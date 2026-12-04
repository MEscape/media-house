"""A cover clip lands on the sentence that says its phrase."""

from media_house.modules.media_pipeline.domain.cover_clips import cover_span, find_phrase

WORDS = [
    ("Der", 10.1, 10.3),
    ("Schallerzeuger", 10.3, 11.0),
    ("von", 11.0, 11.2),
    ("Pyrounion", 11.2, 11.9),
    ("gehört", 11.9, 12.3),
    ("zur", 12.3, 12.5),
    ("Klasse", 12.5, 13.0),
    ("P1.", 13.0, 17.0),
    ("Er", 22.5, 22.7),
    ("ist", 22.7, 23.0),
]


def test_the_phrase_is_found_with_a_recogniser_spelling() -> None:
    assert find_phrase(WORDS, "Schallerzeuger von Pyronion") == 1
    assert find_phrase(WORDS, "Klasse P2") is None


def test_the_cover_runs_from_the_phrase_to_the_end_of_its_sentence() -> None:
    span = cover_span(WORDS, "Schallerzeuger von")
    assert span is not None
    assert span.start == 10.3
    assert span.end == 13.8  # the last word is stretched over the pause: it lasts 0.8 s


def test_nobody_says_it() -> None:
    assert cover_span(WORDS, "Mittelfeuerwerk") is None
