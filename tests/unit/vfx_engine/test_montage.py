"""The firework montage: its cuts accelerate, open calm and end on the boldest moment."""

import pytest

from media_house.modules.vfx_engine.domain.montage import (
    STAGES,
    Moment,
    cut_list,
    total_beats,
    unsteadiness,
)


def _moments(n: int = 20) -> list[Moment]:
    return [Moment(start=i * 0.6, length=1.2, score=i / n) for i in range(n)]


def test_length_is_the_beats_at_the_tempo() -> None:
    cuts = cut_list(_moments(), bpm=120)
    assert len(cuts) == sum(n for _, n in STAGES) + 1
    assert sum(c.length for c in cuts) == pytest.approx(total_beats() * 0.5, abs=0.05)


def test_slices_accelerate_and_the_last_is_held() -> None:
    cuts = cut_list(_moments(), bpm=120)
    lengths = [c.length for c in cuts[:-1]]
    assert lengths == sorted(lengths, reverse=True)
    assert cuts[-1].length > cuts[-2].length


def test_opens_calm_and_closes_on_the_boldest() -> None:
    moments = _moments()
    cuts = cut_list(moments, bpm=120, order="score")
    assert cuts[0].start == min(moments, key=lambda m: m.score).start
    assert cuts[-1].start == max(moments, key=lambda m: m.score).start


def test_zoom_alternates_and_stages_flash() -> None:
    cuts = cut_list(_moments(), bpm=120, order="score")
    assert cuts[0].zoom_to > cuts[0].zoom_from  # a push-in
    assert cuts[1].zoom_to < cuts[1].zoom_from  # a pull-out
    first_of_stages = [0, 4, 10, 18]
    assert all(cuts[i].flash for i in first_of_stages) and cuts[-1].flash
    assert not cuts[1].flash


def test_a_few_moments_are_reused_not_refused() -> None:
    assert len(cut_list(_moments(3), bpm=120)) == len(cut_list(_moments(20), bpm=120))


def test_refuses_without_footage_or_tempo() -> None:
    with pytest.raises(ValueError, match="footage"):
        cut_list([], bpm=120)
    with pytest.raises(ValueError, match="tempo"):
        cut_list(_moments(), bpm=0)


def test_a_hand_that_has_just_started_is_less_steady_than_a_smooth_pan() -> None:
    shaky = [0.30, 0.05, 0.28, 0.02, 0.31, 0.04, 0.29, 0.03]  # jerking
    pan = [0.12] * 8  # a smooth pan: motion, but no jitter

    a = unsteadiness(shaky + pan, 2.0, 0.0, 4.0)
    b = unsteadiness(shaky + pan, 2.0, 4.0, 8.0)

    assert a is not None and b is not None and a > 3 * b


def test_a_window_the_curve_does_not_cover_has_no_steadiness() -> None:
    assert unsteadiness([0.1] * 10, 2.0, 20.0, 22.0) is None


def test_the_last_shot_of_the_progress_order_is_the_boldest_of_the_end() -> None:
    moments = _moments()
    cuts = cut_list(moments, bpm=120)
    tail = sorted(moments, key=lambda m: m.start)[len(moments) * 2 // 3 :]
    assert cuts[-1].start == max(tail, key=lambda m: m.score).start


def _spread(n: int, source: int = 0) -> list[Moment]:
    return [
        Moment(start=2.0 + i * 1.5, length=1.2, score=0.5 + (i % 3) / 10, source=source)
        for i in range(n)
    ]


def test_progress_order_never_jumps_back_within_a_recording() -> None:
    cuts = cut_list(_spread(30), bpm=120)
    starts = [c.start for c in cuts[:-1]]
    assert starts == sorted(starts)


def test_progress_switches_framing_every_slice() -> None:
    cuts = cut_list(_spread(30), bpm=120)
    framings = [(c.zoom_from, c.anchor) for c in cuts]
    assert all(a != b for a, b in zip(framings, framings[1:], strict=False))


def test_progress_alternates_between_recordings() -> None:
    cuts = cut_list(_spread(20, 0) + _spread(20, 1), bpm=120)
    assert {c.source for c in cuts} == {0, 1}
    assert all(a.source != b.source for a, b in zip(cuts, cuts[1:], strict=False))
