"""A packshot cut-out is one solid object (``image_ops.solidify``)."""

import numpy as np

from media_house.modules.visual_asset_generation.infrastructure.image_ops import solidify


def _page() -> np.ndarray:
    rgb = np.ones((200, 200, 3), dtype=np.float32)  # white shop page
    rgb[60:160, 40:160] = 0.15  # dark box body
    rgb[40:60, 40:160] = 0.85  # light lid, not page white
    return rgb


def test_holes_inside_the_product_are_filled() -> None:
    matte = np.zeros((200, 200), dtype=np.float32)
    matte[40:160, 40:160] = 1.0
    matte[90:110, 90:110] = 0.0  # a dark print the model took for background
    out, note = solidify(matte, _page())
    assert out[100, 100] == 1.0
    assert "holes filled" in note


def test_a_lid_the_model_lost_on_a_flat_page_comes_back() -> None:
    matte = np.zeros((200, 200), dtype=np.float32)
    matte[140:160, 40:160] = 1.0  # the model kept the box's bottom edge ...
    matte[60:160, 40:60] = 1.0  # ... and its left side: an L, low solidity
    out, note = solidify(matte, _page())
    assert out[50, 100] > 0.9 and out[100, 100] > 0.9
    assert out[10, 10] == 0.0  # the page stays background
    assert "flat background" in note


def test_a_good_cut_out_stays_as_it_is() -> None:
    matte = np.zeros((200, 200), dtype=np.float32)
    matte[40:160, 40:160] = 1.0
    out, note = solidify(matte, _page())
    assert np.array_equal(out, matte)
    assert note == "solid"
