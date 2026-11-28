"""Green/blue-screen keying: which colour to key, how hard, and whether the matte is usable. Pure.

A keyed element (an explosion shot on green, a stock "money rain" on green) becomes a real alpha
overlay once (ProRes 4444, kept in the asset vault); it is never keyed again per video. The key
colour is MEASURED from the frame border (where a green-screen element has no subject), not
assumed: real "green" ranges from #00B140 to lime #00FF00 and blue screens exist.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

#: Bump when the same source would key differently.
KEY_VERSION: Final = 1


@dataclass(frozen=True, slots=True)
class KeySettings:
    colour: tuple[int, int, int]
    #: chromakey similarity (0.01..1): how far from the key colour still counts as screen
    similarity: float = 0.14
    #: soft edge (0..1)
    blend: float = 0.06
    #: "green" | "blue": colour spill to remove from the subject's edges
    despill: str = "green"

    @property
    def hex(self) -> str:
        return "0x{:02X}{:02X}{:02X}".format(*self.colour)


@dataclass(frozen=True, slots=True)
class KeyVerdict:
    usable: bool
    #: share of the frame keyed out (fully transparent) on average
    transparent: float
    #: share of pixels with a half-transparent alpha (a noisy screen keys "grey")
    partial: float
    reasons: tuple[str, ...]


def key_settings(border: Sequence[tuple[int, int, int]]) -> KeySettings | None:
    """The key colour from border pixels: the median colour, if the border is a screen colour
    (a strongly green or blue hue); ``None`` when the border is not a screen (nothing to key)."""
    if not border:
        return None
    rs = sorted(p[0] for p in border)
    gs = sorted(p[1] for p in border)
    bs = sorted(p[2] for p in border)
    m = len(border) // 2
    r, g, b = rs[m], gs[m], bs[m]
    if g > 90 and g > 1.4 * r and g > 1.25 * b:
        spread = (gs[int(len(gs) * 0.9)] - gs[int(len(gs) * 0.1)]) / 255
        return KeySettings((r, g, b), similarity=min(0.3, 0.12 + spread), despill="green")
    if b > 90 and b > 1.4 * r and b > 1.2 * g:
        spread = (bs[int(len(bs) * 0.9)] - bs[int(len(bs) * 0.1)]) / 255
        return KeySettings((r, g, b), similarity=min(0.3, 0.12 + spread), despill="blue")
    return None


def key_filter(s: KeySettings) -> str:
    """The FFmpeg filter chain: key in RGB, remove the spill, keep 10-bit 4:4:4 + alpha."""
    return (
        f"format=gbrp,chromakey=color={s.hex}:similarity={s.similarity:.3f}:blend={s.blend:.3f},"
        f"despill=type={s.despill},format=yuva444p10le"
    )


def verdict(transparent: float, partial: float) -> KeyVerdict:
    """Is the matte clean enough to put over footage? An element that keys away almost nothing
    was not on a screen; one with much half-transparency keys a noisy screen (grey veil)."""
    reasons: list[str] = []
    if transparent < 0.25:
        reasons.append(f"only {transparent:.0%} keyed out: not a screen element")
    if partial > 0.12:
        reasons.append(f"{partial:.0%} half-transparent pixels: noisy screen, veil over footage")
    return KeyVerdict(not reasons, round(transparent, 4), round(partial, 4), tuple(reasons))
