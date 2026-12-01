"""Frame ties stay consistent from editing through compilation and timeline building."""

from fractions import Fraction

import pytest

from media_house.core.domain import Rational
from media_house.modules.edit_plan_compiler.domain.timing import frame_at, frame_span
from media_house.modules.editing_intelligence.domain.timing import frame_round
from media_house.modules.timeline_builder.domain.timing import frame_at as built_frame_at


@pytest.mark.parametrize("fps", [Fraction(25), Fraction(30), Fraction(30000, 1001)])
@pytest.mark.parametrize("frame", [0, 1, 2, 100, 1000])
def test_half_frame_boundaries_match_editing(fps: Fraction, frame: int) -> None:
    moment = Fraction(2 * frame + 1, 2) / fps
    expected = frame_round(moment, Rational(fps.numerator, fps.denominator))

    assert expected == frame + 1
    assert frame_at(moment, fps) == expected
    assert built_frame_at(moment, fps) == expected


def test_adjacent_fractional_clips_share_one_frame_boundary() -> None:
    fps = Fraction(25)
    boundary = Fraction(201, 50)
    first = frame_span(Fraction(1, 50), boundary, fps)
    second = frame_span(boundary, Fraction(401, 50), fps)

    assert first == (1, 101, 100)
    assert second == (101, 201, 100)
    assert first[1] == second[0]
