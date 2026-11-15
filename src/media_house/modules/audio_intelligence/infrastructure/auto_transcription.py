"""Hardware-aware transcription engine selector with failover between WhisperX and Groq."""

from collections.abc import Callable
from pathlib import Path
from typing import Literal

from media_house.modules.audio_intelligence.application.ports import (
    EngineIdentity,
    TranscriptionEngine,
)
from media_house.modules.audio_intelligence.domain.raw import RawTranscription
from media_house.modules.audio_intelligence.domain.values import TranscriptionConfig
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import ExternalSystemError
from media_house.shared.logging import get_logger

_log = get_logger(__name__)


class AutoTranscriptionEngine:
    """Selects local WhisperX or remote Groq based on GPU VRAM headroom and upload policy."""

    def __init__(
        self,
        local: TranscriptionEngine,
        remote: TranscriptionEngine | None = None,
        *,
        mode: Literal["auto", "local", "remote"] = "auto",
        allow_remote_upload: bool = False,
        has_remote_key: bool = False,
        cuda_headroom_fn: Callable[[], bool] | None = None,
    ) -> None:
        self._local = local
        self._remote = remote
        self._mode = mode
        self._allow_remote = allow_remote_upload
        self._has_remote_key = has_remote_key
        self._cuda_headroom = cuda_headroom_fn or (lambda: False)

    def _ordered_engines(self, config: TranscriptionConfig) -> tuple[TranscriptionEngine, ...]:
        if self._mode == "local":
            return (self._local,)
        if config.engine == "whisperx":
            return (self._local,)
        remote_ready = self._remote is not None and self._allow_remote and self._has_remote_key
        if self._mode == "remote":
            if remote_ready and self._remote is not None:
                return (self._remote,)
            return (self._local,)
        # auto mode
        if config.engine == "groq":
            if remote_ready and self._remote is not None:
                return (self._remote, self._local)
            return (self._local,)
        if self._cuda_headroom():
            if remote_ready and self._remote is not None:
                return (self._local, self._remote)
            return (self._local,)
        if remote_ready and self._remote is not None:
            return (self._remote, self._local)
        return (self._local,)

    def identity(self, config: TranscriptionConfig) -> EngineIdentity:
        for engine in self._ordered_engines(config):
            try:
                return engine.identity(config)
            except ExternalSystemError:
                continue
        return self._local.identity(config)

    def transcribe(
        self,
        audio: Path,
        config: TranscriptionConfig,
        cancellation: CancellationToken,
        on_stage: Callable[[str], None],
    ) -> RawTranscription:
        candidates = self._ordered_engines(config)
        last_error: ExternalSystemError | None = None
        for idx, engine in enumerate(candidates):
            cancellation.raise_if_cancelled()
            try:
                return engine.transcribe(audio, config, cancellation, on_stage)
            except ExternalSystemError as exc:
                last_error = exc
                if idx + 1 < len(candidates):
                    _log.warning(
                        "Transcription engine failed, failing over",
                        reason=exc.user_message,
                        mode=self._mode,
                    )
                    continue
                raise
        if last_error is None:
            raise ExternalSystemError("No transcription engine available")
        raise last_error
