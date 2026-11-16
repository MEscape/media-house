"""The experimental local-floor/hysteresis activity challenger (A11) on synthetic signals."""

import numpy as np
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
    # the whole-file floor calls every pause of the noisy half speech: the disagreement A11 targets
    assert max(1 - share(current, s, e) for s, e in pauses) <= 0.1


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
