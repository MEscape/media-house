"""Hardware- and policy-aware routing tests for ``AutoTranscriptionEngine``."""

from collections.abc import Callable
from pathlib import Path

import pytest

from media_house.modules.audio_intelligence.application.ports import EngineIdentity
from media_house.modules.audio_intelligence.domain.raw import (
    ALIGNMENT_FORCED,
    ALIGNMENT_SEGMENT,
    RawTranscription,
)
from media_house.modules.audio_intelligence.domain.values import TranscriptionConfig
from media_house.modules.audio_intelligence.infrastructure.auto_transcription import (
    AutoTranscriptionEngine,
)
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import ExternalSystemError


def _raw(engine: str, alignment_method: str, device: str) -> RawTranscription:
    return RawTranscription(
        segments=(),
        language="en",
        language_detected=False,
        engine=engine,
        engine_version="1.0",
        model="large-v3",
        model_source=None,
        alignment_engine="wav2vec2" if alignment_method == ALIGNMENT_FORCED else None,
        alignment_model=None,
        alignment_method=alignment_method,
        device=device,
        compute_type="float16" if device == "cuda" else "remote",
    )


class _FakeEngine:
    def __init__(self, identity: EngineIdentity, result: RawTranscription | Exception) -> None:
        self._identity = identity
        self._result = result
        self.calls = 0

    def identity(self, config: TranscriptionConfig) -> EngineIdentity:
        return self._identity

    def transcribe(
        self,
        audio: Path,
        config: TranscriptionConfig,
        cancellation: CancellationToken,
        on_stage: Callable[[str], None],
    ) -> RawTranscription:
        self.calls += 1
        on_stage(f"fake:{self._identity.name}")
        if isinstance(self._result, Exception):
            raise self._result
        return self._result


def test_auto_prefers_local_whisperx_when_cuda_headroom_exists(tmp_path: Path) -> None:
    local = _FakeEngine(
        EngineIdentity("whisperx", "3.0"),
        _raw("whisperx", ALIGNMENT_FORCED, "cuda"),
    )
    remote = _FakeEngine(
        EngineIdentity("groq", "1.0"),
        _raw("groq", ALIGNMENT_SEGMENT, "remote"),
    )
    engine = AutoTranscriptionEngine(
        local,
        remote,
        mode="auto",
        allow_remote_upload=True,
        has_remote_key=True,
        cuda_headroom_fn=lambda: True,
    )
    stages: list[str] = []
    config = TranscriptionConfig(engine="auto")

    assert engine.identity(config) == EngineIdentity("whisperx", "3.0")
    out = engine.transcribe(tmp_path / "audio.wav", config, CancellationToken(), stages.append)
    assert out.engine == "whisperx"
    assert out.alignment_method == ALIGNMENT_FORCED
    assert local.calls == 1
    assert remote.calls == 0


def test_auto_uses_remote_groq_on_cpu_only_when_upload_allowed_and_key_present(
    tmp_path: Path,
) -> None:
    local = _FakeEngine(
        EngineIdentity("whisperx", "3.0"),
        _raw("whisperx", ALIGNMENT_FORCED, "cpu"),
    )
    remote = _FakeEngine(
        EngineIdentity("groq", "1.0"),
        _raw("groq", ALIGNMENT_SEGMENT, "remote"),
    )
    engine = AutoTranscriptionEngine(
        local,
        remote,
        mode="auto",
        allow_remote_upload=True,
        has_remote_key=True,
        cuda_headroom_fn=lambda: False,
    )
    stages: list[str] = []
    config = TranscriptionConfig(engine="auto")

    assert engine.identity(config) == EngineIdentity("groq", "1.0")
    out = engine.transcribe(tmp_path / "audio.wav", config, CancellationToken(), stages.append)
    assert out.engine == "groq"
    assert out.alignment_method == ALIGNMENT_SEGMENT
    assert remote.calls == 1
    assert local.calls == 0


def test_auto_respects_privacy_flag_and_stays_local_without_cuda(tmp_path: Path) -> None:
    local = _FakeEngine(
        EngineIdentity("whisperx", "3.0"),
        _raw("whisperx", ALIGNMENT_FORCED, "cpu"),
    )
    remote = _FakeEngine(
        EngineIdentity("groq", "1.0"),
        _raw("groq", ALIGNMENT_SEGMENT, "remote"),
    )
    engine = AutoTranscriptionEngine(
        local,
        remote,
        mode="auto",
        allow_remote_upload=False,
        has_remote_key=True,
        cuda_headroom_fn=lambda: False,
    )
    config = TranscriptionConfig(engine="auto")

    assert engine.identity(config) == EngineIdentity("whisperx", "3.0")
    out = engine.transcribe(tmp_path / "audio.wav", config, CancellationToken(), lambda _: None)
    assert out.engine == "whisperx"
    assert local.calls == 1
    assert remote.calls == 0


def test_auto_falls_back_to_local_when_remote_fails(tmp_path: Path) -> None:
    local = _FakeEngine(
        EngineIdentity("whisperx", "3.0"),
        _raw("whisperx", ALIGNMENT_FORCED, "cpu"),
    )
    remote = _FakeEngine(
        EngineIdentity("groq", "1.0"),
        ExternalSystemError("groq 429 rate limited"),
    )
    engine = AutoTranscriptionEngine(
        local,
        remote,
        mode="auto",
        allow_remote_upload=True,
        has_remote_key=True,
        cuda_headroom_fn=lambda: False,
    )

    out = engine.transcribe(
        tmp_path / "audio.wav",
        TranscriptionConfig(engine="auto"),
        CancellationToken(),
        lambda _: None,
    )
    assert out.engine == "whisperx"
    assert remote.calls == 1
    assert local.calls == 1


def test_explicit_mode_and_config_engine_overrides() -> None:
    local = _FakeEngine(
        EngineIdentity("whisperx", "3.0"),
        _raw("whisperx", ALIGNMENT_FORCED, "cuda"),
    )
    remote = _FakeEngine(
        EngineIdentity("groq", "1.0"),
        _raw("groq", ALIGNMENT_SEGMENT, "remote"),
    )
    engine = AutoTranscriptionEngine(
        local,
        remote,
        mode="local",
        allow_remote_upload=True,
        has_remote_key=True,
        cuda_headroom_fn=lambda: False,
    )
    assert engine.identity(TranscriptionConfig(engine="auto")).name == "whisperx"
    # Mode="local" strictly enforces local execution even if caller config asks for another engine.
    assert engine.identity(TranscriptionConfig(engine="groq")).name == "whisperx"

    remote_only = AutoTranscriptionEngine(
        local,
        remote,
        mode="remote",
        allow_remote_upload=False,
        has_remote_key=True,
        cuda_headroom_fn=lambda: True,
    )
    failing_remote = _FakeEngine(
        EngineIdentity("groq", "1.0"),
        ExternalSystemError("down"),
    )
    strict = AutoTranscriptionEngine(
        local,
        failing_remote,
        mode="remote",
        allow_remote_upload=True,
        has_remote_key=True,
    )
    # Explicit mode="remote" still guards on allow_remote_upload/key unless requested via config
    with pytest.raises(ExternalSystemError):
        strict.transcribe(
            Path("unused.wav"),
            TranscriptionConfig(engine="groq"),
            CancellationToken(),
            lambda _: None,
        )
    assert remote_only.identity(TranscriptionConfig(engine="whisperx")).name == "whisperx"
