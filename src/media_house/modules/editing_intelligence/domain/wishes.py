"""Cover footage someone asked for: placed where the named speech ends up in the edit.

A wish names a spoken range of a recording and the footage to show over it. The range is found
in the assembled pieces (it may be split by trims, and parts of it may be cut), the footage plays
on continuously over each part, muted, on the cover layer: the narration carries on. Nothing is
judged and nothing is invented: a range the edit no longer contains places nothing (reported),
and footage never plays past its end or over cover that is already placed.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from fractions import Fraction

from media_house.core.domain import Rational
from media_house.modules.editing_intelligence.domain.assemble import Piece, Timeline
from media_house.modules.editing_intelligence.domain.facts import AssetEvidence
from media_house.modules.editing_intelligence.domain.model import (
    Decision,
    EvidenceRef,
    Issue,
    Placement,
)
from media_house.modules.editing_intelligence.domain.product_pages import ProductPage, named_pages
from media_house.modules.editing_intelligence.domain.profile import CoverWish
from media_house.modules.editing_intelligence.domain.ranges import make_range
from media_house.modules.editing_intelligence.domain.timing import (
    exact,
    frame_round,
    to_fraction,
    to_rational,
)
from media_house.modules.editing_intelligence.domain.values import (
    Action,
    AudioBehavior,
    EvidenceKind,
    Executability,
    IssueKind,
    Origin,
    PlacementRole,
    Precision,
    Severity,
    TrackKind,
)

#: Shorter cover than this flickers; it is left out.
_MIN_SECONDS = Fraction(1, 2)
#: A glimpse of the speaker shorter than this between cover and a cut (or two covers) is a
#: flash frame, not a shot: the cover is stretched over it.
#: A glimpse of the main picture shorter than this between covers reads as a flash: closed.
_SEAL = Fraction(3, 2)


@dataclass(slots=True)
class WishResult:
    placements: list[Placement] = field(default_factory=list)
    decisions: list[Decision] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)


def place_wishes(
    wishes: Sequence[CoverWish],
    pieces: Sequence[Piece],
    timeline: Timeline,
    evidence: Mapping[str, AssetEvidence],
    taken: Sequence[Placement],
    rate: Rational,
    issue_id: Callable[[], str],
    pages: Sequence[ProductPage] = (),
) -> WishResult:
    out = WishResult()
    busy = [
        (
            to_fraction(p.timeline_start),
            to_fraction(p.timeline_start) + to_fraction(p.timeline_duration),
        )
        for p in taken
        if p.track is TrackKind.VIDEO and p.layer > 0
    ]
    for n, wish in enumerate(wishes):
        footage = evidence.get(wish.footage_asset_id)
        wish_id = f"wish:{n:03d}"
        if footage is None:
            out.issues.append(_issue(issue_id(), wish_id, f"no facts for {wish.footage_asset_id}"))
            continue
        lo, hi = _kept_span(
            pieces, wish.over_asset_id, exact(wish.over_start), exact(wish.over_end)
        )
        cursor = exact(wish.footage_start)
        budget = exact(wish.max_seconds)
        end_of_footage = (
            exact(footage.source.duration) if footage.source.duration is not None else None
        )
        placed: list[Placement] = []
        for i, piece in enumerate(pieces):
            if piece.asset_id != wish.over_asset_id or budget <= 0:
                continue
            a, b = max(piece.start, lo), min(piece.end, hi)
            start = timeline.starts[i] + (a - piece.start)
            # A short piece inside a running cover is covered too: showing the speaker for a
            # moment between two parts of the same footage is a flicker, not a cut.
            running = bool(placed) and _end(placed[-1]) == start
            shortest = Fraction(0) if running else _MIN_SECONDS
            if b - a <= shortest:
                continue
            length = min(b - a, budget)
            if pages and wish.footage_asset_id in {pg.asset_id for pg in pages}:
                # a shop recording over speech: the page shown is the article the speech names
                shown = _page_for(piece, a, b, cursor, pages, wish.footage_asset_id)
                if shown is None:
                    continue  # it shows another article than the one said: the speaker stays
                cursor, limit = shown
                length = min(length, limit - cursor)
            if end_of_footage is not None:
                length = min(length, end_of_footage - cursor)
            if length <= shortest or any(s < start + length and start < e for s, e in busy):
                continue
            first = frame_round(start, rate)
            frames = max(1, frame_round(start + length, rate) - first)
            placed.append(
                Placement(
                    placement_id=f"cover:{wish_id}:{len(placed)}",
                    track=TrackKind.VIDEO,
                    layer=1,
                    role=PlacementRole.COVER,
                    source=make_range(
                        footage.source,
                        cursor,
                        cursor + length,
                        Precision.SENTENCE_SPAN,
                        Precision.SENTENCE_SPAN,
                    ),
                    timeline_start=to_rational(start),
                    timeline_duration=to_rational(length),
                    start_frame=first,
                    duration_frames=frames,
                    section_id=piece.units[0].section_id if piece.units else None,
                    beat_id=None,
                    decision_ids=(wish_id,),
                    audio=AudioBehavior.MUTED,
                    fade_in=Rational(0, 1),
                    fade_out=Rational(0, 1),
                )
            )
            busy.append((start, start + length))
            cursor += length
            budget -= length
        if not placed:
            out.issues.append(
                _issue(issue_id(), wish_id, "the speech it was asked over is not in the edit")
            )
            continue
        out.placements.extend(placed)
        out.decisions.append(
            Decision(
                decision_id=wish_id,
                action=Action.COVER,
                origin=Origin.MANUAL,
                asset_id=wish.over_asset_id,
                section_id=placed[0].section_id,
                beat_id=None,
                subject=placed[0].source,
                unit_ids=(),
                signals=(),
                executability=Executability.EXECUTABLE,
                rationale=(f"asked for: {wish.note or wish.footage_asset_id}",),
                evidence=(
                    EvidenceRef(kind=EvidenceKind.PROFILE_RULE, ref="cover_wish", detail=wish.note),
                ),
            )
        )
    return out


#: A page's first second is the page loading.
_PAGE_SETTLE = Fraction(1)


def _page_for(
    piece: Piece,
    a: Fraction,
    b: Fraction,
    cursor: Fraction,
    pages: Sequence[ProductPage],
    asset_id: str,
) -> tuple[Fraction, Fraction] | None:
    """Where a shop recording must be over the speech ``[a, b]`` of ``piece``: the page of the
    article that speech names (``cursor`` kept when it is already on that page), else where it is
    when it shows no article's page (``None``: it shows an article the speech does not name)."""
    said = " ".join(
        u.unit.text
        for u in piece.units
        if u.extent is not None and u.extent.start < b and a < u.extent.end
    )
    mine = [pg for pg in pages if pg.asset_id == asset_id]
    named = named_pages(said, mine)
    here = float(cursor)
    if named:
        if any(pg.start <= here < pg.end for pg in named):
            page = next(pg for pg in named if pg.start <= here < pg.end)
            return cursor, exact(page.end)
        page = named[0]
        settle = _PAGE_SETTLE if page.end - page.start > 4 else Fraction(0)
        return exact(page.start) + settle, exact(page.end)
    if any(pg.start <= here < pg.end for pg in mine):
        return None
    return cursor, Fraction(10**9)


