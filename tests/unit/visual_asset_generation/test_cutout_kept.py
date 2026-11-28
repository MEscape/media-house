"""A designer's cut-out (transparent background around a solid subject) is not cut again."""

from pathlib import Path

import numpy as np
from PIL import Image

from media_house.modules.visual_asset_generation.domain.values import AdjustmentSettings
from media_house.modules.visual_asset_generation.infrastructure.pillow_renderer import (
    PillowImageRenderer,
)
from tests.support.vag_fakes import ColourSegmenter


def _box_with_a_red_figure(path: Path, *, transparent_background: bool) -> None:
    """A blue box with a small red figure on its front (a model would find only the figure)."""
    pixels = np.zeros((200, 200, 4), dtype=np.uint8)
    pixels[40:180, 30:170] = (40, 60, 160, 255)
    pixels[80:120, 60:100] = (200, 30, 40, 255)
    if not transparent_background:
        pixels[..., 3] = 255
    Image.fromarray(pixels, "RGBA").save(path)


def _subject_width(path: Path) -> int:
    alpha = np.asarray(Image.open(path).convert("RGBA"))[..., 3]
    columns = np.where((alpha > 128).any(axis=0))[0]
    return int(columns.max() - columns.min() + 1)


def test_a_picture_that_is_already_cut_out_keeps_the_whole_product(tmp_path: Path) -> None:
    source, out = tmp_path / "box.png", tmp_path / "out.png"
    _box_with_a_red_figure(source, transparent_background=True)
    segmenter = ColourSegmenter()
    PillowImageRenderer(segmenter).render(source, out, AdjustmentSettings())
    assert segmenter.calls == 0
    assert _subject_width(out) > 400  # the box fills the canvas, not the 40 px figure
