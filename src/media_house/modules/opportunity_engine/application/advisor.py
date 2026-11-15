"""Optional AI advisory port for Opportunity Engine."""

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@runtime_checkable
class OpportunityScoringAdvisor(Protocol):
    """Supplies optional semantic prioritization and copy hints on top of baseline rules."""

    def advise(self, script_text: str, chosen_labels: tuple[str, ...]) -> tuple[str, ...]: ...


@dataclass(slots=True)
class OpportunityAdvisorSlot:
    """Mutable composition-root slot so bootstrap can attach an advisor without new imports."""

    advisor: OpportunityScoringAdvisor | None = None
