"""Preflight uses the renderer's format-specific plate requirements and existing library cache."""

from dataclasses import dataclass
from typing import cast

from media_house.modules.control_center.application.creative_studio import CreativeStudio
from media_house.modules.media_library.application.contracts import (
    MediaAssetDto,
    MediaLibrary,
    MediaQuery,
    MediaType,
    Page,
)
from media_house.modules.thumbnail_design.application.contracts import (
    ReactionLibrary,
    ThumbnailExporter,
    ThumbnailFormat,
    ThumbnailStudioService,
)
from tests.support.asset_dto import make_asset


@dataclass
class CachedPlates:
    plates: list[MediaAssetDto]

    def search(self, query: MediaQuery) -> Page[MediaAssetDto]:
        matches = [
            plate
            for plate in self.plates
            if query.tags <= plate.tags and plate.media_type in query.media_types
        ]
        return Page(items=matches, total=len(matches), page=1, page_size=query.page_size)


def facade(plates: list[MediaAssetDto], *, generate: bool = False) -> CreativeStudio:
    return CreativeStudio(
        library=cast(MediaLibrary, CachedPlates(plates)),
        studio=cast(ThumbnailStudioService, None),
        reactions=cast(ReactionLibrary, None),
        exporter=cast(ThumbnailExporter, None),
        automatic_background=generate,
    )


def test_gold_cached_plate_does_not_claim_blue_format_support() -> None:
    studio = facade(
        [make_asset(media_type=MediaType.IMAGE, tags=frozenset({"studio_plate:fireworks_gold"}))]
    )
    available = studio.background_formats()
    assert "ranking" in available
    assert "mystery" not in available
    assert "comparison" not in available
    assert "news" not in available


def test_blue_cached_plate_does_not_claim_gold_format_support() -> None:
    studio = facade(
        [make_asset(media_type=MediaType.IMAGE, tags=frozenset({"studio_plate:fireworks_blue"}))]
    )
    available = studio.background_formats()
    assert {"mystery", "comparison", "news"} <= available
    assert "ranking" not in available


def test_configured_generation_supports_each_actual_format_without_a_cached_plate() -> None:
    assert facade([], generate=True).background_formats() == frozenset(
        fmt.value for fmt in ThumbnailFormat
    )
