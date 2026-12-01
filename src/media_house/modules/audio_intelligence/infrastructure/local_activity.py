"""Local-floor, hysteretic speech-activity detector (production default).

Per frame (the shared ``hop`` grid):

* **speech-band energy**: when supplied, energy is measured in ``[SPEECH_BAND_LOW_HZ,
  SPEECH_BAND_HIGH_HZ]`` (120-4500 Hz) to reject 50/60 Hz mains hum, low-frequency rumble and
  out-of-band hiss while keeping full-band ``track.rms_db`` unchanged;
* **speech-aware, edge-preserving local floor**: tracks background level over trailing and
  leading ``_FLOOR_WINDOW_S`` windows (excluding voiced frames and their guard neighbourhood),
  taking the maximum of the two sides so abrupt background steps never create false speech and
  long continuous utterances are never learned as background;
* **low-dynamic-range fallback**: when global dynamic range (p95 - p10) is below
  ``_MIN_DYNAMIC_DB``, steady voiced speech above ``_ABSOLUTE_VOICED_FLOOR_DB`` stays active
  while constant unvoiced noise stays silent;
* **hysteresis with floor-guarded voicing**: a run ENTERS above ``floor + activity_margin_db``
  (or voiced ``_VOICED_MARGIN_DB`` above floor) and HOLDS above ``floor + _EXIT_MARGIN_DB`` (or
  voiced ``_VOICED_EXIT_MARGIN_DB`` above floor), so word tails are preserved without letting
  steady tonal hum or harmonic music beds hold speech active across silent gaps;
* **fricative rescue**: quiet unvoiced onsets/tails (/s/, /f/) with high-band energy
  ``_RESCUE_MARGIN_DB`` above their own local floor extend an adjacent speech run by up to
  ``_RESCUE_MAX_S`` (never create a run);
* **breath rejection + duration smoothing**: short unvoiced runs (``_BREATH_MIN_S``..
  ``_BREATH_MAX_S``) at least ``_BREATH_BELOW_DB`` quieter than nearby voiced speech are dropped
  both before and after bridging gaps up to ``_MAX_BRIDGE_S``, so pre-speech inhales near word
  edges do not merge into words and prevent pause confirmation.

Changing any constant here changes the measured values: bump ``LOCAL_ACTIVITY_VERSION``.
"""

from dataclasses import dataclass
from itertools import pairwise

import numpy as np
from numpy.typing import NDArray
from scipy import signal as dsp

from media_house.modules.audio_intelligence.domain.analysis.config import AcousticConfig

type Floats = NDArray[np.float64]

LOCAL_ACTIVITY_VERSION = "local-hysteresis-4"


@dataclass(frozen=True, slots=True)
class DetectedBreath:
    """An unvoiced low-level breath rejected from the speech mask."""

    start: float
    end: float
    peak_db: float
    below_speech_db: float
    strength: float


#: Speech-band passband (Hz) used to reject mains hum, rumble and out-of-band hiss.
SPEECH_BAND_LOW_HZ = 120.0
SPEECH_BAND_HIGH_HZ = 4500.0
#: Low-dynamic-range fallback (continuous steady voice with no pauses vs constant noise).
_MIN_DYNAMIC_DB = 6.0
_ABSOLUTE_VOICED_FLOOR_DB = -60.0
#: Local noise floor estimation.
_FLOOR_WINDOW_S = 3.0
_FLOOR_STEP_S = 0.5
_FLOOR_GUARD_S = 0.10
_FLOOR_MIN_UNVOICED_S = 0.30
_FLOOR_PERCENTILE = 10.0
#: Hysteresis margins above the local noise floor.
_EXIT_MARGIN_DB = 5.0
_VOICED_MARGIN_DB = 3.0
_VOICED_EXIT_MARGIN_DB = 2.0
#: Nothing quieter than this is speech, whatever the local floor (digital silence has none).
_MIN_ACTIVE_DBFS = -70.0
#: Lower edge of the high band the fricative rescue listens to.
FRICATIVE_BAND_HZ = 2500.0
_RESCUE_MARGIN_DB = 6.0
_RESCUE_MAX_S = 0.3
_MAX_BRIDGE_S = 0.1
_MIN_SPEECH_S = 0.06
#: Breath rejection: an UNVOICED run of duration [_BREATH_MIN_S, _BREATH_MAX_S] ...
_BREATH_MIN_S = 0.16
_BREATH_MAX_S = 0.8
#: ... whose loudest frame lies this far below the voiced speech around it is not speech.
_BREATH_BELOW_DB = 18.0
#: The voiced speech level is looked up this far around the run.
_BREATH_CONTEXT_S = 10.0
_BREATH_MAX_VOICED_SHARE = 0.05
_BLOCK = 65_536


