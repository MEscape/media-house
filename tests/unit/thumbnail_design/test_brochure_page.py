"""Brochure page layer and mosaic concealment (Albert Neuheiten thumbnail, 2026-11-23)."""

import numpy as np

from media_house.modules.thumbnail_design.domain.composer import (
    TIMESTAMP_ZONE,
    LayerKind,
    compose,
)
from media_house.modules.thumbnail_design.domain.design import (
    Caption,
    Concealment,
    Emphasis,
    TextPosition,
    ThumbnailDesign,
)
from media_house.modules.thumbnail_design.domain.formats import ThumbnailFormat
from media_house.modules.thumbnail_design.infrastructure.studio_renderer import (
    _keystone,
    _mosaic,
)


def _design() -> ThumbnailDesign:
    return ThumbnailDesign(
        format=ThumbnailFormat.BROCHURE,
        caption=Caption(("ALBERT", "NEUHEITEN"), accent="NEUHEITEN"),
        text_position=TextPosition.TOP,
        text_band=False,
        reaction_id="face",
        products=("battery",),
        page_id="page",
        logo_id="logo",
        concealment=Concealment.MOSAIC,
        emphasis=Emphasis.OBJECT,
    )


def test_page_is_a_layer_behind_the_hero_and_in_the_config() -> None:
    design = _design()
    assert design.page_id in design.picture_ids()
    again = ThumbnailDesign.from_config(design.to_config())
    assert again == design
    names = [layer.name for layer in compose(design).layers]
    assert names.index("page") < names.index("product:battery")
    assert "page" not in ThumbnailDesign(products=("battery",)).to_config()


def test_hero_is_mosaic_and_the_logo_stays_clear_of_the_chip() -> None:
    comp = compose(_design())
    hero = comp.layer("product:battery")
    assert hero is not None and hero.conceal is Concealment.MOSAIC
    logo = comp.layer("logo")
    assert logo is not None and logo.kind is LayerKind.LOGO
    x0, y0, _, _ = TIMESTAMP_ZONE
    assert not (logo.box.x1 > x0 and logo.box.y1 > y0)
    assert comp.text_box is not None and comp.text_box.y0 >= 80  # below the corner bar


def test_mosaic_keeps_the_shape_and_hides_the_detail() -> None:
    rng = np.random.default_rng(1)
    rgb = rng.random((120, 160, 3), dtype=np.float32)
    alpha = np.zeros((120, 160), np.float32)
    alpha[10:110, 20:140] = 1.0
    out = _mosaic(rgb, alpha, blocks=8)
    assert out.shape == rgb.shape and out.dtype == np.float32
    inside = out[10:110, 20:140]
    assert len(np.unique(inside.round(3).reshape(-1, 3), axis=0)) < 8 * 8 * 4  # few distinct blocks
    assert inside.std() < rgb[10:110, 20:140].std()


def test_keystone_shortens_the_far_edge_and_keeps_the_near_one() -> None:
    rgb = np.ones((200, 300, 3), np.float32)
    alpha = np.ones((200, 300), np.float32)
    _, out = _keystone(rgb, alpha, 0.2)
    assert out[:, 2].sum() > 190  # near (left) edge: full height
    assert out[:, -3].sum() < 170  # far (right) edge: about 20 % shorter
