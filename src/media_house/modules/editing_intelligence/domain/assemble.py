"""From decisions to a timeline: runs, trims, pieces, placements.

Kept sentences that follow each other in the recording (and in the story) form a RUN: one
continuous stretch of source. Inside a run, silence longer than the profile allows and isolated
filler words are TRIMMED (the run is split there, the removed span is recorded with its evidence).
A run is also split where the story changes section, at the middle of the gap, with no cut. Each
piece becomes a picture clip and a sound clip on the timeline, placed back to back, in exact
seconds. Nothing here touches media: a piece is a range of a recording and a place in the edit.
"""

from bisect import bisect_left
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from fractions import Fraction
from itertools import accumulate, pairwise
from math import isfinite

from media_house.core.domain import Rational
from media_house.modules.editing_intelligence.domain.corrections import find_repair
from media_house.modules.editing_intelligence.domain.cutpoints import (
    AWAY_GAP,
    AWAY_KEEP,
    AWAY_SHARE,
    CutContext,
    cut_in,
    cut_out,
    cut_pair,
    keep_split,
    measured,
)
from media_house.modules.editing_intelligence.domain.facts import (
    AssetEvidence,
    PauseFact,
    SourceFacts,
    WordFact,
)
from media_house.modules.editing_intelligence.domain.model import (
    CutPoint,
    Decision,
    EvidenceRef,
    Placement,
    ReviewApproval,
    Signal,
    SourceRange,
    Trim,
)
from media_house.modules.editing_intelligence.domain.profile import EditingProfile
from media_house.modules.editing_intelligence.domain.ranges import make_range
from media_house.modules.editing_intelligence.domain.semantic import (
    GAP_CUT_CLASSIFICATIONS,
    REMOVE_CLASSIFICATIONS,
    GapVerdict,
    SpeechClassification,
    reliable_words,
    removal_boundary_problem,
    validate_speech_edits,
)
from media_house.modules.editing_intelligence.domain.speech import (
    DELIBERATE,
    FILLERS,
    INTENSIFIERS,
    Extent,
)
from media_house.modules.editing_intelligence.domain.timing import (
    exact,
    frame_round,
    snap_into,
    to_fraction,
    to_rational,
)
from media_house.modules.editing_intelligence.domain.units import EditUnit
from media_house.modules.editing_intelligence.domain.values import (
    Action,
    AudioBehavior,
    EvidenceKind,
    Executability,
    Origin,
    PlacementRole,
    Precision,
    ReviewVerdict,
    SignalBasis,
    SignalName,
    TrackKind,
    TrimKind,
)
from media_house.shared.errors import InvariantViolation

#: A laugh is part of the take; a breath in a pause is not (it never keeps a pause).
_REACTION_EVENTS = frozenset({"laughter"})
#: The longest beat a dramatic pause keeps (before an emphasis or a payoff). Shortening such a
#: pause to this beat is the owner's chosen editing style ("tight + protected"): the style itself
#: authorizes it, so it needs no per-pause approval (protected gaps are a different thing).
_DRAMATIC_HOLD = 0.6
_PAYOFF_FUNCTIONS = frozenset({"payoff", "turning_point"})
#: How a removal that needed review was settled when the run policy, not a person, accepted it.
BY_POLICY = "accepted by run policy"
_MIN_REMOVED = Fraction(5, 100)
_ISOLATED_GAP = 0.12
#: Speech the transcript missed inside a gap, from this much on, is never cut as a pause.
_UNHEARD = 0.2
#: A long handling/packaging noise gap (>= this many seconds) is trimmed to ``profile.action_keep``.
_ACTION_GAP = 1.0
#: Maximum voiced-frame share across a gap for unreviewed non-speech handling/packaging removal.
_NONVOCAL_SHARE = 0.04
#: Bilingual cues pointing to an intentional product sound or demonstration in the gap.
#: Forward-looking invitations ("hört", "listen", "drücke", "press") introduce the FOLLOWING gap;
#: reactive words ("klingt", "knall", "laut", "klick", "sound") can also follow an impulse.
_SOUND_INTRO_WORDS = frozenset(
    {
        "hört",
        "hören",
        "hörst",
        "listen",
        "hear",
        "press",
        "button",
        "drücke",
        "drücken",
        "asmr",
    }
)
_SOUND_REACT_WORDS = frozenset(
    {
        "klingt",
        "klang",
        "sound",
        "knall",
        "knallt",
        "laut",
        "krach",
        "geräusch",
        "zischt",
        "pfeift",
        "rattert",
        "bumm",
        "peng",
        "boom",
        "klick",
        "klickt",
        "click",
        "clicks",
    }
)
_SOUND_WORDS = _SOUND_INTRO_WORDS | _SOUND_REACT_WORDS
_SOUND_WINDOW = 3.5
#: The silence that separates a figure from its restatement.
_RESTATE_GAP = 0.6
_FILLER_EMPHASIS = DELIBERATE
#: Pause classes (named in each trim's reason and evidence, for the review).
_INTRA = "inside a sentence"
_SENTENCE = "sentence boundary"
_QUESTION = "after a question"
_ACTION = "handling noise"
_PACKAGING = "packaging noise"
_REVEAL = "before a reveal"
_BREATH_BOUNDARY = "sentence boundary with a breath"
_BREATH = frozenset({"breath"})
_IMPACT = frozenset({"impulse"})
#: A breath kept right after a word keeps this much after it, never more than the cap in all.
_BREATH_PAD = 0.04
_BREATH_CAP = 0.35


@dataclass(frozen=True, slots=True)
class Piece:
    """One continuous stretch of one recording, ready to be placed."""

    asset_id: str
    start: Fraction
    end: Fraction
    start_precision: Precision
    end_precision: Precision
    cut_in: CutPoint | None
    cut_out: CutPoint | None
    units: tuple[EditUnit, ...]
    role: PlacementRole = PlacementRole.MAIN
    #: For a cold open: the unit whose material it repeats.
    reuse_unit: str | None = None
    #: A decision of its own (a cold open), instead of the sentences' decisions.
    decision_id: str | None = None

    @property
    def duration(self) -> Fraction:
        return self.end - self.start


@dataclass(slots=True)
class Assembly:
    pieces: list[Piece] = field(default_factory=list)
    #: Trims per decision id (a pause belongs to the sentence that follows it).
    trims: dict[str, list[Trim]] = field(default_factory=dict)
    #: Confidence of every real cut point touching a sentence, per decision id.
    boundaries: dict[str, list[float | None]] = field(default_factory=dict)
    #: Decisions made while assembling: holds (EXTEND) and kept reactions (REACTION).
    extra: list[Decision] = field(default_factory=list)
    #: Silences the pacing analysis protected or asked to tighten, with what the editor did.
    pacing_notes: list[str] = field(default_factory=list)
    #: The keys of the person's verdicts that matched a proposed removal.
    reviewed: set[str] = field(default_factory=set)


@dataclass(frozen=True, slots=True)
class Review:
    """Who may authorize a removal that is not safe to run unreviewed, and what a person protects.

    A trim that needs review runs only when a person approved (or adjusted) it, its sentence is a
    person's SHORTEN, or the run policy accepts every review trim; otherwise it stays a proposal and
    the placements still play its source. A person's KEEP keeps the sentence whole: no trim inside
    it nor in the pause before it."""

    #: Fresh verdicts of a person, by ``review_key`` (stale ones are left out by the caller).
    approvals: Mapping[str, ReviewApproval] = field(default_factory=dict)
    #: The run policy accepts every removal that needs review (``EditConfig.accept_review_trims``).
    accept: bool = False
    #: Decision ids a person set to KEEP: kept whole.
    keep_whole: frozenset[str] = frozenset()
    #: Decision ids a person set to SHORTEN: their trims run, even in a protected pause.
    shorten: frozenset[str] = frozenset()

    def settle(self, trim: Trim, source: SourceFacts, owner: EditUnit, asm: Assembly) -> Trim:
        """The trim as it runs, or stays a proposal, under the person's verdict and the policy."""
        approval = self.approvals.get(trim.key)
        if approval is not None:
            asm.reviewed.add(trim.key)
            if approval.verdict is ReviewVerdict.REJECT:
                return replace(trim, applied=False, review="rejected by a person")
            if (
                approval.verdict is ReviewVerdict.ADJUST
                and approval.start is not None
                and approval.end is not None
                and to_fraction(approval.end) > to_fraction(approval.start)
            ):
                return replace(
                    trim,
                    range=make_range(
                        source,
                        to_fraction(approval.start),
                        to_fraction(approval.end),
                        trim.range.start_precision,
                        trim.range.end_precision,
                    ),
                    proposed=trim.range,
                    applied=True,
                    review="boundaries adjusted by a person",
                )
            return replace(trim, applied=True, review="approved by a person")
        if owner.decision_id in self.shorten:
            return replace(trim, applied=True, review="authorized by a person's shorten")
        if trim.executability is Executability.EXECUTABLE:
            return trim
        if self.accept:
            return replace(trim, applied=True, review=BY_POLICY)
        return replace(trim, applied=False)


