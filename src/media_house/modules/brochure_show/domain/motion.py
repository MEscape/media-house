"""The stage at any instant: interpolating the plan's keyframes like an editor's curves.

``frame_state(plan, look, t)`` says, for a time on the timeline, which sheet lies on the stage
and where the camera is (a rectangle in sheet units), where the face cam and the brochure
stage are, whether a sheet is sliding in, and how far a product focus has come. Moves are
eased (smootherstep), zooms interpolate in log scale (a zoom feels constant speed), layout
changes and focus fade on their own short curves. Pure and deterministic: frame N of a render
is always the same picture.
"""

import math
from bisect import bisect_right
from dataclasses import dataclass

from media_house.modules.brochure_show.domain.look import Look, Rect
from media_house.modules.brochure_show.domain.model import Box
from media_house.modules.brochure_show.domain.stage import Focus, Mode, Sheet, Shot, StagePlan


def smootherstep(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return x * x * x * (x * (x * 6 - 15) + 10)


def ease_out_back(x: float, overshoot: float = 1.25) -> float:
    x = min(max(x, 0.0), 1.0) - 1.0
    return 1.0 + x * x * ((overshoot + 1) * x + overshoot)


def lerp(a: float, b: float, f: float) -> float:
    return a + (b - a) * f


def lerp_rect(a: Rect, b: Rect, f: float) -> Rect:
    return (lerp(a[0], b[0], f), lerp(a[1], b[1], f), lerp(a[2], b[2], f), lerp(a[3], b[3], f))


@dataclass(frozen=True, slots=True)
class Camera:
    """A view of a sheet: centre (sheet units) and scale (pixels per sheet unit)."""

    cx: float
    cy: float
    scale: float


@dataclass(frozen=True, slots=True)
class SheetLayer:
    sheet: Sheet
    camera: Camera
    #: Horizontal offset of the whole layer in pixels (a sheet sliding in or out).
    shift: float = 0.0
    opacity: float = 1.0


@dataclass(frozen=True, slots=True)
class FocusState:
    focus: Focus
    #: 0 = not yet, 1 = fully out of the page; ``age`` seconds since it began.
    amount: float
    age: float


@dataclass(frozen=True, slots=True)
class FrameState:
    t: float
    stage: Rect
    cam: Rect
    layers: tuple[SheetLayer, ...]
    focus: FocusState | None
    #: Floating offset of the sheet in pixels (dx, dy).
    drift: tuple[float, float]
    shot: Shot


def camera_for(view: Box, stage: Rect, look: Look, sheet: Sheet) -> Camera:
    """The camera that shows ``view`` as large as the stage allows (``look.fill``), never
    smaller than the whole sheet and never closer than ``look.max_zoom``."""
    _, _, sw, sh = stage
    whole = min(sw / sheet.width, sh / 1.0)
    want = min(sw * look.fill / max(view.w, 1e-6), sh * look.fill / max(view.h, 1e-6))
    scale = min(max(want, whole), whole * look.max_zoom)
    # keep the view inside the sheet as far as the zoom allows (no empty stage beside a page)
    half_w, half_h = sw / scale / 2, sh / scale / 2
    cx = _clamp_centre(view.cx, half_w, sheet.width)
    cy = _clamp_centre(view.cy, half_h, 1.0)
    return Camera(cx, cy, scale)


def _clamp_centre(c: float, half: float, size: float) -> float:
    if 2 * half >= size:
        return size / 2
    return min(max(c, half), size - half)


def _stage_rect(mode: Mode, look: Look) -> Rect:
    return look.stage_host if mode is Mode.HOST else look.stage


def _cam_rect(mode: Mode, look: Look) -> Rect:
    return look.cam_host if mode is Mode.HOST else look.cam


def frame_state(plan: StagePlan, look: Look, t: float) -> FrameState:
    shots = plan.shots
    starts = [s.start for s in shots]
    k = max(bisect_right(starts, t) - 1, 0)
    shot = shots[k]
    prev = shots[k - 1] if k > 0 else shot

    # layout (face cam size and stage position) eases on mode changes
    f_layout = smootherstep((t - shot.start) / look.layout_change) if prev is not shot else 1.0
    stage = lerp_rect(_stage_rect(prev.mode, look), _stage_rect(shot.mode, look), f_layout)
    cam = lerp_rect(_cam_rect(prev.mode, look), _cam_rect(shot.mode, look), f_layout)

    target = camera_for(shot.view, _stage_rect(shot.mode, look), look, shot.sheet)
    layers: tuple[SheetLayer, ...]
    if prev is not shot and prev.sheet.key != shot.sheet.key:
        f = smootherstep((t - shot.start) / look.slide)
        old = camera_for(prev.view, _stage_rect(prev.mode, look), look, prev.sheet)
        dist = stage[2] * 1.08
        if f < 1.0:
            layers = (
                SheetLayer(prev.sheet, old, shift=-dist * f, opacity=1.0 - f * 0.6),
                SheetLayer(shot.sheet, target, shift=dist * (1.0 - f), opacity=0.4 + 0.6 * f),
            )
        else:
            layers = (SheetLayer(shot.sheet, target),)
    else:
        f = smootherstep((t - shot.start) / look.move) if prev is not shot else 1.0
        old = camera_for(prev.view, _stage_rect(prev.mode, look), look, shot.sheet)
        layers = (SheetLayer(shot.sheet, _blend(old, target, f)),)

    # floating: slow, small, smaller when zoomed in (text must stay readable)
    whole = min(stage[2] / shot.sheet.width, stage[3])
    calm = whole / max(layers[-1].camera.scale, 1e-6)
    p1, p2 = look.float_periods
    drift = (
        look.float_px * calm * math.sin(2 * math.pi * t / p1),
        look.float_px * calm * math.sin(2 * math.pi * t / p2 + 1.3),
    )
    return FrameState(t, stage, cam, layers, _focus_at(plan, look, t), drift, shot)


def _blend(a: Camera, b: Camera, f: float) -> Camera:
    if f >= 1.0:
        return b
    scale = math.exp(lerp(math.log(a.scale), math.log(b.scale), f))
    return Camera(lerp(a.cx, b.cx, f), lerp(a.cy, b.cy, f), scale)


def _focus_at(plan: StagePlan, look: Look, t: float) -> FocusState | None:
    for f in plan.focuses:
        if f.start <= t < f.end + look.focus_out:
            if t < f.end:
                amount = smootherstep((t - f.start) / look.focus_in)
            else:
                amount = 1.0 - smootherstep((t - f.end) / look.focus_out)
            return FocusState(f, amount, t - f.start)
    return None
