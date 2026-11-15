"""Camera-move rules, focus blur and full-frame backgrounds (pure domain, no fixtures)."""

from fractions import Fraction
from itertools import pairwise

from media_house.core.domain import Rational
from media_house.modules.edit_plan_compiler.domain.facts import AssetFacts
from media_house.modules.edit_plan_compiler.domain.focus import backgrounds, focus_blur
from media_house.modules.edit_plan_compiler.domain.model import OverlayItem, VideoItem
from media_house.modules.edit_plan_compiler.domain.punch import (
    camera_arcs,
    frame_screens,
)
from media_house.modules.edit_plan_compiler.domain.timing import fr
from media_house.modules.edit_plan_compiler.domain.values import (
    FULL_FRAME_ZONE,
    Composite,
    Execution,
    ItemOrigin,
)

FPS = Fraction(30)


def r(value: Fraction | int | float) -> Rational:
    f = Fraction(value)
    return Rational(f.numerator, f.denominator)


def clip(
    item_id: str, start: float, end: float, *, layer: int = 0, asset: str = "talk"
) -> VideoItem:
    return VideoItem(
        item_id=item_id,
        unit_id="u",
        clip_id=item_id,
        track_id="",
        origin=ItemOrigin.EDIT,
        asset_id=asset,
        original_asset_id=asset,
        source_start=r(start + 100),
        source_end=r(end + 100),
        source_start_frame=None,
        timeline_start=r(Fraction(start)),
        timeline_end=r(Fraction(end)),
        start_frame=round(start * 30),
        end_frame=round(end * 30),
        speed=Rational(1, 1),
        layer=layer,
        section_id=None,
        beat_id=None,
    )


def overlay(item_id: str, kind: str, start: float, end: float, zone: str = "") -> OverlayItem:
    return OverlayItem(
        item_id=item_id,
        unit_id="g",
        origin=ItemOrigin.GRAPHICS,
        source_ref=item_id,
        kind=kind,
        track_id="",
        asset_id="mov",
        asset_start_frame=0,
        timeline_start=r(Fraction(start)),
        timeline_end=r(Fraction(end)),
        start_frame=round(start * 30),
        end_frame=round(end * 30),
        composite=Composite.ALPHA_OVER,
        execution=Execution.RENDERED,
        zone=zone,
    )


def zoom_of(key_w: float) -> float:
    return 1 / key_w