def runs_of(kept: Sequence[EditUnit]) -> list[list[EditUnit]]:
    runs: list[list[EditUnit]] = []
    for unit in kept:
        if runs and _joined(runs[-1][-1], unit):
            runs[-1].append(unit)
        else:
            runs.append([unit])
    return runs


def _joined(a: EditUnit, b: EditUnit) -> bool:
    return (
        a.asset_id == b.asset_id
        and b.source_pos == a.source_pos + 1
        and a.extent is not None
        and b.extent is not None
        and not a.coarse
        and not b.coarse
        and b.extent.start >= a.extent.start
    )


def assemble(
    kept: Sequence[EditUnit],
    contexts: Mapping[str, CutContext],
    profile: EditingProfile,
    review: Review | None = None,
) -> Assembly:
    out = Assembly()
    review = review or Review()
    runs = runs_of(kept)
    for k, run in enumerate(runs):
        closing = k == len(runs) - 1
        out.pieces.extend(
            _run_pieces(run, contexts[run[0].asset_id], profile, out, review, closing=closing)
        )
    return out


# --- one run -------------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class _Cut:
    """Source removed between two pieces (``out == in_`` for a plain join)."""

    out: Fraction
    in_: Fraction
    out_cp: CutPoint | None
    in_cp: CutPoint | None
    trim: Trim | None
    owner: EditUnit | None
    #: Where the two times come from when no cut point carries it (a join).
    basis: Precision = Precision.SENTENCE_SPAN


def _run_pieces(
    run: list[EditUnit],
    ctx: CutContext,
    profile: EditingProfile,
    asm: Assembly,
    review: Review,
    *,
    closing: bool = False,
) -> list[Piece]:
    first, last = run[0], run[-1]
    first_extent, last_extent = _extent(first), _extent(last)
    strip = ctx.index is not None and profile.cut_fillers
    if strip and not first.pure_filler and first.decision_id not in review.keep_whole:
        first_extent = _strip_edge(first_extent, ctx, first, asm, review, front=True)
    if strip and not last.pure_filler and last.decision_id not in review.keep_whole:
        last_extent = _strip_edge(last_extent, ctx, last, asm, review, front=False)
    hold = profile.payoff_hold if last.function in _PAYOFF_FUNCTIONS else 0.0
    if closing:
        hold = max(hold, profile.closing_hold)
    if ctx.pacing is not None:
        hold = max(hold, ctx.pacing.reveal_hold(last.beat_id) or 0.0)
    in_cp = cut_in(ctx, first_extent)
    out_cp = cut_out(ctx, last_extent, hold)
    _remember(asm, first, in_cp)
    _remember(asm, last, out_cp)
    if hold and exact(out_cp.time.value) > last_extent.end + exact(profile.tail_out):
        asm.extra.append(_hold_decision(last, ctx, last_extent, out_cp, hold))
    run_start, run_end = to_fraction(in_cp.time), to_fraction(out_cp.time)
    cuts = [
        replace(c, out=max(run_start, c.out), in_=min(run_end, c.in_))
        for c in _cuts(run, first_extent, last_extent, ctx, profile, asm, review)
        if c.in_ > run_start and c.out < run_end
    ]
    # a long run has thousands of sentences: look only at those that can touch a piece
    starts = [_extent(u).start for u in run]
    reach = list(accumulate((_extent(u).end for u in run), max))

    def near(a: Fraction, b: Fraction) -> list[EditUnit]:
        hi = bisect_left(starts, b)
        # none: speech the transcript missed between two sentences; the one before owns it
        return run[bisect_left(reach, a) : hi] or run[max(0, hi - 1) : hi]

    pieces: list[Piece] = []
    start = run_start
    start_cp: CutPoint | None = in_cp
    start_precision = in_cp.precision
    for cut in cuts:
        pieces.append(
            _piece(
                near(start, cut.out),
                ctx,
                start,
                cut.out,
                start_precision,
                _end_precision(cut),
                start_cp,
                cut.out_cp,
            )
        )
        start, start_cp = cut.in_, cut.in_cp
        start_precision = cut.in_cp.precision if cut.in_cp is not None else cut.basis
    pieces.append(
        _piece(
            near(start, to_fraction(out_cp.time)),
            ctx,
            start,
            to_fraction(out_cp.time),
            start_precision,
            out_cp.precision,
            start_cp,
            out_cp,
        )
    )
    return [p for p in pieces if p.end > p.start and p.units]


def _extent(unit: EditUnit) -> Extent:
    if unit.extent is None:
        raise InvariantViolation("Only timed sentences are placed")
    return unit.extent


def _end_precision(cut: _Cut) -> Precision:
    return cut.out_cp.precision if cut.out_cp is not None else cut.basis


def _piece(
    run: list[EditUnit],
    ctx: CutContext,
    start: Fraction,
    end: Fraction,
    start_precision: Precision,
    end_precision: Precision,
    cut_in_: CutPoint | None,
    cut_out_: CutPoint | None,
) -> Piece:
    members = tuple(
        u
        for u in run
        if u.extent is not None and start <= (u.extent.start + u.extent.end) / 2 < end
    )
    if not members:
        # A pause inside a long sentence splits it: the piece without the sentence's midpoint is
        # still that sentence's speech. Without an owner it would be discarded with its words.
        members = tuple(
            u for u in run if u.extent is not None and u.extent.start < end and u.extent.end > start
        ) or tuple(run[-1:])
    return Piece(
        asset_id=ctx.source.asset_id,
        start=start,
        end=end,
        start_precision=start_precision,
        end_precision=end_precision,
        cut_in=cut_in_,
        cut_out=cut_out_,
        units=members,
    )


def _remember(asm: Assembly, unit: EditUnit, point: CutPoint) -> None:
    asm.boundaries.setdefault(unit.decision_id, []).append(point.confidence)


def _strip_edge(
    extent: Extent,
    ctx: CutContext,
    unit: EditUnit,
    asm: Assembly,
    review: Review,
    *,
    front: bool,
) -> Extent:
    """Drop filler words from the very start or end of a run: the run simply begins later. A
    filler that stays a proposal (or was rejected) stops the stripping there."""
    words = list(extent.words)
    while len(words) > 1:
        word = words[0] if front else words[-1]
        if word.text not in FILLERS or (word.emphasis or 0.0) >= _FILLER_EMPHASIS:
            break
        protected = word.index in ctx.protected_word_ids or ctx.keep_pause(word.start, word.end)
        # shortcut: an adjusted edge filler runs as approved (the whole word goes); honour its
        # adjusted boundaries once the review UI offers adjusting edge fillers.
        trim = review.settle(
            _trim(
                ctx,
                unit,
                TrimKind.FILLER,
                word.start,
                word.end,
                [word],
                _word_executable(ctx, [word]) and not protected,
                f"filler word '{word.text}' at the {'start' if front else 'end'} of the passage",
            ),
            ctx.source,
            unit,
            asm,
        )
        asm.trims.setdefault(unit.decision_id, []).append(trim)
        if not trim.applied:
            break
        words.pop(0 if front else -1)
    if len(words) == len(extent.words):
        return extent
    return Extent(exact(words[0].start), exact(words[-1].end), extent.precision, tuple(words))


