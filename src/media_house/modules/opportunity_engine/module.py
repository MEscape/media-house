"""Module registration. The planner is pure; the suggester is built with the brief's data files
(catalog, fit, profile, compliance, inventory), read once when it is first asked for."""

from dataclasses import replace

from media_house.core.modules import Container
from media_house.modules.opportunity_engine.application.advisor import OpportunityAdvisorSlot
from media_house.modules.opportunity_engine.application.contracts import (
    OpportunityPlanner,
    OpportunitySuggester,
)
from media_house.modules.opportunity_engine.application.from_words import (
    PlanningData,
    SuggestCommand,
    SuggestFromWords,
    SuggestResult,
)
from media_house.modules.opportunity_engine.application.plan import PlanOpportunitiesUseCase
from media_house.modules.opportunity_engine.infrastructure.data_files import (
    data_root,
    load_catalog,
    load_inventory,
    load_profile,
    load_rules,
)
from media_house.modules.spoken_truth.application.contracts import SpokenTruthBuilder


class _LazySuggester:
    """Reads the data files at the first suggestion, so an install without them still starts."""

    def __init__(
        self, builder: SpokenTruthBuilder, advisor_slot: OpportunityAdvisorSlot | None = None
    ) -> None:
        self._builder = builder
        self._slot = advisor_slot
        self._inner: SuggestFromWords | None = None

    def suggest(self, cmd: SuggestCommand) -> SuggestResult:
        if self._inner is None:
            self._inner = _suggester(self._builder)
        result = self._inner.suggest(cmd)
        if self._slot is not None and self._slot.advisor is not None:
            chosen_labels = tuple(c.realisation.component for c in result.plan.chosen[:12])
            notes = self._slot.advisor.advise(cmd.script_text or "", chosen_labels)
            if notes:
                return replace(result, ai_notes=tuple(notes))
        return result


def _suggester(builder: SpokenTruthBuilder) -> SuggestFromWords:
    root = data_root()
    data = PlanningData(
        catalog=load_catalog(
            root / "catalog/motion_catalog.json", root / "catalog/fit/lidl_kw46.json"
        ),
        profile=load_profile(root / "catalog/profiles/ranking_sponsored_dense.json"),
        rules=load_rules(root / "compliance/lidl_kw46.json"),
        inventory=load_inventory(root / "catalog/inventory_lidl_kw46.json"),
    )
    return SuggestFromWords(builder, data)


class OpportunityEngineModule:
    name: str = "opportunity_engine"

    def register(self, container: Container) -> None:
        container.register_factory(OpportunityAdvisorSlot, lambda _c: OpportunityAdvisorSlot())
        container.register_factory(OpportunityPlanner, lambda c: PlanOpportunitiesUseCase())
        container.register_factory(
            OpportunitySuggester,
            lambda c: _LazySuggester(
                c.resolve(SpokenTruthBuilder), c.resolve(OpportunityAdvisorSlot)
            ),
        )
