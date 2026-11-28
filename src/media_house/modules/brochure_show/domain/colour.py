"""Matching the face cam's colour across recordings made on different days.

A re-recorded snippet is shot in another light than the main takes (a cooler afternoon, a
warmer evening): cut next to them it jumps. Every talking clip's average picture colour is
measured in the cam window; the clips are pulled to the colour the show spends most time in.
The pull is a plain per-channel gain (average colour of the reference over the clip's), so the
brightness and the white balance of a different day settle on the same value. Small differences
are left alone (the same room on the same day), a huge one is never fully taken out (a coloured
scene is not a cast).
"""

from collections.abc import Sequence

type Rgb = tuple[float, float, float]

IDENTITY: Rgb = (1.0, 1.0, 1.0)
#: A gain this close to 1 is not worth touching the picture for.
_DEAD_BAND = 0.03
#: The strongest correction on one channel (below 1 - limit / above 1 + limit nothing more).
_LIMIT = 0.30


def reference(measured: Sequence[tuple[Rgb, float]]) -> Rgb | None:
    """The average colour of the show: each clip's colour weighted by its length (seconds)."""
    total = sum(w for _, w in measured)
    if total <= 0:
        return None
    return (
        sum(c[0] * w for c, w in measured) / total,
        sum(c[1] * w for c, w in measured) / total,
        sum(c[2] * w for c, w in measured) / total,
    )


def gain(clip: Rgb, target: Rgb) -> Rgb:
    """Per-channel multipliers that move ``clip``'s average colour to ``target``'s."""
    if min(clip) <= 0.02 or min(target) <= 0.02:
        return IDENTITY
    raw = tuple(t / c for t, c in zip(target, clip, strict=True))
    if max(abs(g - 1.0) for g in raw) < _DEAD_BAND:
        return IDENTITY
    r, g, b = (min(max(v, 1.0 - _LIMIT), 1.0 + _LIMIT) for v in raw)
    return (round(r, 4), round(g, 4), round(b, 4))