def _cuts(
    run: list[EditUnit],
    first_extent: Extent,
    last_extent: Extent,
    ctx: CutContext,
    profile: EditingProfile,
    asm: Assembly,
    review: Review,
) -> list[_Cut]:
    if ctx.index is None:
        return _joins(run)
    owner_of: dict[int, EditUnit] = {}
    words: list[WordFact] = []
    for i, unit in enumerate(run):
        if i == 0:
            current: Sequence[WordFact] = first_extent.words
        elif i == len(run) - 1:
            current = last_extent.words
        else:
            current = _extent(unit).words
        for word in current:
            owner_of[word.index] = unit
            words.append(word)
    found: list[_Cut] = []
    semantic_priority: list[_Cut] = _semantic_cuts(
        words, owner_of, ctx, to_fraction(cut_in(ctx, first_extent).time)
    )
    priority: list[_Cut] = []
    spoken = [(w.raw or w.text, w.start, w.end) for w in words]
    # Gaps nothing may cut into: heard laughter, and the pauses of a sentence a person keeps
    # whole (a pause belongs to the sentence that follows it). A person's SHORTEN of either
    # neighbour lifts the protection (and the protection of speech the transcript missed).
    protected: list[tuple[Fraction, Fraction]] = []
    lifted: set[int] = set()
    # one scan of the recording's events per run, not one per gap
    laughs = (
        ctx.audio.events_between(words[0].start, words[-1].end, _REACTION_EVENTS) if words else ()
    )
    for i in range(len(words) - 1):
        left, right = words[i], words[i + 1]
        owners = {owner_of[left.index].decision_id, owner_of[right.index].decision_id}
        if owners & review.shorten:
            lifted.add(i)
            continue
        if right.start <= left.end:
            continue
        laughter = any(e.end > left.end and e.start < right.start for e in laughs)
        if laughter or owner_of[right.index].decision_id in review.keep_whole:
            protected.append((exact(left.end), exact(right.start)))
            if right.start - left.end >= profile.pause_max:
                why = "laughter is heard in it" if laughter else "a person keeps the passage whole"
                asm.pacing_notes.append(
                    f"kept the full {right.start - left.end:.2f} s pause at {left.end:.2f} s: {why}"
                )
    for i, word in enumerate(words):
        if profile.cut_fillers and profile.detect_self_corrections and i:
            repair = _repair_cut(words, spoken, i, owner_of, ctx)
            if repair is not None:
                priority.append(repair)
        restated = (
            _restated_cuts(
                words[i - 1] if i else None,
                words[i],
                words[i + 1],
                owner_of[word.index],
                ctx,
                profile,
            )
            if i + 1 < len(words)
            else []
        )
        priority.extend(restated)
        if i + 1 < len(words) and not restated:
            around = (
                None
                if i in lifted
                else _silence_around_speech(
                    words[i], words[i + 1], owner_of[word.index], ctx, profile
                )
            )
            if around is not None:
                found.extend(around)
                continue
            pause = _pause_cut(
                words[i],
                words[i + 1],
                owner_of[words[i].index],
                owner_of[words[i + 1].index],
                ctx,
                profile,
                asm,
                lift=i in lifted,
            )
            if pause is not None:
                found.append(pause)
        if 0 < i < len(words) - 1 and profile.cut_fillers:
            filler = _filler_cut(words[i - 1], word, words[i + 1], owner_of[word.index], ctx, asm)
            if filler is not None:
                found.append(filler)
            stumble = (
                _stumble_cut(words, i, owner_of[word.index], ctx)
                if profile.remove_repetitions
                else None
            )
            if stumble is not None:
                found.append(stumble)
    # Suggestions remain visible but never change footage or suppress a validated cut.
    protected_words = [
        w for w in words if w.index in ctx.protected_word_ids or ctx.keep_pause(w.start, w.end)
    ]
    kept_whole = [
        u.extent for u in run if u.decision_id in review.keep_whole and u.extent is not None
    ]

    def shielded(c: _Cut) -> bool:
        return any(c.out < b and a < c.in_ for a, b in protected) or any(
            c.out < e.end and e.start < c.in_ for e in kept_whole
        )

    def _respect_kept(c: _Cut) -> _Cut:
        if c.trim is not None and any(
            exact(w.start) < c.in_ and exact(w.end) > c.out for w in protected_words
        ):
            return replace(
                c,
                trim=replace(
                    c.trim,
                    executability=Executability.NEEDS_REVIEW,
                    validation="words explicitly kept by a person",
                ),
            )
        return c

    found = [_settled(_respect_kept(c), review, ctx, asm) for c in found if not shielded(c)]
    semantic_priority = [
        _settled(_respect_kept(c), review, ctx, asm) for c in semantic_priority if not shielded(c)
    ]
    priority = [_settled(_respect_kept(c), review, ctx, asm) for c in priority if not shielded(c)]
    # A runnable semantic repair wins over overlapping heuristic repair/restatement cuts.
    priority = [
        c
        for c in priority
        if not any(c.out < s.in_ and s.out < c.in_ for s in semantic_priority if _runs(s))
    ]
    priority = [*semantic_priority, *priority]
    # a semantic or restated cut wins over overlapping pause and filler cuts, when it runs
    found = [
        c for c in found if not any(c.out < p.in_ and p.out < c.in_ for p in priority if _runs(p))
    ]
    found += priority
    found.sort(key=lambda c: c.out)
    cleaned: list[_Cut] = []
    # only a cut that runs removes material: a proposal never suppresses a later cut
    last_in: Fraction | None = None
    for cut in found:
        if last_in is not None and cut.out < last_in:
            continue
        cleaned.append(cut)
        if _runs(cut):
            last_in = cut.in_
    applied = [c for c in cleaned if _runs(c)]
    covered = [(c.out, c.in_) for c in applied]
    joins = [j for j in _joins(run) if not any(o <= j.out <= i for o, i in covered)]
    for cut in cleaned:
        if cut.trim is not None and cut.owner is not None:
            asm.trims.setdefault(cut.owner.decision_id, []).append(cut.trim)
        if not _runs(cut):
            continue
        for point, side in ((cut.out_cp, cut.owner), (cut.in_cp, cut.owner)):
            if point is not None and side is not None:
                _remember(asm, side, point)
    return sorted([*applied, *joins], key=lambda c: c.out)


def _runs(cut: _Cut) -> bool:
    return cut.trim is None or cut.trim.applied


def _settled(cut: _Cut, review: Review, ctx: CutContext, asm: Assembly) -> _Cut:
    """The cut with its trim settled; a person's adjusted boundaries move the cut points."""
    if cut.trim is None or cut.owner is None:
        return cut
    trim = review.settle(cut.trim, ctx.source, cut.owner, asm)
    if trim.proposed is None:
        return replace(cut, trim=trim)
    out_t, in_t = to_fraction(trim.range.start), to_fraction(trim.range.end)
    return replace(
        cut,
        out=out_t,
        in_=in_t,
        out_cp=_moved(cut.out_cp, out_t),
        in_cp=_moved(cut.in_cp, in_t),
        trim=trim,
    )


def _moved(point: CutPoint | None, time: Fraction) -> CutPoint | None:
    if point is None:
        return None
    return replace(
        point, time=to_rational(time), reason="a person set this boundary", alternatives=()
    )


