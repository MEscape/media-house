"""Optional AI advisory port for Caption Engine."""

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@runtime_checkable
class CaptionStylingAdvisor(Protocol):
    """Supplies optional phrasing/emphasis advice on top of deterministic caption planning."""

    def advise_styling(self, texts: tuple[str, ...]) -> tuple[str, ...]: ...


@dataclass(slots=True)
class CaptionAdvisorSlot:
    """Mutable composition-root slot allowing bootstrap to attach caption styling advice."""

    advisor: CaptionStylingAdvisor | None = None