def seal_covers(
    placements: Sequence[Placement], evidence: Mapping[str, AssetEvidence], rate: Rational
) -> list[Placement]:
    """Close every short glimpse of the main picture next to cover footage: a cover that starts
    just after a cut (or after another cover) starts there, one that ends just before a cut (or
    before the next cover) runs on to it, as far as its footage reaches."""
    covers = sorted(
        (p for p in placements if p.track is TrackKind.VIDEO and p.layer > 0),
        key=lambda p: (to_fraction(p.timeline_start), p.placement_id),
    )
    cuts = sorted(
        {Fraction(0)}
        | {
            to_fraction(p.timeline_start)
            for p in placements
            if p.track is TrackKind.VIDEO and p.layer == 0
        }
    )
    sealed: dict[str, Placement] = {}
    for i, cover in enumerate(covers):
        start, end = to_fraction(cover.timeline_start), _end(cover)
        src_start, src_end = to_fraction(cover.source.start), to_fraction(cover.source.end)
        before = [_end(sealed[c.placement_id]) for c in covers[:i]] + [
            b for b in cuts if b <= start
        ]
        footage = evidence.get(cover.source.asset_id)
        gap = start - max(before)
        length = exact(footage.source.duration) if footage and footage.source.duration else None
        if 0 < gap <= _SEAL and (length is None or src_end + gap <= length):
            # the cover starts earlier on the timeline but its footage never starts earlier: the
            # frames before its in-point may be the recorder's own window, a slate, a take's start
            start, src_end = start - gap, src_end + gap
        after = [to_fraction(c.timeline_start) for c in covers[i + 1 :]] + [
            b for b in cuts if b >= end
        ]
        room = (
            exact(footage.source.duration) - src_end
            if footage is not None and footage.source.duration is not None
            else Fraction(0)
        )
        gap = min(after) - end if after else Fraction(0)
        if 0 < gap <= min(_SEAL, room):
            end, src_end = end + gap, src_end + gap
        if (start, end) == (to_fraction(cover.timeline_start), _end(cover)) or footage is None:
            sealed[cover.placement_id] = cover
            continue
        first = frame_round(start, rate)
        sealed[cover.placement_id] = replace(
            cover,
            source=make_range(
                footage.source,
                src_start,
                src_end,
                cover.source.start_precision,
                cover.source.end_precision,
            ),
            timeline_start=to_rational(start),
            timeline_duration=to_rational(end - start),
            start_frame=first,
            duration_frames=max(1, frame_round(end, rate) - first),
        )
    merged = _absorb_slivers([sealed.get(c.placement_id, c) for c in covers], evidence, rate)
    out: list[Placement] = []
    for p in placements:
        got = merged.get(p.placement_id, p)
        if isinstance(got, Placement):
            out.append(got)
    return out