def _semantic_cuts(
    words: list[WordFact], owner_of: dict[int, EditUnit], ctx: CutContext, run_start: Fraction
) -> list[_Cut]:
    """Turn semantic evidence into ranges only inside measured inter-word gaps.

    Both endpoints may touch a run edge, allowing removal of an unsuccessful first take.
    Frame snapping stays inside the safe gap. No safe frame means a review suggestion.
    """
    out: list[_Cut] = []
    for checked in validate_speech_edits(words, ctx.speech_edits, ctx.profile.semantic_confidence):
        proposal = checked.proposal
        if proposal.classification not in REMOVE_CLASSIFICATIONS:
            continue
        gone = words[checked.first : checked.last + 1]
        first, last = gone[0], gone[-1]
        before = words[checked.first - 1] if checked.first else None
        after = words[checked.last + 1] if checked.last + 1 < len(words) else None
        # Never remove the complete run or words explicitly kept by a person.
        if after is None or any(w.index in ctx.protected_word_ids for w in gone):
            continue
        executable = checked.executable and ctx.audio.audio.word_level
        validation = checked.validation
        boundary_problem = removal_boundary_problem(words, checked.first, checked.last)
        if boundary_problem is not None:
            executable, validation = False, boundary_problem
        # The old take ends in its own gap. The corrected take receives its own lead-in.
        low_out = exact(before.end) if before else run_start
        high_out = exact(first.start)
        low_in, high_in = exact(last.end), exact(after.start)
        start = min(high_out, low_out + exact(ctx.profile.tail_out)) if before else low_out
        end = max(low_in, high_in - exact(ctx.profile.lead_in))
        if ctx.rate is not None:
            slop = exact(ctx.profile.frame_slop)
            snapped_out = snap_into(low_out, high_out, start, ctx.rate) or (
                snap_into(
                    min(low_out, high_out) - slop, max(low_out, high_out) + slop, start, ctx.rate
                )
                if slop
                else None
            )
            snapped_in = snap_into(low_in, high_in, end, ctx.rate) or (
                snap_into(min(low_in, high_in) - slop, max(low_in, high_in) + slop, end, ctx.rate)
                if slop
                else None
            )
            if snapped_out is None or snapped_in is None:
                executable, validation = False, "no complete video frame inside the safe word gap"
            else:
                start, end = snapped_out[0], snapped_in[0]
        if end <= start:
            continue
        if any(
            a < float(end) and b > float(start)
            for pause in ctx.audio.audio.pauses
            for a, b in pause.speech
        ):
            executable, validation = False, "untranscribed speech inside proposed removal"
        if validation == "PASSED" and not executable:
            validation = "forced alignment is unavailable"
        trim = replace(
            _trim(
                ctx,
                owner_of[first.index],
                TrimKind.SPEECH,
                float(start),
                float(end),
                gone,
                executable,
                proposal.reason,
            ),
            classification=proposal.classification.value,
            confidence=(
                proposal.confidence
                if not isinstance(proposal.confidence, bool)
                and isfinite(proposal.confidence)
                and 0 <= proposal.confidence <= 1
                else None
            ),
            validation=validation,
            replacement_word_ids=proposal.replacement_word_ids,
            padding_before=float(high_out - start),
            padding_after=float(end - low_in),
            evidence=(
                *(
                    EvidenceRef(
                        kind=EvidenceKind.AUDIO_WORD,
                        ref=str(w.index),
                        asset_id=ctx.source.asset_id,
                        value=w.confidence,
                        detail=w.text,
                    )
                    for w in gone
                ),
                EvidenceRef(
                    kind=EvidenceKind.SEMANTIC_ANALYSIS,
                    ref=proposal.classification.value,
                    asset_id=ctx.source.asset_id,
                    value=(
                        proposal.confidence
                        if not isinstance(proposal.confidence, bool)
                        and isfinite(proposal.confidence)
                        and 0 <= proposal.confidence <= 1
                        else None
                    ),
                    detail=proposal.reason,
                ),
            ),
        )
        out.append(
            _Cut(start, end, None, None, trim, owner_of[first.index], Precision.WORD_ALIGNED)
        )
    return out


def _joins(run: list[EditUnit]) -> list[_Cut]:
    """A section change inside a run: split at the middle of the gap, remove nothing."""
    out: list[_Cut] = []
    for a, b in pairwise(run):
        if a.section_id != b.section_id and a.extent is not None and b.extent is not None:
            middle = a.extent.end + max(Fraction(0), b.extent.start - a.extent.end) / 2
            out.append(_Cut(middle, middle, None, None, None, None, a.extent.precision))
    return out


