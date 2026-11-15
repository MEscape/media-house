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
