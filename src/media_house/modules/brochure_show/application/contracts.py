"""The Brochure Show PUBLIC API for other modules (import this file only).

A brochure show turns a talking-head edit plus one or more brochure PDFs into the stage
picture of a brochure video: the brochure floats beside a framed face cam over a background
plate, follows what is said (page spreads slide in, the camera pushes onto the product being
talked about) and lifts products out of the page in a focus moment. The caller (the media
pipeline) hands in the edit's timeline words and talking clips; the result is ONE rendered
video covering the timeline, plus the plan and the report of every decision.

Every call is blocking (PDF rendering, decoding, compositing, encoding): run it as a job.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from media_house.modules.brochure_show.application.ports import FaceLocator
from media_house.modules.brochure_show.domain.look import Look
from media_house.modules.brochure_show.domain.mentions import Mention
from media_house.modules.brochure_show.domain.model import (
    Box,
    Brochure,
    BrochureItem,
    ProductPicture,
    hamming,
)
from media_house.modules.brochure_show.domain.names import fold
from media_house.modules.brochure_show.domain.stage import StagePlan, StageRules
from media_house.shared.errors import ExternalSystemError, Result, ValidationError


@dataclass(frozen=True, slots=True)
class BrochureFile:
    """A brochure PDF. ``tag`` is a short name used in ids and chips ("bund", "mv")."""

    path: Path
    tag: str
    title: str
    #: Words that name this brochure when spoken (its region, its market towns).
    cues: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class SpokenWord:
    """A word as heard on the TIMELINE (seconds)."""

    text: str
    start: float
    end: float


@dataclass(frozen=True, slots=True)
class TalkingClip:
    """Timeline [start, end) shows recording ``path`` from ``source_start`` (seconds)."""

    start: float
    end: float
    asset_id: str
    path: Path
    source_start: float


@dataclass(frozen=True, slots=True)
class ProductArt:
    """A product picture ready for the focus moment: ``cutout`` is an RGBA PNG; ``kind`` says
    where it came from (``designer_cutout`` from the PDF's own soft mask, ``segmented``,
    ``original_crop`` when no clean cut-out was possible, ``library`` when reused)."""

    item_id: str
    cutout: Path
    kind: str
    asset_id: str | None = None


class ProductArtSource(Protocol):
    """Turns brochure products into focus pictures (and keeps them for the next video).
    ``picture_of`` saves a product's embedded picture (RGBA PNG, the PDF's soft mask applied)
    into the given folder and returns it with its perceptual hash."""

    def art_for(
        self,
        brochure: Brochure,
        file: BrochureFile,
        items: Sequence[BrochureItem],
        picture_of: Callable[[BrochureItem, Path], ProductPicture],
    ) -> list[ProductArt]: ...


@dataclass(frozen=True, slots=True)
class ShowCommand:
    brochures: Sequence[BrochureFile]
    words: Sequence[SpokenWord]
    clips: Sequence[TalkingClip]
    #: Timeline length and the ranges the stage covers (the talking parts, not the bookends).
    duration: float
    spans: Sequence[tuple[float, float]]
    fps: tuple[int, int]
    out_dir: Path
    plate: Path | None = None
    font_bold: Path | None = None
    font_regular: Path | None = None
    logo: Path | None = None
    #: Names the brief already knows (a facts table): help find products set unusually.
    known_names: Sequence[str] = ()
    #: Extra spellings per product name ("Orcs" for "Orc").
    aliases: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    look: Look = field(default_factory=Look)
    rules: StageRules = field(default_factory=StageRules)
    workers: int = 6
    #: Render only the first N seconds (a quick look); None = all.
    preview_seconds: float | None = None
    #: Hand EVERY product picture to the art source (kept in the library), not only the
    #: products the show focuses on.
    keep_all_products: bool = True


@dataclass(frozen=True, slots=True)
class ShowResult:
    video: Path
    reused: bool
    plan: StagePlan
    mentions: tuple[Mention, ...]
    brochures: tuple[Brochure, ...]
    art: tuple[ProductArt, ...]
    report: Path
    fingerprint: str


class BrochureShowMaker(Protocol):
    def execute(
        self,
        command: ShowCommand,
        art: ProductArtSource | None = None,
        faces: FaceLocator | None = None,
    ) -> Result[ShowResult, ValidationError | ExternalSystemError]: ...


__all__ = [
    "Box",
    "Brochure",
    "BrochureFile",
    "BrochureItem",
    "BrochureShowMaker",
    "FaceLocator",
    "Look",
    "Mention",
    "ProductArt",
    "ProductArtSource",
    "ProductPicture",
    "ShowCommand",
    "ShowResult",
    "SpokenWord",
    "StagePlan",
    "StageRules",
    "TalkingClip",
    "fold",
    "hamming",
]
