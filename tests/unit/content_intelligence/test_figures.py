"""A figure is shown with its unit, qualifier and the noun that names it, copied verbatim."""

import pytest

from media_house.modules.content_intelligence.domain.figures import figure_phrases


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Der hat auch die längste Brenndauer von 140 Sekunden.", ["Brenndauer von 140 Sekunden"]),
        ("Über 1600 Gramm.", ["Über 1600 Gramm"]),
        ("Fast an die 20 Gramm pro Schuss.", ["20 Gramm pro Schuss"]),
        ("Da fallen 39,95 Euro an Speditionskosten an", ["39,95 Euro"]),
        ("Du hast bis zum 22. Januar Zeit.", ["bis zum 22. Januar"]),
        ("Um 4:30 Uhr stehe ich auf und es sind 5 Grad.", ["4:30 Uhr", "5 Grad"]),
        ("Bestellbar vom 09.11. bis 22.11.2026", ["09.11.", "22.11.2026"]),
    ],
)
def test_the_figure_comes_with_what_makes_it_readable(text: str, expected: list[str]) -> None:
    assert figure_phrases(text) == expected
    assert all(p in text for p in figure_phrases(text))


@pytest.mark.parametrize(
    "text",
    ["Das war 2025 und Platz 3.", "Es sind 80.", "Ich habe fünf Batterien", "Nummer 4 ist toll"],
)
def test_a_year_a_place_or_a_bare_number_is_not_a_figure(text: str) -> None:
    assert figure_phrases(text) == []
