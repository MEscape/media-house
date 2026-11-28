"""Which planned graphics hide the picture (no caption there)."""

from fractions import Fraction
from types import SimpleNamespace
from typing import Any, cast

from media_house.core.domain import Rational
from media_house.modules.media_pipeline.application.short_review import full_screen


def _graphic(variant: str, start: int) -> Any:
    return SimpleNamespace(
        composition=SimpleNamespace(full_frame=True),
        request=SimpleNamespace(content=SimpleNamespace(variant=variant)),
        frames=SimpleNamespace(timeline_start=Rational(start, 1), duration=Rational(2, 1)),
    )


def test_a_transparent_effect_layer_does_not_hide_the_picture() -> None:
    plan = SimpleNamespace(graphics=[_graphic("overlay", 0), _graphic("full", 5)])
    assert full_screen(cast(Any, plan)) == [(Fraction(5), Fraction(7))]
