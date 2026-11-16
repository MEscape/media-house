"""Query: every removal of the newest edit plan a person can give a verdict on, with what a
reviewer needs to judge it (backlog A09).

Nothing is computed or stored: the plan, its earlier versions and the recording's word timing are
read from their catalogs. Each item names the removal by the key ``EditReviewer`` takes, says
whether it still waits for a person (pending items come first), why it was proposed, how far its
boundaries can be trusted and whether the picture moves with it. The words around it are reported
so an adjusted boundary can be checked against them. ``command`` replans the plan under review; it
is what ``ReviewEditCommand.plan`` needs.
"""

from dataclasses import dataclass
from typing import Protocol

from media_house.modules.audio_intelligence.application.contracts import (
    AudioIntelligenceTimeline,
)
from media_house.modules.editing_intelligence.application.plan_edit import PlanEditCommand
from media_house.modules.editing_intelligence.domain.errors import InvalidEditDocument
from media_house.modules.editing_intelligence.domain.model import (
    Decision,
    EditPlan,
    EvidenceRef,
    SourceRange,
    Trim,
)
from media_house.modules.editing_intelligence.domain.profile import EditConfig
from media_house.modules.editing_intelligence.domain.values import (
    Action,
    Executability,
    IssueKind,
    ReviewVerdict,
    SignalName,
)
from media_house.modules.media_library.application.contracts import MediaAssetDto, MediaError
from media_house.shared.errors import Err, Ok, Result

#: Seconds of the recording around a removal whose words are reported (the review's context).
CONTEXT_SECONDS = 3.0
SENTENCE = "sentence"


class _Plans(Protocol):
    def latest(
        self, asset_id: str, *, profile: str | None = None
    ) -> Result[tuple[EditPlan, MediaAssetDto] | None, MediaError]: ...

    def history(self, asset_id: str) -> list[MediaAssetDto]: ...

    def load(self, plan_asset_id: str) -> Result[EditPlan, MediaError | InvalidEditDocument]: ...


class _Timelines(Protocol):
    def latest(
        self, asset_id: str
    ) -> Result[tuple[AudioIntelligenceTimeline, MediaAssetDto] | None, MediaError]: ...


@dataclass(frozen=True, slots=True)
class WordSpan:
    start: float
    end: float


@dataclass(frozen=True, slots=True)
class ReviewItem:
    """One removal: a trim inside kept speech, or a whole-sentence cut."""

    #: ``Trim.key`` / ``Decision.review_key``: what ``ReviewEditCommand.key`` takes.
    key: str
    #: ``pause``, ``filler`` or ``sentence``.
    kind: str
    asset_id: str
    #: The range that runs (or would run) on the recording, in seconds.
    start: float
    end: float
    #: The range first proposed, when a person adjusted the boundaries.
    proposed: tuple[float, float] | None
    reason: str
    #: A trim's cut-point confidence, a sentence cut's cut signal; ``None`` = no evidence.
    confidence: float | None
    #: Where the boundaries and the proposal come from (precision, executability, evidence).
    provenance: str
    #: Waits for a person: the timeline still plays the material.
    pending: bool
    #: The removal runs in this plan.
    applied: bool
    #: Who settled it (a person, the run policy); empty for a pending or automatic removal.
    review: str
    #: The person's verdict this plan honoured; ``None``: none (or a stale one, see ``stale``).
    verdict: ReviewVerdict | None
    #: Why a person's verdict on it is ignored (the evidence changed); empty: it is not.
    stale: str
    #: The recording has a picture that is cut with the sound; ``None``: not known.
    moves_video: bool | None
    decision_id: str
    #: The recording's length, when inspection measured it.
    source_duration: float | None
    #: Words of the recording overlapping the removal and ``CONTEXT_SECONDS`` around it.
    words: tuple[WordSpan, ...]
    #: Word timing was available; without it no boundary can be checked against words.
    words_known: bool

    @property
    def seconds(self) -> float:
        return self.end - self.start


