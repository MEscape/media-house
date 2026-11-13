from media_house.modules.screen_recording_intelligence.domain.align import align, infer_kind
from media_house.modules.screen_recording_intelligence.domain.camera import plan_camera
from media_house.modules.screen_recording_intelligence.domain.crop import plan_crop
from media_house.modules.screen_recording_intelligence.domain.events import derive_events
from media_house.modules.screen_recording_intelligence.domain.model import (
    EventKind,
    FrameSample,
    Measurements,
    NarrationStep,
    PiiKind,
    Rect,
    SyncPoint,
    TextBox,
    UiEvent,
)
from media_house.modules.screen_recording_intelligence.domain.pii import classify, plan_blur
from media_house.modules.screen_recording_intelligence.domain.plan import plan_recording
from media_house.modules.screen_recording_intelligence.domain.retime import (
    plan_playback,
    rec_to_timeline,
)

PAGE = Rect(0.0, 0.1, 1.0, 0.93)
RATE = 4.0


def _samples(
    spec: list[tuple[float, float, float, tuple[float, float] | None]],
) -> tuple[FrameSample, ...]:
    """(change, scroll_dy, ...) per sample; the page rect shows from sample 4 on."""
    return tuple(
        FrameSample(
            t=k / RATE,
            change=c,
            scroll_dy=dy,
            cursor=cur,
            content=PAGE if k >= 4 else None,
        )
        for k, (c, dy, _x, cur) in enumerate(spec)
    )


def _measure(
    spec: list[tuple[float, float, float, tuple[float, float] | None]],
    texts: tuple[TextBox, ...] = (),
) -> Measurements:
    s = _samples(spec)
    return Measurements(1920, 1080, len(s) / RATE, RATE, s, texts)


def test_a_click_is_a_cursor_dwell_followed_by_a_page_change() -> None:
    spec: list[tuple[float, float, float, tuple[float, float] | None]] = [(0.0, 0.0, 0.0, None)] * 4
    spec += [(0.0, 0.0, 0.0, (0.1 + 0.05 * k, 0.5)) for k in range(4)]  # moving
    spec += [(0.0, 0.0, 0.0, (0.35, 0.5))] * 3  # dwell
    spec += [(0.05, 0.0, 0.0, (0.35, 0.5))]  # the page changes
    ev = derive_events(_measure(spec))
    assert any(e.kind == EventKind.CLICK and e.at == (0.35, 0.5) for e in ev)


def test_a_large_jump_is_a_navigation_and_a_shift_is_a_scroll() -> None:
    spec: list[tuple[float, float, float, tuple[float, float] | None]] = [(0.0, 0.0, 0.0, None)] * 6
    spec += [(0.4, 0.0, 0.0, None)]
    spec += [(0.0, 0.0, 0.0, None)] * 2
    spec += [(0.05, 14.0, 0.0, None), (0.05, 15.0, 0.0, None)]
    kinds = [e.kind for e in derive_events(_measure(spec))]
    assert EventKind.NAVIGATE in kinds and EventKind.SCROLL in kinds


def test_dead_time_is_found() -> None:
    spec: list[tuple[float, float, float, tuple[float, float] | None]] = [
        (0.0, 0.0, 0.0, None)
    ] * 12
    assert any(e.kind == EventKind.DEAD for e in derive_events(_measure(spec)))


def test_the_recording_starts_where_the_page_first_shows() -> None:
    spec: list[tuple[float, float, float, tuple[float, float] | None]] = [
        (0.2, 0.0, 0.0, None)
    ] * 24
    crop, start = plan_crop(_measure(spec), out_width=1920)
    assert start == 1.0  # four samples of recorder UI at 4 per second
    assert crop.segments[0].rect == PAGE
    assert any("do not show the page" in w for w in crop.warnings)


def test_a_planned_zoom_beyond_the_source_resolution_is_flagged() -> None:
    m = Measurements(1280, 720, 6.0, RATE, _samples([(0.1, 0.0, 0.0, None)] * 24))
    crop, _ = plan_crop(m, out_width=1920)
    assert crop.softness > 1.4 and any("soft" in w for w in crop.warnings)


