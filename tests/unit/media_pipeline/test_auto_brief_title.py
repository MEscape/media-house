"""The words that open the video come from the script's own request before its file heading."""

from media_house.modules.media_pipeline.application.auto_brief import _title


def test_asked_for_title_text_beats_the_document_heading() -> None:
    script = (
        "# Transcript: Kanal x Marke - Shop KW46\n\n## S01\n"
        "Absicht: Schneller Einstieg. Titeltext ab Frame 1: „KANAL MARKE ONLINE“.\n"
    )
    assert _title(script) == "KANAL MARKE ONLINE"


def test_the_heading_is_the_fallback_without_its_label() -> None:
    assert _title("# Transcript: Kanal x Marke\n\nText") == "Kanal x Marke"
    assert _title("kein Titel") == ""


def test_a_title_the_card_cannot_draw_loses_its_last_words() -> None:
    script = "Titeltext ab Frame 1: „KANAL MARKE ONLINE VORBESTELLEN JETZT HEUTE“"
    assert _title(script) == "KANAL MARKE ONLINE VORBESTELLEN JETZT"
