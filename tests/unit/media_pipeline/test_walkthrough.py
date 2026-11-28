"""A screen recording over a spoken walkthrough plays step by step: each line from the moment
the page shows what it names, never back in time, holding through the pauses."""

from media_house.modules.media_pipeline.domain.auto_brief import (
    Footage,
    Line,
    Role,
    ScreenText,
    _Placed,
    _walkthrough,
)


def test_each_line_starts_where_the_page_shows_what_is_said() -> None:
    rec = Footage(asset_id="rec", name="shop", role=Role.SCREEN, video=True, duration=120.0)
    said = [
        Line(asset_id="cam", start=10.0, end=12.0, text="So sieht das Ganze aus."),
        Line(asset_id="cam", start=13.0, end=16.0, text="Alle Neuheiten auf einen Blick."),
        Line(asset_id="cam", start=16.5, end=19.0, text="Dann in den Warenkorb legen."),
    ]
    texts = [
        ScreenText(text="Neuheiten 2026", shot=0, y0=0.3, y1=0.4, first=30.0),
        ScreenText(text="In den Warenkorb", shot=0, y0=0.5, y1=0.6, first=70.0),
        ScreenText(text="Neuheiten 2026", shot=0, y0=0.3, y1=0.4, first=90.0),
    ]
    covers = _walkthrough(_Placed(rec, 0, 0.0, "walkthrough", until=2), said, texts)
    starts = [c.footage_start for c in covers]
    assert starts[1] == 29.4 and starts[2] == 69.4  # the page shows it, a little lead
    assert covers[0].end == 13.0 and covers[1].end == 16.5  # held through the pauses


def test_private_and_foreign_ranges_are_never_shown_and_unrelated_lines_stay_on_the_speaker() -> (
    None
):
    rec = Footage(
        asset_id="rec", name="shop", role=Role.SCREEN, video=True, duration=200.0,
        unusable=((40.0, 60.0),),  # another window in front, e.g. an editor
    )  # fmt: skip
    said = [
        Line(asset_id="cam", start=0.0, end=2.0, text="Schauen wir in den Warenkorb."),
        Line(asset_id="cam", start=3.0, end=6.0, text="Die Medusa kostet 16,95 Euro."),
        Line(asset_id="cam", start=7.0, end=9.0, text="Ich finde die richtig gut."),
        Line(asset_id="cam", start=10.0, end=12.0, text="Mein Opa hatte früher einen Hund."),
        Line(asset_id="cam", start=13.0, end=16.0, text="Dann die Orchid für 16,95 Euro."),
    ]
    texts = [
        ScreenText(text="Argento Medusa 13-Schuss", shot=0, y0=0.3, y1=0.4, first=30.0),
        ScreenText(text="Argento Orchid 13-Schuss", shot=0, y0=0.3, y1=0.4, first=45.0),  # hidden
        ScreenText(text="Argento Orchid 13-Schuss", shot=0, y0=0.3, y1=0.4, first=70.0),
    ]
    covers = _walkthrough(_Placed(rec, 0, 0.0, "walkthrough", until=4), said, texts)
    over = [c.start for c in covers]
    assert 10.0 not in over  # two lines after the last match: back to the speaker
    assert all(not (c.footage_start < 60.0 and c.footage_start + c.seconds > 40.0) for c in covers)
    assert next(c for c in covers if c.start == 13.0).footage_start == 69.4


def test_a_line_naming_a_product_shows_that_products_page() -> None:
    from media_house.modules.media_pipeline.domain.auto_brief import _product_pages

    rec = Footage(
        asset_id="rec", name="shop", role=Role.SCREEN, video=True, duration=300.0,
        unusable=((100.0, 120.0),),
        pages=(("orchid", 50.0, 70.0), ("schrreckschrauben", 95.0, 140.0)),
    )  # fmt: skip
    said = [
        Line(asset_id="cam", start=0.0, end=3.0, text="Dann die Orchid für 16,95 Euro."),
        Line(asset_id="cam", start=4.0, end=8.0, text="Mein Opa hatte einen Hund."),
        Line(asset_id="cam", start=9.0, end=12.0, text="Wer braucht Schreckschrauben?"),
        Line(asset_id="cam", start=13.0, end=15.0, text="Die Orchid noch einmal."),
    ]
    covers = _product_pages(_Placed(rec, 0, 0.0, "pages", until=3), said)
    # the second page plays until the range that must not be shown begins; Orchid shows once
    assert [(c.start, c.footage_start) for c in covers] == [(0.0, 51.5), (9.0, 96.5)]
    assert covers[1].footage_start + covers[1].seconds <= 100.0


def test_a_name_written_as_one_word_is_found_when_said_as_two() -> None:
    from media_house.modules.media_pipeline.domain.auto_brief import _names_in

    assert _names_in("80 Böller, Super Böller 2 von Funke.", "superböller")
    assert _names_in("Und die Titan Balls dazu.", "titanball")
    assert not _names_in("Super Sache, die Böller.", "superböller")