@dataclass(frozen=True, slots=True)
class VerdictRecord:
    """A person's verdict as one plan version carried it."""

    plan_version: int
    plan_asset_id: str
    key: str
    verdict: ReviewVerdict
    start: float | None
    end: float | None
    note: str
    #: Why that plan ignored it; empty: it was honoured.
    stale: str


@dataclass(frozen=True, slots=True)
class ReviewQueue:
    plan_asset_id: str
    plan_version: int
    profile: str
    #: Pending removals first, then the decided ones, each in recording order.
    items: tuple[ReviewItem, ...]
    #: The verdicts of every stored plan version, newest version first.
    history: tuple[VerdictRecord, ...]
    #: Verdicts of this plan that match no removal any more: (key, why).
    orphaned: tuple[tuple[str, str], ...]
    #: Replans the plan under review (``ReviewEditCommand.plan``).
    command: PlanEditCommand


class ListReviewItems:
    def __init__(self, plans: _Plans, timelines: _Timelines) -> None:
        self._plans = plans
        self._timelines = timelines

    def execute(
        self, asset_id: str, *, profile: str | None = None
    ) -> Result[ReviewQueue | None, MediaError | InvalidEditDocument]:
        """The review queue of the newest plan of the recording, or ``Ok(None)`` without one."""
        latest = self._plans.latest(asset_id, profile=profile)
        if isinstance(latest, Err) or latest.value is None:
            return latest if isinstance(latest, Err) else Ok(None)
        plan, stored = latest.value
        history = self._history(asset_id, plan, stored)
        if isinstance(history, Err):
            return history
        words = {s.asset_id: self._words(s.asset_id) for s in plan.sources}
        stale = _stale(plan)
        items = sorted(
            _items(plan, words, stale),
            key=lambda i: (not i.pending, i.asset_id, i.start, i.key),
        )
        known = {i.key for i in items}
        assets = stored.metadata.get("assets", "")
        return Ok(
            ReviewQueue(
                plan_asset_id=stored.id,
                plan_version=plan.plan_version,
                profile=plan.profile,
                items=tuple(items),
                history=history.value,
                orphaned=tuple((k, why) for k, why in sorted(stale.items()) if k not in known),
                # shortcut: replans with the plan's recordings, story format and profile only; a
                # run's own target, excerpt or cover wishes are not stored on the plan, so a plan
                # made with them replans without them. Upgrade when the plan stores its EditConfig.
                command=PlanEditCommand(
                    tuple(a for a in str(assets).split(",") if a) or (asset_id,),
                    config=EditConfig(profile=plan.profile),
                    story_format=plan.story.target_format,
                    project_id=plan.project_id,
                ),
            )
        )

    def _history(
        self, asset_id: str, plan: EditPlan, stored: MediaAssetDto
    ) -> Result[tuple[VerdictRecord, ...], MediaError | InvalidEditDocument]:
        out: list[VerdictRecord] = []
        for asset in self._plans.history(asset_id):
            if asset.metadata.get("profile") not in (None, plan.profile):
                continue
            loaded: Result[EditPlan, MediaError | InvalidEditDocument] = (
                Ok(plan) if asset.id == stored.id else self._plans.load(asset.id)
            )
            if isinstance(loaded, Err):
                if isinstance(loaded.error, InvalidEditDocument):
                    continue  # an unreadable old version hides only its own verdicts
                return loaded
            version, stale = loaded.value, _stale(loaded.value)
            out.extend(
                VerdictRecord(
                    plan_version=version.plan_version,
                    plan_asset_id=asset.id,
                    key=a.key,
                    verdict=a.verdict,
                    start=None if a.start is None else a.start.value,
                    end=None if a.end is None else a.end.value,
                    note=a.note,
                    stale=stale.get(a.key, ""),
                )
                for a in version.approvals
            )
        return Ok(tuple(sorted(out, key=lambda r: (-r.plan_version, r.key))))

    def _words(self, asset_id: str) -> tuple[WordSpan, ...] | None:
        found = self._timelines.latest(asset_id)
        if isinstance(found, Err) or found.value is None:
            return None  # graceful: the review still works, boundaries are not word-checked
        return tuple(WordSpan(w.start, w.end) for w in found.value[0].transcript.words)


