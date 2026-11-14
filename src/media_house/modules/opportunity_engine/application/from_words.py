"""Use case: edit-timeline words (and the script) -> graphic, footage and edit suggestions.

This is what a pipeline calls. It builds the spoken truth, plans the opportunities of the whole
timeline and maps the chosen items to orders. The catalog, profile, rules and inventory are data
the module is built with (``PlanningData``).
"""

from collections.abc import Sequence
from dataclasses import dataclass

from media_house.modules.opportunity_engine.application.plan import (
    Inventory,
    PlanOpportunitiesCommand,
    PlanOpportunitiesUseCase,
    speech_from_truth,
)
from media_house.modules.opportunity_engine.application.suggestions import Suggestions, suggest
from media_house.modules.opportunity_engine.domain.compliance import ComplianceRules
from media_house.modules.opportunity_engine.domain.model import (
    AssetInventory,
    Catalog,
    OpportunityPlan,
    Profile,
)
from media_house.modules.spoken_truth.application.contracts import (
    BuildSpokenTruthCommand,
    SpokenTruthBuilder,
    WordIn,
)


@dataclass(frozen=True, slots=True)
class TimedWord:
    text: str
    start: float
    end: float


@dataclass(frozen=True, slots=True)
class PlanningData:
    catalog: Catalog
    profile: Profile
    rules: ComplianceRules
    inventory: AssetInventory


@dataclass(frozen=True, slots=True)
class SuggestCommand:
    """The words in timeline time, the owner's whole script (facts table and scenes), the brief."""

    source_id: str
    words: Sequence[TimedWord]
    script_text: str | None = None
    sponsored: bool = True
    fps: float = 25.0


@dataclass(frozen=True, slots=True)
class SuggestResult:
    plan: OpportunityPlan
    suggestions: Suggestions


class SuggestFromWords:
    def __init__(self, builder: SpokenTruthBuilder, data: PlanningData) -> None:
        self._builder = builder
        self._data = data

    def suggest(self, cmd: SuggestCommand) -> SuggestResult:
        truth = self._builder.build(
            BuildSpokenTruthCommand(
                cmd.source_id,
                tuple(WordIn(w.text, w.start, w.end) for w in cmd.words),
                script_text=cmd.script_text,
            )
        )
        plan = PlanOpportunitiesUseCase().plan(
            PlanOpportunitiesCommand(
                truth=truth,
                catalog=self._data.catalog,
                profile=self._data.profile,
                rules=self._data.rules,
                inventory=Inventory(self._data.inventory),
                script_text=cmd.script_text,
                fps=cmd.fps,
                sponsored=cmd.sponsored,
            )
        )
        return SuggestResult(plan, suggest(plan, speech_from_truth(truth)))
