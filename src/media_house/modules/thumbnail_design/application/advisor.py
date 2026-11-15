"""Optional AI advisory port for Thumbnail Design."""

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@runtime_checkable
class ThumbnailCopyAdvisor(Protocol):
    """Supplies optional hook/headline CTR critique alongside rendered thumbnails."""

    def critique_brief(
        self, headlines: tuple[str, ...], product_names: tuple[str, ...]
    ) -> tuple[str, ...]: ...


@dataclass(slots=True)
class ThumbnailAdvisorSlot:
    """Mutable composition-root slot allowing bootstrap to attach thumbnail copy critique."""

    advisor: ThumbnailCopyAdvisor | None = None
