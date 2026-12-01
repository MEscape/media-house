"""The review queue (backlog A09): every removal a person can give a verdict on, pending first,
with its context words, the verdicts of every plan version and the command that replans it."""

from dataclasses import replace
from pathlib import Path
from typing import Any

from media_house.modules.editing_intelligence.application.plan_edit import (
    UNKNOWN_REQUEST,
    PlanEditCommand,
)
from media_house.modules.editing_intelligence.application.results import EditResults
from media_house.modules.editing_intelligence.application.review_edit import (
    ReviewEdit,
    ReviewEditCommand,
)
from media_house.modules.editing_intelligence.application.review_queue import (
    CONTEXT_SECONDS,
    ListReviewItems,
    ReviewQueue,
)
from media_house.modules.editing_intelligence.domain.model import EditPlan
from media_house.modules.editing_intelligence.domain.profile import (
    CoverWish,
    EditConfig,
    TargetDuration,
)
from media_house.modules.editing_intelligence.domain.values import (
    DurationMode,
    PlacementRole,
    ReviewVerdict,
    TrackKind,
)
from media_house.shared.errors import Err, Ok
from tests.support.asset_dto import make_asset
from tests.unit.editing_intelligence.test_plan_edit import CTX, Catalog, Rig, duck
from tests.unit.editing_intelligence.test_review import only_trim, plan_of, unconfirmed, verdict

TALKING_HEAD = EditConfig(profile="talking_head")


class Plans:
    """One stored plan per id, the first being the newest."""

    def __init__(self, *plans: EditPlan) -> None:
        self.plans = {f"plan-{p.plan_version}": p for p in plans}

    def latest(self, asset_id: str, *, profile: str | None = None) -> Any:
        if not self.plans:
            return Ok(None)
        plan_id, plan = next(iter(self.plans.items()))
        return Ok((plan, make_asset(plan_id, metadata={"assets": asset_id})))

    def history(self, asset_id: str) -> list[Any]:
        return [make_asset(plan_id) for plan_id in self.plans]

    def load(self, plan_asset_id: str) -> Any:
        return Ok(self.plans[plan_asset_id])


def queue_of(*plans: EditPlan, timelines: Catalog | None = None) -> ReviewQueue:
    result = ListReviewItems(duck(Plans(*plans)), duck(timelines or Catalog())).execute("a1")
    assert isinstance(result, Ok) and result.value is not None
    return result.value


def test_no_plan_means_no_queue() -> None:
    assert ListReviewItems(duck(Plans()), duck(Catalog())).execute("a1") == Ok(None)


def test_a_proposal_waits_for_a_person_and_says_why_and_how_far_it_can_be_trusted() -> None:
    plan = plan_of(unconfirmed())
    trim = only_trim(plan)

    (item,) = queue_of(plan).items

    assert item.key == trim.key and item.kind == "pause" and item.pending and not item.applied
    assert (item.start, item.end) == (trim.range.start.value, trim.range.end.value)
    assert item.reason == trim.reason and "needs_review" in item.provenance
    assert item.verdict is None and item.stale == "" and item.review == ""
    assert not item.words_known and item.words == ()  # no word timing: graceful
    assert queue_of(plan).command.config.profile == plan.profile


def test_a_decided_removal_follows_the_pending_ones_and_a_stale_verdict_is_flagged() -> None:
    rec = unconfirmed()
    key = only_trim(plan_of(rec)).key
    rejected = plan_of(rec, approvals=(verdict(key, ReviewVerdict.REJECT),))
    stale = plan_of(
        rec,
        approvals=(
            verdict(key, ReviewVerdict.APPROVE, inputs="older"),
            verdict("a1:1/1-2/1:pause", ReviewVerdict.APPROVE),
        ),
    )

    (decided,) = queue_of(rejected).items
    stale_queue = queue_of(stale)

    assert not decided.pending and decided.verdict is ReviewVerdict.REJECT
    assert decided.review == "rejected by a person"
    (flagged,) = stale_queue.items
    assert flagged.pending and flagged.verdict is None and "evidence changed" in flagged.stale
    assert [k for k, _ in stale_queue.orphaned] == ["a1:1/1-2/1:pause"]


def test_history_lists_the_verdicts_of_every_plan_version_newest_first() -> None:
    rec = unconfirmed()
    key = only_trim(plan_of(rec)).key
    v1 = plan_of(rec)
    v2 = replace(
        plan_of(rec, approvals=(verdict(key, ReviewVerdict.ADJUST, span=(5.0, 6.0)),)),
        plan_version=2,
    )

    history = queue_of(v2, v1).history

    (record,) = history
    assert record.plan_version == 2 and record.verdict is ReviewVerdict.ADJUST
    assert (record.start, record.end) == (5.0, 6.0)


