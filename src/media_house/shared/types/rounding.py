"""The one endpoint-rounding rule of every timing layer (editor, compiler, builder, mixer, Resolve).

A moment is exact (``Fraction`` seconds); a frame or sample index is derived from it once:
``index = floor(t * rate + 1/2)`` -- the nearest index, an exact half going UP (toward +infinity).
Half-up toward +infinity is translation-invariant (``round(x + n) == round(x) + n``), so a negative
origin rounds exactly like a positive one and a timeline can be shifted without moving any cut.
A length is ``end_index - start_index`` of the quantized endpoints, never ``round(length * rate)``:
pieces laid end to end then share their boundary index and leave no gap or overlap.
"""

import math
from fractions import Fraction

type Exact = Fraction | int


def round_half_up(value: Exact) -> int:
    """The nearest integer; an exact half goes up: 0.5 -> 1, 2.5 -> 3, -0.5 -> 0, -1.5 -> -1."""
    return math.floor(Fraction(value) + Fraction(1, 2))


def quantize(moment: Exact, rate: Exact) -> int:
    """The index (frame or sample) nearest an exact moment on a constant ``rate``."""
    return round_half_up(Fraction(moment) * Fraction(rate))


def rescale(index: int, from_rate: Exact, to_rate: Exact) -> int:
    """An index on one rate as the nearest index on another (exact, no float division)."""
    return quantize(Fraction(index) / Fraction(from_rate), to_rate)


def quantized_span(start: Exact, end: Exact, rate: Exact) -> tuple[int, int, int]:
    """``(start_index, end_index, length)`` with ``length = end_index - start_index``."""
    first, last = quantize(start, rate), quantize(end, rate)
    return first, last, last - first
