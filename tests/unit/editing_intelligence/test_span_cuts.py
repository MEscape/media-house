"""Words the owner wants out of kept sentences (a price off a product name)."""

from media_house.modules.editing_intelligence.domain.facts import WordFact
from media_house.modules.editing_intelligence.domain.semantic import (
    SpeechClassification,
    span_cuts,
)

WORDS = [
    WordFact(index=i, start=i * 0.5, end=i * 0.5 + 0.4, text=t)
    for i, t in enumerate(["Funke", "Honey", "Badger", "5", "Euro", "Und", "Medusa", "6", "Euro"])
]


def test_the_words_inside_a_span_are_one_removal() -> None:
    cuts = span_cuts(WORDS, [(1.5, 2.4, "price talk")])
    assert [(c.first_word_id, c.last_word_id) for c in cuts] == [("3", "4")]
    assert cuts[0].classification is SpeechClassification.FILLER_WORD
    assert cuts[0].reason == "price talk"


def test_two_spans_are_two_removals_and_words_outside_stay() -> None:
    cuts = span_cuts(WORDS, [(1.5, 2.4, "price"), (3.5, 4.4, "price")])
    assert [(c.first_word_id, c.last_word_id) for c in cuts] == [("3", "4"), ("7", "8")]


def test_a_span_with_no_word_removes_nothing() -> None:
    assert span_cuts(WORDS, [(10.0, 11.0, "x")]) == ()
