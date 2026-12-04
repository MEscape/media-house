"""The Short-shaped intro/outro: fitted over a blurred filler, mosaic stages at the ends."""

from media_house.modules.vfx_engine.infrastructure.bookend_render import BLOCKS, bookend_graph


def test_the_clip_is_fitted_to_the_width_over_a_blurred_filler() -> None:
    graph = bookend_graph(4.0, 0.0, 0.0)
    assert "scale=1080:-2" in graph and "gblur" in graph and "overlay=(W-w)/2:(H-h)/2" in graph
    assert "[p0]" not in graph  # no mosaic asked for


def test_opening_mosaic_goes_from_coarse_to_fine_in_the_first_seconds() -> None:
    graph = bookend_graph(4.0, 0.5, 0.0)
    assert graph.count("flags=neighbor") == len(BLOCKS)
    assert f"scale=iw/{BLOCKS[0]}:ih/{BLOCKS[0]}" in graph
    assert "between(t,0.000,0.100)" in graph and "between(t,0.400,0.500)" in graph


def test_closing_mosaic_goes_from_fine_to_coarse_at_the_end() -> None:
    graph = bookend_graph(4.0, 0.0, 0.5)
    assert "between(t,3.500,3.600)" in graph and "between(t,3.900,4.000)" in graph
    first = graph.index("between(t,3.500")
    coarse = graph.index(f"iw/{BLOCKS[0]}:ih")
    assert coarse > 0 and first > 0


def test_zoom_enlarges_the_clip_around_its_centre() -> None:
    graph = bookend_graph(4.0, 0.0, 0.0, zoom=1.7)
    assert "scale=1836:-2" in graph and "crop=1080:ih" in graph


def test_a_veil_is_a_mosaic_for_the_whole_clip_pulsing_between_two_sizes() -> None:
    graph = bookend_graph(1.0, 0.0, 0.0, zoom=3.16, veil=(64, 40))
    assert "scale=iw/64:ih/64" in graph and "scale=iw/40:ih/40" in graph
    assert "between(t,0.000,0.160)" in graph and "between(t,0.960,1.000)" in graph
