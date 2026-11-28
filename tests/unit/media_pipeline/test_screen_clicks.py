"""A click on the recorded shop is heard only where the edit shows that second."""

from types import SimpleNamespace
from typing import Any

from media_house.core.domain import Rational
from media_house.modules.media_pipeline.application.edit_view import ViewClip
from media_house.modules.media_pipeline.application.layer4_inputs import screen_click_events


def _clip(asset: str, src0: int, src1: int, at: int, layer: int = 1) -> ViewClip:
    return ViewClip(
        clip_id=f"c{at}",
        asset_id=asset,
        source_start=Rational(src0, 1),
        source_end=Rational(src1, 1),
        timeline_start=Rational(at, 1),
        layer=layer,
    )


def test_clicks_map_to_the_timeline_where_the_recording_is_shown() -> None:
    view: Any = SimpleNamespace(clips=[_clip("scr", 60, 66, 100), _clip("cam", 0, 200, 0, 0)])
    events = screen_click_events(view, [("scr", 64.0), ("scr", 90.0), ("cam", 5.0)])
    assert [
        (e.kind, float(e.timeline_at.numerator / e.timeline_at.denominator)) for e in events
    ] == [
        ("ui_click", 104.0),
        ("ui_click", 5.0),
    ]
