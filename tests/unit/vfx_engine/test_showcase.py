"""The showcase composite: layout rules and the FFmpeg graph it produces."""

import pytest

from media_house.modules.vfx_engine.domain.showcase import WindowRect, ShowcaseLayout, ShowcaseSound
from media_house.modules.vfx_engine.infrastructure.showcase_render import (
    showcase_graph,
    sound_graph,
)


def _layout(**kw: object) -> ShowcaseLayout:
    return ShowcaseLayout(start=3.0, end=21.0, shrink_at=9.7, **kw)  # type: ignore[arg-type]


def test_default_layout_is_drawable() -> None:
    assert _layout().problem() == ""


@pytest.mark.parametrize(
    ("kw", "word"),
    [
        ({"small": WindowRect(0.6, 0.04, 0.0)}, "width"),
        ({"small": WindowRect(0.8, 0.04, 0.4)}, "inside"),
        ({"big": WindowRect(0.1, 0.8, 0.4)}, "inside"),
        ({"mosaic": (12, 24)}, "coarse"),
        ({"veil": (1,)}, "coarse"),
        ({"source_crop": (0.5, 0.0, 0.6)}, "crop"),
        ({"shrink_at": 30.0}, "shrink"),
    ],
)
def test_layout_problems(kw: dict[str, object], word: str) -> None:
    layout = ShowcaseLayout(start=3.0, end=21.0, shrink_at=9.7)
    from dataclasses import replace

    assert word in replace(layout, **kw).problem()  # type: ignore[arg-type]


def test_window_needs_time() -> None:
    assert "time" in ShowcaseLayout(start=5.0, end=5.0).problem()


def test_graph_resolves_in_steps() -> None:
    layout = _layout()
    graph = showcase_graph(layout, 1920, 1080, 786)
    for i in range(len(layout.mosaic)):
        assert f"[m{i}]overlay=enable='between(t," in graph
    assert "[keep]" in graph and "maskedmerge[base]" in graph
    assert "[border]" in graph and "[win]" in graph and graph.rstrip().endswith("[out]")
    assert "eval=frame" in graph  # the window moves: size and place follow the clock


def test_veil_pulses_and_never_resolves() -> None:
    graph = showcase_graph(_layout(mosaic=(), veil=(48, 32)), 1920, 1080, 786)
    assert "[v0]" in graph and "[v1]" in graph and "mod(t-" in graph
    assert "[m0]" not in graph


def test_source_crop_and_grade_reach_the_graph() -> None:
    graph = showcase_graph(
        _layout(source_crop=(0.12, 0.22, 0.6), source_eq="brightness=0.06"), 1920, 1080, 786
    )
    assert "crop=iw*0.6:iw*0.6*9/16:iw*0.12:ih*0.22" in graph and "eq=brightness=0.06" in graph


def test_graph_refuses_an_undrawable_layout() -> None:
    with pytest.raises(ValueError, match="inside"):
        showcase_graph(_layout(small=WindowRect(0.9, 0.0, 0.3)), 1920, 1080, 100)


def test_the_person_matte_keeps_the_person_sharp_inside_the_mosaic() -> None:
    graph = showcase_graph(_layout(mosaic=(), veil=(48, 32)), 1920, 1080, 786, matte=True)
    assert "[2:v]" in graph and "[pm]" in graph and "maskedmerge[person]" in graph
    assert "[person]format=" in graph  # the window is built from the merged picture
    assert "[pm]" not in showcase_graph(_layout(), 1920, 1080, 786)


def test_sounds_are_delayed_to_their_moment_and_a_riser_ends_there() -> None:
    graph = sound_graph(
        [
            (ShowcaseSound(3.0, "riser.wav", -10.0, ends_at=True), 2.8),
            (ShowcaseSound(9.7, "whoosh.wav", -8.0), 1.7),
        ],
        first=3,
    )
    assert "adelay=200|200" in graph  # starts 0.2 s in so it ends at 3.0 s
    assert "adelay=9700|9700" in graph
    assert (
        "amix=inputs=3:normalize=0:duration=first,alimiter=limit=0.89[aout]" in graph
    )  # no clipping
    assert "[3:a]" in graph and "[4:a]" in graph
