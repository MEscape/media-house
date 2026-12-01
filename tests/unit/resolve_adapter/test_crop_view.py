from dataclasses import replace
from fractions import Fraction

import pytest

from media_house.core.domain import Rational
from media_house.modules.resolve_adapter.application.views import to_facts
from media_house.modules.timeline_builder.domain.model import CropKeyframe, CropPlan
from tests.unit.resolve_adapter import fixtures as f
from tests.unit.timeline_builder import fixtures as bf


def _key(frame: int, x: float, w: float, h: float) -> CropKeyframe:
    return CropKeyframe(
        source_time=Rational(frame, 25),
        timeline_time=Rational(frame, 25),
        timeline_frame=frame,
        x=x,
        y=0.0,
        w=w,
        h=h,
        interpolation="linear",
    )


def test_a_camera_beat_zooms_inside_the_window_whatever_its_analysis_is_called() -> None:
    t = bf.built()
    track = next(tr for tr in t.tracks if tr.video)
    clip = track.video[0]
    a, b = clip.start_frame, clip.end_frame
    window = CropPlan(
        crop_id="w", target="9:16", recommendation_id="fr_1", analysis_id="fr_x",
        strategy="track", keys=(_key(a, 0.3, 0.316, 1.0), _key(b, 0.3, 0.316, 1.0)),
    )  # fmt: skip
    beats = CropPlan(
        crop_id="c", target="source", recommendation_id=f"camera:{clip.clip_id}",
        analysis_id="beats:1.3:7/5", strategy="camera",
        keys=(_key(a, 0.0, 1.0, 1.0), _key(b, 0.1, 0.77, 0.77)),
    )  # fmt: skip
    moved = replace(track, video=(replace(clip, crops=(beats, window)), *track.video[1:]))
    timeline = replace(t, tracks=tuple(moved if tr is track else tr for tr in t.tracks))

    fact = next(c for c in to_facts(timeline, name=f.NAME).clips if c.clip_id == clip.clip_id)

    assert fact.crop is not None
    assert abs(fact.crop.w - 0.316) < 1e-6  # the 9:16 window, not the beat's frame
    assert fact.crop.motion  # the beat is the move inside it


def test_a_clip_at_normal_speed_fills_its_slot_whatever_its_source_times_round_to() -> None:
    t = bf.built()
    fps = Fraction(t.settings.frame_rate.numerator, t.settings.frame_rate.denominator)
    track = next(tr for tr in t.tracks if tr.video)
    clip = track.video[0]
    assert clip.source is not None and clip.time_map is None
    slot = clip.end_frame - clip.start_frame
    out = (slot - Fraction(3, 5)) / fps  # rounds to one frame short of the slot
    short = replace(
        clip.source,
        source_in=Rational(0, 1),
        source_in_frame=0,
        source_out=Rational(out.numerator, out.denominator),
    )
    moved = replace(track, video=(replace(clip, source=short), *track.video[1:]))
    timeline = replace(t, tracks=tuple(moved if tr is track else tr for tr in t.tracks))

    fact = next(c for c in to_facts(timeline, name=f.NAME).clips if c.clip_id == clip.clip_id)

    assert fact.source_frames == slot


@pytest.mark.parametrize("offset", [Rational(1, 50), Rational(3, 50)])
@pytest.mark.parametrize("source_rate", [Rational(25, 1), Rational(30, 1)])
@pytest.mark.parametrize("duration", [Rational(101, 25), Rational(201, 50)])
def test_normal_speed_audio_fills_its_slot_after_rounding(
    offset: Rational, source_rate: Rational, duration: Rational
) -> None:
    timeline = bf.built()
    track = next(tr for tr in timeline.tracks if tr.audio)
    clip = track.audio[0]
    assert clip.source is not None
    start = Fraction(offset.numerator, offset.denominator)
    end = start + Fraction(duration.numerator, duration.denominator)
    source = replace(clip.source, source_in=Rational(0, 1), source_out=duration)
    moved = replace(
        track,
        audio=(
            replace(
                clip,
                source=source,
                timeline_start=offset,
                timeline_end=Rational(end.numerator, end.denominator),
            ),
            *track.audio[1:],
        ),
    )
    timeline = replace(
        timeline,
        tracks=tuple(moved if tr is track else tr for tr in timeline.tracks),
        sources=tuple(
            replace(media, frame_rate=source_rate) if media.source_id == source.source_id else media
            for media in timeline.sources
        ),
    )

    fact = next(c for c in to_facts(timeline, name=f.NAME).clips if c.clip_id == clip.clip_id)

    fps = Fraction(timeline.settings.frame_rate.numerator, timeline.settings.frame_rate.denominator)
    file_fps = Fraction(source_rate.numerator, source_rate.denominator)
    expected = int(Fraction(fact.frames) * file_fps / fps + Fraction(1, 2))
    assert fact.source_frames == expected
    assert fact.start_frame == int(start * fps + Fraction(1, 2))
    assert fact.end_frame == int(end * fps + Fraction(1, 2))