def _pause_cut(
    left: WordFact,
    right: WordFact,
    before: EditUnit,
    owner: EditUnit,
    ctx: CutContext,
    profile: EditingProfile,
    asm: Assembly,
    *,
    lift: bool = False,
) -> _Cut | None:
    """``before`` / ``owner``: the sentences of the two words. ``lift``: a person's SHORTEN
    authorizes cutting through missed speech or a reaction."""
    gap = right.start - left.end
    advised = (
        ctx.pacing.pause_at(ctx.source.asset_id, left.end, right.start) if ctx.pacing else None
    )
    kind, rule, keep = _pause_class(before, owner, profile)
    threshold = max(profile.pause_max, keep)
    tail: float | None = None
    breath_note = ""
    pause = ctx.audio.pause_between(left.end, right.start)
    if ctx.keep_pause(left.start, right.end):
        return None
    verdict = ctx.gap_verdict(left.index, right.index)
    if verdict is not None and verdict.keep and not lift:
        asm.pacing_notes.append(
            f"kept the {gap:.2f} s gap at {left.end:.2f} s: "
            f"{verdict.classification.value} ({verdict.reason})"
        )
        return None
    # Nothing said while the speaker looks at the script: dead time, cut to a stub whatever the
    # profile's breathing room (and never held as a "beat": nobody is being dramatic).
    away = gap >= AWAY_GAP and ctx.away(left.end, right.start) >= AWAY_SHARE
    # A pause before an emphasis or a payoff is kept as a beat, never in full: a presenter
    # reading the next line leaves seconds of silence that only look like a dramatic pause.
    # A fast profile (short pause_max) keeps a short beat too: never longer than its own limit.
    # Authorized style decision: the owner chose "tight + protected", so a meaningful, emphasis
    # or payoff pause keeps a short beat, not its full length. Protected gaps (laughter, missed
    # speech, a person's KEEP) are never shortened by it.
    hold = (
        profile.reveal_keep
        if profile.reveal_keep is not None
        else max(profile.pause_keep, min(_DRAMATIC_HOLD, profile.pause_max))
    )
    dramatic = not away and (
        (advised is not None and advised.verdict == "meaningful")
        or (right.emphasis or 0.0) >= profile.hold_before_emphasis
        or owner.function in _PAYOFF_FUNCTIONS
        # a figure (a rank, a price) is a reveal where the profile names a reveal beat
        or (profile.reveal_keep is not None and any(ch.isdigit() for ch in right.text))
    )
    if dramatic:
        kind, rule = _REVEAL, "reveal_keep"
        if gap <= hold * 1.5:
            if advised is not None and advised.verdict == "meaningful":
                asm.pacing_notes.append(
                    f"kept the {gap:.2f} s silence at {left.end:.2f} s: the pacing analysis "
                    f"marks it meaningful ({', '.join(advised.reasons)})"
                )
            return None
        threshold, keep = hold * 1.5, hold
        asm.pacing_notes.append(
            f"shortened the {gap:.2f} s silence at {left.end:.2f} s to a {hold:.2f} s beat "
            "before the emphasis"
        )
    elif away:
        threshold, keep = AWAY_GAP, AWAY_KEEP
        asm.pacing_notes.append(
            f"cut the {gap:.2f} s silence at {left.end:.2f} s to {AWAY_KEEP:.2f} s: the speaker "
            "looks away from the camera and says nothing"
        )
    elif advised is not None and advised.verdict in ("dead_air", "long") and advised.keep:
        # The pacing analysis calls this silence dead air or too long; the editor still decides,
        # and every check below (reaction, cut points) still applies. Advice only ever shortens:
        # it never keeps more of a gap, nor leaves one whole, that the profile alone would trim.
        threshold = min(threshold, max(advised.keep * 1.5, 0.4))
        keep = min(keep, advised.keep)
    if kind == _SENTENCE and profile.sentence_keep is not None:
        breath = ctx.audio.events_between(left.end, right.start, _BREATH)
        if breath:
            kind = _BREATH_BOUNDARY
            room = breath[0].start - left.end
            if room >= profile.min_tail:
                tail = min(float(keep_split(profile, keep)[0]), room)
                breath_note = "; the breath is cut"
            else:
                # cutting the breath would clip the word's release: the breath stays (tighter cap
                # in fast-paced profiles so a long inhale does not re-introduce dead air)
                cap = 0.14 if profile.trim_pre_sentence_breath else _BREATH_CAP
                pad = 0.02 if profile.trim_pre_sentence_breath else _BREATH_PAD
                tail = min(breath[0].end - left.end + pad, cap)
                breath_note = "; the breath right after the word stays"
    packaging_s = _packaging_seconds(pause, profile)
    handling_s = _handling_seconds(pause, profile)
    non_speech_s = packaging_s + handling_s
    if non_speech_s > 0.0 and not away:
        is_packaging = packaging_s >= handling_s and packaging_s > 0.0
        kind = _PACKAGING if is_packaging else _ACTION
        if gap >= _ACTION_GAP:
            rule, keep = "action_keep", min(gap, max(keep, profile.action_keep))
            threshold = min(threshold, keep)
            asm.pacing_notes.append(
                f"cut the {gap:.2f} s of {kind} at {left.end:.2f} s to {keep:.2f} s"
            )
        else:
            threshold = min(threshold, max(profile.pause_max, keep))
            asm.pacing_notes.append(
                f"tightened {gap:.2f} s of {kind} at {left.end:.2f} s to {keep:.2f} s"
            )
    if (
        verdict is not None
        and not verdict.keep
        and verdict.classification is SpeechClassification.NATURAL_PAUSE
        and non_speech_s == 0.0
        and gap <= max(profile.pause_max * 1.4, 0.35)
    ):
        return None
    if gap < threshold:
        return None
    if not lift and pause is not None and _speech_seconds(pause, profile) >= _UNHEARD - 1e-9:
        # the transcript has no words here but someone speaks: never cut through it
        asm.pacing_notes.append(
            f"kept the {gap:.2f} s gap at {left.end:.2f} s: it holds speech the transcript missed"
        )
        return None
    has_impact = bool(ctx.audio.events_between(left.end, right.start, _IMPACT))
    if (
        (non_speech_s > 0.0 or has_impact)
        and not lift
        and verdict is None
        and _demonstrates(ctx, left, right, pause, has_impact=has_impact)
    ):
        asm.pacing_notes.append(
            f"kept the {gap:.2f} s gap at {left.end:.2f} s: the speaker points at its sound"
        )
        return None
    reaction = ctx.audio.events_between(left.end, right.start, _REACTION_EVENTS)
    if reaction and not lift:
        asm.extra.append(
            _reaction_decision(owner, ctx, reaction[0].kind, reaction[0].start, reaction[0].end)
        )
        return None
    precision = Precision.WORD_ALIGNED if ctx.audio.audio.word_level else Precision.SEGMENT_ALIGNED
    out_cp, in_cp = cut_pair(ctx, left, right, keep, precision, tail=tail)
    out_t, in_t = to_fraction(out_cp.time), to_fraction(in_cp.time)
    if in_t - out_t < _MIN_REMOVED:
        return None
    confirmed = (
        pause is not None
        and pause.silence_ratio is not None
        and pause.silence_ratio >= profile.pause_confirm
    ) or _nonvocal(pause, profile)
    if not confirmed and profile.keep_unconfirmed_gaps:
        return None
    confident = all((c.confidence or 0.0) >= profile.min_auto_confidence for c in (out_cp, in_cp))
    executable = (
        confirmed
        and confident
        and _measured_all(ctx, [left, right])
        and reliable_words([left, right], profile.pause_edge_confidence)
        and left.timing == "aligned"
        and right.timing == "aligned"
    )
    ratio = (
        "not measured"
        if pause is None or pause.silence_ratio is None
        else f"{pause.silence_ratio:.0%}"
    )
    classification = _gap_classification(verdict, packaging_s, handling_s)
    evidence: list[EvidenceRef] = [
        EvidenceRef(
            kind=EvidenceKind.AUDIO_PAUSE,
            ref=f"{left.index}-{right.index}",
            asset_id=ctx.source.asset_id,
            value=None if pause is None else pause.silence_ratio,
            detail="silence ratio",
        ),
        EvidenceRef(
            kind=EvidenceKind.PROFILE_RULE,
            ref=f"{profile.name}.pause_max",
            value=profile.pause_max,
        ),
        # the pause class, for the review: which target this trim kept
        EvidenceRef(
            kind=EvidenceKind.PROFILE_RULE,
            ref=f"{profile.name}.{rule}",
            value=keep,
            detail=kind,
        ),
    ]
    if verdict is not None:
        evidence.append(
            EvidenceRef(
                kind=EvidenceKind.SEMANTIC_ANALYSIS,
                ref=verdict.classification.value,
                asset_id=ctx.source.asset_id,
                value=verdict.confidence,
                detail=verdict.reason,
            )
        )
    noise_label = "noise" if non_speech_s > 0.0 else "silence"
    trim = Trim(
        kind=TrimKind.PAUSE,
        range=make_range(ctx.source, out_t, in_t, out_cp.precision, in_cp.precision),
        reason=(
            f"{kind}: {noise_label} of {gap:.2f} s is longer than {threshold:.2f} s; "
            f"{keep:.2f} s remain (silent for {ratio}){breath_note}"
            + (
                " - the pacing analysis calls it " + advised.verdict.replace("_", " ")
                if advised
                else ""
            )
            + (f" [{verdict.reason}]" if verdict is not None else "")
        ),
        executability=Executability.EXECUTABLE if executable else Executability.NEEDS_REVIEW,
        classification=classification.value,
        confidence=min(out_cp.confidence or 0.0, in_cp.confidence or 0.0),
        validation="PASSED" if executable else "silence or word boundary not confirmed",
        evidence=tuple(evidence),
    )
    return _Cut(out_t, in_t, out_cp, in_cp, trim, owner)


def _packaging_seconds(pause: PauseFact | None, profile: EditingProfile) -> float:
    """Measured unvoiced packaging/crinkling runs inside the gap when the profile cuts them."""
    if pause is None or not profile.cut_handling_noise:
        return 0.0
    return sum(b - a for a, b in pause.packaging)


def _handling_seconds(pause: PauseFact | None, profile: EditingProfile) -> float:
    """Measured unvoiced object-handling runs inside the gap when the profile cuts them."""
    if pause is None or not profile.cut_handling_noise:
        return 0.0
    return sum(b - a for a, b in pause.handling)


def _speech_seconds(pause: PauseFact, profile: EditingProfile) -> float:
    """Speech the transcript missed; without ``cut_handling_noise`` loud noise still counts."""
    runs = (
        pause.speech
        if profile.cut_handling_noise
        else (*pause.speech, *pause.handling, *pause.packaging)
    )
    return sum(b - a for a, b in runs)


def _nonvocal(pause: PauseFact | None, profile: EditingProfile) -> bool:
    """The gap holds packaging/handling noise, no speech run and near-zero voicing."""
    return (
        profile.cut_handling_noise
        and pause is not None
        and not pause.speech
        and bool(pause.handling or pause.packaging)
        and pause.voiced_share is not None
        and pause.voiced_share <= _NONVOCAL_SHARE
    )


def _gap_classification(
    verdict: GapVerdict | None, packaging_s: float, handling_s: float
) -> SpeechClassification:
    if (
        verdict is not None
        and not verdict.keep
        and verdict.classification in GAP_CUT_CLASSIFICATIONS
    ):
        return verdict.classification
    if packaging_s > 0.0 and packaging_s >= handling_s:
        return SpeechClassification.PACKAGING_NOISE
    if handling_s > 0.0:
        return SpeechClassification.OBJECT_HANDLING
    return SpeechClassification.UNNECESSARY_SILENCE


