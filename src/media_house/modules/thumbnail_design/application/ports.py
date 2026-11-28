"""What the thumbnail use cases need from the outside world: pixels."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from media_house.modules.thumbnail_design.domain.brief import DeviceCard, Headline, StoryBadge
from media_house.modules.thumbnail_design.domain.composer import Composition
from media_house.modules.thumbnail_design.domain.layout import Layout
from media_house.modules.thumbnail_design.domain.qc import Box
from media_house.shared.concurrency import CancellationToken


@dataclass(frozen=True, slots=True, kw_only=True)
class Colours:
    """Channel palette as ``#RRGGBB`` (from the resolved style, never hard-coded by callers)."""

    blue: str
    blue_light: str
    highlight: str
    white: str
    black: str
    silver_light: str
    silver_mid: str
    silver_dark: str
    strike: str
    price: str = "#0B3F8C"
    #: Accent choices of the studio (yellow is ``highlight``, blue is ``blue_light``).
    red: str = "#E0262F"
    green: str = "#2BD94A"


@dataclass(frozen=True, slots=True, kw_only=True)
class Scene:
    """Everything one render needs: local files, the layout, the words. No library ids."""

    layout: Layout
    font: Path
    colours: Colours
    headline: Headline
    reaction: Path
    flip_reaction: bool = False
    #: Asset id -> local cut-out file, for the layout's product slots.
    products: dict[str, Path] = field(default_factory=dict)
    logo: Path | None = None
    device: DeviceCard | None = None
    device_product: Path | None = None
    device_screen: Path | None = None
    badge: StoryBadge | None = None
    plate: Path | None = None


@dataclass(frozen=True, slots=True)
class RenderReport:
    width: int
    height: int
    #: What was drawn where (left, top, right, bottom), for the quality checks.
    boxes: dict[str, Box]
    #: The headline size actually used per line (after shrinking to fit).
    headline_px: tuple[int, ...]


class ThumbnailRenderer(Protocol):
    def identity(self) -> dict[str, str]:
        """Renderer name and version: part of every thumbnail's cache key."""
        ...

    def render(
        self, scene: Scene, destination: Path, cancellation: CancellationToken
    ) -> RenderReport:
        """Write a 1920x1080 PNG. Raises ``ThumbnailFailed`` for an unusable input."""
        ...

    def export(self, source: Path, destination: Path, width: int, max_bytes: int) -> Path:
        """A delivery copy (JPEG at ``width``, under ``max_bytes``); returns the written file."""
        ...


@dataclass(frozen=True, slots=True, kw_only=True)
class StudioScene:
    """One studio render: the placed layers plus the local files the layers name."""

    composition: Composition
    font: Path
    colours: Colours
    #: Library id -> local file (cut-outs for reaction and products, logo and plate as they are).
    files: dict[str, Path] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class StudioRenderReport:
    width: int
    height: int
    #: Drawn layer boxes by layer name (plus ``text``), for the checks and the score.
    boxes: dict[str, Box]
    #: Cap height of the words in master pixels (0 without words).
    text_px: int
    #: Measured facts of the finished picture (see ``domain.scoring``), all 0..1.
    measures: dict[str, float]


class StudioRenderer(Protocol):
    def identity(self) -> dict[str, str]:
        """Renderer name and version: part of every thumbnail's cache key."""
        ...

    def render(
        self, scene: StudioScene, destination: Path, cancellation: CancellationToken
    ) -> StudioRenderReport:
        """Write a 1920x1080 PNG. Raises ``ThumbnailFailed`` for an unusable input."""
        ...

    def preview(self, source: Path, destination: Path, width: int) -> Path:
        """A small copy (feed-size check, concept cards)."""
        ...

    def palette(self, source: Path) -> tuple[str, ...]:
        """The picture's most saturated colours as ``#RRGGBB``, strongest first (up to 5)."""
        ...

    def inspect(self, source: Path) -> dict[str, float]:
        """Statistics of any picture (a reference): light, colourfulness, near-black share,
        detail, and the same per cell of the 4x3 review grid - measured exactly like a render.
        Raises ``ThumbnailFailed`` for an unreadable file."""
        ...


class ReferencePictures(Protocol):
    """Identity references for pose generation, made from the owner's cut-out photos."""

    def on_grey(self, cutout: Path, destination: Path) -> Path:
        """The whole cut-out on a flat light grey (the photo the model edits), as JPEG."""
        ...

    def head(self, cutout: Path, destination: Path) -> Path:
        """A head-and-shoulders close-up on light grey (face detail for the model), as JPEG."""
        ...
