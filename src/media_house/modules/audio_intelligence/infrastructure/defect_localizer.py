"""Time-local recording defects: clipping, mains hum, level steps, dropouts, clicks.

Deterministic signal processing on the decoded (prepared) audio, conservative by design: a
defect is reported only when the evidence is unlike speech, so consonants, plosives, breaths
and room ambience stay unflagged. Each defect is an ``AudioEvent`` with a ``DEFECT_*`` kind,
``strength`` = severity in [0, 1] and the detector's own ``confidence``.

* clipping  - runs of >= ``_CLIP_MIN_RUN`` samples at the file's peak level, only when the
  amplitude histogram is flat-topped (top bin far fuller than the bin below), which also finds
  clipping that was attenuated afterwards;
* hum       - per 1 s window, narrow spectral lines at 50 or 60 Hz harmonics standing far above
  their neighbourhood, lasting at least two windows;
* level step - the background (non-speech frames) level jumps between two adjacent quiet
  stretches; speech onsets are excluded because only frames without speech are compared;
* dropout   - near-digital-zero runs with abrupt edges inside speech (a gate fading out is not);
* click     - an isolated 1-few sample spike in the second difference, far above its 30 ms
  neighbourhood. Plosive bursts last milliseconds and raise that neighbourhood, so they never
  qualify; spikes inside an ``impulse`` event (a bang, reused from ``ImpulseDetector``) or at a
  dropout edge are not counted again.

Changing any constant here changes the stored defects: bump ``DEFECTS_VERSION``.
"""

import math
from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

from media_house.modules.audio_intelligence.domain.analysis.acoustic import (
    DEFECT_CLICK,
    DEFECT_CLIPPING,
    DEFECT_DROPOUT,
    DEFECT_HUM,
    DEFECT_LEVEL_STEP,
    AudioEvent,
)
from media_house.modules.audio_intelligence.infrastructure.local_activity import runs

type Floats = NDArray[np.float64]
type Samples = NDArray[np.float32]

DEFECTS_VERSION = "defects-1"
_SOURCE = f"defects/{DEFECTS_VERSION}"
_EPSILON = 1e-12

_CLIP_MIN_PEAK = 0.01
_CLIP_BIN = 0.01
_CLIP_FLAT_RATIO = 5.0  # a pure sine's top/next bin ratio is ~2.4; speech is far lower
_CLIP_MIN_SAMPLES = 16
_CLIP_MIN_RUN = 3
_CLIP_FULL_SCALE = 0.99
_CLIP_MERGE_S = 0.05

_HUM_WINDOW_S = 1.0
_HUM_HOP_S = 0.5
_HUM_MAINS = (50.0, 60.0)
_HUM_HARMONICS = 4
_HUM_PROMINENCE_DB = 10.0
_HUM_MIN_LINES = 2
_HUM_MIN_LINE_DBFS = -80.0
_HUM_MIN_WINDOWS = 2
_HUM_BLOCK = 64

_STEP_DB = 8.0
_STEP_CONTEXT_S = 0.5
_STEP_MAX_GAP_S = 0.5
_STEP_MIN_DBFS = -100.0

_DROPOUT_LEVEL = 2.0 / 32768.0
_DROPOUT_MIN_S = 0.005
_DROPOUT_MAX_S = 0.2
_DROPOUT_CONTEXT_S = 0.06
_DROPOUT_EDGE_S = 0.002
_DROPOUT_EDGE_DBFS = -40.0

_CLICK_BLOCK_S = 0.01
_CLICK_RATIO = 12.0
_CLICK_MIN = 0.02
_CLICK_MAX_S = 0.001
_CLICK_ISOLATION_S = 0.005
_CLICK_ISOLATION_RATIO = 10.0


