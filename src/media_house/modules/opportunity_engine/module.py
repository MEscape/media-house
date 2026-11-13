"""Module registration: the planner is pure; the data files are read by the caller."""

from media_house.core.modules import Container
from media_house.modules.opportunity_engine.application.contracts import OpportunityPlanner
from media_house.modules.opportunity_engine.application.plan import PlanOpportunitiesUseCase


class OpportunityEngineModule:
    name: str = "opportunity_engine"

    def register(self, container: Container) -> None:
        container.register_factory(OpportunityPlanner, lambda c: PlanOpportunitiesUseCase())
