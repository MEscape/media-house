"""Virtual camera and cursor: eased moves to the element the narration is about."""

from collections.abc import Mapping, Sequence

from media_house.modules.screen_recording_intelligence.domain.model import (
    CameraKey,
    CropPlan,
    CursorKey,
    EventKind,
    FrameSample,
    PlaySegment,
    Rect,
    SyncPoint,
    UiEvent,
)
from media_house.modules.screen_recording_intelligence.domain.retime import rec_to_timeline

_ANTICIPATION_S = 0.15
_HOLD_S = 1.6
_CLICK_BOX = 0.28
_CURSOR_STEP_S = 0.1


def _around(x: float, y: float, size: float, bounds: Rect) -> Rect:
    half = size / 2
    r = Rect(
        max(bounds.x0, x - half),
        max(bounds.y0, y - half * 0.5625),
        min(bounds.x1, x + half),
        min(bounds.y1, y + half * 0.5625),
    )
    return r if r.area > 0 else bounds


def plan_camera(
    sync: Sequence[SyncPoint],
    events: Sequence[UiEvent],
    crop: CropPlan,
    targets: Mapping[str, Rect],
) -> tuple[CameraKey, ...]:
    """Content crop first; for each sync point an eased push toward the target, then back."""
    if not crop.segments:
        return ()
    main = max(crop.segments, key=lambda s: s.t1 - s.t0).rect
    by_id = {e.id: e for e in events}
    keys: list[CameraKey] = []
    first = min((s.timeline_t for s in sync), default=0.0)
    keys.append(CameraKey(round(max(0.0, first - 0.5), 3), main, "expo_out", "content"))
    for sp in sorted(sync, key=lambda s: s.timeline_t):
        ev = by_id.get(sp.event_id)
        if ev is None:
            continue
        target: Rect | None = None
        label = ""
        low = ev.text.casefold()
        for name, rect in targets.items():
            if name.casefold() in low:
                target, label = rect, name
                break
        if target is None and ev.kind == EventKind.CLICK and ev.at is not None:
            target, label = _around(ev.at[0], ev.at[1], _CLICK_BOX, main), "click"
        if target is None:
            continue
        t = max(0.0, sp.timeline_t - _ANTICIPATION_S)
        keys.append(CameraKey(round(t, 3), target.expand(0.01), "expo_out", label))
        keys.append(CameraKey(round(t + _HOLD_S, 3), main, "expo_out", "content"))
    keys.sort(key=lambda k: k.timeline_t)
    return tuple(keys)


def plan_cursor(
    samples: Sequence[FrameSample],
    events: Sequence[UiEvent],
    playback: Sequence[PlaySegment],
) -> tuple[CursorKey, ...]:
    """The tracked cursor path re-timed onto the timeline (drawn large, click ripples)."""
    out: list[CursorKey] = []
    last_t = -1.0
    clicks = {round(e.t0, 2) for e in events if e.kind == EventKind.CLICK}
    for s in samples:
        if s.cursor is None:
            continue
        tl = rec_to_timeline(playback, s.t)
        if tl is None or tl - last_t < _CURSOR_STEP_S:
            continue
        out.append(CursorKey(round(tl, 3), s.cursor[0], s.cursor[1], round(s.t, 2) in clicks))
        last_t = tl
    return tuple(out)
