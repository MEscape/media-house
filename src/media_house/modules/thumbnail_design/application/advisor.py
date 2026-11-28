"""Optional AI advisory ports for Thumbnail Design.

Everything here is optional: without an advisor the studio works on its deterministic rules.
Advice is plain JSON-like data; the use cases validate it against the same rules as the owner's
own input before anything of it reaches a design.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, runtime_checkable

type Advice = dict[str, object]


@runtime_checkable
class ThumbnailCopyAdvisor(Protocol):
    """Supplies optional hook/headline CTR critique alongside rendered thumbnails."""

    def critique_brief(
        self, headlines: tuple[str, ...], product_names: tuple[str, ...]
    ) -> tuple[str, ...]: ...


@runtime_checkable
class ThumbnailCreativeAdvisor(Protocol):
    """A language/vision model acting as creative director. Every method may return ``None``."""

    def concepts(self, brief: Advice) -> Advice | None:
        """Headline words per concept: ``{"format": str, "concepts": [{"lines": [..],
        "accent": str, "hook": str}, x3]}``."""
        ...

    def describe_reaction(self, picture: Path) -> Advice | None:
        """``{"expression": str, "gaze": "camera|left|right|up|down", "gesture": str}``."""
        ...

    def describe_reference(self, picture: Path) -> Advice | None:
        """``{"face_side": "left|right|none", "text_position": "top|bottom", "words": int,
        "objects": int, "accent": "yellow|red|green|blue", "notes": [str]}``."""
        ...

    def critique(self, picture: Path, context: Advice) -> tuple[str, ...]:
        """Up to four short notes on what is weak or confusing in the rendered thumbnail."""
        ...

    def look(
        self, system: str, payload: Advice, pictures: Sequence[tuple[Path, int]]
    ) -> Advice | None:
        """One vision reviewer: its own instructions, the JSON payload and the pictures (each
        sent at most ``side`` px on its longer edge). The reply as a JSON object, plus
        ``"_model"`` (who looked); ``None`` when no vision model may or can look."""
        ...


@dataclass(slots=True)
class ThumbnailAdvisorSlot:
    """Mutable composition-root slot allowing bootstrap to attach the AI advisors."""

    advisor: ThumbnailCopyAdvisor | None = None
    creative: ThumbnailCreativeAdvisor | None = None
