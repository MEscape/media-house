"""UI event timeline from per-sample measurements (no model, no frame access)."""

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from math import hypot

from media_house.modules.screen_recording_intelligence.domain.model import (
    EventKind,
    FrameSample,
    Measurements,
    TextBox,
    UiEvent,
)


@dataclass(frozen=True, slots=True)
class EventConfig:
    #: A sample changes the page when its change is at least this.
    active: float = 0.01
    #: A jump this large is a navigation (a new page replaces the old).
    navigate: float = 0.10
    scroll_px: float = 6.0
    #: Cursor speed (frame widths per second) below which it dwells.
    dwell_speed: float = 0.04
    dwell_min_s: float = 0.15
    #: A change within this after a dwell makes the dwell a click.
    click_window_s: float = 0.7
    dead_min_s: float = 1.2
    type_min_s: float = 0.4


def _speed(a: FrameSample, b: FrameSample) -> float:
    if a.cursor is None or b.cursor is None or b.t <= a.t:
        return 0.0
    return hypot(b.cursor[0] - a.cursor[0], b.cursor[1] - a.cursor[1]) / (b.t - a.t)


def _text_between(texts: Sequence[TextBox], t0: float, t1: float) -> str:
    seen: list[str] = []
    for tb in texts:
        if tb.t0 <= t1 and tb.t1 >= t0 and tb.text not in seen:
            seen.append(tb.text)
    return " | ".join(seen[:6])


def derive_events(m: Measurements, cfg: EventConfig | None = None) -> tuple[UiEvent, ...]:
    cfg = cfg or EventConfig()
    s = list(m.samples)
    events: list[UiEvent] = []

    def add(kind: EventKind, t0: float, t1: float, at: tuple[float, float] | None = None) -> None:
        events.append(
            UiEvent(
                id=f"e{len(events) + 1:03d}",
                kind=kind,
                t0=round(t0, 3),
                t1=round(t1, 3),
                at=at,
                text=_text_between(m.texts, t0, t1),
            )
        )

    # navigations and scrolls
    i = 1
    while i < len(s):
        cur = s[i]
        if cur.change >= cfg.navigate and abs(cur.scroll_dy) < cfg.scroll_px:
            j = i
            while (
                j + 1 < len(s)
                and s[j + 1].change >= cfg.active * 2
                and s[j + 1].change < cfg.navigate
            ):
                j += 1
            add(EventKind.NAVIGATE, s[i - 1].t, s[j].t)
            if j > i:
                add(EventKind.LOAD, s[i].t, s[j].t)
            i = j + 1
            continue
        if abs(cur.scroll_dy) >= cfg.scroll_px:
            j = i
            while j + 1 < len(s) and abs(s[j + 1].scroll_dy) >= cfg.scroll_px:
                j += 1
            add(EventKind.SCROLL, s[i - 1].t, s[j].t)
            i = j + 1
            continue
        i += 1
    # clicks: a cursor dwell followed by a change of the page
    i = 1
    while i < len(s):
        if s[i].cursor is not None and _speed(s[i - 1], s[i]) < cfg.dwell_speed:
            j = i
            while (
                j + 1 < len(s)
                and s[j + 1].cursor is not None
                and _speed(s[j], s[j + 1]) < cfg.dwell_speed
            ):
                j += 1
            if s[j].t - s[i - 1].t >= cfg.dwell_min_s:
                after = [
                    x
                    for x in s[j : j + 1 + int(cfg.click_window_s * m.sample_rate) + 1]
                    if x.change >= cfg.active
                ]
                if after:
                    add(EventKind.CLICK, s[j].t, after[0].t, s[j].cursor)
            i = j + 1
            continue
        i += 1
    # typing: small text-field changes of the page for a while with the cursor still
    runs = _runs(
        [
            x.change >= cfg.active / 2
            and x.change < cfg.navigate / 2
            and abs(x.scroll_dy) < cfg.scroll_px
            for x in s
        ]
    )
    for a, b in runs:
        if s[b].t - s[a].t >= cfg.type_min_s and _cursor_still(s[a : b + 1], cfg) and m.texts:
            grow = _text_growth(m.texts, s[a].t, s[b].t)
            if grow:
                add(EventKind.TYPE, s[a].t, s[b].t)
    # dead time
    dead = _runs([x.change < cfg.active and abs(x.scroll_dy) < cfg.scroll_px for x in s])
    for a, b in dead:
        if s[b].t - s[a].t >= cfg.dead_min_s:
            add(EventKind.DEAD, s[a].t, s[b].t)
    events.sort(key=lambda e: (e.t0, e.id))
    return tuple(
        UiEvent(f"e{k + 1:03d}", e.kind, e.t0, e.t1, e.at, e.text) for k, e in enumerate(events)
    )


def _runs(flags: Sequence[bool]) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    start: int | None = None
    for i, f in enumerate(flags):
        if f and start is None:
            start = i
        elif not f and start is not None:
            out.append((start, i - 1))
            start = None
    if start is not None:
        out.append((start, len(flags) - 1))
    return out


def _cursor_still(samples: Sequence[FrameSample], cfg: EventConfig) -> bool:
    pts = [x for x in samples if x.cursor is not None]
    return all(_speed(a, b) < cfg.dwell_speed * 2 for a, b in pairwise(pts))


def _text_growth(texts: Sequence[TextBox], t0: float, t1: float) -> bool:
    inside = sorted(
        (tb for tb in texts if tb.t0 >= t0 - 0.05 and tb.t0 <= t1), key=lambda tb: tb.t0
    )
    lens = [len(tb.text) for tb in inside]
    return len(lens) >= 2 and all(b >= a for a, b in pairwise(lens)) and lens[-1] > lens[0]
