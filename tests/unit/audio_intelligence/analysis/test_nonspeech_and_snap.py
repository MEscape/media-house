"""Unit tests for acoustic non-speech detection (packaging/handling) and refined word snapping."""

import numpy as np
from numpy.typing import NDArray
from scipy import signal as dsp

from media_house.modules.audio_intelligence.domain.analysis.acoustic import (
    OBJECT_HANDLING,
    PACKAGING_NOISE,
    AcousticTrack,
)
from media_house.modules.audio_intelligence.domain.analysis.config import AcousticConfig
from media_house.modules.audio_intelligence.domain.analysis.snap import snap_to_speech
from media_house.modules.audio_intelligence.domain.builder import BuildContext, build_transcript
from media_house.modules.audio_intelligence.domain.transcript import Transcript
from media_house.modules.audio_intelligence.infrastructure.acoustic_extractor import (
    AudioSignal,
    measure_band_level,
    measure_energy,
    measure_speech_band_level,
)
from media_house.modules.audio_intelligence.infrastructure.local_activity import (
    measure_local_activity,
)
from media_house.modules.audio_intelligence.infrastructure.nonspeech_detector import (
    detect_nonspeech_events,
)
from tests.support.analysis_fakes import raw_segments
from tests.support.audio_fakes import CREATED

RATE = 16_000


def _transcript(groups: list[list[tuple[str, float, float]]], duration: float) -> Transcript:
    return build_transcript(
        raw_segments(groups),
        BuildContext("src", "wav", duration, 0.0, 16_000, 1, 1, CREATED),
    )


def _voiced_vowel(duration: float, f0: float = 135.0, gain: float = 0.18) -> NDArray[np.float32]:
    t = np.arange(round(duration * RATE), dtype=np.float64) / RATE
    wave = sum((gain / k) * np.sin(2 * np.pi * k * f0 * t) for k in range(1, 7))
    env = np.hanning(len(t))
    return np.asarray(wave * (0.2 + 0.8 * env), dtype=np.float32)


def _plastic_crinkle(duration: float, seed: int = 1, gain: float = 0.22) -> NDArray[np.float32]:
    rng = np.random.default_rng(seed)
    raw = rng.standard_normal(round(duration * RATE))
    sos = dsp.butter(4, 3200.0, "highpass", fs=RATE, output="sos")
    crinkle = dsp.sosfilt(sos, raw)
    # Rapid envelope modulation like crinkling foil / plastic packaging
    t = np.arange(len(crinkle)) / RATE
    mod = 0.5 + 0.5 * np.sin(2 * np.pi * 14.0 * t)
    return np.asarray(crinkle / (np.std(crinkle) + 1e-9) * gain * mod, dtype=np.float32)


def _cardboard_handling(duration: float, seed: int = 2, gain: float = 0.20) -> NDArray[np.float32]:
    rng = np.random.default_rng(seed)
    raw = rng.standard_normal(round(duration * RATE))
    sos = dsp.butter(4, [250.0, 1800.0], "bandpass", fs=RATE, output="sos")
    thud = dsp.sosfilt(sos, raw)
    return np.asarray(thud / (np.std(thud) + 1e-9) * gain, dtype=np.float32)


def _run_nonspeech(
    samples: NDArray[np.float32], voiced_spans: list[tuple[float, float]]
) -> list[tuple[str, float, float, float]]:
    config = AcousticConfig()
    signal = AudioSignal(samples.astype(np.float32), RATE)
    frames = int(np.ceil(signal.duration / config.hop))
    rms_db, _ = measure_energy(signal, config, frames)
    band_db = measure_band_level(signal, config, frames)
    speech_band_db = measure_speech_band_level(signal, config, frames)
    f0 = np.full(frames, np.nan, dtype=np.float64)
    conf = np.zeros(frames, dtype=np.float64)
    for start, end in voiced_spans:
        lo, hi = round(start / config.hop), round(end / config.hop)
        f0[lo:hi] = 135.0
        conf[lo:hi] = 0.90
    activity = measure_local_activity(
        rms_db, band_db, f0, conf, config, speech_band_db=speech_band_db
    )
    events = detect_nonspeech_events(
        signal.samples,
        signal.sample_rate,
        rms_db=rms_db,
        speech_band_db=speech_band_db,
        band_db=band_db,
        f0=f0,
        pitch_confidence=conf,
        speech_activity=activity,
        config=config,
    )
    return [(e.kind, e.start, e.end, e.confidence or 0.0) for e in events]


