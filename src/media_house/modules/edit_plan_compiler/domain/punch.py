"""Camera moves on the talking picture: how the main picture is framed over time.

A jump cut shows the same person from the same place; the usual cure is a framing change at every
cut, but a step at every cut looks nervous. Here the framing is one slow, continuous path over a
whole RUN of back-to-back clips of one recording: it eases in towards the speaker's face over
several seconds, eases back, eases in again, with every turn on a quiet point of the path (its
speed is zero there) and, where a cut lies close by, on that cut. A cut itself never changes the
framing: the picture keeps moving the same way through it, so the clips read as one shot.

* the path depends only on the run's own clock, so a clip hidden under cover footage still advances
  it and the framing is right where the speaker comes back;
* every clip gets the stretch of the path it shows as a few keys (about every third of a second,
  linear between them, so no key stops the movement); keys stay on the clip's own frames;
* a clip with another speed, a shot change or a gap starts a new run; so does a clip that already
  has a window of its own (a reframed or baked one).

Screen recordings get their own window (the page without the browser bar and the task bar), with
a slow push across the clip: either the window fills the frame (``crop``) or the whole window
floats as a card on a dark ground (``card``: strategy ``screen_card``, nothing of the page is cut).
"""

from collections.abc import Mapping, Sequence
from dataclasses import replace
from fractions import Fraction
from itertools import pairwise

from media_house.core.domain import Rational
from media_house.modules.edit_plan_compiler.domain.model import CropKey, Reframe, VideoItem
from media_house.modules.edit_plan_compiler.domain.timing import fr, snap
from media_house.modules.edit_plan_compiler.domain.values import ItemOrigin

#: The point the picture grows from: a talking head's eyes are in the upper half.
_FACE = (0.5, 0.42)
#: A landscape talking picture's seconds from one turn of the path to the next, and a portrait
#: Short's (``CompilerConfig.camera_beat`` overrides both).
LONG_ARC = 9.0
SHORT_ARC = 3.5
#: Seconds between two keys of the path inside a clip.
_KEY_STEP = Fraction(1, 3)
#: Each turn of the path differs a little from the one before it (share of the tightest zoom the
#: push reaches, and share of the nominal length), repeating: a fixed breathing would be heard.
_REACH = (1.0, 0.6, 0.85, 0.5)
_LENGTH = (1.0, 1.25, 0.85, 1.1)
#: The path never rests on the full wide frame (a talking head is small in it): it breathes
#: between this share of the way to the tightest zoom and the tightest zoom.
_REST = 0.35
#: A turn moves to a cut this close (share of its length) so the quiet point hides in the cut.
_SNAP_TO_CUT = 0.3
#: A screen recording's push grows the window by this factor over the clip (a card less: it is
#: already smaller than the frame).
_SCREEN_PUSH = 1.08
_CARD_PUSH = 1.06

type Key = tuple[Fraction, float, str]  # (seconds into the clip, zoom, curve into the key)


#: Amplitude of each punched stretch relative to ``cut_punch`` (repeating): never the same twice in
#: a row, so the alternation does not become a metronome.
_PUNCH = (1.0, 0.8, 1.2)
#: Seconds between framing cuts INSIDE one take (repeating): the jump-cut rhythm of a creator edit.
_PUNCH_EVERY = (2.4, 3.3, 2.7, 3.6)
#: A framing cut is not placed within this many seconds of the clip's end.
_PUNCH_TAIL = Fraction(9, 10)
#: A framing step moves to an emphasis point (a figure, a card, a sticker landing) this close to
#: its metronome time, and never closer than ``_PUNCH_MIN`` to the previous step.
_EMPHASIS_REACH = Fraction(7, 10)
_PUNCH_MIN = Fraction(8, 10)


