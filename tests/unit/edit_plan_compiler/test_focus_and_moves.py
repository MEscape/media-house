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

    def test_a_clip_placed_whole_beside_the_talk_gets_no_push(self) -> None:
        video = [clip("a", 0, 20), clip("outro", 20, 26, asset="third-party")]
        moved = {v.item_id: v for v in camera_arcs(video, 1.15, Fraction(9), FPS)}
        assert moved["a"].reframe  # the talking head breathes
        assert not moved["outro"].reframe  # a landscape clip keeps its fill, no push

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

    def test_a_framing_step_lands_with_a_figure_that_lands_close_to_it(self) -> None:
        video = [clip("a", 0, 14)]
        (plain,) = camera_arcs(video, 1.0, Fraction(0), FPS, 0.08)
        first = next(k for k in plain.reframe[0].keys[1:] if k.interpolation == "hold")
        due = float(fr(first.source_time) - 100)
        landing = Fraction(round((due + 0.4) * 10), 10)  # a figure lands 0.4 s after the step
        (synced,) = camera_arcs(video, 1.0, Fraction(0), FPS, 0.08, 1.0, [landing])
        step = next(k for k in synced.reframe[0].keys[1:] if k.interpolation == "hold")
        assert abs(float(fr(step.source_time) - 100) - float(landing)) <= 1 / 30
        far = [Fraction(5, 1) + Fraction(due).limit_denominator(10) + 2]  # out of reach
        (alone,) = camera_arcs(video, 1.0, Fraction(0), FPS, 0.08, 1.0, far)
        assert alone.reframe[0].keys[1:3] == plain.reframe[0].keys[1:3]

    def test_a_short_steps_its_framing_more_often_with_a_smaller_punch_scale(self) -> None:
        video = [clip("a", 0, 14)]
        (wide,) = camera_arcs(video, 1.0, Fraction(0), FPS, 0.08)
        (quick,) = camera_arcs(video, 1.0, Fraction(0), FPS, 0.08, 0.75)
        count = lambda v: len([k for k in v.reframe[0].keys[1:] if k.interpolation == "hold"])  # noqa: E731
        assert count(quick) > count(wide)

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


def test_a_floating_screen_card_blurs_the_picture_behind_it() -> None:
    main = clip("a", 0, 10)
    (card,) = frame_screens(
        [clip("s", 3, 6, layer=1, asset="screen")], {"screen": (0.1, 0.1, 0.8, 0.8)}, "card", FPS
    )
    first, _ = focus_blur([main, card], [], 0.0, FPS, card_blur=9.0)
    assert [k.size for k in first.blur] == [0.0, 9.0, 9.0, 0.0]
    assert float(fr(first.blur[0].source_time) - 100) == 3.0


def test_without_a_card_blur_a_screen_card_leaves_the_picture_sharp() -> None:
    main = clip("a", 0, 10)
    (card,) = frame_screens(
        [clip("s", 3, 6, layer=1, asset="screen")], {"screen": (0.1, 0.1, 0.8, 0.8)}, "card", FPS
    )
    first, _ = focus_blur([main, card], [], 0.0, FPS)
    assert first.blur == ()


class TestScreenLooks:
    def test_a_short_screen_stays_one_slow_push(self) -> None:
        (v,) = frame_screens(
            [clip("s", 0, 1.0, layer=1, asset="screen")],
            {"screen": (0.0, 0.1, 1.0, 0.8)},
            "crop",
            FPS,
        )
        assert len(v.reframe[0].keys) == 2

    def test_a_long_screen_gets_quick_looks_closer_with_increasing_times(self) -> None:
        (v,) = frame_screens(
            [clip("s", 0, 6.0, layer=1, asset="screen")],
            {"screen": (0.0, 0.1, 1.0, 0.8)},
            "crop",
            FPS,
        )
        keys = v.reframe[0].keys
        times = [float(fr(k.source_time) - 100) for k in keys]
        assert times == sorted(set(times))
        zooms = [zoom_of(k.w) for k in keys]
        assert max(zooms) / min(zooms) > 1.15  # the page gets bigger for a moment
        assert sum(1 for a, b in pairwise(zooms) if b > a * 1.1) >= 2  # and more than once


def test_the_page_style_crops_the_page_whole_and_narrows_it_for_a_look_closer() -> None:
    (v,) = frame_screens(
        [clip("s", 0, 6.0, layer=1, asset="screen")], {"screen": (0.0, 0.1, 1.0, 0.8)}, "page", FPS
    )
    (reframe,) = v.reframe
    assert reframe.strategy == "screen_page"
    first = reframe.keys[0]
    assert (first.x, first.y, first.w, first.h) == (0.0, 0.1, 1.0, 0.8)  # the whole page
    assert any(k.w < 0.9 for k in reframe.keys)  # and a narrower window: the text grows


