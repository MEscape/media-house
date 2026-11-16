"""Silero VAD adapter (A12): deterministic, bundled model only; skipped without the extra."""

import importlib.util
from pathlib import Path

import numpy as np
import pytest

from media_house.modules.audio_intelligence.application.ports import VoiceActivityDetector
from media_house.modules.audio_intelligence.infrastructure.silero_vad import (
    NOT_AVAILABLE,
    SileroVoiceActivityDetector,
)
from media_house.shared.concurrency import CancellationToken
from tests.support.analysis_fakes import write_wav

pytestmark = pytest.mark.integration

needs_silero = pytest.mark.skipif(
    importlib.util.find_spec("silero_vad") is None, reason="optional extra 'vad' not installed"
)


def test_without_the_package_it_says_not_available(monkeypatch: pytest.MonkeyPatch) -> None:
    real = importlib.util.find_spec
    monkeypatch.setattr(
        importlib.util,
        "find_spec",
        lambda name, *a: None if name == "silero_vad" else real(name, *a),
    )
    detector: VoiceActivityDetector = SileroVoiceActivityDetector()

    assert detector.unavailable() is not None
    assert NOT_AVAILABLE == "not_available"


@needs_silero
def test_tone_and_noise_give_the_same_regions_every_time(tmp_path: Path) -> None:
    rate = 48_000  # not the model's rate: the adapter resamples deterministically
    t = np.arange(rate) / rate
    rng = np.random.default_rng(0)
    tone = 0.3 * np.sin(2 * np.pi * 150 * t) * (1 + 0.5 * np.sin(2 * np.pi * 4 * t))
    samples = np.concatenate(
        (0.001 * rng.standard_normal(rate), tone, 0.001 * rng.standard_normal(rate))
    )
    wav = write_wav(tmp_path / "probe.wav", samples.tolist(), rate=rate)
    detector = SileroVoiceActivityDetector()

    first = detector.detect(wav, CancellationToken())
    again = SileroVoiceActivityDetector().detect(wav, CancellationToken())

    assert detector.unavailable() is None
    assert detector.identity()["vad"].startswith("silero-vad-6.")
    assert first == again
    assert all(0.0 <= r.start < r.end <= 3.0 for r in first)
    assert not any(r.end <= 0.9 or r.start >= 2.1 for r in first)  # nothing in faint noise alone
