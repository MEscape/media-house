"""The firework montage: a short, hard-cut sequence made only of the best moments of a recording.

The montage accelerates with the music: slices of two beats, then one, a half, a quarter, and
a held last shot. Moments are scored (colour, light, sharpness; hands and faces are the editor's
to exclude by giving only clean stretches); calm moments open the montage, the boldest close it.
Every slice gets a push-in or pull-out and a drift, the first slice of each stage a white flash.
Pure: numbers only; FFmpeg work is in ``infrastructure/montage_render.py``.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise


def unsteadiness(curve: Sequence[float], rate: float, start: float, end: float) -> float | None:
    """How unsteady the camera is in [start, end): the jitter of a motion curve (the mean change
    from one sample to the next, plus a share of its level). A smooth pan or a hold has little,
    a hand that is just starting or still shaking has a lot. ``None`` = the curve does not cover
    it."""
    lo, hi = int(start * rate), int(end * rate) + 1
    part = curve[lo:hi]
    if len(part) < 3 or hi > len(curve) + 1:
        return None
    jitter = sum(abs(b - a) for a, b in pairwise(part)) / (len(part) - 1)
    return jitter + 0.25 * sum(part) / len(part)


@dataclass(frozen=True, slots=True)
class Moment:
    """A stretch of footage that could be a slice: source second, usable length, score 0..1.
    ``source`` says which recording it is from when a montage cuts several."""

    start: float
    length: float
    score: float
    source: int = 0


@dataclass(frozen=True, slots=True)
class Cut:
    start: float
    #: Seconds on screen.
    length: float
    #: Source seconds used (the slice is played at ``used / length`` speed).
    used: float
    zoom_from: float
    zoom_to: float
    #: Pan while zooming, -1..1 per axis (the share of the free margin).
    drift: tuple[float, float]
    flash: bool
    #: Which recording the slice is from, and where in the picture the framing sits (-1..1 per
    #: axis from the centre): a close-up on the left, a wide shot, a low angle ...
    source: int = 0
    anchor: tuple[float, float] = (0.0, 0.0)


#: (slice length in beats, how many) from the calm opening to the climax.
STAGES: tuple[tuple[float, int], ...] = ((2.0, 4), (1.0, 6), (0.5, 8), (0.25, 8))
HOLD_BEATS = 2.0
_DRIFTS = ((0.8, 0.0), (-0.8, 0.0), (0.0, 0.6), (0.0, -0.6))
#: The framings a montage switches through, so that no two slices in a row look at the footage the
#: same way: (zoom at the start, zoom at the end, anchor). Wide, close left, low, close right, mid.
PERSPECTIVES: tuple[tuple[float, float, tuple[float, float]], ...] = (
    (1.00, 1.12, (0.0, 0.0)),
    (1.38, 1.24, (-0.75, 0.10)),
    (1.00, 1.10, (0.0, 0.55)),
    (1.38, 1.24, (0.75, -0.10)),
    (1.12, 1.30, (0.0, -0.15)),
)


def total_beats(stages: tuple[tuple[float, int], ...] = STAGES, hold: float = HOLD_BEATS) -> float:
    return sum(b * n for b, n in stages) + hold


def cut_list(
    moments: list[Moment],
    *,
    bpm: float,
    stages: tuple[tuple[float, int], ...] = STAGES,
    hold_beats: float = HOLD_BEATS,
    order: str = "progress",
) -> list[Cut]:
    """The cuts of a montage at ``bpm``, from ``moments``.

    ``order="progress"`` (the default): the montage MOVES ON through the footage. Each recording's
    moments are taken in the order of the footage, spread evenly over the slices, so a slice never
    jumps back to where an earlier one was (a pan is not replayed from its start again and again);
    with several recordings the slices switch between them. Every slice looks at the footage
    differently from the one before (``PERSPECTIVES``: wide, close left, low, close right ...).
    The held last shot is the boldest moment of the last third.
    ``order="score"``: calm first, the boldest last, a moment reused from another spot when there
    are too few. ``order="time"``: the order of the footage (a recap tells it in order)."""
    if bpm <= 0:
        raise ValueError("the tempo must be positive")
    if not moments:
        raise ValueError("a montage needs footage")
    beat = 60.0 / bpm
    lengths = [b * beat for b, n in stages for _ in range(n)] + [hold_beats * beat]
    stage_starts: set[int] = set()
    k = 0
    for _, n in stages:
        stage_starts.add(k)
        k += n
    if order == "progress":
        return _progress(moments, lengths, stage_starts)
    ranked = sorted(
        moments, key=(lambda m: m.start) if order == "time" else (lambda m: (m.score, m.start))
    )
    # the slices (calm -> bold) take the moments in that order, wrapping with an offset
    picks: list[tuple[Moment, int]] = []
    for i in range(len(lengths)):
        picks.append((ranked[(i * len(ranked)) // len(lengths) % len(ranked)], i // len(ranked)))
    if order != "time":  # the held last shot is the boldest moment of all
        picks[-1] = (ranked[-1], 0)
    out: list[Cut] = []
    for i, (length, (moment, round_)) in enumerate(zip(lengths, picks, strict=True)):
        used = min(moment.length, length * 1.4)  # at most 1.4x: faster looks like a glitch
        shift = min(round_ * 0.3, max(0.0, moment.length - used))
        pull = i % 2 == 1
        last = i == len(lengths) - 1
        out.append(
            Cut(
                start=round(moment.start + shift, 3),
                length=round(length, 3),
                used=round(used, 3),
                zoom_from=1.20 if pull else 1.0,
                zoom_to=1.0 if pull else (1.10 if last else 1.18),
                drift=_DRIFTS[i % len(_DRIFTS)],
                flash=i in stage_starts or last,
                source=moment.source,
            )
        )
    return out


def _progress(moments: list[Moment], lengths: list[float], stage_starts: set[int]) -> list[Cut]:
    sources = sorted({m.source for m in moments})
    tracks = {
        s: sorted((m for m in moments if m.source == s), key=lambda m: m.start) for s in sources
    }
    count = len(lengths)
    per_source = {
        s: len([i for i in range(count) if sources[i % len(sources)] == s]) for s in sources
    }
    seen = dict.fromkeys(sources, 0)
    out: list[Cut] = []
    for i, length in enumerate(lengths):
        s = sources[i % len(sources)]
        track = tracks[s]
        last = i == count - 1
        if last:  # the held shot: the boldest of the last third of the footage
            tail = track[len(track) * 2 // 3 :] or track
            moment = max(tail, key=lambda m: (m.score, m.start))
        else:
            moment = track[min(len(track) - 1, seen[s] * len(track) // per_source[s])]
        seen[s] += 1
        used = min(moment.length, length * 1.25)
        zoom_from, zoom_to, anchor = PERSPECTIVES[i % len(PERSPECTIVES)]
        sign = 1.0 if (i // len(PERSPECTIVES)) % 2 == 0 else -1.0
        out.append(
            Cut(
                start=round(moment.start, 3),
                length=round(length, 3),
                used=round(used, 3),
                zoom_from=zoom_from,
                zoom_to=zoom_to,
                drift=(sign * _DRIFTS[i % 2][0], 0.0) if anchor[0] == 0.0 else (0.0, 0.0),
                flash=i in stage_starts or last,
                source=s,
                anchor=anchor,
            )
        )
    return out
