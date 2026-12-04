"""A take's own brief keeps its scenes and gains the code and the address the owner names."""

from media_house.modules.opportunity_engine.application.from_words import TimedWord
from media_house.modules.opportunity_engine.application.speech_brief import speech_brief
from media_house.modules.opportunity_engine.domain.brief_tables import parse_brief_tables


def test_notes_added_to_the_speech_brief_are_read_as_code_and_address() -> None:
    words = [
        TimedWord(w, i * 0.4, i * 0.4 + 0.3) for i, w in enumerate(["Das", "ist", "der", "Test"])
    ]
    brief = (
        speech_brief(words, ()) + "\nGutscheincode 5MESCYT: 5 % sparen. Shop: pyroteam-store.de\n"
    )
    tables = parse_brief_tables(brief, set())
    assert tables.codes == ("5MESCYT",)
    assert tables.urls == ("pyroteam-store.de",)
    assert "SPRECHTEXT" in brief  # the take's own scenes are still there
