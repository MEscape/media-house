"""Use case: a person's verdict on one proposed removal (a trim or a whole-sentence cut).

A removal that is not safe to run unreviewed stays a proposal: the timeline keeps playing its
material until a person approves it. The verdict (approve, reject, adjust the trim's boundaries,
or restore = forget the verdict) is stored where a person's overrides are stored: on the edit
plan. Recording one replans, which makes a new plan version that supersedes the old one (earlier
plans are never changed). A verdict names the removal by its ``review_key`` (recording, exact
source range, kind) and carries a fingerprint of that key and the evidence the plan read; when
the evidence changes, the replan ignores the verdict and reports it.
"""

from dataclasses import dataclass, replace
from typing import Protocol

from media_house.core.domain import Rational
from media_house.modules.editing_intelligence.application.plan_edit import (
    EditResult,
    PlanEditCommand,
    PlanEditError,
)
from media_house.modules.editing_intelligence.domain.model import (
    EditPlan,
    ReviewApproval,
    approval_fingerprint,
)
from media_house.modules.editing_intelligence.domain.values import ReviewVerdict
from media_house.shared.concurrency import JobContext
from media_house.shared.errors import Err, Result, ValidationError


class _Planner(Protocol):
    def execute(
        self, command: PlanEditCommand, ctx: JobContext
    ) -> Result[EditResult, PlanEditError]: ...


@dataclass(frozen=True, slots=True)
class ReviewEditCommand:
    #: The command that made the plan under review (same recordings, story and configuration).
    plan: PlanEditCommand
    #: ``Trim.key`` or ``Decision.review_key`` of a removal in that plan.
    key: str
    #: ``None`` restores the proposal: the person's verdict on it is forgotten.
    verdict: ReviewVerdict | None
    #: ``ADJUST`` only: the trim's new boundaries on the recording (exact seconds).
    start: Rational | None = None
    end: Rational | None = None
    note: str = ""


class ReviewEdit:
    def __init__(self, planner: _Planner) -> None:
        self._planner = planner

    def execute(
        self, command: ReviewEditCommand, ctx: JobContext
    ) -> Result[EditResult, PlanEditError]:
        current = self._planner.execute(command.plan, ctx)
        if isinstance(current, Err):
            return current
        plan = current.value.plan
        trims, cuts = _proposals(plan)
        recorded = {a.key for a in plan.approvals}
        problem = _problem(command, trims, cuts, recorded)
        if problem is not None:
            return Err(ValidationError(problem, field="key", user_message=problem))
        approvals = tuple(a for a in plan.approvals if a.key != command.key)
        if command.verdict is not None:
            approvals += (
                ReviewApproval(
                    key=command.key,
                    verdict=command.verdict,
                    fingerprint=approval_fingerprint(
                        command.key, plan.provenance.inputs_fingerprint
                    ),
                    start=command.start if command.verdict is ReviewVerdict.ADJUST else None,
                    end=command.end if command.verdict is ReviewVerdict.ADJUST else None,
                    note=command.note,
                ),
            )
        return self._planner.execute(
            replace(command.plan, approvals=approvals, carry_approvals=False, newest=True), ctx
        )


def _proposals(plan: EditPlan) -> tuple[set[str], set[str]]:
    """The keys a person can give a verdict on: every trim, and every whole-sentence cut that is
    proposed or was settled by a person's verdict."""
    trims = {t.key for d in plan.decisions for t in d.trims}
    cuts = {
        d.review_key
        for d in plan.decisions
        if d.review_key is not None and (d.proposal is not None or d.review)
    }
    return trims, cuts


def _problem(
    command: ReviewEditCommand, trims: set[str], cuts: set[str], recorded: set[str]
) -> str | None:
    if command.verdict is None:
        return None if command.key in recorded else "There is no verdict on this removal."
    if command.key not in trims | cuts:
        return "This removal is not part of the current edit plan."
    if command.verdict is ReviewVerdict.ADJUST:
        if command.key not in trims:
            return "Only a trim's boundaries can be adjusted; approve or reject a whole sentence."
        if command.start is None or command.end is None or command.end.value <= command.start.value:
            return "An adjusted trim needs a start before its end."
    return None


__all__ = ["ReviewEdit", "ReviewEditCommand"]
