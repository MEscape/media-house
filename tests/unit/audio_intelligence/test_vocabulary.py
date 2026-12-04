"""Names the owner gave are written as given when the recogniser heard a near word."""

from media_house.modules.audio_intelligence.domain.vocabulary import (
    respell,
    respell_text,
    vocabulary_terms,
)

TERMS = vocabulary_terms("Pyrounion, Röder Feuerwerk, Schallerzeuger P1, NEM, BKS")


def test_terms_are_single_long_words() -> None:
    assert TERMS == ("Pyrounion", "Röder", "Feuerwerk", "Schallerzeuger")


def test_a_near_miss_becomes_the_name() -> None:
    assert respell("Pyronion", TERMS) == "Pyrounion"
    assert respell("Schallerzeugers", TERMS) == "Schallerzeugers"
    assert respell("Pyronion,", TERMS) == "Pyrounion,"


def test_inflections_and_other_words_stay() -> None:
    assert respell("Feuerwerks", TERMS) == "Feuerwerks"
    assert respell("Feuerwerkskategorien.", TERMS) == "Feuerwerkskategorien."
    assert respell("Silvester", TERMS) == "Silvester"
    assert respell("Schallerzeuger", TERMS) == "Schallerzeuger"


def test_a_sentence_is_respelled_word_by_word() -> None:
    assert respell_text("von Pyronion gehört", TERMS) == "von Pyrounion gehört"
    assert respell_text("nichts", ()) == "nichts"
