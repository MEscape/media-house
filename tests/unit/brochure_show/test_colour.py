"""A clip shot on another day is pulled to the colour of the rest of the show."""

from media_house.modules.brochure_show.domain.colour import IDENTITY, gain, reference


def test_the_reference_is_weighted_by_length() -> None:
    ref = reference([((0.4, 0.4, 0.4), 90.0), ((0.8, 0.8, 0.8), 10.0)])
    assert ref is not None
    assert abs(ref[0] - 0.44) < 1e-9


def test_a_cooler_brighter_day_is_pulled_to_the_main_takes() -> None:
    main = (0.45, 0.40, 0.35)  # warm room
    other = (0.50, 0.50, 0.55)  # cool afternoon
    g = gain(other, main)
    assert g[0] < 1.0 and g[2] < 1.0 and g[0] > g[2] * 0.9
    assert abs(other[2] * g[2] - main[2]) < 0.05  # the blue step hits the limit


def test_the_same_light_is_left_alone() -> None:
    assert gain((0.45, 0.40, 0.35), (0.46, 0.40, 0.35)) == IDENTITY


def test_a_huge_difference_is_not_fully_taken_out() -> None:
    g = gain((0.1, 0.4, 0.4), (0.5, 0.4, 0.4))
    assert g[0] == 1.3
