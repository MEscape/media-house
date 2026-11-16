"""Time-local recording-defect localization (A13) on synthetic signals with known faults."""

import numpy as np
import pytest
from numpy.typing import NDArray

from media_house.modules.audio_intelligence.domain.analysis.acoustic import (
    DEFECT_CLICK,
    DEFECT_CLIPPING,
    DEFECT_DROPOUT,
    DEFECT_HUM,
    DEFECT_LEVEL_STEP,
    IMPULSE,
    AudioEvent,
)
from media_house.modules.audio_intelligence.infrastructure.defect_localizer import (
    localize_defects,
)

RATE = 16_000
HOP = 0.02
type Wave = NDArray[np.float64]


def at_level(x: Wave, dbfs: float) -> Wave:
    return np.asarray(x * (10 ** (dbfs / 20) / np.sqrt(np.mean(x**2))), dtype=np.float64)


def voice(seconds: float, dbfs: float, glide: tuple[float, float] = (150.0, 150.0)) -> Wave:
    t = np.arange(round(seconds * RATE)) / RATE
    phase = 2 * np.pi * np.cumsum(np.linspace(*glide, len(t))) / RATE
    x = at_level(np.sum([np.sin(k * phase) / k for k in range(1, 7)], axis=0), dbfs)
    ramp = np.sin(np.linspace(0, np.pi / 2, 160)) ** 2  # 10 ms: real voices do not start in a step
    x[:160] *= ramp
    x[-160:] *= ramp[::-1]
    return x


def noise(seconds: float, dbfs: float, seed: int = 0) -> Wave:
    return at_level(np.random.default_rng(seed).standard_normal(round(seconds * RATE)), dbfs)


def defects(
    x: Wave,
    *,
    speech: Wave | None = None,
    rms_db: Wave | None = None,
    transients: tuple[AudioEvent, ...] = (),
) -> list[AudioEvent]:
    frames = len(x) * 50 // RATE
    return localize_defects(
        x.astype(np.float32),
        RATE,
        np.full(frames, -30.0) if rms_db is None else rms_db,
        np.ones(frames) if speech is None else speech,
        HOP,
        transients,
    )


def kinds(found: list[AudioEvent], kind: str) -> list[AudioEvent]:
    return [e for e in found if e.kind == kind]


def test_clean_speech_and_room_noise_have_no_defects() -> None:
    x = np.concatenate((voice(1.5, -18, (110, 190)), noise(0.5, -60), voice(1.5, -14, (180, 120))))

    assert defects(x) == []


# --- clipping ------------------------------------------------------------------------------------
@pytest.mark.parametrize(("gain", "full_scale"), [(1.0, True), (0.4, False)])
def test_held_peaks_are_localized_as_clipping_also_after_attenuation(
    gain: float, full_scale: bool
) -> None:
    x = voice(3.0, -14)
    hot = slice(16_000, 24_000)
    x[hot] = np.clip(x[hot] * 8, -1.0, 1.0)
    found = kinds(defects(x * gain), DEFECT_CLIPPING)

    assert found
    assert all(e.start >= 1.0 and e.end <= 1.5 for e in found)
    assert (found[0].details["level_dbfs"] > -0.5) is full_scale
    assert all(0 < (e.confidence or 0) <= 1 and 0 < e.strength <= 1 for e in found)


def test_a_loud_clean_sine_peak_is_not_clipping() -> None:
    t = np.arange(2 * RATE) / RATE

    assert kinds(defects(0.99 * np.sin(2 * np.pi * 100 * t)), DEFECT_CLIPPING) == []


# --- hum -----------------------------------------------------------------------------------------
@pytest.mark.parametrize("mains", [50.0, 60.0])
def test_mains_hum_is_found_where_it_is(mains: float) -> None:
    t = np.arange(8 * RATE) / RATE
    hum = sum(0.003 / k * np.sin(2 * np.pi * mains * k * t) for k in (1, 2, 3))
    x = noise(8.0, -60) + np.where((t >= 2) & (t < 6), hum, 0.0)
    found = kinds(defects(x), DEFECT_HUM)

    assert len(found) == 1
    assert found[0].details["mains_hz"] == mains
    assert 1.5 <= found[0].start <= 2.5 and 5.5 <= found[0].end <= 6.5


def test_gliding_voiced_speech_is_not_hum() -> None:
    x = np.concatenate([voice(1.0, -18, (95 + 10 * i, 140 - 5 * i)) for i in range(6)])

    assert kinds(defects(x + noise(6.0, -60)), DEFECT_HUM) == []


