"""Background plates for the studio: real-looking fireworks behind the content, never a void.

A plate is generated ONCE (visual asset generation, ``DECORATIVE_BACKGROUND``, the cheap
text-to-image model: about 0.015 USD) and kept in the Media Library tagged
``studio_plate:<kind>``; every later thumbnail reuses it. Without generation (switched off,
budget used up) the thumbnail is rendered without a plate - nothing fails.
"""

from dataclasses import dataclass
from typing import Final

from media_house.modules.media_library.application.contracts import (
    MediaLibrary,
    MediaQuery,
    MediaType,
)
from media_house.modules.thumbnail_design.domain.formats import ThumbnailFormat
from media_house.modules.visual_asset_generation.application.contracts import (
    GenerateImageCommand,
    GenerationKind,
    GenerationRequest,
    ImageGenerationService,
)
from media_house.shared.concurrency import JobContext
from media_house.shared.errors import Err
from media_house.shared.logging import get_logger

_log = get_logger(__name__)

PLATE_TAG: Final = "studio_plate"


@dataclass(frozen=True, slots=True)
class PlateSpec:
    kind: str
    prompt: str


_COMMON: Final = (
    "No people, no text, no logos, no products, nothing in the foreground. Photographic, "
    "high contrast, deep black sky."
)
PLATES: Final = {
    "fireworks_gold": PlateSpec(
        "fireworks_gold",
        "Wide 16:9 background plate for a YouTube thumbnail: a pitch-black night sky with "
        "several large golden, pink and white firework bursts and glowing sparks, soft smoke, "
        "bokeh, bright towards the right half, dark and empty in the lower left. " + _COMMON,
    ),
    "fireworks_blue": PlateSpec(
        "fireworks_blue",
        "Wide 16:9 background plate for a YouTube thumbnail: a pitch-black night sky with large "
        "electric-blue, white and silver firework bursts, crackling sparks and light smoke, "
        "bright towards the right half, dark in the lower left. " + _COMMON,
    ),
}
_BY_FORMAT: Final = {
    ThumbnailFormat.COMPARISON: "fireworks_blue",
    ThumbnailFormat.MYSTERY: "fireworks_blue",
    ThumbnailFormat.NEWS: "fireworks_blue",
}


def studio_plate_tag(fmt: ThumbnailFormat) -> str:
    """The reusable Media Library plate tag required by a thumbnail format."""
    return f"{PLATE_TAG}:{_BY_FORMAT.get(fmt, 'fireworks_gold')}"


class StudioPlates:
    def __init__(self, library: MediaLibrary, generator: ImageGenerationService) -> None:
        self._library = library
        self._generator = generator

    def plate_for(self, fmt: ThumbnailFormat, ctx: JobContext) -> str | None:
        """The stored plate for a format, made once when missing; ``None`` when it cannot be."""
        spec = PLATES[_BY_FORMAT.get(fmt, "fireworks_gold")]
        tag = studio_plate_tag(fmt)
        found = self._library.search(
            MediaQuery(media_types=frozenset({MediaType.IMAGE}), tags=frozenset({tag}), page_size=1)
        ).items
        if found:
            return found[0].id
        made = self._generator.execute(
            GenerateImageCommand(
                request=GenerationRequest(
                    request_id=f"studio-plate-{spec.kind}",
                    concept=f"studio plate {spec.kind}",
                    kind=GenerationKind.DECORATIVE_BACKGROUND,
                    prompt=spec.prompt,
                    reason="Thumbnail background plate, made once and reused by every thumbnail.",
                    width=1920,
                    height=1080,
                )
            ),
            ctx,
        )
        if isinstance(made, Err):
            _log.info("No studio plate", kind=spec.kind, reason=made.error.user_message)
            return None
        asset = made.value.asset
        tagged = self._library.add_tags(asset.id, (PLATE_TAG, tag))
        return asset.id if not isinstance(tagged, Err) else None
