"""Silero VAD behind the ``VoiceActivityDetector`` port (optional ``vad`` extra, MIT licence).

A comparison detector for benchmarks (backlog A12), not part of the production analysis. Only
the TorchScript model bundled inside the ``silero-vad`` wheel is used: nothing is downloaded.
Inference runs on one CPU thread with fixed settings, so the same file always gives the same
regions. Without the package it reports ``not_available`` instead of failing.
"""

import importlib.util
import threading
from importlib.metadata import PackageNotFoundError, version
from math import gcd
from pathlib import Path
from typing import Any

import numpy as np
from scipy import signal as dsp

from media_house.modules.audio_intelligence.application.ports import SpeechRegion
from media_house.modules.audio_intelligence.infrastructure.wav_io import read_mono_pcm16
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import ExternalSystemError

NOT_AVAILABLE = "not_available"
_RATE = 16_000
#: Fixed postprocessing settings (part of the identity); upstream defaults, written out.
SETTINGS: dict[str, float] = {
    "threshold": 0.5,
    "min_speech_duration_ms": 250,
    "min_silence_duration_ms": 100,
    "speech_pad_ms": 30,
}


class SileroVoiceActivityDetector:
    """Structurally implements ``application.ports.VoiceActivityDetector``."""

    def __init__(self) -> None:
        self._model: Any = None
        self._lock = threading.Lock()

    def identity(self) -> dict[str, str]:
        try:
            engine = f"silero-vad-{version('silero-vad')}"
        except PackageNotFoundError:
            engine = NOT_AVAILABLE
        return {
            "vad": engine,
            "model": "silero_vad.jit (bundled)",
            "settings": ",".join(f"{k}={v:g}" for k, v in sorted(SETTINGS.items())),
            "threads": "1",
        }

    def unavailable(self) -> str | None:
        if importlib.util.find_spec("silero_vad") is None:
            return "silero-vad is not installed (optional extra: vad)."
        return None

    def detect(self, audio: Path, cancellation: CancellationToken) -> tuple[SpeechRegion, ...]:
        reason = self.unavailable()
        if reason is not None:
            raise ExternalSystemError(reason, user_message="Silero VAD is not installed.")
        samples, rate = read_mono_pcm16(audio)
        if rate != _RATE:
            common = gcd(rate, _RATE)
            samples = dsp.resample_poly(samples, _RATE // common, rate // common).astype(np.float32)
        cancellation.raise_if_cancelled()
        try:
            import torch
            from silero_vad import get_speech_timestamps, load_silero_vad

            with self._lock:
                if self._model is None:
                    self._model = load_silero_vad(onnx=False)
                previous = torch.get_num_threads()
                torch.set_num_threads(1)
                try:
                    self._model.reset_states()
                    found = get_speech_timestamps(
                        torch.from_numpy(np.ascontiguousarray(samples)),
                        self._model,
                        sampling_rate=_RATE,
                        threshold=SETTINGS["threshold"],
                        min_speech_duration_ms=int(SETTINGS["min_speech_duration_ms"]),
                        min_silence_duration_ms=int(SETTINGS["min_silence_duration_ms"]),
                        speech_pad_ms=int(SETTINGS["speech_pad_ms"]),
                    )
                finally:
                    torch.set_num_threads(previous)
        except Exception as exc:
            raise ExternalSystemError(
                f"Silero VAD failed: {exc}", user_message="Voice activity detection failed."
            ) from exc
        return tuple(
            SpeechRegion(round(item["start"] / _RATE, 4), round(item["end"] / _RATE, 4))
            for item in found
        )
