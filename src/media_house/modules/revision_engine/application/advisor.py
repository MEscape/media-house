"""Optional AI advisory port for Revision Engine."""

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@runtime_checkable
class RevisionAdvicePort(Protocol):
    """Supplies optional clarification hints and fix proposals alongside deterministic plans."""

    def suggest_fixes(
        self, feedback: tuple[str, ...], issues: tuple[str, ...]
    ) -> tuple[str, ...]: ...


@dataclass(slots=True)
class RevisionAdvisorSlot:
    """Mutable composition-root slot allowing bootstrap to attach revision planning advice."""

    advisor: RevisionAdvicePort | None = None
