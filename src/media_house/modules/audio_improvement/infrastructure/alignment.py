"""Sample alignment by cross-correlation (NumPy/SciPy): how far one signal is shifted against
another. Used to prove a processed file is sample-aligned with its source and to measure a
filter's latency from a synthetic impulse train.

Structurally implements ``application.ports.AlignmentMeter`` (``CorrelationAligner``).
"""

from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from scipy import signal

from media_house.modules.audio_improvement.application.ports import EngineIdentity
from media_house.modules.audio_improvement.infrastructure.ffmpeg_transcoder import read_wav
from media_house.shared.concurrency import CancellationToken

type Floats = NDArray[np.float64]

_REVISION = "1"
#: Shifts searched (s): far beyond any filter latency, far below a repeated word.
_MAX_LAG_SECONDS = 0.1
#: Long files are compared in windows this long at the start, middle and end.
_WINDOW_SECONDS = 20.0
#: A window quieter than this (RMS) carries no evidence.
_SILENT_RMS = 1e-5
#: An impulse response peak must beat the next best lag by this factor to count as measured.
_IMPULSE_DOMINANCE = 1.5
#: Lags this close to the peak are its own shoulder, not a competing peak.
_PEAK_SHOULDER = 2


def _correlation(reference: Floats, candidate: Floats, max_lag: int) -> tuple[Floats, Floats]:
    """``(lags, |correlation|)`` for lags within ±``max_lag``: positive = candidate is late."""
    values = np.abs(signal.correlate(candidate, reference, mode="full", method="fft"))
    lags = signal.correlation_lags(len(candidate), len(reference), mode="full")
    keep = np.abs(lags) <= max_lag
    return lags[keep].astype(np.float64), values[keep]


def lag_samples(reference: Floats, candidate: Floats, max_lag: int) -> int | None:
    """Samples ``candidate`` lags ``reference``; ``None`` when either is silent."""
    if _rms(reference) < _SILENT_RMS or _rms(candidate) < _SILENT_RMS:
        return None
    lags, values = _correlation(reference, candidate, max_lag)
    return int(lags[int(np.argmax(values))])


def impulse_latency(stimulus: Floats, response: Floats, max_lag: int) -> int | None:
    """Delay (samples) of a filter from its response to an impulse train; ``None`` when the
    response does not show one clear, non-negative delay (the probe is then inconclusive)."""
    if _rms(response) < _SILENT_RMS:
        return None
    lags, values = _correlation(stimulus, response, max_lag)
    best = int(np.argmax(values))
    others = values[np.abs(lags - lags[best]) > _PEAK_SHOULDER]
    if others.size and values[best] < _IMPULSE_DOMINANCE * float(others.max()):
        return None
    lag = int(lags[best])
    return lag if lag >= 0 else None


def _rms(x: Floats) -> float:
    return float(np.sqrt(np.mean(x**2))) if x.size else 0.0


def _windows(length: int, window: int) -> list[slice]:
    if length <= 3 * window:
        return [slice(0, length)]
    middle = (length - window) // 2
    return [slice(0, window), slice(middle, middle + window), slice(length - window, length)]


class CorrelationAligner:
    """The largest shift found between a source and its processed file (start, middle, end)."""

    @property
    def identity(self) -> EngineIdentity:
        return EngineIdentity("correlation-aligner", _REVISION)

    def lag(self, reference: Path, candidate: Path, cancellation: CancellationToken) -> int | None:
        before, rate = read_wav(reference)
        after, _ = read_wav(candidate)
        a, b = before.mean(axis=1), after.mean(axis=1)
        length = min(len(a), len(b))
        found: list[int] = []
        for part in _windows(length, int(_WINDOW_SECONDS * rate)):
            cancellation.raise_if_cancelled()
            lag = lag_samples(a[part], b[part], int(_MAX_LAG_SECONDS * rate))
            if lag is not None:
                found.append(lag)
        return max(found, key=abs) if found else None
