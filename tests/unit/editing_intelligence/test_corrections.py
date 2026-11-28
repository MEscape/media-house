"""A spoken self-correction is cut only when the words after the marker say it again."""

import pytest

from media_house.modules.editing_intelligence.domain.corrections import Repair, find_repair


def _words(text: str) -> list[tuple[str, float, float]]:
    return [(w, i * 0.35, i * 0.35 + 0.3) for i, w in enumerate(text.split())]


def _repair(text: str) -> tuple[str, str] | None:
    words = _words(text)
    for i in range(len(words)):
        found = find_repair(words, i)
        if found is not None:
            assert isinstance(found, Repair)
            gone = " ".join(w for w, _, _ in words[found.first : found.resume])
            kept = " ".join(w for w, _, _ in words[found.resume :])
            return gone, kept
    return None


def test_a_figure_said_again_after_falsch_is_replaced() -> None:
    assert _repair("eins davon ist für 375 märkte falsch 378 märkte") == (
        "375 märkte falsch",
        "378 märkte",
    )


def test_a_denied_name_goes_with_the_slip() -> None:
    assert _repair("und eins für Sachsen-Anhalt. Falsch, nicht Sachsen, Sachsen.") == (
        "Sachsen-Anhalt. Falsch, nicht Sachsen,",
        "Sachsen.",
    )


@pytest.mark.parametrize(
    "text",
    [
        "Ich kann da natürlich auch falsch liegen, vielleicht doch",
        "das Preisschild ist falsch 99 Euro stehen drauf",
        "die Batterie ist nicht falsch herum",
        "ich habe das falsch gemacht",
        "nein danke das passt so",
    ],
)
def test_the_word_as_content_is_never_cut(text: str) -> None:
    assert _repair(text) is None
