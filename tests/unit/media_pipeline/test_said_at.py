"""A figure card is timed to the moment its figure is spoken."""

from fractions import Fraction

from media_house.core.domain import Rational
from media_house.modules.media_pipeline.application.layer4_inputs import _said_at

WORDS = [
    ("Der", Fraction(10)),
    ("Brenndauer", Fraction(11)),
    ("von", Fraction(115, 10)),
    ("140", Fraction(12)),
    ("Sekunden.", Fraction(125, 10)),
    ("Später", Fraction(30)),
    ("nur", Fraction(31)),
    ("140", Fraction(32)),
    ("Sekunden", Fraction(33)),
]


def test_the_number_of_the_phrase_is_the_time() -> None:
    at = _said_at(WORDS, "Brenndauer von 140 Sekunden", Rational(10, 1))
    assert at == Rational(12, 1)


def test_the_occurrence_closest_to_the_request_wins() -> None:
    assert _said_at(WORDS, "140 Sekunden", Rational(31, 1)) == Rational(32, 1)


def test_no_number_or_no_match_leaves_the_request_time() -> None:
    assert _said_at(WORDS, "Brenndauer", Rational(10, 1)) is None
    assert _said_at(WORDS, "99 Meter", Rational(10, 1)) is None
