"""Thumbnail Studio canvas on the real application: hand placement, own elements, presets.

The design uses only pictures drawn as they are (logo, own element), so no cut-out is needed.
"""

from collections.abc import Iterator
from pathlib import Path

import pytest
from PIL import Image

from media_house.bootstrap.application import Application, StartupOptions
from media_house.modules.media_library.application.contracts import MediaLibrary
from media_house.modules.thumbnail_design.application.contracts import (
    Accent,
    Caption,
    ThumbnailDesign,
    ThumbnailStudioService,
)
from media_house.shared.concurrency import JobContext
from media_house.shared.configuration import Environment
from media_house.shared.errors import Err, Ok

pytestmark = pytest.mark.integration


@pytest.fixture
def app(tmp_path: Path) -> Iterator[Application]:
    application = Application.start(
        StartupOptions(env={}, home=tmp_path / "home", environment=Environment.TEST)
    )
    yield application
    application.shutdown()


def _picture(app: Application, path: Path, colour: tuple[int, int, int, int]) -> str:
    Image.new("RGBA", (400, 400), colour).save(path)
    imported = app.container.resolve(MediaLibrary).import_file(path)
    assert isinstance(imported, Ok), imported
    return imported.value.asset.id


def test_placed_layers_land_where_dragged_and_a_look_is_reused(
    app: Application, tmp_path: Path
) -> None:
    studio = app.container.resolve(ThumbnailStudioService)
    logo = _picture(app, tmp_path / "logo.png", (255, 220, 0, 255))
    star_file = tmp_path / "star.png"
    Image.new("RGBA", (300, 300), (240, 40, 40, 255)).save(star_file)
    element = studio.add_element(star_file)
    assert isinstance(element, Ok), element
    star = element.value.id
    assert [a.id for a in studio.elements()] == [star]

    design = ThumbnailDesign(caption=Caption(("FEUERWERK",), "WERK"), logo_id=logo).with_sticker(
        star
    )
    ctx = JobContext.detached()
    first = studio.render(design, ctx)
    assert isinstance(first, Ok), first
    before = first.value.boxes
    assert {"logo", "text", f"sticker:{star}"} <= set(before)

    moved = design.placed(f"sticker:{star}", dx=300, dy=200).placed("text", dy=-120)
    second = studio.render(moved, ctx)
    assert isinstance(second, Ok), second
    after = second.value.boxes
    sx0, sy0 = before[f"sticker:{star}"][:2]
    mx0, my0 = after[f"sticker:{star}"][:2]
    assert abs(mx0 - sx0 - 300) <= 4 and abs(my0 - sy0 - 200) <= 4
    assert after["text"][1] < before["text"][1] - 80
    assert second.value.asset.id != first.value.asset.id
    # the boxes travel with the stored picture: a cache hit still has its canvas handles
    again = studio.render(moved, ctx)
    assert isinstance(again, Ok) and not again.value.created
    assert again.value.boxes == after

    looked = ThumbnailDesign(caption=Caption(("TOP 5",)), logo_id=logo, accent=Accent.YELLOW)
    preset = studio.save_preset(second.value.asset.id, "  Lidl   ranking ")
    assert isinstance(preset, Ok), preset
    assert [p.name for p in studio.presets()] == ["Lidl ranking"]
    applied = studio.apply_preset(looked, preset.value.asset_id)
    assert isinstance(applied, Ok), applied
    assert applied.value[0].edit_of("text").dy == -120
    assert applied.value[0].caption == looked.caption
    assert isinstance(studio.delete_preset(preset.value.asset_id), Ok)
    assert studio.presets() == ()
    assert isinstance(studio.save_preset(logo, "not a thumbnail"), Err)