# --- level steps ---------------------------------------------------------------------------------
def test_a_jump_of_the_background_level_is_a_step() -> None:
    rms_db = np.concatenate((np.full(150, -62.0), np.full(150, -44.0)))
    rms_db += np.random.default_rng(1).normal(0, 1.0, 300)
    found = kinds(
        defects(np.zeros(6 * RATE), rms_db=rms_db, speech=np.zeros(300)), DEFECT_LEVEL_STEP
    )

    assert len(found) == 1
    assert found[0].start == pytest.approx(3.0, abs=0.1)
    assert found[0].details["jump_db"] == pytest.approx(18.0, abs=2.0)


def test_a_speech_onset_is_not_a_level_step() -> None:
    rms_db = np.concatenate((np.full(150, -62.0), np.full(100, -20.0), np.full(50, -62.0)))
    speech = np.concatenate((np.zeros(150), np.ones(100), np.zeros(50)))

    found = defects(np.zeros(6 * RATE), rms_db=rms_db, speech=speech)

    assert kinds(found, DEFECT_LEVEL_STEP) == []


# --- dropouts ------------------------------------------------------------------------------------
def test_digital_silence_inside_speech_is_a_dropout() -> None:
    x = voice(2.0, -18)
    x[16_000:16_480] = 0.0  # 30 ms
    found = kinds(defects(x), DEFECT_DROPOUT)

    assert len(found) == 1
    assert found[0].start == pytest.approx(1.0, abs=0.002)
    assert found[0].end == pytest.approx(1.03, abs=0.002)
    assert found[0].details["exact_zero"] == 1.0


def test_a_faded_pause_and_silence_outside_speech_are_not_dropouts() -> None:
    fade = np.linspace(1.0, 0.0, 800)
    x = np.concatenate((voice(1.0, -18), np.zeros(3200), voice(1.0, -18)))
    x[16_000 - 800 : 16_000] *= fade
    x[19_200:20_000] *= fade[::-1]
    speech = np.ones(len(x) * 50 // RATE)

    assert kinds(defects(x, speech=speech), DEFECT_DROPOUT) == []
    gap = np.concatenate((voice(1.0, -18), np.zeros(1600)))
    assert (
        kinds(defects(gap, speech=np.concatenate((np.ones(50), np.zeros(5)))), DEFECT_DROPOUT) == []
    )


# --- clicks versus plosives ----------------------------------------------------------------------
def plosive(peak: float, seed: int) -> Wave:
    """A 15 ms broadband burst decaying in ~4 ms, like a /p/ or /t/ release."""
    t = np.arange(240) / RATE
    burst = np.random.default_rng(seed).standard_normal(240) * np.exp(-t / 0.004)
    return np.asarray(peak * burst / np.abs(burst).max(), dtype=np.float64)


def test_a_single_sample_click_is_found_in_silence_and_in_speech() -> None:
    x = np.concatenate((noise(1.0, -70), voice(1.0, -20), noise(1.0, -70)))
    x[8_000] += 0.4
    x[24_000] += 0.4
    found = kinds(defects(x), DEFECT_CLICK)

    assert [round(e.start, 2) for e in found] == [0.5, 1.5]
    assert all(e.end - e.start <= 0.001 for e in found)


@pytest.mark.parametrize("seed", range(5))
def test_plosive_bursts_before_vowels_are_never_clicks(seed: int) -> None:
    parts = [noise(0.3, -65, seed)]
    for i in range(4):
        parts += [plosive(0.5, seed * 10 + i), voice(0.25, -20, (130, 170)), noise(0.2, -65, i)]
    found = defects(np.concatenate(parts))

    assert kinds(found, DEFECT_CLICK) == []


def test_a_spike_inside_a_bang_is_left_to_the_impulse_event() -> None:
    x = noise(2.0, -70)
    x[16_000] += 0.4
    bang = AudioEvent(kind=IMPULSE, start=0.99, end=1.2, strength=0.8)

    assert kinds(defects(x, transients=(bang,)), DEFECT_CLICK) == []
    assert len(kinds(defects(x), DEFECT_CLICK)) == 1


def test_defects_are_deterministic_and_sorted() -> None:
    x = voice(3.0, -14)
    x[8_000] += 0.5
    x[30_000:30_400] = 0.0
    first, again = defects(x), defects(x)

    assert first == again
    assert [e.start for e in first] == sorted(e.start for e in first)
    assert {e.source for e in first} == {"defects/defects-1"}
