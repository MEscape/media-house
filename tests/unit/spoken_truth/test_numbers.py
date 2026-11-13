from decimal import Decimal

import pytest

from media_house.modules.spoken_truth.domain.numbers import (
    extract_mentions,
    parse_cardinal,
    parse_digits,
)


@pytest.mark.parametrize(
    ("word", "value"),
    [
        ("neunundsiebzig", 79),
        ("vierhundertvierundneunzig", 494),
        ("zweitausendvierhundertvierundsiebzig", 2474),
        ("einhundertdreiundachtzig", 183),
        ("dreißig", 30),
        ("hundert", 100),
    ],
)
def test_cardinals(word: str, value: int) -> None:
    assert parse_cardinal(word) == value


@pytest.mark.parametrize("word", ["Feuerwerk", "und", "", "Haus"])
def test_not_a_cardinal(word: str) -> None:
    assert parse_cardinal(word) is None


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("2.474,75", "2474.75"),
        ("1.183", "1183"),
        ("6,3", "6.3"),
        ("187", "187"),
        ("79,99", "79.99"),
    ],
)
def test_german_digits(text: str, value: str) -> None:
    assert parse_digits(text) == Decimal(value)


def _one(text: str) -> tuple[str, str]:
    (m,) = extract_mentions(text.split())
    return f"{m.value.normalize():f}", m.unit


def test_spoken_price_pair_equals_written_price() -> None:
    assert _one("neunundsiebzig neunundneunzig Euro") == _one("79,99 Euro") == ("79.99", "EUR")


def test_euro_and_cents_in_words() -> None:
    assert _one("494 Euro fünfundneunzig") == ("494.95", "EUR")


def test_decimal_comma_spoken() -> None:
    assert _one("sechs Komma drei Gramm") == ("6.3", "g")


def test_dates_and_times() -> None:
    assert _one("22. November") == ("22.11", "date")
    assert _one("4:30 Uhr") == ("4.3", "time")


def test_an_article_is_not_a_number() -> None:
    assert extract_mentions(["ein", "Mann", "kam"]) == []


def test_multiples_and_fractions() -> None:
    assert _one("dreimal") == ("3", "x")
    assert _one("zwei Drittel")[1] == "ratio"


def test_eins_is_a_number_not_an_article() -> None:
    assert _one("Batterie eins: Pure") == ("1", "")