def camera_arcs(
    video: Sequence[VideoItem],
    zoom: float,
    arc: Fraction,
    fps: Fraction = Fraction(30),
    cut_punch: float = 0.0,
    punch_scale: float = 1.0,
    emphasis: Sequence[Fraction] = (),
) -> tuple[VideoItem, ...]:
    """Frame every clip of the main picture along its run's continuous path (``zoom`` = the
    tightest framing a push reaches, ``arc`` = seconds from one turn of the path to the next).

    ``cut_punch`` > 0 adds the classic jump-cut alternation on top: every second clip of a run is
    framed ``cut_punch`` (about 0.06-0.12) tighter than its neighbours, so a cut inside one take
    reads as an edit, not a glitch. Inside a long take it steps the framing every 2.4-3.6 s too (a
    stepped key, no split of the clip). 0 = a cut never changes the framing.

    ``emphasis`` (timeline seconds where something lands: a figure, a card) pulls a framing step
    onto the moment it lands when one is due close by, so the picture punches WITH the point."""
    if cut_punch <= 0 and (zoom <= 1.0 or arc <= 0):
        return tuple(video)
    if arc <= 0:
        arc = Fraction(9)
    covers = _covered_spans(video)
    talking = _talking_recordings(video)
    main = sorted(
        (
            v
            for v in video
            if v.layer == 0
            and v.origin is ItemOrigin.EDIT
            and v.original_asset_id in talking
            and all(r.target != "source" for r in v.reframe)
        ),
        key=lambda v: fr(v.timeline_start),
    )
    moved: dict[str, tuple[Key, ...]] = {}
    for run in _runs(main):
        origin = fr(run[0].timeline_start)
        cuts = [fr(v.timeline_end) - origin for v in run[:-1]]
        path = _path(max(zoom, 1.0), arc, fr(run[-1].timeline_end) - origin, cuts)
        rhythm = _Rhythm()
        for item in run:
            begin = fr(item.timeline_start) - origin
            last = _last_frame(item, fps)
            if cut_punch > 0:
                at = fr(item.timeline_start)
                marks = [e - at for e in emphasis if at < e < fr(item.timeline_end)]
                keys = _stepped(path, begin, last, fps, cut_punch, rhythm, punch_scale, marks)
            else:
                keys = _sample(path, begin, last)
            if _hidden(item, covers):
                continue
            if any(z > 1.0 for _, z, _ in keys):
                moved[item.item_id] = keys
    return tuple(
        _framed(v, moved[v.item_id], _pivot_of(v), f"arc:{zoom:g}:{arc}:{cut_punch:g}")
        if v.item_id in moved
        else v
        for v in video
    )


def _talking_recordings(video: Sequence[VideoItem]) -> frozenset[str]:
    """The recordings that carry the talk (a quarter of the main picture or more): a clip placed
    whole beside them (a channel outro, a third-party clip) is not a talking head and gets no push
    (it keeps its fill, never a landscape picture floating small in a portrait frame)."""
    length: dict[str, Fraction] = {}
    for v in video:
        if v.layer == 0 and v.origin is ItemOrigin.EDIT:
            length[v.original_asset_id] = length.get(v.original_asset_id, Fraction(0)) + (
                fr(v.timeline_end) - fr(v.timeline_start)
            )
    total = sum(length.values(), Fraction(0))
    return frozenset(a for a, n in length.items() if total and n * 4 >= total)


class _Rhythm:
    """Where a run is in its framing alternation (survives from clip to clip)."""

    def __init__(self) -> None:
        self.started = False
        self.parity = 0  # 1 = the tighter framing
        self.since = Fraction(0)  # seconds since the last framing cut
        self.count = 0  # framing cuts so far (picks the length and strength)


