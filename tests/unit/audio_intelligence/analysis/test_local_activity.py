"""The experimental local-floor/hysteresis activity challenger (A11) on synthetic signals."""

import numpy as np
import pytest
from numpy.typing import NDArray
from scipy import signal as dsp

from media_house.modules.audio_intelligence.domain.analysis.config import AcousticConfig
from media_house.modules.audio_intelligence.infrastructure.acoustic_extractor import (
    AudioSignal,
    measure_activity,
    measure_band_level,
    measure_energy,
)
from media_house.modules.audio_intelligence.infrastructure.local_activity import (
    measure_local_activity,
)

RATE = 16_000
CONFIG = AcousticConfig(activity_detector="local_hysteresis")
type Wave = NDArray[np.float64]


def at_level(x: Wave, dbfs: float) -> Wave:
    return np.asarray(x * (10 ** (dbfs / 20) / np.sqrt(np.mean(x**2))), dtype=np.float64)


def voice(seconds: float, dbfs: float) -> Wave:
    t = np.arange(round(seconds * RATE)) / RATE
    return at_level(
        np.sum([np.sin(2 * np.pi * 150 * k * t) / k for k in range(1, 7)], axis=0), dbfs
    )


def noise(seconds: float, dbfs: float, seed: int, band: tuple[str, float] | None = None) -> Wave:
    x = np.random.default_rng(seed).standard_normal(round(seconds * RATE))
    if band is not None:
        x = dsp.sosfilt(dsp.butter(6, band[1], band[0], fs=RATE, output="sos"), x)
    return at_level(x, dbfs)


def both(x: Wave) -> tuple[Wave, Wave]:
    """(challenger, current production) activity of ``x`` from energy alone (no pitch)."""
    sig = AudioSignal(x.astype(np.float32), RATE)
    frames = len(x) * 50 // RATE
    rms_db, _ = measure_energy(sig, CONFIG, frames)
    band = measure_band_level(sig, CONFIG, frames)
    unvoiced = np.full(frames, np.nan)
    return (
        measure_local_activity(rms_db, band, unvoiced, unvoiced, CONFIG),
        measure_activity(rms_db, unvoiced, unvoiced, CONFIG),
    )


def share(mask: Wave, start: float, end: float) -> float:
    return float(mask[round(start * 50) : round(end * 50)].mean())


def test_a_rising_noise_floor_is_followed_so_pauses_in_the_noisy_part_stay_pauses() -> None:
    bursts = np.concatenate([np.concatenate((voice(0.6, -20), np.zeros(9600))) for _ in range(8)])
    quiet = bursts + noise(len(bursts) / RATE, -65, seed=1)
    loud = 2 * bursts + noise(len(bursts) / RATE, -35, seed=2)
    challenger, current = both(np.concatenate((quiet, loud)))
    half = len(quiet) / RATE
    pauses = [(half + 1.2 * i + 0.7, half + 1.2 * i + 1.1) for i in range(1, 7)]
    talk = [(half + 1.2 * i + 0.1, half + 1.2 * i + 0.5) for i in range(1, 7)]

    assert min(1 - share(challenger, s, e) for s, e in pauses) >= 0.9
    assert min(share(challenger, s, e) for s, e in talk) >= 0.9
    # adaptive-2 now tracks changing noise floors too, keeping noisy pauses as pauses
    assert min(1 - share(current, s, e) for s, e in pauses) >= 0.9


def test_a_quiet_fricative_onset_is_kept_with_its_vowel() -> None:
    room = noise(2.0, -55, seed=3, band=("lowpass", 800))
    fricative = noise(0.15, -62, seed=4, band=("highpass", 4000))
    x = room.copy()
    x[16_000:18_400] += fricative
    x[18_400:26_400] += voice(0.5, -20)
    challenger, current = both(x)

    assert share(challenger, 1.02, 1.15) >= 0.8
    assert share(current, 1.02, 1.12) <= 0.2
    assert share(challenger, 0.2, 0.8) == 0.0  # the rescue never invents speech in room tone


def test_a_short_dropout_is_bridged_but_a_real_pause_is_not() -> None:
    x = np.concatenate(
        (voice(1.0, -20), np.zeros(1920), voice(1.0, -20), np.zeros(8000), voice(1.0, -20))
    ) + noise(3.62, -70, seed=5)
    challenger, current = both(x)

    assert share(challenger, 0.9, 1.2) == 1.0  # 120 ms dropout bridged
    assert share(current, 1.0, 1.12) < 1.0  # production's 60 ms bridge leaves the hole
    assert share(challenger, 2.25, 2.55) == 0.0  # the 500 ms pause stays a pause


