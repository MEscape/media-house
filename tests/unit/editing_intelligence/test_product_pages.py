"""A cover of a passage that names an article shows that article's page."""

from media_house.modules.editing_intelligence.domain.product_pages import (
    ProductPage,
    distinctive_words,
    named_pages,
)

PAGES = [
    ProductPage("scr", "Albert Asoka 7-Schuss-Feuerwerk-Batterie", 22.0, 38.0),
    ProductPage("scr", "Albert Aidos 7-Schuss-Feuerwerk-Batterie", 62.0, 88.0),
    ProductPage("scr", "Argento Agathia 10-Schuss-Feuerwerk-Batterie", 632.0, 648.0),
    ProductPage("scr", "Argento Mephisto 10-Schuss-Feuerwerk-Batterie", 704.0, 710.0),
    ProductPage("scr", "Pyroland Crackling Beam 3er Schachtel", 132.0, 152.0),
]


def test_the_distinctive_words_leave_out_maker_and_kind() -> None:
    assert distinctive_words("Argento Agathia 10-Schuss-Feuerwerk-Batterie") == ("agathia",)
    assert distinctive_words("Pyroland Crackling Beam 3er Schachtel") == ("crackling", "beam")


def test_a_named_article_is_found_even_when_whisper_spells_it_differently() -> None:
    assert [
        p.name.split()[1] for p in named_pages("Albert Alpha, Ion, Eidos und Ahsoka", PAGES)
    ] == [
        "Asoka",
        "Aidos",
    ]


def test_the_page_of_another_article_is_not_the_named_one() -> None:
    (page,) = named_pages("Und die Mephisto. Die kosten auch jeweils 9,95 Euro.", PAGES)
    assert page.start == 704.0  # not Agathia's 632


def test_a_passage_naming_nothing_finds_no_page() -> None:
    assert named_pages("Die kosten je 4,50 Euro.", PAGES) == []


def _piece(text: str, start: float, end: float):  # type: ignore[no-untyped-def]
    from types import SimpleNamespace

    unit = SimpleNamespace(
        unit=SimpleNamespace(text=text), extent=SimpleNamespace(start=start, end=end)
    )
    return SimpleNamespace(units=[unit])


def test_a_screen_over_speech_is_moved_to_the_page_of_the_named_article() -> None:
    from fractions import Fraction

    from media_house.modules.editing_intelligence.domain.wishes import _page_for

    piece = _piece("Und die Mephisto. Die kosten auch jeweils 9,95 Euro.", 100, 105)
    # the wish was made for the Agathia page (633 s): the speech names Mephisto
    shown = _page_for(piece, Fraction(100), Fraction(105), Fraction(633), PAGES, "scr")  # type: ignore[arg-type]
    assert shown is not None and shown[0] == Fraction(704) + 1  # Mephisto's page, once loaded


def test_a_screen_showing_an_article_the_speech_does_not_name_is_left_out() -> None:
    from fractions import Fraction

    from media_house.modules.editing_intelligence.domain.wishes import _page_for

    piece = _piece("Die kosten auch jeweils 9,95 Euro.", 100, 103)
    assert _page_for(piece, Fraction(100), Fraction(103), Fraction(633), PAGES, "scr") is None  # type: ignore[arg-type]
    # not on any article's page: stays as wished
    assert _page_for(piece, Fraction(100), Fraction(103), Fraction(5), PAGES, "scr") is not None  # type: ignore[arg-type]
