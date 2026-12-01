"""The Editing Intelligence PUBLIC API for other modules.

Other modules may import this file (and only this file) from ``editing_intelligence``.

``EditPlanner.execute`` turns a validated story plan and the stored analyses of its recordings
(content, audio, video, alignment, inspection) into an ``EditPlan``: what to keep, cut, shorten,
reorder and cover, as exact source ranges placed on a backend-neutral timeline. It is blocking
(with ``Acquire.REQUEST`` it may ask the story planner to plan): run it as a job. It never edits
media, never builds a timeline for a tool and never names one: a later stage compiles the plan.

    result = planner.execute(PlanEditCommand((asset_id,), EditConfig(profile="talking_head")), ctx)
    if isinstance(result, Ok):
        plan = result.value.plan
        for clip in plan.track(TrackKind.VIDEO):            # the timeline, main layer
            clip.source, clip.timeline_start, clip.timeline_duration
        for decision in plan.decisions_for(Action.CUT):      # what was removed, and why
            decision.rationale, decision.signals, decision.executability
        plan.issues, plan.checks        # what to look at, what was not checkable

Stored plans are read without recomputation through ``EditCatalog``; ``created`` is ``False`` when
the identical plan already existed. A person's decisions go in ``PlanEditCommand.overrides`` and are
carried through every later replan.

A removal that is not safe to run unreviewed (``Executability.NEEDS_REVIEW``) is a PROPOSAL: a
``Trim`` with ``applied=False``, or a sentence kept with ``Decision.proposal == Action.CUT``. The
timeline plays its material until a person's verdict approves it (``EditReviewer``, keyed by
``Trim.key`` / ``Decision.review_key``) or the run policy accepts every proposal
(``EditConfig.accept_review_trims``).
"""

from typing import Protocol

from media_house.modules.editing_intelligence.application.plan_edit import (
    Acquire,
    Advisors,
    ContinuityAdvisor,
    CoverageAdvisor,
    EditResult,
    PlanEditCommand,
    PlanEditError,
)
from media_house.modules.editing_intelligence.application.review_edit import ReviewEditCommand
from media_house.modules.editing_intelligence.application.review_queue import (
    CONTEXT_SECONDS,
    ReviewItem,
    ReviewQueue,
    VerdictRecord,
    WordSpan,
)
from media_house.modules.editing_intelligence.application.speech_analysis import SpeechAdvisor
from media_house.modules.editing_intelligence.domain.errors import (
    EditingIntelligenceError,
    InvalidEditConfig,
    InvalidEditDocument,
    InvalidEditPlan,
    InvalidStoryInput,
    MissingStoryPlan,
    NothingToEdit,
)
from media_house.modules.editing_intelligence.domain.facts import ShotChoice
from media_house.modules.editing_intelligence.domain.hooks import (
    ContinuityVerdict,
    CoverageQuery,
    CutQuery,
)
from media_house.modules.editing_intelligence.domain.model import (
    AudioBridge,
    Check,
    Confidence,
    Constraint,
    CoverageRequest,
    CoverCandidate,
    CutAlternative,
    CutPoint,
    Decision,
    EditDuration,
    EditPlan,
    EffectRequest,
    EvidenceRef,
    InputRecord,
    Issue,
    ManualOverride,
    PacingNote,
    PauseAssessment,
    Placement,
    Provenance,
    ReviewApproval,
    ShortPart,
    Signal,
    SourceRange,
    SourceRecord,
    StageReport,
    StoryRef,
    StructuralProposal,
    TargetRecord,
    Timebase,
    Trim,
)
from media_house.modules.editing_intelligence.domain.profile import (
    DEFAULT_PROFILE,
    PROFILES,
    ConformCut,
    CoverWish,
    EditConfig,
    EditingProfile,
    TargetDuration,
)
from media_house.modules.editing_intelligence.domain.semantic import (
    SpeechClassification,
    SpeechEdit,
    SpeechQuery,
)
from media_house.modules.editing_intelligence.domain.serialization import (
    plan_from_json,
    plan_to_json,
)
from media_house.modules.editing_intelligence.domain.values import (
    DOCUMENT_TYPE,
    EDITOR_VERSION,
    SCHEMA_VERSION,
    VOCABULARY_VERSION,
    Action,
    AudioBehavior,
    BridgeKind,
    CheckState,
    ConstraintKind,
    ConstraintState,
    DurationMode,
    EffectIntent,
    EffectKind,
    EvidenceKind,
    ExcerptMode,
    Executability,
    InputHow,
    IssueKind,
    Origin,
    PlacementRole,
    PlanState,
    Precision,
    ReviewVerdict,
    Severity,
    SignalBasis,
    SignalName,
    StageState,
    StructuralKind,
    TrackKind,
    TrimKind,
)
from media_house.modules.media_library.application.contracts import MediaAssetDto, MediaError
from media_house.shared.concurrency import JobContext
from media_house.shared.errors import Result