def runs(mask: NDArray[np.bool_]) -> list[tuple[int, int]]:
    """``[start, end)`` of every True run."""
    edges = np.diff(np.concatenate(([0], mask.astype(np.int8), [0])))
    return list(
        zip(np.flatnonzero(edges == 1).tolist(), np.flatnonzero(edges == -1).tolist(), strict=True)
    )


def smooth_runs(active: NDArray[np.bool_], max_gap: int, max_speck: int) -> NDArray[np.bool_]:
    """Fill inactive gaps up to ``max_gap`` frames, then drop active runs up to ``max_speck``.

    Only runs enclosed by the other state are changed; the start and end stay as measured.
    """
    result = active.copy()
    for value, max_length in ((False, max_gap), (True, max_speck)):
        boundaries = np.concatenate(
            ([0], np.flatnonzero(np.diff(result.astype(np.int8))) + 1, [len(result)]),
        )
        for start, end in pairwise(boundaries.tolist()):
            if (
                bool(result[start]) is value
                and end - start <= max_length
                and 0 < start < len(result)
                and end < len(result)
            ):
                result[start:end] = not value
    return result


def local_floor(levels: Floats, width: int) -> Floats:
    """Edge-preserving ``_FLOOR_PERCENTILE`` of ``levels`` over trailing/leading ``width`` frames.

    Taking the maximum of trailing and leading window percentiles tracks abrupt background level
    steps immediately without a transient false-speech spike.
    """
    n = len(levels)
    if n <= width:
        return np.full(n, float(np.percentile(levels, _FLOOR_PERCENTILE)), dtype=np.float64)
    windows = np.lib.stride_tricks.sliding_window_view(levels, width)
    # in blocks: the percentile copies its input, and an hour is 180k windows
    values = np.concatenate(
        [
            np.percentile(windows[i : i + _BLOCK], _FLOOR_PERCENTILE, axis=1)
            for i in range(0, len(windows), _BLOCK)
        ],
    )
    left = np.empty(n, dtype=np.float64)
    left[width - 1 :] = values
    left[: width - 1] = values[0]
    right = np.empty(n, dtype=np.float64)
    right[: len(values)] = values
    right[len(values) :] = values[-1]
    return np.maximum(left, right)


def speech_aware_floor(levels: Floats, voiced: NDArray[np.bool_], hop: float) -> Floats:
    """Local noise floor excluding voiced frames (and guard neighbourhood) when available."""
    n = len(levels)
    if n == 0:
        return np.zeros(0, dtype=np.float64)
    width = max(1, round(_FLOOR_WINDOW_S / hop))
    if not voiced.any():
        return local_floor(levels, width)
    guard = max(1, round(_FLOOR_GUARD_S / hop))
    protected = (
        dsp.convolve(
            voiced.astype(np.float64), np.ones(2 * guard + 1), mode="same", method="direct"
        )
        > 0
    )
    background = ~protected
    step = max(1, round(_FLOOR_STEP_S / hop))
    minimum = max(1, round(_FLOOR_MIN_UNVOICED_S / hop))
    anchors_x: list[int] = []
    anchors_y: list[float] = []
    for centre in range(0, n, step):
        estimates: list[float] = []
        left = levels[max(0, centre - width) : centre][background[max(0, centre - width) : centre]]
        if len(left) >= minimum:
            estimates.append(float(np.percentile(left, _FLOOR_PERCENTILE)))
        right = levels[centre : min(n, centre + width)][background[centre : min(n, centre + width)]]
        if len(right) >= minimum:
            estimates.append(float(np.percentile(right, _FLOOR_PERCENTILE)))
        if estimates:
            anchors_x.append(centre)
            anchors_y.append(max(estimates))
    if not anchors_x:
        return np.full(n, float(np.percentile(levels, _FLOOR_PERCENTILE)), dtype=np.float64)
    return np.asarray(np.interp(np.arange(n), anchors_x, anchors_y), dtype=np.float64)


def measure_local_activity(
    rms_db: Floats,
    band_db: Floats,
    f0: Floats,
    confidence: Floats,
    config: AcousticConfig,
    speech_band_db: Floats | None = None,
) -> Floats:
    """1 = speech, 0 = none, per frame.

    ``band_db`` is the high-band level (NaN = unknown); ``speech_band_db`` is optional speech-band
    RMS (falls back to ``rms_db`` when omitted or non-finite).
    """
    speech, _ = measure_local_activity_with_breaths(
        rms_db, band_db, f0, confidence, config, speech_band_db=speech_band_db
    )
    return speech