def _stepped(
    path: Sequence[tuple[Fraction, float]],
    start: Fraction,
    duration: Fraction,
    fps: Fraction,
    punch: float,
    rhythm: _Rhythm,
    scale: float = 1.0,
    marks: Sequence[Fraction] = (),
) -> tuple[Key, ...]:
    """The slow path of a clip with a framing step at its cut and every few seconds inside it:
    every second stretch is ``punch`` (varying) tighter. A step is a ``hold`` key (the value stays
    until the key, then jumps), on a frame."""
    if rhythm.started:  # the cut that starts this clip is a framing cut
        rhythm.parity ^= 1
        rhythm.count += 1
        rhythm.since = Fraction(0)
    rhythm.started = True
    stretches: list[tuple[Fraction, int, int]] = [(Fraction(0), rhythm.parity, rhythm.count)]
    here = Fraction(0)
    while True:
        base = _PUNCH_EVERY[rhythm.count % len(_PUNCH_EVERY)]
        every = Fraction(base * scale).limit_denominator(10)
        nxt = here + (every - rhythm.since)
        if nxt >= duration - _PUNCH_TAIL:
            break
        close = [
            m
            for m in marks
            if abs(m - nxt) <= _EMPHASIS_REACH
            and m - here >= _PUNCH_MIN
            and m <= duration - _PUNCH_TAIL
        ]
        if close:  # the step lands with the figure, not beside it
            nxt = min(close, key=lambda m: abs(m - nxt))
        nxt = snap(nxt, fps)  # on a frame
        rhythm.parity ^= 1
        rhythm.count += 1
        rhythm.since = Fraction(0)
        here = nxt
        stretches.append((nxt, rhythm.parity, rhythm.count))
    rhythm.since += duration - here
    keys: list[Key] = []
    ends = [t for t, _, _ in stretches[1:]] + [duration]
    for (t0, parity, count), t1 in zip(stretches, ends, strict=True):
        gain = 1.0 + punch * _PUNCH[(count // 2) % len(_PUNCH)] if parity else 1.0
        t = t0
        first = True
        while t < t1:
            keys.append(
                (t, round(_level(path, start + t) * gain, 4), "hold" if first else "linear")
            )
            first = False
            t += _KEY_STEP
        if t1 == duration:
            keys.append((duration, round(_level(path, start + duration) * gain, 4), "linear"))
    return tuple(keys)


def crop_in(item: VideoItem, zoom: float, pivot: tuple[float, float], analysis: str) -> VideoItem:
    """A still window of ``item`` for the whole clip: ``zoom`` about ``pivot`` (0..1, top-left)."""
    return _framed(item, ((Fraction(0), zoom, "hold"),), pivot, analysis)


def _runs(main: Sequence[VideoItem]) -> list[list[VideoItem]]:
    """Clips that follow each other on the timeline from one recording (a jump-cut run)."""
    runs: list[list[VideoItem]] = []
    for item in main:
        if fr(item.speed) != 1:
            continue
        last = runs[-1][-1] if runs else None
        if (
            last is not None
            and fr(item.timeline_start) == fr(last.timeline_end)
            and item.original_asset_id == last.original_asset_id
        ):
            runs[-1].append(item)
        else:
            runs.append([item])
    return runs


def _path(
    zoom: float, arc: Fraction, length: Fraction, cuts: Sequence[Fraction]
) -> list[tuple[Fraction, float]]:
    """The turns of one run's path (seconds from its start, zoom): rest, push in, back out, ..."""
    rest = 1.0 + (zoom - 1.0) * _REST
    turns: list[tuple[Fraction, float]] = [(Fraction(0), rest)]
    k = 0
    while turns[-1][0] < length:
        here = turns[-1][0]
        span = arc * Fraction(_LENGTH[k % len(_LENGTH)]).limit_denominator(100)
        at = here + span
        near = [
            c for c in cuts if abs(c - at) <= span * Fraction(_SNAP_TO_CUT).limit_denominator(100)
        ]
        if near:
            at = min(near, key=lambda c: abs(c - at))
        k += 1
        reach = rest + (zoom - rest) * _REACH[(k // 2) % len(_REACH)]
        turns.append((at, reach if k % 2 else rest))
    return turns


def _level(path: Sequence[tuple[Fraction, float]], at: Fraction) -> float:
    for (t0, z0), (t1, z1) in pairwise(path):
        if t0 <= at <= t1:
            u = float((at - t0) / (t1 - t0))
            ease = u * u * u * (u * (6 * u - 15) + 10)  # smootherstep: speed AND accel are 0
            return z0 + (z1 - z0) * ease
    return path[-1][1]


def _sample(
    path: Sequence[tuple[Fraction, float]], start: Fraction, duration: Fraction
) -> tuple[Key, ...]:
    """The stretch of the path a clip shows, as keys (the first holds, the rest are linear)."""
    times = [Fraction(0)]
    while times[-1] + _KEY_STEP < duration:
        times.append(times[-1] + _KEY_STEP)
    if duration > times[-1]:
        times.append(duration)
    return tuple(
        (t, round(_level(path, start + t), 4), "hold" if i == 0 else "linear")
        for i, t in enumerate(times)
    )


def _pivot_of(item: VideoItem) -> tuple[float, float]:
    """The face, or in a reframed format (9:16 of 16:9) the middle of the window the clip shows:
    the move then zooms into what the viewer sees."""
    keys = [k for r in item.reframe for k in r.keys]
    if not keys:
        return _FACE
    middle = (fr(item.source_start) + fr(item.source_end)) / 2
    k = min(keys, key=lambda k: abs(fr(k.source_time) - middle))
    return (round(k.x + k.w / 2, 6), _FACE[1])


def _covered_spans(video: Sequence[VideoItem]) -> list[tuple[Fraction, Fraction]]:
    """Where cover footage hides the main picture (merged spans of the timeline)."""
    spans = sorted((fr(v.timeline_start), fr(v.timeline_end)) for v in video if v.layer >= 1)
    merged: list[tuple[Fraction, Fraction]] = []
    for a, b in spans:
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    return merged


def _hidden(item: VideoItem, covers: Sequence[tuple[Fraction, Fraction]]) -> bool:
    a, b = fr(item.timeline_start), fr(item.timeline_end)
    return any(s <= a and b <= e for s, e in covers)


def _last_frame(item: VideoItem, fps: Fraction) -> Fraction:
    """Seconds from the clip's first frame to its last one (a key never lands past the clip)."""
    return Fraction(max(item.frames - 1, 0)) / fps


def frame_screens(
    video: Sequence[VideoItem],
    windows: Mapping[str, tuple[float, float, float, float]],
    style: str = "crop",
    fps: Fraction = Fraction(30),
) -> tuple[VideoItem, ...]:
    """A screen recording shows only its page (``windows``: recording -> x, y, w, h), pushed in
    slowly so the still page keeps moving."""
    if not windows:
        return tuple(video)
    out: list[VideoItem] = []
    for v in video:
        window = windows.get(v.original_asset_id)
        if window is None or v.reframe:
            out.append(v)
            continue
        x, y, w, h = window
        duration = _last_frame(v, fps)
        if style == "card":
            out.append(_card(v, window, duration))
            continue
        if style == "page":
            out.append(_page(v, window, duration))
            continue
        if style == "fill":
            out.append(_fill(v, window, duration))
            continue
        pivot = (_pivot(x, w), _pivot(y, h))
        start = 1.0 / max(w, h)
        out.append(_framed(v, _screen_keys(duration, start), pivot, "screen_window"))
    return tuple(out)


#: A page held longer than this gets a look closer (a quick push-in on the page, the text gets
#: bigger) and, longer still, back out and in again: a still page with only captions moving
#: loses the viewer (the gate measures it as a stretch without a visible change).
_LOOK_AT = Fraction(11, 10)
_LOOK_EVERY = Fraction(21, 10)
_LOOK_FOR = Fraction(14, 10)
_LOOK_ZOOM = 1.22
_LOOK_RAMP = Fraction(1, 4)


def _screen_keys(duration: Fraction, start: float) -> tuple[Key, ...]:
    """The zoom of a screen recording over its clip: the page at rest, then a quick push in on it
    every ~2 s of the clip and back out after ~1.4 s, the end slightly pushed."""
    if duration < _LOOK_AT + 2 * _LOOK_RAMP:
        return ((Fraction(0), start, "hold"), (duration, start * _SCREEN_PUSH, "ease_in_out"))
    keys: list[Key] = [(Fraction(0), start, "hold")]
    at = _LOOK_AT
    while at + _LOOK_RAMP < duration - Fraction(1, 5):
        keys.append((at, start, "linear"))
        keys.append((at + _LOOK_RAMP, start * _LOOK_ZOOM, "ease_out"))
        back = at + _LOOK_RAMP + _LOOK_FOR
        if back + _LOOK_RAMP >= duration - Fraction(1, 5):
            break
        keys.append((back, start * _LOOK_ZOOM, "linear"))
        keys.append((back + _LOOK_RAMP, start, "ease_in_out"))
        at = back + _LOOK_RAMP + (_LOOK_EVERY - _LOOK_FOR - _LOOK_RAMP)
    keys.append((duration, keys[-1][1] * 1.02, "linear"))
    return tuple(keys)


def _page(
    item: VideoItem, window: tuple[float, float, float, float], duration: Fraction
) -> VideoItem:
    """The page window cropped whole and shown full width (strategy ``screen_page``): the keys
    are the window narrowing for a look closer, so the text of a held page grows."""
    x, y, w, h = window
    start = fr(item.source_start)
    keys = []
    for at, zoom, curve in _screen_keys(duration, 1.0):
        nw, nh = w / zoom, h / zoom
        keys.append(
            CropKey(
                source_time=_rational(start + at),
                x=round(x + (w - nw) / 2, 6),
                y=round(y + (h - nh) / 2, 6),
                w=round(nw, 6),
                h=round(nh, 6),
                interpolation=curve,
            )
        )
    reframe = Reframe(
        target="source",
        recommendation_id=f"screen_page:{item.item_id}",
        analysis_id="screen_page",
        strategy="screen_page",
        keys=tuple(keys),
    )
    return replace(item, reframe=(*item.reframe, reframe))


#: A page filling a portrait frame is shown through a window of the frame's own shape (9:16 of a
#: 16:9 recording: this share of the page's height as its width), panning from the picture
#: (left of a product page) to the title and price (right) over the clip.
_FILL_ASPECT = (9 / 16) / (16 / 9)
_FILL_FROM = 0.27
_FILL_TO = 0.76


def _fill(
    item: VideoItem, window: tuple[float, float, float, float], duration: Fraction
) -> VideoItem:
    """The page fills the whole portrait frame (strategy ``screen_fill``): a window of the page's
    full height and the frame's shape, panning across the page, with the quick look-closer
    pushes of a held page. Keys are the window (x = its left edge) at each moment."""
    x, y, w, h = window
    ww = min(w, h * _FILL_ASPECT)
    start = fr(item.source_start)
    total = float(duration) or 1.0
    keys = []
    for at, zoom, curve in _screen_keys(duration, 1.0):
        along = min(max(float(at) / total, 0.0), 1.0)
        eased = along * along * (3 - 2 * along)
        centre = x + w * (_FILL_FROM + (_FILL_TO - _FILL_FROM) * eased)
        nw, nh = ww / zoom, h / zoom
        left = min(max(centre - nw / 2, x), x + w - nw)
        keys.append(
            CropKey(
                source_time=_rational(start + at),
                x=round(left, 6),
                y=round(y + (h - nh) / 2, 6),
                w=round(nw, 6),
                h=round(nh, 6),
                interpolation=curve,
            )
        )
    reframe = Reframe(
        target="source",
        recommendation_id=f"screen_fill:{item.item_id}",
        analysis_id="screen_fill",
        strategy="screen_fill",
        keys=tuple(keys),
    )
    return replace(item, reframe=(*item.reframe, reframe))


def _card(
    item: VideoItem, window: tuple[float, float, float, float], duration: Fraction
) -> VideoItem:
    """The page window as a floating card (strategy ``screen_card``): both keys are the window
    itself; the application fits it to the frame and grows it by ``_CARD_PUSH`` over the clip."""
    x, y, w, h = window
    start = fr(item.source_start)
    keys = tuple(
        CropKey(source_time=_rational(start + at), x=x, y=y, w=w, h=h, interpolation=curve)
        for at, curve in ((Fraction(0), "hold"), (duration, "ease_in_out"))
    )
    reframe = Reframe(
        target="source",
        recommendation_id=f"screen_card:{item.item_id}",
        analysis_id=f"screen_card:{_CARD_PUSH:g}",
        strategy="screen_card",
        keys=keys,
    )
    return replace(item, reframe=(*item.reframe, reframe))


def _pivot(start: float, side: float) -> float:
    return 0.5 if side >= 1.0 else min(max(start / (1.0 - side), 0.0), 1.0)


def _framed(
    item: VideoItem, keys: Sequence[Key], pivot: tuple[float, float], analysis: str
) -> VideoItem:
    if len(keys) == 1 and keys[0][1] <= 1.0:
        return item
    source_start = fr(item.source_start)
    crop = tuple(
        CropKey(
            source_time=_rational(source_start + at),
            **_window(zoom, pivot),
            interpolation=curve,
        )
        for at, zoom, curve in keys
    )
    reframe = Reframe(
        target="source",
        recommendation_id=f"camera:{item.item_id}",
        analysis_id=analysis,
        strategy="camera_move" if len(keys) > 1 else "punch_in",
        keys=crop,
    )
    return replace(item, reframe=(*item.reframe, reframe))


def _window(zoom: float, pivot: tuple[float, float]) -> dict[str, float]:
    """The window a zoom about ``pivot`` shows (normalised, top-left)."""
    side = 1.0 / zoom
    return {
        "x": round(pivot[0] * (1.0 - side), 6),
        "y": round(pivot[1] * (1.0 - side), 6),
        "w": round(side, 6),
        "h": round(side, 6),
    }


def _rational(value: Fraction) -> Rational:
    return Rational(value.numerator, value.denominator)