class EditPlanner(Protocol):
    """Plan the edit of a story's recordings."""

    def execute(
        self, command: PlanEditCommand, ctx: JobContext
    ) -> Result[EditResult, PlanEditError]: ...


class EditReviewer(Protocol):
    """Record a person's verdict on one proposed removal (approve, reject, adjust, restore).

    Replans with the verdict and returns the new plan version; the old plan stays as it was."""

    def execute(
        self, command: ReviewEditCommand, ctx: JobContext
    ) -> Result[EditResult, PlanEditError]: ...


class EditReviewQueue(Protocol):
    """Every removal of the newest plan of a recording a person can give a verdict on (pending
    first), the verdicts of every plan version and the command that replans it. Nothing is
    computed; ``Ok(None)`` when the recording has no plan."""

    def execute(
        self, asset_id: str, *, profile: str | None = None
    ) -> Result[ReviewQueue | None, MediaError | InvalidEditDocument]: ...


class EditCatalog(Protocol):
    """Read stored plans. Nothing is computed."""

    def latest(
        self,
        asset_id: str,
        *,
        profile: str | None = None,
    ) -> Result[tuple[EditPlan, MediaAssetDto] | None, MediaError]: ...

    def history(self, asset_id: str) -> list[MediaAssetDto]:
        """Every stored plan of the asset, newest first (earlier plans are never changed)."""
        ...

    def load(self, plan_asset_id: str) -> Result[EditPlan, MediaError | InvalidEditDocument]: ...


__all__ = [
    "CONTEXT_SECONDS",
    "DEFAULT_PROFILE",
    "DOCUMENT_TYPE",
    "EDITOR_VERSION",
    "PROFILES",
    "SCHEMA_VERSION",
    "VOCABULARY_VERSION",
    "Acquire",
    "Action",
    "Advisors",
    "AudioBehavior",
    "AudioBridge",
    "BridgeKind",
    "Check",
    "CheckState",
    "Confidence",
    "ConformCut",
    "Constraint",
    "ConstraintKind",
    "ConstraintState",
    "ContinuityAdvisor",
    "ContinuityVerdict",
    "CoverCandidate",
    "CoverWish",
    "CoverageAdvisor",
    "CoverageQuery",
    "CoverageRequest",
    "CutAlternative",
    "CutPoint",
    "CutQuery",
    "Decision",
    "DurationMode",
    "EditCatalog",
    "EditConfig",
    "EditDuration",
    "EditPlan",
    "EditPlanner",
    "EditResult",
    "EditReviewQueue",
    "EditReviewer",
    "EditingIntelligenceError",
    "EditingProfile",
    "EffectIntent",
    "EffectKind",
    "EffectRequest",
    "EvidenceKind",
    "EvidenceRef",
    "ExcerptMode",
    "Executability",
    "InputHow",
    "InputRecord",
    "InvalidEditConfig",
    "InvalidEditDocument",
    "InvalidEditPlan",
    "InvalidStoryInput",
    "Issue",
    "IssueKind",
    "ManualOverride",
    "MissingStoryPlan",
    "NothingToEdit",
    "Origin",
    "PacingNote",
    "PauseAssessment",
    "Placement",
    "PlacementRole",
    "PlanEditCommand",
    "PlanEditError",
    "PlanState",
    "Precision",
    "Provenance",
    "ReviewApproval",
    "ReviewEditCommand",
    "ReviewItem",
    "ReviewQueue",
    "ReviewVerdict",
    "Severity",
    "ShortPart",
    "ShotChoice",
    "Signal",
    "SignalBasis",
    "SignalName",
    "SourceRange",
    "SourceRecord",
    "SpeechAdvisor",
    "SpeechClassification",
    "SpeechEdit",
    "SpeechQuery",
    "StageReport",
    "StageState",
    "StoryRef",
    "StructuralKind",
    "StructuralProposal",
    "TargetDuration",
    "TargetRecord",
    "Timebase",
    "TrackKind",
    "Trim",
    "TrimKind",
    "VerdictRecord",
    "WordSpan",
    "plan_from_json",
    "plan_to_json",
]
