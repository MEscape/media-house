"""The product reel's cut filter: tall crop around the product, push-in, flash."""

from pathlib import Path

from media_house.modules.vfx_engine.infrastructure.reel_render import (
    ReelCut,
    cut_filter,
)


def test_the_crop_is_tall_centred_on_the_product_and_pushes_in() -> None:
    vf = cut_filter(ReelCut(Path("a.mp4"), 10.0, 0.4, centre=0.35), 1080, 1920)
    assert "crop='min(iw,ih*1080/1920)':ih:" in vf and "*0.350" in vf
    assert "zoompan=z='1.0+0.10*on/" in vf and "fade=t=in" in vf and "s=1080x1920" in vf


def test_the_centre_is_the_widest_dark_mass_not_a_thin_dark_curtain() -> None:
    from media_house.modules.vfx_engine.infrastructure.reel_render import centre_of

    room = [150.0] * 24
    assert centre_of(room) == (0.5, 0.0)
    scene = list(room)
    scene[0] = 60.0  # a dark curtain at the edge
    for i in range(12, 17):
        scene[i] = 40.0  # the speaker in a dark hoodie
    centre, share = centre_of(scene)
    assert 0.5 < centre < 0.7 and 0.15 < share < 0.25


def test_an_exact_box_is_cropped_and_kept_inside_the_picture() -> None:
    vf = cut_filter(
        ReelCut(Path("a.mp4"), 10.0, 0.5, box=(0.7, 0.6, 0.6), caption="MEDUSA"), 1080, 1920
    )
    assert "crop=w='ih*0.6000*1080/1920':h='ih*0.6000'" in vf
    assert "min(max(0.7000*iw-ow/2,0),iw-ow)" in vf and "drawtext" in vf
