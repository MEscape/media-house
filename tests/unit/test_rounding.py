"""The one endpoint-rounding rule every timing layer uses (``shared.types.rounding``)."""

import itertools
from fractions import Fraction

import pytest

from media_house.shared.types.rounding import quantize, quantized_span, round_half_up


class TestRoundHalfUp:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            (Fraction(1, 2), 1),
            (Fraction(3, 2), 2),
            (Fraction(5, 2), 3),  # half-even would give 2
            (Fraction(-1, 2), 0),  # toward +infinity, not away from zero
            (Fraction(-3, 2), -1),
            (Fraction(-5, 2), -2),
            (Fraction(49, 100), 0),
            (Fraction(-51, 100), -1),
            (Fraction(7), 7),
            (0, 0),
        ],
    )
    def test_an_exact_half_goes_up(self, value: Fraction, expected: int) -> None:
        assert round_half_up(value) == expected

    @pytest.mark.parametrize("shift", [-1000, -1, 0, 1, 1000])
    def test_a_shifted_origin_rounds_the_same_way(self, shift: int) -> None:
        for n in range(-20, 21):
            x = Fraction(n, 4)
            assert round_half_up(x + shift) == round_half_up(x) + shift


class TestQuantize:
    def test_a_half_frame_tie_at_30_fps_goes_to_the_later_frame(self) -> None:
        assert quantize(Fraction(1, 60), 30) == 1
        assert quantize(Fraction(5, 60), 30) == 3  # 2.5 frames: half-even would say 2

    @pytest.mark.parametrize("rate", [44100, 48000, 96000])
    def test_a_half_sample_tie_goes_up(self, rate: int) -> None:
        assert quantize(Fraction(5, 2 * rate), rate) == 3

    @pytest.mark.parametrize("fps", [Fraction(30000, 1001), Fraction(24000, 1001)])
    def test_ntsc_frames_are_exact(self, fps: Fraction) -> None:
        # frame 1000 starts exactly at 1000 / fps seconds
        assert quantize(Fraction(1000) / fps, fps) == 1000
        assert quantize(Fraction(1001, 2) / fps, fps) == 501  # a tie at 500.5

    def test_the_length_is_the_difference_of_the_quantized_endpoints(self) -> None:
        start, end = Fraction(1, 60), Fraction(4, 60)  # 0.5 and 2.0 frames at 30 fps
        first, last, frames = quantized_span(start, end, 30)
        assert (first, last, frames) == (1, 2, 1)
        assert frames != round_half_up((end - start) * 30)  # 1.5 -> 2: never this


@pytest.mark.parametrize(
    "rate",
    [44100, 48000, 96000, Fraction(30000, 1001), Fraction(24000, 1001), 25, 30],
)
@pytest.mark.parametrize("origin", [Fraction(0), Fraction(-7, 3), Fraction(1001, 60000)])
def test_two_hundred_consecutive_pieces_leave_no_gap_and_no_overlap(
    rate: int | Fraction, origin: Fraction
) -> None:
    """Pieces of awkward exact lengths laid end to end: each piece's quantized end is the next
    piece's quantized start, and the lengths add up to the whole, wherever the origin is."""
    cursor = origin
    spans = []
    for n in range(200):
        length = Fraction(1, 60) + Fraction(n % 7, 97) + Fraction(1, 2 * 48000)
        spans.append(quantized_span(cursor, cursor + length, rate))
        cursor += length
    for (_, end, _), (start, _, _) in itertools.pairwise(spans):
        assert end == start
    assert sum(length for _, _, length in spans) == spans[-1][1] - spans[0][0]
    assert spans[0][0] == quantize(origin, rate)
    assert spans[-1][1] == quantize(cursor, rate)


def test_every_timing_layer_rounds_a_tie_the_same_way() -> None:
    """Editor, compiler, builder and mixer agree at exact half-frame and half-sample ties (the
    editor rounded half up while the compiler and builder rounded half to even)."""
    from media_house.core.domain import Rational
    from media_house.modules.audio_mix_engine.domain.timebase import seconds_to_sample
    from media_house.modules.edit_plan_compiler.domain import timing as compiler
    from media_house.modules.editing_intelligence.domain import timing as editor
    from media_house.modules.timeline_builder.domain import timing as builder

    for fps in (Fraction(25), Fraction(30), Fraction(30000, 1001), Fraction(24000, 1001)):
        for half_frames in range(-9, 40, 2):  # every odd half: a tie
            t = Fraction(half_frames, 2) / fps
            expected = quantize(t, fps)
            assert editor.frame_round(t, Rational(fps.numerator, fps.denominator)) == expected
            assert compiler.frame_at(t, fps) == expected
            assert builder.frame_at(t, fps) == expected
    for rate in (44100, 48000, 96000):
        for half_samples in range(-9, 40, 2):
            t = Fraction(half_samples, 2 * rate)
            expected = quantize(t, rate)
            assert editor.sample_round(t, rate) == expected
            assert compiler.sample_at(t, rate) == expected
            assert builder.sample_at(t, rate) == expected
            assert seconds_to_sample(t, rate) == expected
