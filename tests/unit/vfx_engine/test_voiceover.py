"""The voice-over of the product part: names placed one after the other, overlapping."""

from media_house.modules.vfx_engine.domain.product_reel import body_layout
from media_house.modules.vfx_engine.infrastructure.voiceover_render import voiceover_graph


def test_each_name_starts_before_the_one_before_ends() -> None:
    starts = body_layout([1.0, 0.5, 2.0], 0.3)
    assert [round(s, 3) for s in starts] == [0.0, 0.7, 0.95]


def test_the_overlap_is_at_most_half_of_a_short_name() -> None:
    starts = body_layout([0.4, 0.4], 0.3)
    assert round(starts[1], 3) == 0.2


def test_no_overlap_places_names_end_to_end() -> None:
    assert body_layout([1.0, 1.0], 0.0) == [0.0, 1.0]


def test_the_graph_places_every_stretch_at_its_start_and_mixes_them() -> None:
    graph = voiceover_graph([(10.0, 11.0), (20.0, 20.5)], [0.0, 0.7])
    assert "atrim=start=20.0000:end=20.5000" in graph and "adelay=700|700[a1]" in graph
    assert graph.endswith(
        "[a0][a1]amix=inputs=2:normalize=0:duration=longest,alimiter=limit=0.97[out]"
    )