def measure_local_activity_with_breaths(
    rms_db: Floats,
    band_db: Floats,
    f0: Floats,
    confidence: Floats,
    config: AcousticConfig,
    speech_band_db: Floats | None = None,
) -> tuple[Floats, tuple[DetectedBreath, ...]]:
    """Speech activity mask plus the low-level unvoiced breaths rejected from it."""
    if len(rms_db) == 0:
        return np.zeros(0, dtype=np.float64), ()
    levels = (
        speech_band_db
        if speech_band_db is not None and np.isfinite(speech_band_db).all()
        else rms_db
    )
    voiced = np.isfinite(f0) & (np.nan_to_num(confidence) >= config.voicing_threshold)
    max_gap = round(_MAX_BRIDGE_S / config.hop)
    max_speck = max(0, round(_MIN_SPEECH_S / config.hop) - 1)
    global_floor, global_peak = np.percentile(levels, [10, 95])
    if float(global_peak - global_floor) < _MIN_DYNAMIC_DB:
        active = voiced & (rms_db > _ABSOLUTE_VOICED_FLOOR_DB)
        return smooth_runs(active, max_gap=max_gap, max_speck=max_speck).astype(np.float64), ()
    floor = speech_aware_floor(levels, voiced, config.hop)
    audible = levels > _MIN_ACTIVE_DBFS
    enter = audible & (
        (levels > floor + config.activity_margin_db)
        | (voiced & (levels > floor + _VOICED_MARGIN_DB))
    )
    hold = enter | (
        audible
        & (
            (levels > floor + _EXIT_MARGIN_DB)
            | (voiced & (levels > floor + _VOICED_EXIT_MARGIN_DB))
        )
    )
    active = np.zeros(len(levels), dtype=bool)
    for start, end in runs(hold):
        if enter[start:end].any():
            active[start:end] = True
    if np.isfinite(band_db).all():
        fricative = (
            band_db > speech_aware_floor(band_db, voiced, config.hop) + _RESCUE_MARGIN_DB
        ) & (band_db > _MIN_ACTIVE_DBFS)
        active = _rescue(active, fricative, max(1, round(_RESCUE_MAX_S / config.hop)))
    # Drop breaths before bridging so pre-speech inhales do not merge into the next word,
    # and once more after bridging in case an inhale had a brief internal dip.
    active, breaths_pre = _drop_breaths(active, levels, floor, voiced, config.hop)
    smoothed = smooth_runs(active, max_gap=max_gap, max_speck=max_speck)
    final, breaths_post = _drop_breaths(smoothed, levels, floor, voiced, config.hop)
    all_breaths = tuple(sorted((*breaths_pre, *breaths_post), key=lambda b: (b.start, b.end)))
    return final.astype(np.float64), all_breaths


def _drop_breaths(
    active: NDArray[np.bool_],
    rms_db: Floats,
    floor: Floats,
    voiced: NDArray[np.bool_],
    hop: float,
) -> tuple[NDArray[np.bool_], list[DetectedBreath]]:
    """Deactivate short unvoiced runs far quieter than the voiced speech around them (breaths).

    Conservative: requires at least ``_BREATH_MIN_S`` (so short unvoiced consonant bursts survive
    bridging to their vowel), requires voiced speech nearby for level reference, and keeps any
    run with voiced frames above ``_BREATH_MAX_VOICED_SHARE``.
    """
    result = active.copy()
    detected: list[DetectedBreath] = []
    context = max(1, round(_BREATH_CONTEXT_S / hop))
    shortest = max(1, round(_BREATH_MIN_S / hop))
    longest = round(_BREATH_MAX_S / hop)
    for start, end in runs(active):
        if (
            not (shortest <= end - start <= longest)
            or voiced[start:end].mean() > _BREATH_MAX_VOICED_SHARE
        ):
            continue
        lo, hi = max(0, start - context), min(len(active), end + context)
        near = active[lo:hi] & voiced[lo:hi]
        if not near.any():
            continue
        reference = float(np.percentile(rms_db[lo:hi][near], 90))
        peak = float(rms_db[start:end].max())
        if peak < reference - _BREATH_BELOW_DB:
            result[start:end] = False
            rise = max(0.0, peak - float(np.median(floor[start:end])))
            detected.append(
                DetectedBreath(
                    start=start * hop,
                    end=end * hop,
                    peak_db=peak,
                    below_speech_db=reference - peak,
                    strength=min(1.0, max(0.0, rise / 20.0)),
                )
            )
    return result, detected


def _rescue(
    active: NDArray[np.bool_], fricative: NDArray[np.bool_], longest: int
) -> NDArray[np.bool_]:
    """Extend every speech run through adjacent fricative frames, at most ``longest`` each way."""
    result = active.copy()
    for start, end in runs(active):
        before = start
        while before > 0 and start - before < longest and fricative[before - 1]:
            before -= 1
        after = end
        while after < len(active) and after - end < longest and fricative[after]:
            after += 1
        result[before:after] = True
    return result