def localize_defects(
    samples: Samples,
    rate: int,
    rms_db: Floats,
    speech: Floats,
    hop: float,
    transients: Sequence[AudioEvent] = (),
) -> list[AudioEvent]:
    """Every defect found, by start time. ``rms_db``/``speech`` are on the ``hop`` frame grid."""
    if len(samples) == 0:
        return []
    magnitude = np.abs(samples)
    dropouts = _dropouts(samples, magnitude, rate, speech, hop)
    excluded = [(e.start, e.end) for e in (*transients, *dropouts)]
    found = [
        *_clipping(magnitude, rate),
        *_hum(samples, rate),
        *_level_steps(rms_db, speech, hop),
        *dropouts,
        *_clicks(samples, rate, excluded),
    ]
    return sorted(found, key=lambda e: (e.start, e.kind))


def _defect(
    kind: str, start: float, end: float, severity: float, confidence: float, **details: float
) -> AudioEvent:
    return AudioEvent(
        kind=kind,
        start=round(start, 4),
        end=round(end, 4),
        strength=round(min(1.0, max(0.0, severity)), 4),
        confidence=round(min(1.0, max(0.0, confidence)), 4),
        source=_SOURCE,
        details={name: round(value, 4) for name, value in details.items()},
    )


def _merge(spans: list[tuple[int, int]], gap: int) -> list[list[tuple[int, int]]]:
    """Group sorted ``[start, end)`` spans whose gap is at most ``gap``."""
    groups: list[list[tuple[int, int]]] = []
    for span in spans:
        if groups and span[0] - groups[-1][-1][1] <= gap:
            groups[-1].append(span)
        else:
            groups.append([span])
    return groups


def _dbfs(amplitude: float) -> float:
    return 20 * math.log10(max(amplitude, _EPSILON))


# --- clipping ------------------------------------------------------------------------------------
def _clipping(magnitude: Samples, rate: int) -> list[AudioEvent]:
    top = float(magnitude.max())
    if top < _CLIP_MIN_PEAK:
        return []
    at_top = magnitude >= top * (1 - _CLIP_BIN)
    count = int(np.count_nonzero(at_top))
    below = int(np.count_nonzero(magnitude >= top * (1 - 2 * _CLIP_BIN))) - count
    if count < _CLIP_MIN_SAMPLES or count < _CLIP_FLAT_RATIO * max(below, 1):
        return []
    held = [
        (s, e) for s, e in runs(magnitude >= top * (1 - 2 * _CLIP_BIN)) if e - s >= _CLIP_MIN_RUN
    ]
    full_scale = top >= _CLIP_FULL_SCALE
    flatness = count / max(below, 1)
    events: list[AudioEvent] = []
    for group in _merge(held, round(_CLIP_MERGE_S * rate)):
        clipped = sum(e - s for s, e in group)
        events.append(
            _defect(
                DEFECT_CLIPPING,
                group[0][0] / rate,
                group[-1][1] / rate,
                severity=clipped / (0.01 * rate),  # 10 ms of held samples = full severity
                confidence=(0.7 if full_scale else 0.5)
                + 0.3 * min(1.0, flatness / (4 * _CLIP_FLAT_RATIO)),
                level_dbfs=_dbfs(top),
                clipped_samples=float(clipped),
            ),
        )
    return events


