"""Experimental speech-activity challenger: local noise floor, hysteresis, durations, rescue.

NOT the production default (``AcousticConfig.activity_detector = "adaptive"`` is). It exists to
be compared against the whole-file floor on reviewed labels (backlog A11) and is selected only
explicitly with ``activity_detector = "local_hysteresis"``; that choice is part of the
measurements fingerprint and of the analyzer identity.

Per frame (the shared ``hop`` grid):

* the noise floor is the 10th percentile of the RMS within a centred 3 s window, so a floor that
  changes during the recording is followed instead of judged against the whole file;
* hysteresis: a run becomes speech only if it ENTERS above ``floor + activity_margin_db`` (or is
  voiced ``_VOICED_MARGIN_DB`` above it) and it HOLDS while it stays ``_EXIT_MARGIN_DB`` above
  the floor or voiced, so word tails are not chopped off;
* fricative rescue: quiet unvoiced onsets/tails (/s/, /f/) carry little broadband energy but
  clear high-band energy; frames whose high-band level rises ``_RESCUE_MARGIN_DB`` above its own
  local floor extend an adjacent speech run by up to ``_RESCUE_MAX_S`` (never create a run);
* minimum durations: inactive gaps up to ``_MAX_BRIDGE_S`` are bridged, then speech runs shorter
  than ``_MIN_SPEECH_S`` are dropped.

Changing any constant here changes the measured values: bump ``LOCAL_ACTIVITY_VERSION``.
"""

from itertools import pairwise

import numpy as np
from numpy.typing import NDArray

from media_house.modules.audio_intelligence.domain.analysis.config import AcousticConfig

type Floats = NDArray[np.float64]

LOCAL_ACTIVITY_VERSION = "local-hysteresis-1"
_FLOOR_WINDOW_S = 3.0
_FLOOR_PERCENTILE = 10.0
_EXIT_MARGIN_DB = 5.0
_VOICED_MARGIN_DB = 3.0
#: Nothing quieter than this is speech, whatever the local floor (digital silence has none).
_MIN_ACTIVE_DBFS = -70.0
#: Lower edge of the high band the fricative rescue listens to.
FRICATIVE_BAND_HZ = 2500.0
_RESCUE_MARGIN_DB = 8.0
_RESCUE_MAX_S = 0.3
_MAX_BRIDGE_S = 0.1
_MIN_SPEECH_S = 0.06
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
    """The ``_FLOOR_PERCENTILE`` of ``levels`` in a centred window of ``width`` frames.

    Near the edges the first/last full window is reused (no padding that would bias it).
    """
    if len(levels) <= width:
        return np.full(len(levels), float(np.percentile(levels, _FLOOR_PERCENTILE)))
    windows = np.lib.stride_tricks.sliding_window_view(levels, width)
    # in blocks: the percentile copies its input, and an hour is 180k windows
    values = np.concatenate(
        [
            np.percentile(windows[i : i + _BLOCK], _FLOOR_PERCENTILE, axis=1)
            for i in range(0, len(windows), _BLOCK)
        ],
    )
    half = width // 2
    floor = np.empty(len(levels))
    floor[half : half + len(values)] = values
    floor[:half] = values[0]
    floor[half + len(values) :] = values[-1]
    return floor


def measure_local_activity(
    rms_db: Floats,
    band_db: Floats,
    f0: Floats,
    confidence: Floats,
    config: AcousticConfig,
) -> Floats:
    """1 = speech, 0 = none, per frame. ``band_db`` is the high-band level (NaN = unknown)."""
    if len(rms_db) == 0:
        return np.zeros(0)
    width = max(1, round(_FLOOR_WINDOW_S / config.hop))
    floor = local_floor(rms_db, width)
    voiced = np.isfinite(f0) & (np.nan_to_num(confidence) >= config.voicing_threshold)
    audible = rms_db > _MIN_ACTIVE_DBFS
    enter = audible & (
        (rms_db > floor + config.activity_margin_db)
        | (voiced & (rms_db > floor + _VOICED_MARGIN_DB))
    )
    hold = enter | (audible & ((rms_db > floor + _EXIT_MARGIN_DB) | voiced))
    active = np.zeros(len(rms_db), dtype=bool)
    for start, end in runs(hold):
        if enter[start:end].any():
            active[start:end] = True
    if np.isfinite(band_db).all():
        fricative = (band_db > local_floor(band_db, width) + _RESCUE_MARGIN_DB) & (
            band_db > _MIN_ACTIVE_DBFS
        )
        active = _rescue(active, fricative, max(1, round(_RESCUE_MAX_S / config.hop)))
    smoothed = smooth_runs(
        active,
        max_gap=round(_MAX_BRIDGE_S / config.hop),
        max_speck=max(0, round(_MIN_SPEECH_S / config.hop) - 1),
    )
    return smoothed.astype(np.float64)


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