def _demonstrates(
    ctx: CutContext,
    left: WordFact,
    right: WordFact,
    pause: PauseFact | None,
    *,
    has_impact: bool = False,
) -> bool:
    """A sound/bang/action in the gap that the speaker points at ("hört ihr den Knall").

    Forward-looking invitations ("hört", "listen", "drücke") only protect the gap AFTER them,
    never a preceding handling gap. Reactive sound words after an impulse also protect it.
    """
    if pause is None:
        return False
    has_signal = has_impact or bool(pause.packaging or pause.handling)
    if not has_signal:
        return False
    before_words: list[WordFact] = [left]
    prev = left
    for _ in range(3):
        earlier = ctx.audio.word_before(prev)
        if earlier is None:
            break
        before_words.append(earlier)
        prev = earlier
    before_tokens = [
        w.text.strip(".,!?:;\"'()").casefold()
        for w in before_words
        if abs(left.end - w.start) <= _SOUND_WINDOW
    ]
    if any(tok in _SOUND_WORDS for tok in before_tokens):
        return True
    if not has_impact:
        return False
    after_words: list[WordFact] = [right]
    nxt = right
    for _ in range(2):
        later = ctx.audio.word_after(nxt)
        if later is None:
            break
        after_words.append(later)
        nxt = later
    after_tokens = [
        w.text.strip(".,!?:;\"'()").casefold()
        for w in after_words
        if abs(w.start - right.start) <= _SOUND_WINDOW
    ]
    return any(tok in _SOUND_REACT_WORDS for tok in after_tokens)


def _pause_class(
    before: EditUnit, owner: EditUnit, profile: EditingProfile
) -> tuple[str, str, float]:
    """Which pause this is, the profile field that sets its target, and the target (seconds)."""
    if before.decision_id == owner.decision_id:
        return _INTRA, "pause_keep", profile.pause_keep
    if before.unit.text.rstrip().endswith("?"):
        return _QUESTION, "question_keep", _or(profile.question_keep, profile.pause_keep)
    return _SENTENCE, "sentence_keep", _or(profile.sentence_keep, profile.pause_keep)


def _or(value: float | None, default: float) -> float:
    return default if value is None else value


def _measured_all(ctx: CutContext, words: Sequence[WordFact]) -> bool:
    """Every word's own times were measured (per-word provenance, not the transcript's)."""
    return all(measured(ctx, w) for w in words)


def _filler_cut(
    before: WordFact,
    word: WordFact,
    after: WordFact,
    owner: EditUnit,
    ctx: CutContext,
    asm: Assembly,
) -> _Cut | None:
    if word.text not in FILLERS or (word.emphasis or 0.0) >= _FILLER_EMPHASIS or owner.pure_filler:
        return None
    room = max(word.start - before.end, after.start - word.end)
    if room < _ISOLATED_GAP:
        return None
    precision = Precision.WORD_ALIGNED if ctx.audio.audio.word_level else Precision.SEGMENT_ALIGNED
    out_cp, in_cp = cut_pair(ctx, before, after, 0.12, precision)
    out_t, in_t = to_fraction(out_cp.time), to_fraction(in_cp.time)
    if not out_t <= exact(word.start) or not in_t >= exact(word.end):
        return None
    trim = _trim(
        ctx,
        owner,
        TrimKind.FILLER,
        float(out_t),
        float(in_t),
        [word],
        _word_executable(ctx, [word]) and all((c.confidence or 0) >= 0.6 for c in (out_cp, in_cp)),
        f"filler word '{word.text}' with room around it",
    )
    return _Cut(out_t, in_t, out_cp, in_cp, trim, owner)


def _bare(text: str) -> str:
    return "".join(ch for ch in text.casefold() if ch.isalnum())


def _stumble(words: list[WordFact], i: int) -> int:
    """How many words starting at ``i`` are a slip that the next words say again: a doubled
    word ("die die"), a doubled pair ("das ist das ist") or a broken-off start of the next
    word ("Feu- Feuerwerk"). 0 = no stumble."""
    one = [_bare(w.text) for w in words[i : i + 4]]
    if len(one) >= 2 and one[0] and not one[0].isdigit():
        if one[0] == one[1] and len(one[0]) >= 2:
            return 1
        if len(one[0]) >= 2 and len(one[1]) >= len(one[0]) + 2 and one[1].startswith(one[0]):
            return 1
    if len(one) == 4 and one[0] and one[:2] == one[2:] and not one[0].isdigit():
        return 2
    return 0


def _stumble_cut(words: list[WordFact], i: int, owner: EditUnit, ctx: CutContext) -> _Cut | None:
    """Cut a slip the speaker repeats right away, keeping the clean second attempt."""
    count = _stumble(words, i)
    if not count or i + count >= len(words):
        return None
    before, slip, after = words[i - 1], words[i : i + count], words[i + count]
    precision = Precision.WORD_ALIGNED if ctx.audio.audio.word_level else Precision.SEGMENT_ALIGNED
    out_cp, in_cp = cut_pair(ctx, before, after, 0.08, precision)
    out_t, in_t = to_fraction(out_cp.time), to_fraction(in_cp.time)
    if not out_t <= exact(slip[0].start) or not in_t >= exact(slip[-1].end):
        return None
    said = " ".join(w.text for w in slip)
    deliberate = _deliberate(slip, after)
    trim = _trim(
        ctx,
        owner,
        TrimKind.FILLER,
        float(out_t),
        float(in_t),
        slip,
        not deliberate
        and _measured_all(ctx, [*slip, after])
        and all((c.confidence or 0) >= 0.6 for c in (out_cp, in_cp)),
        f"slip '{said}' said again right after"
        + ("; may be repeated for effect (needs review)" if deliberate else ""),
    )
    return _Cut(out_t, in_t, out_cp, in_cp, trim, owner)


def _repair_cut(
    words: list[WordFact],
    spoken: list[tuple[str, float, float]],
    i: int,
    owner_of: dict[int, EditUnit],
    ctx: CutContext,
) -> _Cut | None:
    """A spoken self-correction ("375 Märkte, falsch, 378 Märkte"): the slip, the marker and the
    denied wording go, the corrected wording stays. Only a marker whose neighbourhood restates
    what came before counts (``corrections.find_repair``): "falsch liegen" stays."""
    repair = find_repair(spoken, i, pause_before=words[i].start - words[i - 1].end)
    if repair is None or repair.first < 1 or repair.resume >= len(words):
        return None
    before, after = words[repair.first - 1], words[repair.resume]
    gone = words[repair.first : repair.resume]
    precision = Precision.WORD_ALIGNED if ctx.audio.audio.word_level else Precision.SEGMENT_ALIGNED
    out_cp: CutPoint | None
    in_cp: CutPoint | None
    out_cp, in_cp = cut_pair(ctx, before, after, 0.08, precision)
    out_t, in_t = to_fraction(out_cp.time), to_fraction(in_cp.time)
    if not out_t <= exact(gone[0].start) or not in_t >= exact(gone[-1].end):
        # a hurried speaker leaves 20-40 ms between the words: no cut point is searched there,
        # the cut goes through the middle of the two tiny gaps
        out_t = (exact(before.end) + exact(gone[0].start)) / 2
        in_t = (exact(gone[-1].end) + exact(after.start)) / 2
        out_cp = in_cp = None
        if out_t >= in_t:
            return None
    said = " ".join(w.text for w in gone)
    trim = _trim(
        ctx,
        owner_of[gone[0].index],
        TrimKind.FILLER,
        float(out_t),
        float(in_t),
        gone,
        False,  # Marker heuristics remain review suggestions; semantic validation owns execution.
        f"spoken correction '{said}': the speaker says it again right after",
    )
    return _Cut(out_t, in_t, out_cp, in_cp, trim, owner_of[gone[0].index])


def _deliberate(slip: Sequence[WordFact], after: WordFact) -> bool:
    """A word said again on purpose ("very very", a stressed or pitched repeat), not a slip. A
    broken-off start ("Feu- Feuerwerk") is never deliberate."""
    if _bare(slip[0].text) != _bare(after.text):
        return False
    return (len(slip) == 1 and _bare(after.text) in INTENSIFIERS) or any(
        max(w.emphasis or 0.0, w.expressiveness or 0.0) >= DELIBERATE for w in (*slip, after)
    )