# --- mains hum -----------------------------------------------------------------------------------
def _hum(samples: Samples, rate: int) -> list[AudioEvent]:
    width = round(_HUM_WINDOW_S * rate)
    step = round(_HUM_HOP_S * rate)
    resolution = rate / width
    if len(samples) < width or rate < 2 * (max(_HUM_MAINS) * _HUM_HARMONICS + 20):
        return []
    window = np.hanning(width)
    scale = 2.0 / window.sum()
    starts = range(0, len(samples) - width + 1, step)
    views = np.lib.stride_tricks.sliding_window_view(samples, width)[::step]
    flagged: list[tuple[int, float, float, int]] = []  # window index, mains, line dBFS, lines
    for first in range(0, len(starts), _HUM_BLOCK):
        spectra = np.abs(np.fft.rfft(views[first : first + _HUM_BLOCK] * window, axis=1)) * scale
        power = spectra**2
        for offset, row in enumerate(power):
            best: tuple[int, float, float] | None = None
            for mains in _HUM_MAINS:
                lines, loudest = 0, -math.inf
                for harmonic in range(1, _HUM_HARMONICS + 1):
                    centre = round(mains * harmonic / resolution)
                    line = float(row[centre - 1 : centre + 2].max())
                    near = np.concatenate(
                        (row[centre - 15 : centre - 4], row[centre + 5 : centre + 16])
                    )
                    prominence = 10 * math.log10(
                        (line + _EPSILON) / (float(np.median(near)) + _EPSILON)
                    )
                    level = 10 * math.log10(line + _EPSILON)
                    if prominence >= _HUM_PROMINENCE_DB and level >= _HUM_MIN_LINE_DBFS:
                        lines += 1
                        loudest = max(loudest, level)
                if lines >= _HUM_MIN_LINES and (best is None or lines > best[0]):
                    best = (lines, mains, loudest)
            if best is not None:
                flagged.append((first + offset, best[1], best[2], best[0]))
    events: list[AudioEvent] = []
    group: list[tuple[int, float, float, int]] = []
    for item in [*flagged, (-10, 0.0, 0.0, 0)]:  # sentinel closes the last group
        if group and (item[0] != group[-1][0] + 1 or item[1] != group[-1][1]):
            if len(group) >= _HUM_MIN_WINDOWS:
                loudest = max(g[2] for g in group)
                lines = max(g[3] for g in group)
                events.append(
                    _defect(
                        DEFECT_HUM,
                        group[0][0] * step / rate,
                        (group[-1][0] * step + width) / rate,
                        severity=(loudest + 70.0) / 40.0,  # -70 dBFS line = 0 .. -30 dBFS = 1
                        confidence=0.5 + 0.5 * (lines - 1) / (_HUM_HARMONICS - 1),
                        mains_hz=group[0][1],
                        line_dbfs=loudest,
                        lines=float(lines),
                    ),
                )
            group = []
        group.append(item)
    return events


# --- background level steps ----------------------------------------------------------------------
def _level_steps(rms_db: Floats, speech: Floats, hop: float) -> list[AudioEvent]:
    quiet = np.flatnonzero((speech < 0.5) & (rms_db > _STEP_MIN_DBFS))
    width = max(1, round(_STEP_CONTEXT_S / hop))
    if len(quiet) < 2 * width:
        return []
    levels = rms_db[quiet]
    medians = np.median(np.lib.stride_tricks.sliding_window_view(levels, width), axis=1)
    candidates: list[tuple[int, float]] = []  # position in ``quiet``, jump
    for j in range(width, len(quiet) - width + 1):
        if quiet[j] - quiet[j - 1] > round(_STEP_MAX_GAP_S / hop) + 1:
            continue  # too far apart: the background may simply have changed meanwhile
        if (
            quiet[j - 1] - quiet[j - width] > 2 * width
            or quiet[j + width - 1] - quiet[j] > 2 * width
        ):
            continue  # the context is not one quiet stretch
        jump = float(medians[j] - medians[j - width])
        if abs(jump) >= _STEP_DB:
            candidates.append((j, jump))
    events: list[AudioEvent] = []
    cluster: list[tuple[int, float]] = []
    for item in [*candidates, (-10, 0.0)]:
        if cluster and item[0] != cluster[-1][0] + 1:
            j, jump = max(cluster, key=lambda c: abs(c[1]))
            contiguous = quiet[j] - quiet[j - 1] == 1
            events.append(
                _defect(
                    DEFECT_LEVEL_STEP,
                    int(quiet[j - 1]) * hop,
                    (int(quiet[j]) + 1) * hop,
                    severity=abs(jump) / 24.0,
                    confidence=(0.6 if contiguous else 0.4)
                    + 0.4 * min(1.0, (abs(jump) - _STEP_DB) / 12.0),
                    jump_db=jump,
                    before_db=float(medians[j - width]),
                    after_db=float(medians[j]),
                ),
            )
            cluster = []
        cluster.append(item)
    return [e for e in events if e.start >= 0]