_DROP = object()


def _absorb_slivers(
    covers: Sequence[Placement], evidence: Mapping[str, AssetEvidence], rate: Rational
) -> dict[str, object]:
    """A cover piece of a few frames between two others is a flicker: the cover before it runs
    on over its time (as far as its footage reaches) and the sliver is dropped."""
    out: dict[str, object] = {c.placement_id: c for c in covers}
    ordered = sorted(covers, key=lambda c: (to_fraction(c.timeline_start), c.placement_id))
    prev: Placement | None = None
    for c in ordered:
        length = to_fraction(c.timeline_duration)
        if (
            prev is not None
            and length < _SLIVER
            and abs(_end(prev) - to_fraction(c.timeline_start)) < Fraction(1, 10)
        ):
            footage = evidence.get(prev.source.asset_id)
            src_end = to_fraction(prev.source.end) + length
            room = (
                footage is None
                or footage.source.duration is None
                or src_end <= exact(footage.source.duration)
            )
            if footage is not None and room:
                start = to_fraction(prev.timeline_start)
                grown = replace(
                    prev,
                    source=make_range(
                        footage.source,
                        to_fraction(prev.source.start),
                        src_end,
                        prev.source.start_precision,
                        prev.source.end_precision,
                    ),
                    timeline_duration=to_rational(to_fraction(prev.timeline_duration) + length),
                    duration_frames=max(
                        1,
                        frame_round(start + to_fraction(prev.timeline_duration) + length, rate)
                        - frame_round(start, rate),
                    ),
                )
                out[prev.placement_id] = grown
                out[c.placement_id] = _DROP
                prev = grown
                continue
        prev = c
    return out


#: How far the speech a cover was asked over may have moved (trimmed by the edit) for the cover
#: to follow it to the kept speech next to it.
_FOLLOW = Fraction(6)
#: A cover piece shorter than this is a flicker: the previous cover runs over it instead.
_SLIVER = Fraction(7, 20)


def _kept_span(
    pieces: Sequence[Piece], asset_id: str, lo: Fraction, hi: Fraction
) -> tuple[Fraction, Fraction]:
    """The asked span, or, when the edit kept too little of it (a trimmed or retaken line), the
    kept speech of the same recording nearest to it (within ``_FOLLOW``), as long as asked."""
    own = [p for p in pieces if p.asset_id == asset_id and p.end - p.start >= _MIN_SECONDS]
    if any(min(p.end, hi) - max(p.start, lo) >= _MIN_SECONDS for p in own):
        return lo, hi
    near = [(max(p.start - hi, lo - p.end, Fraction(0)), p) for p in own]
    near = [(d, p) for d, p in near if d <= _FOLLOW]
    if not near:
        return lo, hi
    _, p = min(near, key=lambda x: (x[0], x[1].start))
    # on over the next kept pieces (the edit cut the pauses between them) as long as asked
    remaining, end = hi - lo, p.start
    for q in sorted((q for q in own if q.start >= p.start), key=lambda q: q.start):
        take = min(q.end - q.start, remaining)
        end, remaining = q.start + take, remaining - take
        if remaining <= 0:
            break
    return p.start, end


def _end(p: Placement) -> Fraction:
    return to_fraction(p.timeline_start) + to_fraction(p.timeline_duration)


def _issue(issue_id: str, wish_id: str, detail: str) -> Issue:
    return Issue(
        issue_id=issue_id,
        kind=IssueKind.COVER_NEEDED,
        severity=Severity.WARNING,
        detail=f"cover asked for was not placed: {detail}",
        subject=wish_id,
    )
