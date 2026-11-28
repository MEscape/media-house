"""The brochure show as a plan: what the stage shows when, decided from what is said.

A *sheet* is what lies on the stage: one page, or a spread of two facing pages (even page
left, odd page right, as printed). Views are rectangles in *sheet units*: the sheet is 1 tall
and as wide as its pages side by side.

Editorial rules (an editor following the presenter by hand):

* Before the first product and while the presenter talks about nothing on the brochure for a
  while, the stage is HOST: the face cam is large, the current sheet floats beside it whole.
* A product mention moves the camera onto the product (its name, picture and price). A new
  sheet slides in whole first and the camera then pushes onto the product.
* The camera only moves when the subject changes, and never more often than ``min_hold``:
  products named in quick succession on one sheet are framed together.
* A product the presenter stays with long enough gets FOCUS: the brochure blurs back, the
  product's picture comes out of the page as a cut-out with its name and price. Not every
  product: only those talked about long enough, and with breathing room between two focuses.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from enum import StrEnum
from itertools import pairwise

from media_house.modules.brochure_show.domain.model import Box, Brochure, BrochureItem


class Mode(StrEnum):
    HOST = "host"
    SHEET = "sheet"
    ITEM = "item"


@dataclass(frozen=True, slots=True)
class Sheet:
    brochure_id: str
    pages: tuple[int, ...]
    #: Left edge of each page in sheet units, and each page's width.
    offsets: tuple[float, ...]
    widths: tuple[float, ...]

    @property
    def width(self) -> float:
        return sum(self.widths)

    @property
    def key(self) -> str:
        return f"{self.brochure_id}:{'-'.join(str(p) for p in self.pages)}"

    def to_sheet(self, page: int, box: Box) -> Box:
        k = self.pages.index(page)
        return Box(self.offsets[k] + box.x * self.widths[k], box.y, box.w * self.widths[k], box.h)

    @property
    def whole(self) -> Box:
        return Box(0.0, 0.0, self.width, 1.0)


@dataclass(frozen=True, slots=True)
class TimedMention:
    """A mention on the TIMELINE (seconds)."""

    start: float
    end: float
    brochure_id: str
    page: int
    item_id: str | None
    score: float
    #: How the mention was found ("brochure named" = its region or title was said).
    evidence: str = ""
    #: A printed region of the page that was named ("Bestellformular"), shares of the page.
    region: Box | None = None


@dataclass(frozen=True, slots=True)
class Shot:
    """A hold of the stage from ``start`` to ``end`` (the move into it starts at ``start``)."""

    start: float
    end: float
    mode: Mode
    sheet: Sheet
    view: Box
    item_ids: tuple[str, ...] = ()
    why: str = ""


@dataclass(frozen=True, slots=True)
class Focus:
    start: float
    end: float
    item_id: str
    brochure_id: str
    sheet_key: str
    #: A second product shown beside it (the same battery under two names).
    partner_id: str | None = None


@dataclass(frozen=True, slots=True)
class StageRules:
    """The editorial timing of the show (seconds)."""

    min_hold: float = 2.6
    #: The camera arrives slightly before the name is said.
    lead: float = 0.35
    #: A new sheet is shown whole this long before the camera pushes onto the product.
    sheet_intro: float = 1.1
    #: Talking this long without naming anything on the brochure returns to the whole sheet,
    #: and this much longer to the host layout.
    idle_to_sheet: float = 14.0
    idle_to_host: float = 24.0
    #: Focus: a product talked about at least this long, the focus ends this early, and two
    #: focuses keep this much time between them.
    focus_min: float = 3.5
    focus_delay: float = 0.8
    focus_release: float = 0.4
    focus_gap: float = 3.0
    focus_max_share: float = 0.4
    #: Two products of different brochures named this close together are shown side by side
    #: for ``pair_hold`` seconds.
    pair_window: float = 10.0
    pair_hold: float = 6.0
    #: A product of another spread named for less than this pops out instead of a page slide.
    detour: float = 4.5
    #: The same product pops out again only after this long.
    focus_repeat: float = 120.0
    #: A mention below this score does not move the camera.
    min_score: float = 0.78
    #: Talk without a product longer than ``talk_max`` alternates host (``talk_host`` s) and
    #: the brochure large (``talk_sheet`` s).
    talk_max: float = 24.0
    talk_host: float = 14.0
    talk_sheet: float = 9.0
    #: A hold on a sheet or a product longer than this (talk without a new name) also gives way to
    #: the host layout for a moment; ``None`` = a hold lasts until the next name.
    hold_max: float | None = None
    #: A named brochure's cover is shown only when nothing else is named this soon after.
    cover_gap: float = 6.0
    #: Products named within this many seconds on the same sheet are framed together.
    cluster: float = 1.6

    #: ``False``: the face cam never takes the whole stage (the host layout shows the brochure
    #: small): the brochure keeps one size and only the camera moves on it.
    host_layout: bool = True

    @classmethod
    def short(cls) -> "StageRules":
        """A 9:16 Short: the brochure keeps one size (no host layout switching), calm moves."""
        return cls(host_layout=False)


@dataclass(frozen=True, slots=True)
class StagePlan:
    duration: float
    shots: tuple[Shot, ...]
    focuses: tuple[Focus, ...] = ()
    sheets: tuple[Sheet, ...] = field(default_factory=tuple)


def sheets_of(brochure: Brochure) -> list[Sheet]:
    """Pages grouped as printed: an even page and the odd page after it face each other."""
    out: list[Sheet] = []
    pages = list(brochure.pages)
    k = 0
    while k < len(pages):
        p = pages[k]
        nxt = pages[k + 1] if k + 1 < len(pages) else None
        if (
            nxt is not None
            and p.label.isdigit()
            and nxt.label.isdigit()
            and int(p.label) % 2 == 0
            and int(nxt.label) == int(p.label) + 1
        ):
            out.append(
                Sheet(
                    brochure.brochure_id,
                    (p.index, nxt.index),
                    (0.0, p.aspect),
                    (p.aspect, nxt.aspect),
                )
            )
            k += 2
        else:
            out.append(Sheet(brochure.brochure_id, (p.index,), (0.0,), (p.aspect,)))
            k += 1
    return out


def plan_stage(
    mentions: Sequence[TimedMention],
    brochures: Sequence[Brochure],
    duration: float,
    rules: StageRules | None = None,
    spans: Sequence[tuple[float, float]] = (),
) -> StagePlan:
    """Shots and focuses for a timeline of ``duration`` seconds. ``spans`` are the timeline
    ranges the stage covers (the talking parts); outside them nothing is planned."""
    rules = rules or StageRules()
    by_id = {b.brochure_id: b for b in brochures}
    sheets = [s for b in brochures for s in sheets_of(b)]
    sheet_of = {(s.brochure_id, p): s for s in sheets for p in s.pages}
    items = {i.item_id: (b.brochure_id, i) for b in brochures for i in b.items}
    usable = [
        m
        for m in sorted(mentions, key=lambda m: m.start)
        if (m.item_id is None or m.score >= rules.min_score)
        and (m.brochure_id, m.page) in sheet_of
        and _inside(m.start, spans)
    ]
    # a brochure named in passing ("aus dem Bundesprospekt") right before a product of it is
    # no reason to show its cover first
    usable = [
        m
        for k, m in enumerate(usable)
        if m.evidence != "brochure named"
        or k + 1 >= len(usable)
        or usable[k + 1].start - m.start > rules.cover_gap
    ]
    if not sheets:
        return StagePlan(duration, ())
    first = (
        sheet_of.get((usable[0].brochure_id, usable[0].page), sheets[0]) if usable else sheets[0]
    )
    shots: list[Shot] = [Shot(0.0, duration, Mode.HOST, first, first.whole, why="opening")]

    regions: dict[float, Box] = {}
    targets = _targets(usable, sheet_of, items, rules, regions)
    pops: list[Focus] = []
    for k, (t_start, t_end, sheet, item_ids, why) in enumerate(targets):
        start = max(t_start - rules.lead, shots[-1].start + 0.01)
        prev = shots[-1]
        nxt = targets[k + 1] if k + 1 < len(targets) else None
        if (
            len(item_ids) == 1
            and prev.sheet.key != sheet.key
            and t_end - t_start < rules.detour
            and nxt is not None
            and nxt[2].key == prev.sheet.key
        ):
            # a product of another spread named in passing: it pops out over the spread on
            # screen instead of two page slides within seconds
            pops.append(
                Focus(
                    t_start,
                    min(t_start + 3.2, t_end),
                    item_ids[0],
                    sheet.brochure_id,
                    prev.sheet.key,
                )
            )
            continue
        if (
            prev.sheet.key != sheet.key
            and item_ids
            and t_end - start > rules.sheet_intro + rules.min_hold
        ):
            _cut(shots, start)
            shots.append(Shot(start, duration, Mode.SHEET, sheet, sheet.whole, why="new sheet"))
            start += rules.sheet_intro
        view = _view(sheet, [items[i][1] for i in item_ids]) if item_ids else sheet.whole
        mode = Mode.ITEM if item_ids else Mode.SHEET
        if why == "region" and t_start in regions:
            view, mode = regions[t_start], Mode.ITEM  # the named printed block, framed
        if why == "cover" and prev.mode is Mode.HOST:
            mode = Mode.HOST  # the host keeps talking; the brochure he names slides in beside him
        _cut(shots, start)
        shots.append(Shot(start, duration, mode, sheet, view, tuple(item_ids), why))
        # nothing named for a while: zoom out to the sheet, later back to the host layout
        idle_sheet = t_start + rules.idle_to_sheet
        idle_host = t_start + rules.idle_to_host
        if mode is Mode.ITEM and t_end > idle_sheet:
            _cut(shots, idle_sheet)
            shots.append(Shot(idle_sheet, duration, Mode.SHEET, sheet, sheet.whole, why="idle"))
        if t_end > idle_host:
            _cut(shots, idle_host)
            shots.append(Shot(idle_host, duration, Mode.HOST, sheet, sheet.whole, why="talk"))
    _ = by_id
    shots = _settle(_vary_long_talk(shots, rules), rules)
    if not rules.host_layout:
        shots = [
            replace(s, mode=Mode.SHEET, view=s.sheet.whole) if s.mode is Mode.HOST else s
            for s in shots
        ]
    focuses = sorted([*_focuses(shots, items, rules, duration), *pops], key=lambda f: f.start)
    focuses = [f for k, f in enumerate(focuses) if k == 0 or f.start >= focuses[k - 1].end]
    focuses = _pairs(focuses, usable, items, rules)
    return StagePlan(
        duration, tuple(s for s in shots if s.end - s.start > 1e-3), tuple(focuses), tuple(sheets)
    )


def _pairs(
    focuses: list[Focus],
    mentions: Sequence[TimedMention],
    items: dict[str, tuple[str, BrochureItem]],
    rules: StageRules,
) -> list[Focus]:
    """Two products of different brochures named within a breath ("Prezident Piro und Greater
    Lion"): one focus shows both side by side, so the comparison is seen, not only heard."""
    named = [m for m in mentions if m.item_id is not None and m.score >= rules.min_score]
    out = list(focuses)
    for a, b in pairwise(named):
        if a.item_id == b.item_id or a.brochure_id == b.brochure_id:
            continue
        if b.start - a.start > rules.pair_window:
            continue
        if a.item_id is None or b.item_id is None:
            continue
        ia, ib = items[a.item_id][1], items[b.item_id][1]
        if ia.picture is None or ib.picture is None:
            continue
        start, end = a.start + 0.4, max(b.end + rules.pair_hold, a.start + rules.pair_hold)
        out = [f for f in out if f.end <= start - 0.3 or f.start >= end + 0.3]
        sheet_key = f"{a.brochure_id}:{a.page}"
        out.append(Focus(start, end, ia.item_id, a.brochure_id, sheet_key, partner_id=ib.item_id))
    return sorted(out, key=lambda f: f.start)


def _settle(shots: list[Shot], rules: StageRules) -> list[Shot]:
    """No hold shorter than ``min_hold`` except a new spread's short look before the push: a
    short idle or talk step is absorbed by the shot before it (no zoom out and straight back)."""
    out: list[Shot] = []
    for s in shots:
        short = s.end - s.start < rules.min_hold and s.why != "new sheet"
        if out and short and s.mode is not Mode.ITEM:
            last = out[-1]
            out[-1] = Shot(
                last.start, s.end, last.mode, last.sheet, last.view, last.item_ids, last.why
            )
            continue
        out.append(s)
    return out


def _vary_long_talk(shots: list[Shot], rules: StageRules) -> list[Shot]:
    """A long stretch of talk with nothing named alternates the host layout with the brochure
    shown large (the sheet on screen), so the picture never stands still for long."""
    out: list[Shot] = []
    for s in shots:
        limit = rules.talk_max if s.mode is Mode.HOST else rules.hold_max
        if limit is None or s.end - s.start <= limit:
            out.append(s)
            continue
        t, host, first = s.start, s.mode is Mode.HOST, True
        while s.end - t > 1e-3:
            keeps = first and s.mode is not Mode.HOST  # the hold itself comes first
            length = rules.talk_host if host else rules.talk_sheet
            end = s.end if s.end - t < length + rules.min_hold else t + length
            if keeps:
                out.append(Shot(t, end, s.mode, s.sheet, s.view, s.item_ids, s.why))
            else:
                mode = Mode.HOST if host else Mode.SHEET
                out.append(Shot(t, end, mode, s.sheet, s.sheet.whole, s.item_ids, s.why))
            t, host, first = end, True if keeps else not host, False
    return out


def _inside(t: float, spans: Sequence[tuple[float, float]]) -> bool:
    return not spans or any(a <= t < b for a, b in spans)


def _cut(shots: list[Shot], at: float) -> None:
    last = shots[-1]
    shots[-1] = Shot(
        last.start, max(at, last.start), last.mode, last.sheet, last.view, last.item_ids, last.why
    )


def _targets(
    mentions: Sequence[TimedMention],
    sheet_of: dict[tuple[str, int], Sheet],
    items: dict[str, tuple[str, BrochureItem]],
    rules: StageRules,
    regions: dict[float, Box] | None = None,
) -> list[tuple[float, float, Sheet, list[str], str]]:
    """Consecutive subjects (start, end, sheet, items, why). Repeats of the subject on screen are
    one subject; products named in quick succession on one sheet are one subject."""
    out: list[tuple[float, float, Sheet, list[str], str]] = []
    for k, m in enumerate(mentions):
        sheet = sheet_of[(m.brochure_id, m.page)]
        ids = [m.item_id] if m.item_id else []
        why = "named" if ids else ("cover" if m.evidence == "brochure named" else "page")
        if m.region is not None and not ids:
            why = "region"
            if regions is not None:
                regions[m.start] = sheet.to_sheet(m.page, m.region.grown(0.04, 0.03).clamped())
        if out:
            s0, _e0, sh0, ids0, _why0 = out[-1]
            same_subject = sh0.key == sheet.key and (ids == ids0 or (not ids and not ids0))
            # named again after the camera went back to the whole sheet: frame it again
            gone_idle = m.start - s0 > rules.idle_to_sheet
            page_again = sh0.key == sheet.key and not ids and m.region is None
            if (same_subject and not gone_idle and m.region is None) or page_again:
                continue  # still the same subject (or the page of the product on screen)
            quick = sh0.key == sheet.key and ids and ids0 and m.start - s0 < rules.cluster
            if quick:
                out[-1] = (s0, _e0, sh0, [*ids0, *[i for i in ids if i not in ids0]], "together")
                continue
        out.append((m.start, m.start, sheet, ids, why))
        _ = k
    # each subject lasts until the next one starts; a subject shorter than the minimum hold
    # gives way (the camera never moves twice within min_hold)
    ends = [out[k + 1][0] for k in range(len(out) - 1)] + ([float("inf")] if out else [])
    timed = [(s, e, sh, ids, why) for (s, _, sh, ids, why), e in zip(out, ends, strict=True)]
    kept: list[tuple[float, float, Sheet, list[str], str]] = []
    for s, e, sh, ids, why in timed:
        if kept and e - s < rules.min_hold and kept[-1][2].key == sh.key and ids:
            ps, _pe, psh, pids, _pw = kept[-1]
            kept[-1] = (ps, e, psh, [*pids, *[i for i in ids if i not in pids]], "together")
            continue
        if kept and s - kept[-1][0] < rules.min_hold:
            ps, _pe, psh, pids, _pw = kept[-1]
            if psh.key == sh.key:
                kept[-1] = (ps, e, psh, [*pids, *[i for i in ids if i not in pids]], "together")
                continue
        kept.append((s, e, sh, ids, why))
    return kept


def _view(sheet: Sheet, items: Sequence[BrochureItem]) -> Box:
    """The products' focus boxes together, in sheet units."""
    box: Box | None = None
    for it in items:
        if it.page not in sheet.pages:
            continue
        b = sheet.to_sheet(it.page, it.focus)
        box = b if box is None else box.union(b)
    return box if box is not None else sheet.whole


def _focuses(
    shots: Sequence[Shot],
    items: dict[str, tuple[str, BrochureItem]],
    rules: StageRules,
    duration: float,
) -> list[Focus]:
    out: list[Focus] = []
    budget = duration * rules.focus_max_share
    used = 0.0
    last_end = -1e9
    for s in shots:
        if s.mode is not Mode.ITEM or len(s.item_ids) != 1:
            continue
        brochure_id, item = items[s.item_ids[0]]
        if item.picture is None:
            continue
        start = s.start + rules.focus_delay
        end = s.end - rules.focus_release
        if (
            s.end - s.start < rules.focus_min
            or end - start < 2.5
            or start - last_end < rules.focus_gap
        ):
            continue
        if used + (end - start) > budget:
            continue
        if any(f.item_id == item.item_id and start - f.end < rules.focus_repeat for f in out):
            continue  # the same product does not pop out twice in a row
        out.append(Focus(start, end, item.item_id, brochure_id, s.sheet.key))
        used += end - start
        last_end = end
    return out