def test_retimed_audio_keeps_its_source_span() -> None:
    timeline = bf.built()
    track = next(tr for tr in timeline.tracks if tr.audio)
    clip = track.audio[0]
    assert clip.source is not None
    source = replace(clip.source, source_in=Rational(0, 1), source_out=Rational(8, 1))
    moved = replace(track, audio=(replace(clip, source=source, speed=Rational(2, 1)),))
    timeline = replace(
        timeline, tracks=tuple(moved if tr is track else tr for tr in timeline.tracks)
    )

    fact = next(c for c in to_facts(timeline, name=f.NAME).clips if c.clip_id == clip.clip_id)

    assert fact.source_frames == 200
    assert fact.frames == 100
    assert fact.retime is not None


def test_a_screen_page_is_a_cropped_card_whose_look_closer_keys_are_zooms() -> None:
    t = bf.built()
    track = next(tr for tr in t.tracks if tr.video)
    clip = track.video[0]
    a, b = clip.start_frame, clip.end_frame
    mid = (a + b) // 2
    page = CropPlan(
        crop_id="p", target="source", recommendation_id=f"screen_page:{clip.clip_id}",
        analysis_id="screen_page", strategy="screen_page",
        keys=(_key(a, 0.0, 1.0, 0.8), _key(mid, 0.1, 0.8, 0.64), _key(b, 0.1, 0.8, 0.64)),
    )  # fmt: skip
    moved = replace(track, video=(replace(clip, crops=(page,)), *track.video[1:]))
    timeline = replace(t, tracks=tuple(moved if tr is track else tr for tr in t.tracks))

    fact = next(c for c in to_facts(timeline, name=f.NAME).clips if c.clip_id == clip.clip_id)

    assert fact.crop is not None and fact.crop.page
    assert fact.crop.card == (0.0, 0.0, 1.0, 0.8)  # the whole page window is cut out
    sizes = [k.size for k in fact.crop.motion]
    assert sizes[0] == 1.0 and abs(sizes[1] - 1.25) < 1e-6  # then the look closer


def test_a_filling_page_pans_its_cropped_window_and_zooms_about_the_centre() -> None:
    t = bf.built()
    track = next(tr for tr in t.tracks if tr.video)
    clip = track.video[0]
    a, b = clip.start_frame, clip.end_frame
    mid = (a + b) // 2
    fill = CropPlan(
        crop_id="p", target="source", recommendation_id=f"screen_fill:{clip.clip_id}",
        analysis_id="screen_fill", strategy="screen_fill",
        keys=(_key(a, 0.2, 0.3, 0.8), _key(mid, 0.4, 0.25, 0.64), _key(b, 0.5, 0.3, 0.8)),
    )  # fmt: skip
    moved = replace(track, video=(replace(clip, crops=(fill,)), *track.video[1:]))
    timeline = replace(t, tracks=tuple(moved if tr is track else tr for tr in t.tracks))

    fact = next(c for c in to_facts(timeline, name=f.NAME).clips if c.clip_id == clip.clip_id)

    assert fact.crop is not None and fact.crop.page
    xs = [k.x for k in fact.crop.motion]
    assert all(x is not None for x in xs)  # every key says where the window sits
    assert xs[0] == 0.2 and xs[-1] == 0.5  # the first and last window edges (first width kept)
    assert fact.crop.motion[1].size > 1.0  # the narrower middle window is a look closer