def test_the_queue_replans_the_same_plan_and_a_verdict_and_its_restore_are_reversible(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path)
    first = rig.plan(config=TALKING_HEAD)
    queue = ListReviewItems(EditResults(duck(rig.library)), duck(rig.audio))

    before = queue.execute("a1")
    assert isinstance(before, Ok) and before.value is not None
    item = before.value.items[0]
    replanned = rig.edit.execute(before.value.command, CTX)
    assert isinstance(replanned, Ok) and not replanned.value.created  # the same plan
    assert item.words_known and item.words
    assert all(
        w.end > item.start - CONTEXT_SECONDS and w.start < item.end + CONTEXT_SECONDS
        for w in item.words
    )

    reviewer = ReviewEdit(rig.edit)
    command = ReviewEditCommand(before.value.command, item.key, ReviewVerdict.REJECT)
    assert isinstance(reviewer.execute(command, CTX), Ok)
    after = queue.execute("a1")
    assert isinstance(reviewer.execute(replace(command, verdict=None), CTX), Ok)
    restored = queue.execute("a1")
    carried = rig.plan(config=TALKING_HEAD)  # the next run carries the restore, not the verdict

    assert carried.plan.approvals == ()
    assert isinstance(after, Ok) and after.value is not None
    assert after.value.plan_version == first.plan.plan_version + 1
    decided = next(i for i in after.value.items if i.key == item.key)
    assert decided.verdict is ReviewVerdict.REJECT and not decided.applied
    assert isinstance(restored, Ok) and restored.value is not None
    back = next(i for i in restored.value.items if i.key == item.key)
    assert back.verdict is None and back.applied == item.applied
    assert [(r.plan_version, r.verdict) for r in restored.value.history] == [
        (after.value.plan_version, ReviewVerdict.REJECT)
    ]


def test_an_unreadable_plan_is_an_error() -> None:
    class Broken(Plans):
        def latest(self, asset_id: str, *, profile: str | None = None) -> Any:
            return Err("unreadable")

    assert isinstance(ListReviewItems(duck(Broken()), duck(Catalog())).execute("a1"), Err)


def test_a_verdict_given_again_after_a_restore_becomes_the_newest_plan(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    first = rig.plan(config=TALKING_HEAD)
    key = next(t for d in first.plan.decisions for t in d.trims).key
    reviewer = ReviewEdit(rig.edit)
    reject = ReviewEditCommand(
        PlanEditCommand(("a1",), config=TALKING_HEAD), key, ReviewVerdict.REJECT
    )

    versions = [
        result.value.plan.plan_version
        for command in (reject, replace(reject, verdict=None), reject)
        if isinstance(result := reviewer.execute(command, CTX), Ok)
    ]
    carried = rig.plan(config=TALKING_HEAD)

    assert versions == [2, 3, 4]  # every verdict is a new version, even one seen before
    assert [a.verdict for a in carried.plan.approvals] == [ReviewVerdict.REJECT]


RUN = EditConfig(
    profile="talking_head",
    target=TargetDuration(high=30.0, mode=DurationMode.SOFT),
    excerpt=(12.0, 20.0),
    accept_review_trims=True,
    cover_wishes=(
        CoverWish(
            footage_asset_id="a1", over_asset_id="a1", over_start=0.5, over_end=2.0, note="wish"
        ),
    ),
)


def played(plan: EditPlan) -> list[tuple[float, float]]:
    """The recording's moments the main sound plays, merged."""
    spans = sorted(
        (p.source.start.value, p.source.end.value)
        for p in plan.track(TrackKind.AUDIO)
        if p.role is PlacementRole.MAIN
    )
    out: list[tuple[float, float]] = []
    for start, end in spans:
        if out and start <= out[-1][1] + 1e-9:
            out[-1] = (out[-1][0], max(out[-1][1], end))
        else:
            out.append((start, end))
    return out


def test_a_verdict_replans_with_the_runs_own_settings_and_changes_only_that_removal(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path)
    first = rig.plan(config=RUN, reframing_target="9:16", use_continuity=False).plan
    queue = ListReviewItems(EditResults(duck(rig.library)), duck(rig.audio))
    listed = queue.execute("a1")
    assert isinstance(listed, Ok) and listed.value is not None
    assert listed.value.inexact == ""
    command = listed.value.command
    assert command.config == RUN and command.reframing_target == "9:16"
    assert not command.use_continuity
    trim = next(t for d in first.decisions for t in d.trims)
    assert trim.applied  # the run policy accepted it

    rejected = ReviewEdit(rig.edit).execute(
        ReviewEditCommand(command, trim.key, ReviewVerdict.REJECT), CTX
    )

    assert isinstance(rejected, Ok)
    second = rejected.value.plan
    assert second.plan_version == first.plan_version + 1 and second.request == first.request
    # every other decision and removal is as it was; the rejected trim plays again (its sentence
    # is kept whole instead of shortened)
    owner = next(d.decision_id for d in first.decisions if trim in d.trims)
    assert [
        (d.decision_id, d.action, d.subject) for d in second.decisions if d.decision_id != owner
    ] == [(d.decision_id, d.action, d.subject) for d in first.decisions if d.decision_id != owner]
    trims = {t.key: t for d in second.decisions for t in d.trims}
    assert not trims[trim.key].applied and trims[trim.key].review == "rejected by a person"
    assert [t for d in first.decisions for t in d.trims if t.key != trim.key] == [
        t for d in second.decisions for t in d.trims if t.key != trim.key
    ]
    gap = (trim.range.start.value, trim.range.end.value)
    before, after = played(first), played(second)
    assert gap not in before and len(after) == len(before) - 1
    assert sum(e - s for s, e in after) == sum(e - s for s, e in before) + (gap[1] - gap[0])
    assert [p for p in second.placements if p.track is not TrackKind.AUDIO] != [] and [
        (p.track, p.role, p.source) for p in second.placements if p.role is PlacementRole.COVER
    ] == [(p.track, p.role, p.source) for p in first.placements if p.role is PlacementRole.COVER]


def test_a_plan_stored_without_its_request_replans_what_it_states_and_says_so() -> None:
    plan = replace(plan_of(unconfirmed()), request=None)

    queue = queue_of(plan)

    assert queue.inexact == UNKNOWN_REQUEST
    assert queue.command.config == EditConfig(profile=plan.profile)
    assert queue.command.story_format == plan.story.target_format