def _silence_around_speech(
    left: WordFact, right: WordFact, owner: EditUnit, ctx: CutContext, profile: EditingProfile
) -> list[_Cut] | None:
    """A gap that holds speech the transcript missed: that speech stays, only the silence
    before and after it is shortened. ``None`` = a plain pause (no missed speech)."""
    if ctx.keep_pause(left.start, right.end):
        return []
    pause = ctx.audio.pause_between(left.end, right.start)
    if pause is None:
        return None
    runs = sorted(
        pause.speech
        if profile.cut_handling_noise
        else (*pause.speech, *pause.handling, *pause.packaging)
    )
    if sum(b - a for a, b in runs) < _UNHEARD - 1e-9:
        return None
    out: list[_Cut] = []
    edges = [
        (exact(left.end), exact(runs[0][0])),
        # the silence BETWEEN two runs of missed speech is a pause like any other
        *((exact(a[1]), exact(b[0])) for a, b in pairwise(runs)),
        (exact(runs[-1][1]), exact(right.start)),
    ]
    for a, b in edges:
        away = b - a >= exact(AWAY_GAP) and ctx.away(a, b) >= AWAY_SHARE
        half = exact(AWAY_KEEP if away else profile.pause_keep) / 2
        limit = exact(AWAY_GAP if away else profile.pause_max)
        if b - a > limit and b - a - 2 * half >= _MIN_REMOVED:
            out.append(
                _Cut(
                    a + half,
                    b - half,
                    None,
                    None,
                    _trim(
                        ctx,
                        owner,
                        TrimKind.PAUSE,
                        float(a + half),
                        float(b - half),
                        [],
                        _measured_all(ctx, [left, right])
                        and reliable_words([left, right], profile.pause_edge_confidence),
                        f"{float(b - a):.2f} s pause next to speech the transcript missed",
                    ),
                    owner,
                )
            )
    return out


def _restated_cuts(
    before: WordFact | None,
    word: WordFact,
    after: WordFact,
    owner: EditUnit,
    ctx: CutContext,
    profile: EditingProfile,
) -> list[_Cut]:
    """A figure said, then said again in speech the transcript missed ("694,95 ... 694 Euro
    70 Cent"): the first attempt goes, the restatement and what follows stay."""
    if not any(ch.isdigit() for ch in word.text):
        return []
    pause = ctx.audio.pause_between(word.end, after.start)
    # a restatement is a second, separate run of speech: one run right after the figure is
    # the rest of the same figure (the aligner gives a long number one short word time)
    if (
        pause is None
        or len(pause.speech) < 2
        or sum(b - a for a, b in pause.speech[1:]) < _UNHEARD
        or pause.speech[-1][0] - pause.speech[-2][1] < _RESTATE_GAP
    ):
        return []
    last = pause.speech[-1]
    # from just after the word before (the pause before the first attempt goes with it)
    out = (
        exact(before.end) + exact(profile.pause_keep) / 2
        if before is not None
        else exact(word.start)
    )
    resume = exact(last[0]) - Fraction(5, 100)
    if resume - out < _MIN_REMOVED:
        return []
    # only a restatement whose words the transcript holds, with the same figure, runs unreviewed
    said = ctx.audio.words_in(last[0], last[1])
    same = bool(said) and _figure(said) == _figure([word])
    cuts = [
        _Cut(
            out,
            resume,
            None,
            None,
            _trim(
                ctx,
                owner,
                TrimKind.FILLER,
                float(out),
                float(resume),
                [word],
                same and _measured_all(ctx, [word, *said]),
                f"figure '{word.text}' said again right after: the first attempt goes"
                + ("" if same else "; the restated figure is not verified (needs review)"),
            ),
            owner,
        )
    ]
    tail = exact(after.start) - exact(last[1])
    if tail > exact(profile.pause_max):
        half = exact(profile.pause_keep) / 2
        cuts.append(
            _Cut(
                exact(last[1]) + half,
                exact(after.start) - half,
                None,
                None,
                _trim(
                    ctx,
                    owner,
                    TrimKind.PAUSE,
                    float(exact(last[1]) + half),
                    float(exact(after.start) - half),
                    [],
                    _measured_all(ctx, [after]),
                    f"{float(tail):.2f} s pause after the restated figure",
                ),
                owner,
            )
        )
    return cuts


def _word_executable(ctx: CutContext, words: list[WordFact]) -> bool:
    """Each word was recognized with confidence and its own times were measured."""
    return _measured_all(ctx, words) and reliable_words(words)


def _figure(words: Sequence[WordFact]) -> str:
    """The digits a figure is said with ("694,95" and "694 95" are the same figure).
    shortcut: digits only, a figure said in number words never matches; add number words once
    the transcript spells them out."""
    return "".join(ch for w in words for ch in w.text if ch.isdigit())


def _trim(
    ctx: CutContext,
    owner: EditUnit,
    kind: TrimKind,
    start: float,
    end: float,
    words: list[WordFact],
    executable: bool,
    reason: str,
) -> Trim:
    precision = Precision.WORD_ALIGNED if ctx.audio.audio.word_level else Precision.SEGMENT_ALIGNED
    return Trim(
        kind=kind,
        range=make_range(ctx.source, exact(start), exact(end), precision, precision),
        reason=reason,
        executability=Executability.EXECUTABLE if executable else Executability.NEEDS_REVIEW,
        evidence=tuple(
            EvidenceRef(
                kind=EvidenceKind.AUDIO_WORD,
                ref=str(w.index),
                asset_id=ctx.source.asset_id,
                value=w.confidence,
                detail=w.text,
            )
            for w in words
        ),
    )


def _hold_decision(
    unit: EditUnit, ctx: CutContext, extent: Extent, point: CutPoint, hold: float
) -> Decision:
    return Decision(
        decision_id=f"ext:{unit.key}",
        action=Action.EXTEND,
        origin=Origin.AUTOMATIC,
        asset_id=unit.asset_id,
        section_id=unit.section_id,
        beat_id=unit.beat_id,
        subject=make_range(
            ctx.source, extent.end, to_fraction(point.time), extent.precision, point.precision
        ),
        unit_ids=(unit.unit.unit_id,),
        signals=(),
        executability=Executability.EXECUTABLE
        if (point.confidence or 0.0) >= 0.6
        else Executability.NEEDS_REVIEW,
        rationale=(f"holds {hold:.2f} s past the last word of a {unit.function} passage",),
        evidence=(EvidenceRef(kind=EvidenceKind.STORY_BEAT, ref=unit.beat_id or unit.section_id),),
    )


def _reaction_decision(
    unit: EditUnit, ctx: CutContext, kind: str, start: float, end: float
) -> Decision:
    return Decision(
        decision_id=f"rea:{unit.key}:{kind}",
        action=Action.REACTION,
        origin=Origin.AUTOMATIC,
        asset_id=unit.asset_id,
        section_id=unit.section_id,
        beat_id=unit.beat_id,
        subject=make_range(
            ctx.source, exact(start), exact(end), Precision.ESTIMATED, Precision.ESTIMATED
        ),
        unit_ids=(unit.unit.unit_id,),
        signals=(),
        executability=Executability.EXECUTABLE,
        rationale=(f"a long gap is not shortened: {kind} is heard in it",),
        evidence=(
            EvidenceRef(
                kind=EvidenceKind.AUDIO_EVENT,
                ref=kind,
                asset_id=unit.asset_id,
                detail="heard event",
            ),
        ),
    )