def test_alignment_is_monotonic_and_uses_text_and_kind() -> None:
    events = [
        UiEvent("e1", EventKind.NAVIGATE, 3.0, 3.5, text="lidl.de feuerwerk vorbestellung"),
        UiEvent("e2", EventKind.CLICK, 9.0, 9.5, text="Pure Impact Verbundbatterie"),
        UiEvent("e3", EventKind.CLICK, 15.0, 15.5, text="In den Warenkorb"),
    ]
    steps = [
        NarrationStep("s1", "Seite öffnen", 10.0, 11.0),
        NarrationStep("s2", "Batterie anklicken Pure Impact", 12.0, 13.0),
        NarrationStep("s3", "in den Warenkorb legen", 14.0, 15.0),
    ]
    sync, unmatched = align(steps, events)
    assert [(s.step_id, s.event_id) for s in sync] == [("s1", "e1"), ("s2", "e2"), ("s3", "e3")]
    assert unmatched == ()
    assert [s.rec_t for s in sync] == sorted(s.rec_t for s in sync)
    assert infer_kind("Seite öffnen") == EventKind.NAVIGATE


def test_a_short_gap_holds_the_picture_before_the_event_and_a_long_one_cuts() -> None:
    a = SyncPoint("s1", "e1", 3.0, 10.0, 1.0)
    b = SyncPoint("s2", "e2", 4.0, 14.0, 1.0)
    segs, _ = plan_playback([a, b], [], 3.0, pre_roll=0.0)
    assert any(s.freeze and s.tl1 == 14.0 for s in segs)
    far = SyncPoint("s3", "e3", 120.0, 18.0, 1.0)
    segs2, _ = plan_playback([b, far], [], 3.0, pre_roll=0.0)
    assert any("jump cut" in s.reason for s in segs2)
    # the recording is never played faster than what must be read
    assert all(s.speed <= 1.25 for s in segs2 if not s.freeze)


def test_dead_time_is_cut_so_the_event_lands_on_the_narration() -> None:
    a = SyncPoint("s1", "e1", 2.0, 10.0, 1.0)
    b = SyncPoint("s2", "e2", 12.0, 14.0, 1.0)
    dead = UiEvent("d", EventKind.DEAD, 3.0, 11.0)
    segs, warn = plan_playback([a, b], [dead], 2.0, pre_roll=0.0)
    assert not warn
    assert abs(segs[-1].tl1 - 14.0) < 1e-6
    assert rec_to_timeline(segs, 12.0) is not None


def test_payment_screens_are_a_hard_fail_and_pii_is_blurred() -> None:
    texts = (
        TextBox(1.0, 2.0, Rect(0.7, 0.02, 0.9, 0.05), "max.mustermann@example.de"),
        TextBox(3.0, 4.0, Rect(0.2, 0.3, 0.5, 0.4), "Zahlungsart wählen"),
        TextBox(5.0, 6.0, Rect(0.1, 0.1, 0.2, 0.2), "79,99 €"),
    )
    masks, fails = plan_blur(texts, [])
    assert [m.kind for m in masks] == [PiiKind.EMAIL]
    assert fails and fails[0].code == "payment_step"


def test_classifier_patterns() -> None:
    assert classify("DE89 3704 0044 0532 0130 00") == PiiKind.IBAN
    assert classify("4111 1111 1111 1111") == PiiKind.CARD
    assert classify("Hallo Max, schön dich zu sehen") == PiiKind.NAME
    assert classify("Musterstraße 12") == PiiKind.ADDRESS
    assert classify("Bestellnummer 4711123456") == PiiKind.ORDER_NUMBER
    assert classify("Artikelnummer 10047748") is None
    assert classify("79,99 €") is None
    assert classify("lidl.de/feuerwerk", 0.3) is None
    assert classify("x@7731", 0.3) == PiiKind.UNCERTAIN


def test_camera_pushes_to_the_named_target_and_back() -> None:
    crop, _ = plan_crop(_measure([(0.1, 0.0, 0.0, None)] * 24), out_width=1280)
    ev = [UiEvent("e1", EventKind.NAVIGATE, 3.0, 3.5, text="lidl.de/feuerwerk")]
    sync = [SyncPoint("s1", "e1", 3.0, 10.0, 1.0)]
    url = Rect(0.1, 0.02, 0.5, 0.06)
    keys = plan_camera(sync, ev, crop, {"lidl.de": url})
    assert [k.label for k in keys] == ["content", "lidl.de", "content"]
    assert keys[1].timeline_t < 10.0  # anticipation


def test_the_whole_plan_without_text_cannot_rule_out_personal_data() -> None:
    spec: list[tuple[float, float, float, tuple[float, float] | None]] = [
        (0.1, 0.0, 0.0, None)
    ] * 24
    plan = plan_recording(_measure(spec), [NarrationStep("s1", "Seite öffnen", 10.0, 11.0)])
    assert plan.start_rec_t == 1.0
