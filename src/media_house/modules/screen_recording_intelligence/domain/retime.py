"""Retiming: the recording follows the narration, never the other way round.

Between two sync points the recording time (what the capture took) is fitted to the timeline time
(what the narration takes). Dead time is cut first, scrolls and loads are sped up (never a page
the viewer must read), a short gap is filled by holding the last picture before the event, never
by cutting mid-click.
"""

from collections.abc import Sequence

from media_house.modules.screen_recording_intelligence.domain.model import (
    EventKind,
    PlaySegment,
    SyncPoint,
    UiEvent,
)

_MAX_SPEED_READABLE = 1.25
_MAX_SPEED_COMPRESSIBLE = 3.0
_DEAD_KEEP_S = 0.25
_FREEZE_MIN_S = 0.05
#: Beyond this ratio of recording time to narration time the steps are not consecutive.
_JUMP_RATIO = 3.0
_COMPRESSIBLE = (EventKind.DEAD, EventKind.LOAD, EventKind.SCROLL)


def _pieces(events: Sequence[UiEvent], a: float, b: float) -> list[tuple[float, float, bool]]:
    """Recording interval ``a..b`` as (start, end, compressible) pieces. Dead time is cut."""
    cuts = sorted(
        (max(a, e.t0), min(b, e.t1), e.kind)
        for e in events
        if e.kind in _COMPRESSIBLE and e.t1 > a and e.t0 < b
    )
    out: list[tuple[float, float, bool]] = []
    cur = a
    for s, e, _kind in cuts:
        if s > cur:
            out.append((cur, s, False))
        s = max(s, cur)
        if e > s:
            out.append((s, e, True))
        cur = max(cur, e)
    if cur < b:
        out.append((cur, b, False))
    return out


def plan_playback(
    sync: Sequence[SyncPoint],
    events: Sequence[UiEvent],
    start_rec_t: float,
    *,
    pre_roll: float = 0.5,
    timeline_start: float | None = None,
) -> tuple[tuple[PlaySegment, ...], tuple[str, ...]]:
    warnings: list[str] = []
    if not sync:
        return (), ("no sync points: the recording cannot be placed on the narration",)
    anchors = sorted(sync, key=lambda s: s.timeline_t)
    segs: list[PlaySegment] = []
    first = anchors[0]
    tl0 = timeline_start if timeline_start is not None else first.timeline_t - pre_roll
    # lead-in: show the recording from just before the first relevant event
    lead_rec = max(start_rec_t, first.rec_t - (first.timeline_t - tl0))
    avail = first.rec_t - lead_rec
    need = first.timeline_t - tl0
    if need - avail > _FREEZE_MIN_S:
        segs.append(
            PlaySegment(
                lead_rec, lead_rec, tl0, tl0 + (need - avail), 0.0, True, "hold the first state"
            )
        )
        tl0 += need - avail
    if first.rec_t > lead_rec:
        segs.append(
            PlaySegment(lead_rec, first.rec_t, tl0, first.timeline_t, 1.0, False, "lead-in")
        )
    prev = first
    for nxt in anchors[1:]:
        tl_d = nxt.timeline_t - prev.timeline_t
        rec_d = nxt.rec_t - prev.rec_t
        if tl_d <= 0 or rec_d < 0:
            warnings.append(f"sync {prev.step_id}->{nxt.step_id} is not monotonic and was skipped")
            continue
        segs.extend(_fit(prev, nxt, events, tl_d, rec_d, warnings))
        prev = nxt
    return tuple(segs), tuple(warnings)