# --- decisions after assembly ------------------------------------------------------------------
def apply_assembly(decisions: dict[str, Decision], asm: Assembly, profile: EditingProfile) -> None:
    """Fold trims and boundary confidence into the sentence decisions (in place)."""
    for decision_id, trims in asm.trims.items():
        current = decisions[decision_id]
        if current.action is Action.CUT or (
            current.origin is Origin.MANUAL and current.action is not Action.SHORTEN
        ):
            continue
        removed = sum(t.range.seconds for t in trims if t.applied)
        ran = sum(t.applied for t in trims)
        pending = sum(not t.applied and not t.review for t in trims)
        span = current.subject.seconds if current.subject is not None else 0.0
        signals = [s for s in current.signals if s.name is not SignalName.SHORTEN]
        signals.append(
            Signal(
                name=SignalName.SHORTEN,
                value=round(min(1.0, removed / span), 3) if span > 0 else None,
                basis=SignalBasis.MEASURED,
                reason=f"{removed:.2f} s of pauses and fillers removed from {span:.2f} s",
            )
        )
        executability = current.executability
        # a person's verdict settles a trim; the run policy only accepts it unchecked
        if any(
            t.executability is not Executability.EXECUTABLE and t.review in ("", BY_POLICY)
            for t in trims
        ):
            executability = _weaker(executability, Executability.NEEDS_REVIEW)
        decisions[decision_id] = replace(
            current,
            action=Action.SHORTEN if ran else current.action,
            signals=tuple(signals),
            executability=executability,
            rationale=(
                *current.rationale,
                *((f"shortened: {ran} trim(s), {removed:.2f} s removed",) if ran else ()),
                *((f"{pending} trim proposal(s) wait for a person's review",) if pending else ()),
            ),
            trims=tuple(trims),
        )
    for decision_id, confidences in asm.boundaries.items():
        current = decisions[decision_id]
        known = [c for c in confidences if c is not None]
        low = min(known) if known else None
        signals = [s for s in current.signals if s.name is not SignalName.CUT_POINT_CONFIDENCE]
        signals.append(
            Signal(
                name=SignalName.CUT_POINT_CONFIDENCE,
                value=low,
                basis=SignalBasis.HEURISTIC,
                reason="weakest boundary of the stretch this sentence starts or ends"
                if low is not None
                else "no evidence about the boundary",
            )
        )
        executability = current.executability
        warnings = current.warnings
        if (
            low is None or low < profile.min_auto_confidence
        ) and current.origin is Origin.AUTOMATIC:
            executability = _weaker(executability, Executability.NEEDS_REVIEW)
            warnings = (
                *warnings,
                "the cut point next to this passage is not safe enough to run unreviewed",
            )
        decisions[decision_id] = replace(
            current, signals=tuple(signals), executability=executability, warnings=warnings
        )
    for extra in asm.extra:
        decisions.setdefault(extra.decision_id, extra)


def _weaker(a: Executability, b: Executability) -> Executability:
    order = (Executability.EXECUTABLE, Executability.NEEDS_REVIEW, Executability.UNRESOLVED)
    return max(a, b, key=order.index)


# --- the timeline ----------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Timeline:
    placements: tuple[Placement, ...]
    total: Fraction
    #: Where each piece starts on the timeline (parallel to the pieces).
    starts: tuple[Fraction, ...]


def voice_overlaps(
    pieces: Sequence[Piece], evidence: Mapping[str, AssetEvidence], most: float
) -> list[Fraction]:
    """How far each piece moves up into the one before it (index 0: never), for ``most`` seconds
    at the longest: the speaker's next sentence starts while the last word of the one before still
    rings out ("overlapping voices", a fast creator style).

    What may overlap is bounded so that every word stays understandable: the silence after the
    previous sentence's last word, the silence before the next one's first word, and at most
    0.7 of the previous last word's own length (its fading end). Only sentences of the same
    recording that follow each other as speech are overlapped, never an interlude, an intro or a
    piece without words. The picture follows the sound (an L-cut): the previous piece's picture
    ends where the next one starts, its sound plays on."""
    out = [Fraction(0)] * len(pieces)
    cap = exact(most)
    for i in range(1, len(pieces)):
        before, now = pieces[i - 1], pieces[i]
        if not (before.units and now.units) or before.asset_id != now.asset_id:
            continue
        audio = evidence[now.asset_id].audio
        if audio is None or not audio.word_level:  # a guess of a word's end is not enough
            continue
        spoken_before = [w for w in audio.words if before.start <= w.start < before.end]
        spoken_now = [w for w in audio.words if now.start <= w.start < now.end]
        if not spoken_before or not spoken_now:
            continue
        last, first = spoken_before[-1], spoken_now[0]
        tail = max(Fraction(0), before.end - exact(last.end))
        lead = max(Fraction(0), exact(first.start) - now.start)
        bleed = Fraction(7, 10) * max(Fraction(0), exact(last.end) - exact(last.start))
        out[i] = min(cap, tail + lead + bleed)
    return out


def build_timeline(
    pieces: Sequence[Piece],
    evidence: Mapping[str, AssetEvidence],
    rate: Rational,
    profile: EditingProfile,
    voice_overlap: float = 0.0,
) -> Timeline:
    placements: list[Placement] = []
    starts: list[Fraction] = []
    cursor = Fraction(0)
    fade = to_rational(exact(profile.audio_fade))
    zero = Rational(0, 1)
    overlaps = voice_overlaps(pieces, evidence, voice_overlap) if voice_overlap > 0 else []
    for i, piece in enumerate(pieces):
        source = evidence[piece.asset_id].source
        # the sound of the previous piece rings out `into` seconds under this one; this piece's
        # picture ends `out` seconds early so the next sentence's picture comes with its voice
        into = overlaps[i] if overlaps else Fraction(0)
        out = overlaps[i + 1] if overlaps and i + 1 < len(pieces) else Fraction(0)
        cursor -= into
        starts.append(cursor)
        rng = make_range(source, piece.start, piece.end, piece.start_precision, piece.end_precision)
        picture_end = piece.end - out
        picture_rng = (
            rng
            if not out
            else make_range(
                source, piece.start, picture_end, piece.start_precision, piece.end_precision
            )
        )
        first_frame = frame_round(cursor, rate)
        frames = max(1, frame_round(cursor + piece.duration - out, rate) - first_frame)
        decision_ids = (
            (piece.decision_id,) if piece.decision_id else tuple(u.decision_id for u in piece.units)
        )
        beat = piece.units[0].beat_id if piece.units else None
        section = piece.units[0].section_id if piece.units else None
        confidences = [
            c.confidence
            for c in (piece.cut_in, piece.cut_out)
            if c is not None and c.confidence is not None
        ]
        confidence = min(confidences) if confidences else None
        has_video, has_audio = media_tracks(evidence[piece.asset_id])
        base = f"clip:{i:03d}"
        links = {TrackKind.VIDEO: f"{base}:a", TrackKind.AUDIO: f"{base}:v"}
        for track, present, suffix in (
            (TrackKind.VIDEO, has_video, "v"),
            (TrackKind.AUDIO, has_audio, "a"),
        ):
            if not present:
                continue
            sound = track is TrackKind.AUDIO
            length = piece.duration if sound else piece.duration - out
            placements.append(
                Placement(
                    placement_id=f"{base}:{suffix}",
                    track=track,
                    layer=0,
                    role=piece.role,
                    source=rng if sound else picture_rng,
                    timeline_start=to_rational(cursor),
                    timeline_duration=to_rational(length),
                    start_frame=first_frame,
                    duration_frames=(
                        max(1, frame_round(cursor + piece.duration, rate) - first_frame)
                        if sound
                        else frames
                    ),
                    section_id=section,
                    beat_id=beat,
                    decision_ids=decision_ids,
                    audio=AudioBehavior.SOURCE_SYNC,
                    fade_in=fade if track is TrackKind.AUDIO and piece.cut_in is not None else zero,
                    fade_out=(
                        to_rational(max(exact(profile.audio_fade), out))
                        if track is TrackKind.AUDIO and out
                        else fade
                        if track is TrackKind.AUDIO and piece.cut_out is not None
                        else zero
                    ),
                    cut_in=piece.cut_in,
                    cut_out=piece.cut_out,
                    linked=links[track] if has_video and has_audio else None,
                    confidence=confidence,
                )
            )
        cursor += piece.duration
    return Timeline(tuple(placements), cursor, tuple(starts))


def media_tracks(evidence: AssetEvidence) -> tuple[bool, bool]:
    """Which tracks a recording contributes. An unknown stream is taken from the analyses that
    exist for it; speech implies sound. A recording nobody inspected at all is placed as a
    picture, never as nothing."""
    source = evidence.source
    has_video = source.has_video if source.has_video is not None else evidence.video is not None
    has_audio = (
        source.has_audio
        if source.has_audio is not None
        else (evidence.audio is not None or evidence.content is not None)
    )
    if not has_video and not has_audio and source.has_video is None and source.has_audio is None:
        # a recording the edit places but nobody inspected (a channel intro, an outro): it has a
        # picture; leaving both tracks out would put a hole in the timeline the clip's length wide
        has_video = True
    return bool(has_video), bool(has_audio)


def source_range(evidence: AssetEvidence, piece: Piece) -> SourceRange:
    return make_range(
        evidence.source, piece.start, piece.end, piece.start_precision, piece.end_precision
    )