def test_detects_plastic_packaging_and_cardboard_handling_without_flagging_speech() -> None:
    rng = np.random.default_rng(42)
    total = round(8.0 * RATE)
    samples = (rng.standard_normal(total) * 1e-4).astype(np.float32)

    # 0.5-1.5s: normal voiced speech
    samples[round(0.5 * RATE) : round(1.5 * RATE)] += _voiced_vowel(1.0, gain=0.18)
    # 2.2-3.4s: plastic bag crinkling (unvoiced, high-frequency)
    samples[round(2.2 * RATE) : round(3.4 * RATE)] += _plastic_crinkle(1.2)
    # 4.2-5.2s: cardboard box handling (unvoiced, low-mid broadband)
    samples[round(4.2 * RATE) : round(5.2 * RATE)] += _cardboard_handling(1.0)
    # 6.0-7.0s: quiet low-volume speech (-20 dB)
    samples[round(6.0 * RATE) : round(7.0 * RATE)] += _voiced_vowel(1.0, gain=0.02)

    found = _run_nonspeech(samples, voiced_spans=[(0.5, 1.5), (6.0, 7.0)])

    pkg = [e for e in found if e[0] == PACKAGING_NOISE]
    hdl = [e for e in found if e[0] == OBJECT_HANDLING]
    assert len(pkg) == 1 and 2.1 <= pkg[0][1] <= 2.3 and 3.3 <= pkg[0][2] <= 3.5
    assert len(hdl) == 1 and 4.1 <= hdl[0][1] <= 4.3 and 5.1 <= hdl[0][2] <= 5.3
    # Neither normal speech nor quiet speech is flagged
    assert not any(e[1] < 1.6 and e[2] > 0.4 for e in found)
    assert not any(e[1] < 7.1 and e[2] > 5.9 for e in found)


def test_speech_mixed_with_plastic_crinkle_is_never_flagged_as_nonspeech() -> None:
    rng = np.random.default_rng(7)
    total = round(4.0 * RATE)
    samples = (rng.standard_normal(total) * 1e-4).astype(np.float32)
    # Speaker talks while crinkling plastic packaging simultaneously (1.0-2.5s)
    samples[round(1.0 * RATE) : round(2.5 * RATE)] += _voiced_vowel(1.5, gain=0.16)
    samples[round(1.0 * RATE) : round(2.5 * RATE)] += _plastic_crinkle(1.5, gain=0.12)

    found = _run_nonspeech(samples, voiced_spans=[(1.0, 2.5)])
    assert found == []


def test_snap_rejects_next_word_onset_and_unvoiced_handling_noise_in_stretched_word() -> None:
    # 10 s track at 20 ms hop (500 frames)
    n = 500
    speech = [0.0] * n
    f0 = [float("nan")] * n
    conf = [0.0] * n
    # Word 0 real speech: 0.20 - 0.80 s (frames 10..40, voiced)
    for i in range(10, 40):
        speech[i], f0[i], conf[i] = 1.0, 140.0, 0.9
    # Unvoiced handling noise inside stretched word: 2.00 - 2.60 s (frames 100..130, unvoiced)
    for i in range(100, 130):
        speech[i] = 1.0
    # Next word onset reaching back into stretched word end: 3.70 - 4.00 s (frames 185..200)
    for i in range(185, 230):
        speech[i], f0[i], conf[i] = 1.0, 150.0, 0.9

    track = AcousticTrack.of(
        origin=0.0,
        hop=0.02,
        f0=f0,
        pitch_confidence=conf,
        rms_db=[-20.0 if s else -60.0 for s in speech],
        loudness=[-20.0 if s else -60.0 for s in speech],
        speech=speech,
    )
    transcript = _transcript(
        [[("Kaufen.", 0.2, 4.0), ("Jetzt", 4.0, 4.6)]],
        duration=10.0,
    )

    snapped = snap_to_speech(transcript, track)

    # Word 0 snaps back to ~0.86 s instead of staying stretched across handling noise / onset
    assert 0.80 <= snapped.words[0].end <= 0.92
    assert snapped.words[0].raw_end == 4.0


def test_snap_extends_early_ended_word_over_its_own_decaying_tail() -> None:
    n = 200  # 4.0 s
    speech = [0.0] * n
    f0 = [float("nan")] * n
    conf = [0.0] * n
    # Word 0 actually speaks 0.20 - 1.10 s (frames 10..55), but recogniser ended it at 0.70 s
    for i in range(10, 55):
        speech[i], f0[i], conf[i] = 1.0, 140.0, 0.9
    # Word 1 speaks 2.50 - 3.00 s (frames 125..150)
    for i in range(125, 150):
        speech[i], f0[i], conf[i] = 1.0, 145.0, 0.9

    track = AcousticTrack.of(
        origin=0.0,
        hop=0.02,
        f0=f0,
        pitch_confidence=conf,
        rms_db=[-20.0 if s else -60.0 for s in speech],
        loudness=[-20.0 if s else -60.0 for s in speech],
        speech=speech,
    )
    transcript = _transcript(
        [[("Feuerwerk.", 0.2, 0.7), ("Weiter", 2.5, 3.0)]],
        duration=4.0,
    )

    snapped = snap_to_speech(transcript, track)

    assert snapped.words[0].end >= 1.10
    assert snapped.words[0].end <= 1.25
    assert snapped.words[0].raw_end == 0.7
