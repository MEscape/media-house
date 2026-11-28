"""What the brochure show needs from the outside world (adapters in ``infrastructure``)."""

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Protocol

from media_house.modules.brochure_show.domain.look import Look
from media_house.modules.brochure_show.domain.model import Box, PagePrimitives, ProductPicture
from media_house.modules.brochure_show.domain.stage import StagePlan


class BrochureReader(Protocol):
    def primitives(self, path: Path) -> list[PagePrimitives]: ...

    def save_picture(
        self, path: Path, page_index: int, object_index: int, out: Path
    ) -> ProductPicture:
        """One embedded picture as an RGBA PNG at ``out`` (the PDF's soft mask applied, the
        transparent margin trimmed), with its perceptual hash."""
        ...

    def save_price(self, path: Path, page_index: int, box: Box, out: Path) -> Path | None:
        """The price exactly as the retailer printed it (digits, marker, the plate behind them)
        cut out of the page at ``out``; ``None`` when the price sits on a picture and has no
        plate of its own."""
        ...


class FaceLocator(Protocol):
    def face(self, path: Path, at_seconds: Sequence[float]) -> tuple[Box | None, tuple[int, int]]:
        """The presenter's face in the recording (shares of the frame, median of a few
        frames; None when none is found) and the frame size in pixels."""
        ...

    def tint(
        self, path: Path, at_seconds: Sequence[float], crop: tuple[int, int, int, int]
    ) -> tuple[float, float, float] | None:
        """The average colour (0-1 per channel) of ``crop`` (x, y, w, h pixels) over a few
        moments of the recording; ``None`` when it cannot be measured."""
        ...


class StageRenderer(Protocol):
    def render(
        self,
        *,
        plan: StagePlan,
        look: Look,
        fps: tuple[int, int],
        frames: int,
        cams: Sequence[tuple[float, float, Path, float, tuple[int, int, int, int]]],
        sheets: Sequence[tuple[str, Path, tuple[int, ...], str]],
        focus_art: Sequence[tuple[str, Path, str, str, tuple[str, ...], str, int, Box]],
        price_art: Mapping[str, Path] | None = None,
        cam_gains: Sequence[tuple[float, float, float]] | None = None,
        plate: Path | None,
        fonts: tuple[Path | None, Path | None],
        logo: Path | None,
        out: Path,
        workers: int,
    ) -> Path: ...
