"""The Opportunity Engine PUBLIC API for other modules (import this file only).

``OpportunityPlanner.plan`` is pure and fast: it needs the spoken truth of the edit timeline
(``spoken_truth`` contracts), the catalog and the brief's data, and what material exists. It
returns every candidate, what was chosen (with word anchors, timing and rationale), what was
rejected and why, the number ledger, the gaps (pickups, capabilities, components to build) and the
coverage of the draft timeline.
"""

from typing import Protocol

from media_house.modules.opportunity_engine.application.advisor import (
    OpportunityAdvisorSlot,
    OpportunityScoringAdvisor,
)
from media_house.modules.opportunity_engine.application.from_words import (
    PlanningData,
    SuggestCommand,
    SuggestFromWords,
    SuggestResult,
    TimedWord,
    compose_scenes,
)
from media_house.modules.opportunity_engine.application.plan import (
    Inventory,
    PlanOpportunitiesCommand,
    PlanOpportunitiesUseCase,
    speech_from_truth,
)
from media_house.modules.opportunity_engine.application.speech_brief import (
    join_split_numbers,
    speech_brief,
)
from media_house.modules.opportunity_engine.application.suggestions import (
    EditSuggestion,
    FootageSuggestion,
    GraphicSuggestion,
    Suggestions,
    suggest,
)
from media_house.modules.opportunity_engine.domain.compliance import ComplianceRules
from media_house.modules.opportunity_engine.domain.evaluate import EvalReport, GoldItem, evaluate
from media_house.modules.opportunity_engine.domain.integrity import (
    IntegrityIssue,
    RenderedText,
    check_numbers,
)
from media_house.modules.opportunity_engine.domain.model import (
    AssetInventory,
    Catalog,
    Chosen,
    Gap,
    OpportunityPlan,
    Profile,
    Reaction,
    Rejected,
)
from media_house.modules.opportunity_engine.domain.scenes import SceneCue
from media_house.modules.opportunity_engine.domain.stills import StillIn


class OpportunityPlanner(Protocol):
    def plan(self, cmd: PlanOpportunitiesCommand) -> OpportunityPlan: ...


class OpportunitySuggester(Protocol):
    """Words of an edit timeline (+ script) -> what to show where (the pipeline's entry point)."""

    def suggest(self, cmd: SuggestCommand) -> SuggestResult: ...


__all__ = [
    "AssetInventory",
    "Catalog",
    "Chosen",
    "ComplianceRules",
    "EditSuggestion",
    "EvalReport",
    "FootageSuggestion",
    "Gap",
    "GoldItem",
    "GraphicSuggestion",
    "IntegrityIssue",
    "Inventory",
    "OpportunityAdvisorSlot",
    "OpportunityPlan",
    "OpportunityPlanner",
    "OpportunityScoringAdvisor",
    "OpportunitySuggester",
    "PlanOpportunitiesCommand",
    "PlanOpportunitiesUseCase",
    "PlanningData",
    "Profile",
    "Reaction",
    "Rejected",
    "RenderedText",
    "SceneCue",
    "StillIn",
    "SuggestCommand",
    "SuggestFromWords",
    "SuggestResult",
    "Suggestions",
    "TimedWord",
    "check_numbers",
    "compose_scenes",
    "evaluate",
    "join_split_numbers",
    "speech_brief",
    "speech_from_truth",
    "suggest",
]
