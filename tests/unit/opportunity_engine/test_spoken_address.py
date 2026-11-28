"""An address is typed only where the speaker says it; a time of day is not a date."""

from media_house.modules.opportunity_engine.domain.model import SpeechWord
from media_house.modules.opportunity_engine.domain.scenes import _bare, _spoken_address
from media_house.modules.spoken_truth.domain.numbers import extract_mentions


def _said(text: str) -> list[float] | None:
    words = [SpeechWord(f"w{i}", w, i * 0.4, i * 0.4 + 0.3) for i, w in enumerate(text.split())]
    return _spoken_address(
        words, [_bare(w.text) for w in words], ["feuerwerk", "vorbestellung", "de"]
    )


def test_a_sentence_that_only_starts_like_the_address_is_not_it() -> None:
    assert _said("Feuerwerksartikel. Mehr Feuerwerk steht im Prospekt für ganz Deutschland") is None


def test_the_spoken_address_is_found_in_its_parts() -> None:
    assert _said("Feuerwerk Vorbestellung punkt de") is not None
    assert _said("feuerwerk-vorbestellung.de") is not None


def test_one_oclock_in_the_night_is_a_time_not_the_first_of_november() -> None:
    mentions = extract_mentions("um 1.11 Uhr geht es los".split())
    assert [(m.unit, m.text) for m in mentions if m.unit in ("date", "time")] == [
        ("time", "1.11 Uhr")
    ]


def test_a_written_date_stays_a_date() -> None:
    assert [m.unit for m in extract_mentions("bis zum 24.12. bestellen".split())] == ["date"]