def _stale(plan: EditPlan) -> dict[str, str]:
    """The verdicts this plan ignored, by key (reported as issues by the planner)."""
    keys = {a.key for a in plan.approvals}
    return {
        i.subject: i.detail
        for i in plan.issues
        if i.kind is IssueKind.MANUAL_OVERRIDE_RISK and i.subject in keys
    }


def _items(
    plan: EditPlan,
    words: dict[str, tuple[WordSpan, ...] | None],
    stale: dict[str, str],
) -> list[ReviewItem]:
    verdicts = {a.key: a.verdict for a in plan.approvals if a.key not in stale}
    sources = {s.asset_id: s for s in plan.sources}

    def item(
        d: Decision,
        key: str,
        kind: str,
        rng: SourceRange,
        *,
        proposed: SourceRange | None,
        reason: str,
        confidence: float | None,
        executability: Executability,
        evidence: tuple[EvidenceRef, ...],
        pending: bool,
        applied: bool,
        review: str,
    ) -> ReviewItem:
        source = sources.get(rng.asset_id)
        spans = words.get(rng.asset_id)
        low, high = rng.start.value - CONTEXT_SECONDS, rng.end.value + CONTEXT_SECONDS
        kinds = ", ".join(sorted({e.kind.value for e in evidence})) or "none"
        return ReviewItem(
            key=key,
            kind=kind,
            asset_id=rng.asset_id,
            start=rng.start.value,
            end=rng.end.value,
            proposed=None if proposed is None else (proposed.start.value, proposed.end.value),
            reason=reason,
            confidence=confidence,
            provenance=f"boundaries {rng.start_precision.value} / {rng.end_precision.value}; "
            f"{executability.value}; evidence: {kinds}",
            pending=pending,
            applied=applied,
            review=review,
            verdict=verdicts.get(key),
            stale=stale.get(key, ""),
            moves_video=None if source is None else source.has_video,
            decision_id=d.decision_id,
            source_duration=None if source is None else source.duration,
            words=tuple(w for w in spans or () if w.end > low and w.start < high),
            words_known=spans is not None,
        )

    def trim(d: Decision, t: Trim) -> ReviewItem:
        signal = d.signal(SignalName.CUT_POINT_CONFIDENCE)
        return item(
            d,
            t.key,
            t.kind.value,
            t.range,
            proposed=t.proposed,
            reason=t.reason,
            confidence=None if signal is None else signal.value,
            executability=t.executability,
            evidence=t.evidence,
            pending=not t.applied and not t.review,
            applied=t.applied,
            review=t.review,
        )

    def cut(d: Decision, key: str, rng: SourceRange) -> ReviewItem:
        signal = d.signal(SignalName.CUT)
        return item(
            d,
            key,
            SENTENCE,
            rng,
            proposed=None,
            reason="; ".join(d.rationale),
            confidence=None if signal is None else signal.value,
            executability=d.executability,
            evidence=d.evidence,
            pending=d.proposal is Action.CUT and not d.review,
            applied=d.action is Action.CUT,
            review=d.review,
        )

    out = [trim(d, t) for d in plan.decisions for t in d.trims]
    # The whole-sentence removals ``EditReviewer`` accepts a verdict on (see ``ReviewEdit``).
    out.extend(
        cut(d, d.review_key, d.subject)
        for d in plan.decisions
        if d.review_key is not None
        and d.subject is not None
        and (d.proposal is not None or d.review)
    )
    return out


__all__ = [
    "CONTEXT_SECONDS",
    "ListReviewItems",
    "ReviewItem",
    "ReviewQueue",
    "VerdictRecord",
    "WordSpan",
]