def test_steady_background_alone_is_never_speech_and_results_are_stable() -> None:
    x = noise(6.0, -40, seed=6)

    first, _ = both(x)
    again, _ = both(x)

    assert first.sum() == 0.0
    assert np.array_equal(first, again)


def test_empty_input_gives_empty_activity() -> None:
    empty = np.zeros(0)

    assert len(measure_local_activity(empty, empty, empty, empty, CONFIG)) == 0


def test_steady_voiced_speech_without_pauses_stays_active() -> None:
    frames = 150
    level = np.full(frames, -20.0)
    f0 = np.full(frames, 150.0)
    conf = np.full(frames, 0.9)
    nan = np.full(frames, np.nan)

    activity = measure_local_activity(level, nan, f0, conf, CONFIG)

    assert activity.mean() == 1.0


def test_voiced_tonal_background_in_gaps_does_not_hold_speech_active() -> None:
    frames = 400  # 8 s
    level = np.full(frames, -38.0)
    level[50:120] = -22.0
    level[260:330] = -22.0
    # Tonal hum / harmonic music makes every frame voiced, including the 2.8 s gap.
    f0 = np.full(frames, 120.0)
    conf = np.full(frames, 0.9)
    nan = np.full(frames, np.nan)

    activity = measure_local_activity(level, nan, f0, conf, CONFIG)

    assert activity[50:120].mean() == 1.0
    assert activity[260:330].mean() == 1.0
    assert activity[125:255].mean() == 0.0


def test_abrupt_background_noise_step_produces_no_false_speech() -> None:
    rng = np.random.default_rng(7)
    levels = np.concatenate((np.full(500, -70.0), np.full(500, -45.0)))
    levels += rng.normal(0.0, 0.3, len(levels))
    nan = np.full(len(levels), np.nan)

    activity = measure_local_activity(levels, nan, nan, nan, CONFIG)

    assert activity.sum() == 0.0


def test_continuous_voiced_speech_is_not_learned_as_background() -> None:
    levels = np.concatenate((np.full(100, -75.0), np.full(500, -30.0)))
    voiced = np.arange(len(levels)) >= 100
    f0 = np.where(voiced, 150.0, np.nan)
    conf = np.where(voiced, 0.9, np.nan)
    nan = np.full(len(levels), np.nan)

    activity = measure_local_activity(levels, nan, f0, conf, CONFIG)

    assert activity[voiced].mean() == 1.0
    assert activity[~voiced].sum() == 0.0


def test_pre_speech_edge_breath_is_dropped_while_quiet_voiced_word_survives() -> None:
    frames = 350  # 7 s
    levels = np.full(frames, -70.0)
    f0 = np.full(frames, np.nan)
    conf = np.full(frames, np.nan)
    # Normal voiced word [25, 75), 1.4 s gap with 0.36 s unvoiced breath ending 60 ms before word 2
    levels[25:75] = -22.0
    f0[25:75], conf[25:75] = 150.0, 0.9
    levels[124:142] = -46.0  # unvoiced breath (0.36 s), 3 frames (60 ms) before next word
    levels[145:195] = -22.0
    f0[145:195], conf[145:195] = 150.0, 0.9
    # Quiet voiced word (-16 dB below normal, still voiced) [260, 300)
    levels[260:300] = -38.0
    f0[260:300], conf[260:300] = 150.0, 0.9
    nan = np.full(frames, np.nan)

    activity = measure_local_activity(levels, nan, f0, conf, CONFIG)

    assert activity[25:75].mean() == 1.0
    assert activity[124:142].sum() == 0.0
    assert activity[145:195].mean() == 1.0
    assert activity[260:300].mean() == 1.0


def test_breath_events_are_emitted_for_rejected_inhales_and_not_clean_speech() -> None:
    from media_house.modules.audio_intelligence.infrastructure.local_activity import (
        measure_local_activity_with_breaths,
    )

    frames = 300
    levels = np.full(frames, -64.0)
    f0 = np.full(frames, np.nan)
    conf = np.full(frames, np.nan)
    levels[25:75], f0[25:75], conf[25:75] = -22.0, 150.0, 0.9
    levels[145:195], f0[145:195], conf[145:195] = -22.0, 150.0, 0.9
    nan = np.full(frames, np.nan)

    _, clean_breaths = measure_local_activity_with_breaths(levels, nan, f0, conf, CONFIG)
    assert clean_breaths == ()

    levels[110:128] = -46.0  # 0.36 s unvoiced inhale in the gap
    activity, breaths = measure_local_activity_with_breaths(levels, nan, f0, conf, CONFIG)
    assert activity[110:128].sum() == 0.0
    assert len(breaths) == 1
    assert breaths[0].start == pytest.approx(110 * CONFIG.hop)
    assert breaths[0].end == pytest.approx(128 * CONFIG.hop)
    assert breaths[0].below_speech_db >= 18.0
