"""The sponsor label stays above full-frame effect layers (cinema bars, a recap's ground)."""

from media_house.modules.edit_plan_compiler.domain.engine import _place
from media_house.modules.edit_plan_compiler.domain.values import OVERLAY_ZONE, TrackRole
from tests.unit.edit_plan_compiler.test_focus_and_moves import overlay


def test_a_label_that_starts_first_is_not_covered_by_a_full_frame_effect_layer() -> None:
    label = overlay("label", "sponsor_label", 0, 120)
    bars = overlay("bars", "scene", 40, 52, OVERLAY_ZONE)

    _, placed, _, tracks = _place((), (label, bars), ())

    role = {t.track_id: t.role for t in tracks}
    order = {t.track_id: t.index for t in tracks}
    by_id = {o.item_id: o for o in placed}
    assert role[by_id["bars"].track_id] is TrackRole.COVER
    assert role[by_id["label"].track_id] is TrackRole.GRAPHICS
    assert order[by_id["label"].track_id] > order[by_id["bars"].track_id]  # higher = on top