def test_the_compiler_config_accepts_the_page_screen_style() -> None:
    from media_house.modules.edit_plan_compiler.domain.profile import CompilerConfig

    CompilerConfig(screen_style="page").check()


def test_the_fill_style_covers_the_portrait_frame_and_pans_across_the_page() -> None:
    (v,) = frame_screens(
        [clip("s", 0, 6.0, layer=1, asset="screen")], {"screen": (0.0, 0.1, 1.0, 0.8)}, "fill", FPS
    )
    (reframe,) = v.reframe
    assert reframe.strategy == "screen_fill"
    first = reframe.keys[0]
    # the window has the frame's own shape: 9:16 cut from a 16:9 recording, the page's full height
    assert first.h == 0.8 and abs(first.w - 0.8 * (9 / 16) / (16 / 9)) < 1e-4
    lefts = [k.x for k in reframe.keys]
    assert lefts[-1] > lefts[0] + 0.1  # it pans from the picture to the title and price
    assert all(0.0 <= k.x and k.x + k.w <= 1.0 + 1e-6 for k in reframe.keys)  # never off the page


def test_the_compiler_config_accepts_the_fill_screen_style() -> None:
    from media_house.modules.edit_plan_compiler.domain.profile import CompilerConfig

    CompilerConfig(screen_style="fill").check()


def test_a_rendered_stage_covers_its_spans_frame_aligned() -> None:
    from media_house.modules.edit_plan_compiler.domain.focus import stage_plate

    plate = AssetFacts(asset_id="stage", exists=True, duration=Rational(60, 1))
    first, second = stage_plate(plate, [(0.0, 10.02), (12.5, 70.0)], FPS)
    assert (first.layer, first.asset_id, first.start_frame, first.end_frame) == (1, "stage", 0, 301)
    assert fr(first.source_start) == fr(first.timeline_start)  # the plate runs on timeline time
    assert second.end_frame == 1800  # never beyond the plate


def test_over_a_stage_only_full_frame_graphics_stay() -> None:
    from media_house.modules.edit_plan_compiler.domain.engine import _clear_stage

    kept = _clear_stage(
        (
            overlay("tag", "price_tag", 2, 4, "callout_left"),
            overlay("table", "comparison", 3, 8, FULL_FRAME_ZONE),
            overlay("late", "price_tag", 40, 42, "callout_left"),
        ),
        ((0.0, 30.0),),
    )
    assert [o.item_id for o in kept] == ["table", "late"]


def test_over_a_stage_a_generic_price_punch_gives_way_to_the_brochures_own_price() -> None:
    from media_house.modules.edit_plan_compiler.domain.engine import _clear_stage

    kept = _clear_stage(
        (
            overlay("short:punch:product:p1:preis", "callout", 2, 4, FULL_FRAME_ZONE),
            overlay("short:punch:product:p1:neu", "callout", 5, 7, FULL_FRAME_ZONE),
            overlay("short:punch:product:p2:preis", "callout", 40, 42, FULL_FRAME_ZONE),
        ),
        ((0.0, 30.0),),
    )
    assert [o.item_id for o in kept] == [
        "short:punch:product:p1:neu",
        "short:punch:product:p2:preis",
    ]


def test_an_end_screen_touching_the_stage_stays() -> None:
    from media_house.modules.edit_plan_compiler.domain.engine import _clear_stage

    kept = _clear_stage((overlay("end", "end_screen", 29.98, 50, "card_safe"),), ((0.0, 30.0),))
    assert [o.item_id for o in kept] == ["end"]


def test_over_a_stage_a_decorative_scene_gives_way_but_facts_stay() -> None:
    from media_house.modules.edit_plan_compiler.domain.engine import _clear_stage

    kept = _clear_stage(
        (
            overlay("scene:0:keyword:detector", "scene", 0.3, 5.8, FULL_FRAME_ZONE),
            overlay("scene:1:search:detector", "scene", 6, 9, FULL_FRAME_ZONE),
            overlay("scene:2:date_chip:detector", "scene", 10, 12, FULL_FRAME_ZONE),
            overlay("scene:4:split_compare:opp_1", "scene", 14, 20, FULL_FRAME_ZONE),
        ),
        ((0.0, 30.0),),
    )
    # the address, the date and the comparison are facts the brochure does not print
    assert [o.item_id for o in kept] == [
        "scene:1:search:detector",
        "scene:2:date_chip:detector",
        "scene:4:split_compare:opp_1",
    ]


def test_the_werbung_label_stays_over_a_stage() -> None:
    from media_house.modules.edit_plan_compiler.domain.engine import _clear_stage

    kept = _clear_stage(
        (overlay("brand:sponsor:0", "sponsor_label", 0, 30, "top_right"),), ((0.0, 30.0),)
    )
    assert [o.item_id for o in kept] == ["brand:sponsor:0"]