class TestCameraArcs:
    def keys_of(self, v):  # (timeline seconds, zoom) of a clip's keys
        start = float(fr(v.timeline_start))
        src = float(fr(v.source_start))
        return [(start + float(fr(k.source_time)) - src, zoom_of(k.w)) for k in v.reframe[0].keys]

    def test_a_cut_inside_a_run_never_changes_the_framing(self) -> None:
        video = [clip(f"c{i}", i * 3.0, i * 3.0 + 3.0) for i in range(8)]
        moved = {v.item_id: v for v in camera_arcs(video, 1.15, Fraction(9), FPS)}
        for a, b in pairwise(video):
            end = self.keys_of(moved[a.item_id])[-1][1]
            start = self.keys_of(moved[b.item_id])[0][1]
            assert abs(end - start) < 0.004  # one key step of a slow path, never a jump

    def test_cut_punch_frames_every_second_clip_tighter_with_varying_strength(self) -> None:
        video = [clip(f"c{i}", i * 2.0, i * 2.0 + 2.0) for i in range(8)]
        plain = {v.item_id: v for v in camera_arcs(video, 1.15, Fraction(9), FPS)}
        punched = {v.item_id: v for v in camera_arcs(video, 1.15, Fraction(9), FPS, 0.08)}
        gains = []
        for i, v in enumerate(video):
            a = self.keys_of(plain[v.item_id])[0][1]
            b = self.keys_of(punched[v.item_id])[0][1]
            if i % 2:
                gains.append(round(b / a - 1, 3))
            else:
                assert abs(a - b) < 1e-3  # the clips between stay on the slow path
        assert min(gains) > 0.05 and max(gains) < 0.11 and len(set(gains)) > 1  # never a metronome

    def test_cut_punch_steps_the_framing_inside_a_long_take_on_frames(self) -> None:
        video = [clip("a", 0, 14)]
        (v,) = camera_arcs(video, 1.0, Fraction(0), FPS, 0.08)
        keys = v.reframe[0].keys
        steps = [k for k in keys[1:] if k.interpolation == "hold"]
        assert 3 <= len(steps) <= 5  # about every 2.4-3.6 s, not at the tail
        for k in steps:
            assert (fr(k.source_time) * FPS).denominator == 1  # on a frame
        sizes = [zoom_of(k.w) for k in keys]
        jumps = [abs(b - a) / a for a, b in pairwise(sizes) if abs(b - a) / a > 0.04]
        assert len(jumps) == len(steps)  # a step at every hold key, smooth everywhere else
        assert len({round(j, 3) for j in jumps}) > 1  # strength varies

    def test_cut_punch_alone_works_without_the_slow_path(self) -> None:
        video = [clip(f"c{i}", i * 2.0, i * 2.0 + 2.0) for i in range(4)]
        moved = {v.item_id: v for v in camera_arcs(video, 1.0, Fraction(0), FPS, 0.1)}
        assert moved["c0"].reframe == () and moved["c2"].reframe == ()
        assert moved["c1"].reframe and moved["c3"].reframe

    def test_the_path_is_slow_and_smooth_and_stays_inside_the_zoom(self) -> None:
        video = [clip(f"c{i}", i * 3.0, i * 3.0 + 3.0) for i in range(10)]
        moved = {v.item_id: v for v in camera_arcs(video, 1.15, Fraction(9), FPS)}
        points = [p for v in video for p in self.keys_of(moved[v.item_id])]
        zooms = [z for _, z in points]
        assert min(zooms) >= 1.05 and max(zooms) <= 1.15 + 1e-3
        assert max(zooms) > 1.12  # it does push in
        for (t0, z0), (t1, z1) in pairwise(points):
            if t1 > t0:
                assert abs(z1 - z0) / (t1 - t0) < 0.05  # at most 5 % of zoom per second

    def test_keys_stay_on_the_clips_frames(self) -> None:
        video = [clip(f"c{i}", i * 2.0, i * 2.0 + 2.0) for i in range(4)]
        for v in camera_arcs(video, 1.15, Fraction(9), FPS):
            for k in v.reframe[0].keys:
                assert fr(v.source_start) <= fr(k.source_time) <= fr(v.source_end) - Fraction(1, 30)

    def test_a_clip_hidden_under_cover_footage_gets_no_move_but_the_path_goes_on(self) -> None:
        video = [
            clip("a", 0, 3),
            clip("b", 3, 6),
            clip("c", 6, 9),
            clip("cover", 2.5, 6.5, layer=1, asset="broll"),
        ]
        moved = {v.item_id: v for v in camera_arcs(video, 1.15, Fraction(9), FPS)}
        assert moved["b"].reframe == ()
        end = self.keys_of(moved["a"])[-1]
        start = self.keys_of(moved["c"])[0]
        assert start[1] > end[1]  # 3 s further along the push, not restarted

    def test_a_new_shot_starts_a_new_run(self) -> None:
        video = [clip("a", 0, 6), clip("b", 6, 12, asset="other")]
        moved = {v.item_id: v for v in camera_arcs(video, 1.15, Fraction(9), FPS)}
        assert abs(self.keys_of(moved["b"])[0][1] - 1.0525) < 1e-3  # the rest level

    def test_a_long_take_turns_back_out(self) -> None:
        (v,) = camera_arcs([clip("a", 0, 30)], 1.15, Fraction(9), FPS)
        zooms = [z for _, z in self.keys_of(v)]
        peak = zooms.index(max(zooms))
        assert 0 < peak < len(zooms) - 1 and zooms[-1] < max(zooms)

    def test_off_without_a_zoom_or_an_arc(self) -> None:
        video = [clip("a", 0, 10)]
        assert camera_arcs(video, 1.0, Fraction(9), FPS) == tuple(video)
        assert camera_arcs(video, 1.15, Fraction(0), FPS) == tuple(video)

    def test_a_card_keeps_the_whole_page_window(self) -> None:
        (v,) = frame_screens(
            [clip("s", 0, 5, asset="screen")], {"screen": (0.1, 0.1, 0.8, 0.8)}, "card", FPS
        )
        (reframe,) = v.reframe
        assert reframe.strategy == "screen_card"
        assert {(k.x, k.y, k.w, k.h) for k in reframe.keys} == {(0.1, 0.1, 0.8, 0.8)}


class TestFocusBlur:
    def test_the_picture_blurs_in_fast_and_out_fast_around_a_focus_graphic(self) -> None:
        video = [clip("a", 0, 10)]
        (v,) = focus_blur(video, [overlay("chart", "chart", 2, 6)], 6.0, FPS)
        times = [float(fr(k.source_time) - 100) for k in v.blur]
        sizes = [k.size for k in v.blur]
        assert times == [2.0, 2.25, 5.8, 6.0]
        assert sizes == [0.0, 6.0, 6.0, 0.0]
        assert [k.interpolation for k in v.blur][1::2] == ["ease_out", "ease_in"]

    def test_small_graphics_and_full_frame_cards_never_blur(self) -> None:
        video = [clip("a", 0, 10)]
        cards = [
            overlay("tag", "price_tag", 1, 3),
            overlay("full", "spec_card", 4, 8, FULL_FRAME_ZONE),
        ]
        (v,) = focus_blur(video, cards, 6.0, FPS)
        assert v.blur == ()


def test_a_counting_figure_beside_the_speaker_never_blurs_the_speaker() -> None:
    video = [clip("a", 0, 10)]
    (v,) = focus_blur(video, [overlay("count", "chart", 2, 6, "callout_right")], 6.0, FPS)
    assert v.blur == ()


def test_each_full_frame_card_gets_its_own_part_of_the_background() -> None:
    footage = AssetFacts(asset_id="bg", exists=True, duration=Rational(200, 1))
    cards = [
        overlay("one", "spec_card", 1, 6, FULL_FRAME_ZONE),
        overlay("two", "spec_card", 10, 15, FULL_FRAME_ZONE),
    ]
    first, second = backgrounds(cards, footage)
    assert (first.layer, first.asset_id) == (1, "bg")
    assert fr(first.source_start) != fr(second.source_start)
    assert fr(second.source_end) - fr(second.source_start) == 5