# --- dropouts ------------------------------------------------------------------------------------
def _dropouts(
    samples: Samples, magnitude: Samples, rate: int, speech: Floats, hop: float
) -> list[AudioEvent]:
    shortest, longest = round(_DROPOUT_MIN_S * rate), round(_DROPOUT_MAX_S * rate)
    edge = max(1, round(_DROPOUT_EDGE_S * rate))
    events: list[AudioEvent] = []
    for start, end in runs(magnitude <= _DROPOUT_LEVEL):
        if not shortest <= end - start <= longest or start < edge or end + edge > len(samples):
            continue
        before = math.floor((start / rate - _DROPOUT_CONTEXT_S) / hop)
        after = math.floor((end / rate + _DROPOUT_CONTEXT_S) / hop)
        if before < 0 or after >= len(speech) or speech[before] < 0.5 or speech[after] < 0.5:
            continue
        edges = np.concatenate((samples[start - edge : start], samples[end : end + edge]))
        if _dbfs(float(np.sqrt(np.mean(edges.astype(np.float64) ** 2)))) < _DROPOUT_EDGE_DBFS:
            continue  # faded out (a gate or a soft pause), not a sudden loss of signal
        exact = np.count_nonzero(samples[start:end] == 0) >= 0.9 * (end - start)
        seconds = (end - start) / rate
        events.append(
            _defect(
                DEFECT_DROPOUT,
                start / rate,
                end / rate,
                severity=seconds / 0.1,
                confidence=0.9 if exact else 0.7,
                exact_zero=1.0 if exact else 0.0,
            ),
        )
    return events


# --- clicks --------------------------------------------------------------------------------------
def _clicks(samples: Samples, rate: int, excluded: list[tuple[float, float]]) -> list[AudioEvent]:
    block = max(1, round(_CLICK_BLOCK_S * rate))
    count = len(samples) // block
    if count < 1 or len(samples) < 3:
        return []
    curvature = np.zeros(len(samples), dtype=np.float32)
    curvature[1:-1] = np.abs(samples[1:-1] - 0.5 * (samples[:-2] + samples[2:]))
    medians = np.median(curvature[: count * block].reshape(count, block), axis=1)
    padded = np.concatenate((medians[:1], medians, medians[-1:]))
    scale = np.maximum(np.maximum(padded[:-2], padded[1:-1]), padded[2:])
    scale = np.concatenate((scale, scale[-1:]))  # the trailing partial block uses the last one
    limit = np.maximum(_CLICK_RATIO * scale, _CLICK_MIN).astype(np.float32)
    outliers = np.concatenate(
        (
            (curvature[: count * block].reshape(count, block) > limit[:count, None]).ravel(),
            curvature[count * block :] > limit[count],
        ),
    )
    events: list[AudioEvent] = []
    for group in _merge(runs(outliers), round(_CLICK_ISOLATION_S * rate)):
        start, end = group[0][0], group[-1][1]
        if end - start > max(3, round(_CLICK_MAX_S * rate)):
            continue  # a burst of energy over milliseconds: a plosive, fricative or noise
        if any(lo - 0.001 <= start / rate <= hi + 0.001 for lo, hi in excluded):
            continue
        peak = float(curvature[start:end].max())
        # the spike must stand alone: a plosive burst is loud right before or after its onset
        reach = round(_CLICK_ISOLATION_S * rate)
        sides = (
            curvature[max(0, start - 1 - reach) : max(0, start - 1)],
            curvature[end + 1 : end + 1 + reach],
        )
        context = max(
            (float(np.sqrt(np.mean(side.astype(np.float64) ** 2))) for side in sides if len(side)),
            default=0.0,
        )
        if peak < _CLICK_ISOLATION_RATIO * context:
            continue
        ratio = peak / max(float(scale[min(start // block, count)]), _EPSILON)
        events.append(
            _defect(
                DEFECT_CLICK,
                start / rate,
                end / rate,
                severity=(_dbfs(peak) - _dbfs(_CLICK_MIN)) / 28.0,
                confidence=0.5 + 0.5 * min(1.0, (ratio - _CLICK_RATIO) / (2 * _CLICK_RATIO)),
                peak_dbfs=_dbfs(peak),
            ),
        )
    return events