def _fit(
    a: SyncPoint,
    b: SyncPoint,
    events: Sequence[UiEvent],
    tl_d: float,
    rec_d: float,
    warnings: list[str],
) -> list[PlaySegment]:
    # The narration takes far less time than the recording between the two events: they are not
    # consecutive in the capture. Play the end of the first stretch, jump, and play the stretch
    # that leads into the second event, so each step starts when the narration reaches it.
    if rec_d > tl_d * _JUMP_RATIO:
        keep_a = min(tl_d * 0.3, rec_d)
        lead_b = tl_d - keep_a
        return [
            PlaySegment(
                a.rec_t,
                a.rec_t + keep_a,
                a.timeline_t,
                a.timeline_t + keep_a,
                1.0,
                False,
                "after the event",
            ),
            PlaySegment(
                b.rec_t - lead_b,
                b.rec_t,
                a.timeline_t + keep_a,
                b.timeline_t,
                1.0,
                False,
                "jump cut: lead-in to the next event",
            ),
        ]
    pieces = _pieces(events, a.rec_t, b.rec_t)
    dead = {
        (max(a.rec_t, ev.t0), min(b.rec_t, ev.t1)) for ev in events if ev.kind == EventKind.DEAD
    }
    kinds = [
        "dead" if comp and (s, e) in dead else "comp" if comp else "read" for s, e, comp in pieces
    ]
    lens = [e - s for s, e, _c in pieces]
    read = sum(ln for ln, k in zip(lens, kinds, strict=True) if k == "read")
    deadk = sum(min(ln, _DEAD_KEEP_S) for ln, k in zip(lens, kinds, strict=True) if k == "dead")
    comp = sum(ln for ln, k in zip(lens, kinds, strict=True) if k == "comp")
    relaxed = read + deadk + comp
    read_speed, comp_speed = 1.0, 1.0
    if relaxed > tl_d:
        comp_dur = max(comp / _MAX_SPEED_COMPRESSIBLE, tl_d - read - deadk)
        comp_speed = comp / comp_dur if comp > 0 and comp_dur > 0 else 1.0
        if read + deadk + comp / _MAX_SPEED_COMPRESSIBLE > tl_d:
            comp_speed = _MAX_SPEED_COMPRESSIBLE
            room = max(tl_d - deadk - comp / _MAX_SPEED_COMPRESSIBLE, 1e-6)
            read_speed = read / room if read > 0 else 1.0
            if read_speed > _MAX_SPEED_READABLE:
                short = read / _MAX_SPEED_READABLE + deadk + comp / _MAX_SPEED_COMPRESSIBLE - tl_d
                warnings.append(
                    f"{a.step_id}->{b.step_id}: the narration is {short:.1f} s "
                    "shorter than the recording can be played"
                )
    segs: list[PlaySegment] = []
    t = a.timeline_t
    for (s, e, _c), ln, k in zip(pieces, lens, kinds, strict=True):
        if k == "dead":
            dur = min(ln, _DEAD_KEEP_S)
            sp = ln / dur if dur > 0 else 1.0
            reason = "cut dead time"
        elif k == "comp":
            sp, dur, reason = comp_speed, ln / comp_speed, "compress"
        else:
            sp, dur, reason = read_speed, ln / read_speed, "play"
        segs.append(PlaySegment(s, e, t, t + dur, round(sp, 3), False, reason))
        t += dur
    if t < b.timeline_t - _FREEZE_MIN_S:
        last = segs[-1].rec1 if segs else a.rec_t
        segs.append(PlaySegment(last, last, t, b.timeline_t, 0.0, True, "hold before the event"))
    elif t > b.timeline_t + 1e-6 and segs:
        k2 = (b.timeline_t - a.timeline_t) / (t - a.timeline_t)
        cur = a.timeline_t
        fixed: list[PlaySegment] = []
        for sg in segs:
            d = sg.tl_duration * k2
            fixed.append(
                PlaySegment(
                    sg.rec0, sg.rec1, cur, cur + d, round(sg.speed / k2, 3), sg.freeze, sg.reason
                )
            )
            cur += d
        segs = fixed
    return segs


def rec_to_timeline(playback: Sequence[PlaySegment], rec_t: float) -> float | None:
    for s in playback:
        if s.freeze:
            continue
        if s.rec0 <= rec_t <= s.rec1 and s.rec1 > s.rec0:
            return s.tl0 + (rec_t - s.rec0) / s.speed if s.speed > 0 else s.tl0
    return None
