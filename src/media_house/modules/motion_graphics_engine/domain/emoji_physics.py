"""Deterministic physics-based animation synthesizer for caption sticker emojis.

Pure Python domain math (no I/O, no randomness, no third-party dependencies). Models each
emoji as a physical object with initial velocity, curved gravity trajectory, angular momentum,
spring-damper overshoot & settling, restitution bounces, impact vibration, alive harmonic hold,
and velocity-driven curved fly-out with synchronized parallel opacity fading on ONE shared
frame-grid timeline.

Supported entrance styles:
* ``throw_in``   (also default for ``pop_in`` / ``""``): curved diagonal throw with spin,
                 gravity arc, overshoot, subtle bounce and natural settling.
* ``pop_bounce``: energetic spring-damper scale expansion with playful tilt overshoot.
* ``spin_in``:   sweeping curved arc with high angular velocity and damped wobble settle.
* ``impact``:    fast punch slam with damped high-frequency impact shake and overshoot.
* ``drop_in``:   gravity-accelerated downward fall with multi-bounce restitution.
* ``burst_up``:  explosive upward launch with ballistic apex overshoot (fireworks/celebration).
* ``fast_fly``:  high-speed aerodynamic horizontal swoop with banking tilt (cars/speed).
* ``gentle_drop``: soft damped downward drift (sadness/failure/price drops).
* ``fade_in``:   calm gentle float & fade (for calm styles).

Supported exit styles (all execute opacity fade IN PARALLEL with physical movement):
* ``arc_out``    (default): accelerating curved upward-outward arc + natural spin + scale taper.
* ``throw_out``: fast directional fling accelerating off-screen + spin + parallel fade.
* ``spin_out``:  accelerating rotational whirl outward + scale shrink + parallel fade.
* ``drop_out``:  gravity-accelerated downward fall + nose-dive rotation + parallel fade.
* ``pop_out``:   quick elastic anticipation pop then tuck + upward drift + parallel fade.
* ``fade_out``:  calm soft drift + smooth opacity dissolve.
"""

import hashlib
import math
from dataclasses import dataclass
from fractions import Fraction
from typing import Final

from media_house.core.domain import Rational
from media_house.modules.motion_graphics_engine.domain.model import Keyframe, Track
from media_house.modules.motion_graphics_engine.domain.values import Prop

STICKER_ENTRANCE_STYLES: Final = frozenset(
    {
        "",
        "pop_in",
        "fade_in",
        "throw_in",
        "pop_bounce",
        "spin_in",
        "impact",
        "drop_in",
        "burst_up",
        "fast_fly",
        "gentle_drop",
    }
)

STICKER_EXIT_STYLES: Final = frozenset(
    {
        "",
        "arc_out",
        "throw_out",
        "spin_out",
        "pop_out",
        "drop_out",
        "fade_out",
    }
)


@dataclass(frozen=True, slots=True, kw_only=True)
class EmojiPhysicsParams:
    """Physical and artistic parameters for one sticker emoji instance."""

    element_id: str
    seed: str
    emoji_index: int
    emoji_count: int
    start: Fraction
    duration: Fraction
    fps: Fraction
    width_px: int
    height_px: int
    entry_style: str = "throw_in"
    exit_style: str = "arc_out"
    physics_intensity: float = 1.0
    rotation_intensity: float = 1.0
    bounce_intensity: float = 1.0
    animation_speed: float = 1.0
    #: Horizontal side relative to caption text (+1 = right of text, -1 = left, 0 = centred).
    #: Ensures side-placed emojis enter from outside and exit AWAY from the caption letters.
    outward_side: float = 0.0


@dataclass(frozen=True, slots=True)
class _Pose:
    x: float
    y: float
    scale: float
    rotation: float
    opacity: float


def _clamp(value: float, lo: float, hi: float) -> float:
    return lo if value < lo else hi if value > hi else value


def _r(f: Fraction) -> Rational:
    f = max(f, Fraction(0))
    return Rational(f.numerator, f.denominator)


def _spring(u: float, omega: float, zeta: float) -> float:
    """Underdamped harmonic spring response normalized to hit exact 1.0 at u=1."""
    if u <= 0.0:
        return 0.0
    if u >= 1.0:
        return 1.0
    zeta = _clamp(zeta, 0.22, 0.99)
    wd = omega * math.sqrt(max(1e-6, 1.0 - zeta * zeta))
    raw = 1.0 - math.exp(-zeta * omega * u) * (
        math.cos(wd * u) + (zeta / math.sqrt(max(1e-6, 1.0 - zeta * zeta))) * math.sin(wd * u)
    )
    end_raw = 1.0 - math.exp(-zeta * omega) * (
        math.cos(wd) + (zeta / math.sqrt(max(1e-6, 1.0 - zeta * zeta))) * math.sin(wd)
    )
    # Smoothly remove tiny residual error near u=1 so settlement is exact with zero snap
    tail = u * u * u
    return raw + (1.0 - end_raw) * tail


def _gravity_bounce(u: float, bounces: float = 2.2, decay: float = 0.44) -> float:
    """Normalized drop-and-bounce progress from 0 (release) to 1 (resting on floor)."""
    if u <= 0.0:
        return 0.0
    if u >= 1.0:
        return 1.0
    # First free-fall segment hits floor at u = 0.42 under constant gravity (parabola)
    t1 = 0.42
    if u < t1:
        s = u / t1
        return s * s
    # Subsequent damped parabolic bounces with energy restitution ``decay``
    rem = (u - t1) / (1.0 - t1)
    amp = decay * math.exp(-2.6 * rem)
    height = abs(math.sin(rem * math.pi * bounces)) * amp * (1.0 - rem * rem)
    return 1.0 - height


def _side_and_variation(
    seed: str, emoji_index: int, emoji_count: int, outward_side: float = 0.0
) -> tuple[float, float, float, float]:
    """Deterministic (entry_side, exit_side, arc_variation, bounce_variation).

    When ``outward_side`` is non-zero (+1 right of caption, -1 left of caption), the emoji enters
    from the outer edge AND exits outward away from the caption text so it never obscures letters.
    When centred (0.0), multiple emojis automatically get opposite horizontal arcs.
    """
    digest = hashlib.sha256(f"{seed}:{emoji_index}".encode()).digest()
    if outward_side != 0.0:
        entry_side = 1.0 if outward_side > 0 else -1.0
        exit_side = entry_side
    else:
        base_side = 1.0 if hashlib.sha256(seed.encode()).digest()[0] % 2 else -1.0
        entry_side = (
            (base_side if emoji_index % 2 == 0 else -base_side) if emoji_count > 1 else base_side
        )
        exit_side = -entry_side
    arc_var = 0.90 + (digest[1] / 255.0) * 0.25  # 0.90 .. 1.15
    bounce_var = 0.92 + (digest[2] / 255.0) * 0.20  # 0.92 .. 1.12
    return entry_side, exit_side, arc_var, bounce_var


def _eval_enter(
    u: float,
    *,
    style: str,
    side: float,
    size: float,
    phys: float,
    rot_i: float,
    bounce_i: float,
    rest_tilt: float,
    arc_var: float,
    fade_end_u: float,
) -> _Pose:
    """Evaluate physical state during entrance (u in [0, 1])."""
    # Parallel opacity fade-in: smooth ramp while moving, reaching 1.0 well before settling
    if style == "fade_in":
        opacity = _clamp(u / 0.65, 0.0, 1.0)
        opacity = opacity * opacity * (3.0 - 2.0 * opacity)
    elif style == "gentle_drop":
        op_u = _clamp(u / 0.50, 0.0, 1.0)
        opacity = op_u * op_u * (3.0 - 2.0 * op_u)
    else:
        op_u = _clamp(u / max(fade_end_u, 0.15), 0.0, 1.0)
        opacity = 1.0 - (1.0 - op_u) ** 2.2  # fast smooth fade-in parallel with throw

    # Damping ratio inversely controlled by bounce_intensity (lower zeta = bouncier overshoot)
    zeta_pos = _clamp(0.56 - 0.18 * (bounce_i - 1.0), 0.26, 0.88)
    zeta_scale = _clamp(0.35 - 0.14 * (bounce_i - 1.0), 0.20, 0.85)
    zeta_rot = _clamp(0.46 - 0.14 * (bounce_i - 1.0), 0.24, 0.86)

    if style == "fade_in":
        ease = 1.0 - (1.0 - u) ** 3
        return _Pose(
            x=0.0,
            y=size * 0.18 * phys * (1.0 - ease),
            scale=0.92 + 0.08 * ease,
            rotation=rest_tilt * 0.5 * ease,
            opacity=opacity,
        )

    if style == "pop_bounce":
        s_pos = _spring(u, omega=10.5, zeta=zeta_pos)
        s_sc = _spring(u, omega=12.5, zeta=zeta_scale)
        s_rot = _spring(u, omega=10.0, zeta=zeta_rot)
        x = side * size * 0.28 * phys * (1.0 - s_pos)
        y = size * 0.55 * phys * (1.0 - s_pos) - size * 0.14 * phys * 4.0 * u * (1.0 - u)
        scale = 0.34 + 0.66 * s_sc
        rot0 = -20.0 * side * rot_i
        rotation = rot0 + (rest_tilt - rot0) * s_rot
        return _Pose(x=x, y=y, scale=max(0.1, scale), rotation=rotation, opacity=opacity)

    if style == "spin_in":
        s_pos = _spring(u, omega=9.5, zeta=zeta_pos)
        s_sc = _spring(u, omega=11.0, zeta=zeta_scale)
        s_rot = _spring(u, omega=9.2, zeta=zeta_rot)
        x = side * size * 1.15 * phys * arc_var * (1.0 - s_pos)
        # Sweeping parabolic gravity arc
        y = size * 0.72 * phys * (1.0 - s_pos) - size * 0.42 * phys * arc_var * 4.0 * u * (1.0 - u)
        scale = 0.42 + 0.58 * s_sc
        rot0 = -135.0 * side * rot_i
        rotation = rot0 + (rest_tilt - rot0) * s_rot
        return _Pose(x=x, y=y, scale=max(0.1, scale), rotation=rotation, opacity=opacity)

    if style == "impact":
        s_pos = _spring(u, omega=14.0, zeta=max(0.28, zeta_pos - 0.08))
        s_sc = _spring(u, omega=14.5, zeta=max(0.24, zeta_scale - 0.10))
        # High-frequency damped impact vibration starting right at arrival (u >= 0.28)
        shake_x = 0.0
        shake_y = 0.0
        if u > 0.25:
            su = (u - 0.25) / 0.75
            env = math.exp(-5.2 * su) * (1.0 - su)
            amp = size * 0.095 * phys * bounce_i
            shake_x = amp * env * math.sin(24.0 * su)
            shake_y = amp * 0.65 * env * math.cos(28.0 * su)
        x = side * size * 0.45 * phys * (1.0 - s_pos) + shake_x
        y = size * 0.85 * phys * (1.0 - s_pos) + shake_y
        scale = 0.36 + 0.64 * s_sc
        rot0 = -18.0 * side * rot_i
        rotation = rot0 + (rest_tilt - rot0) * _spring(u, omega=12.0, zeta=zeta_rot)
        return _Pose(x=x, y=y, scale=max(0.1, scale), rotation=rotation, opacity=opacity)

    if style == "drop_in":
        drop = _gravity_bounce(u, bounces=2.1, decay=0.42 * _clamp(bounce_i, 0.3, 1.5))
        s_x = _spring(u, omega=9.0, zeta=0.72)
        s_sc = _spring(u, omega=11.5, zeta=zeta_scale)
        s_rot = _spring(u, omega=9.5, zeta=zeta_rot)
        x = side * size * 0.35 * phys * (1.0 - s_x)
        # Falls from above (-y) onto target (0) with real bounce restitution
        y = -size * 1.25 * phys * arc_var * (1.0 - drop)
        # Subtle squash on first floor hit around u=0.42
        squash = math.exp(-(((u - 0.42) / 0.09) ** 2)) * 0.10 * bounce_i
        scale = (0.52 + 0.48 * s_sc) + squash
        rot0 = -16.0 * side * rot_i
        rotation = rot0 + (rest_tilt - rot0) * s_rot
        return _Pose(x=x, y=y, scale=max(0.1, scale), rotation=rotation, opacity=opacity)

    if style == "burst_up":
        s_pos = _spring(u, omega=11.2, zeta=max(0.28, zeta_pos - 0.06))
        s_sc = _spring(u, omega=12.5, zeta=max(0.26, zeta_scale - 0.06))
        s_rot = _spring(u, omega=10.0, zeta=zeta_rot)
        x = side * size * 0.48 * phys * arc_var * (1.0 - s_pos)
        # Strong energetic upward launch with high apex arc
        y = size * 1.35 * phys * arc_var * (1.0 - s_pos) - size * 0.36 * phys * 4.0 * u * (1.0 - u)
        scale = 0.38 + 0.62 * s_sc
        rot0 = -32.0 * side * rot_i
        rotation = rot0 + (rest_tilt - rot0) * s_rot
        return _Pose(x=x, y=y, scale=max(0.1, scale), rotation=rotation, opacity=opacity)

    if style == "fast_fly":
        s_pos = _spring(u, omega=13.0, zeta=zeta_pos)
        s_sc = _spring(u, omega=12.0, zeta=zeta_scale)
        s_rot = _spring(u, omega=11.0, zeta=zeta_rot)
        # Fast horizontal aerodynamic swoop with gentle upward skim
        x = side * size * 1.65 * phys * arc_var * (1.0 - s_pos)
        y = size * 0.38 * phys * (1.0 - s_pos) - size * 0.16 * phys * 4.0 * u * (1.0 - u)
        scale = 0.55 + 0.45 * s_sc
        rot0 = -24.0 * side * rot_i
        rotation = rot0 + (rest_tilt - rot0) * s_rot
        return _Pose(x=x, y=y, scale=max(0.1, scale), rotation=rotation, opacity=opacity)

    if style == "gentle_drop":
        ease = 1.0 - (1.0 - u) ** 2.6
        s_rot = _spring(u, omega=6.5, zeta=0.86)
        x = side * size * 0.18 * phys * (1.0 - ease)
        y = -size * 0.70 * phys * (1.0 - ease)
        scale = 0.78 + 0.22 * ease
        rot0 = -10.0 * side * rot_i
        rotation = rot0 + (rest_tilt * 0.6 - rot0) * s_rot
        return _Pose(x=x, y=y, scale=max(0.1, scale), rotation=rotation, opacity=opacity)

    # Default: "throw_in" (also used for "pop_in" and "")
    # Feels like a real 3D object physically thrown diagonally into the frame with spin & bounce!
    s_pos = _spring(u, omega=10.8, zeta=zeta_pos)
    s_sc = _spring(u, omega=12.0, zeta=zeta_scale)
    s_rot = _spring(u, omega=10.2, zeta=zeta_rot)
    x = side * size * 0.92 * phys * arc_var * (1.0 - s_pos)
    # Thrown up from below along a curved parabolic arc under gravity, overshooting slightly
    y = size * 0.96 * phys * arc_var * (1.0 - s_pos) - size * 0.30 * phys * 4.0 * u * (1.0 - u)
    scale = 0.48 + 0.52 * s_sc
    rot0 = -28.0 * side * rot_i
    rotation = rot0 + (rest_tilt - rot0) * s_rot
    return _Pose(x=x, y=y, scale=max(0.1, scale), rotation=rotation, opacity=opacity)


def _eval_hold(
    u: float,
    *,
    hold_seconds: float,
    size: float,
    phys: float,
    rot_i: float,
    rest_tilt: float,
    side: float,
) -> _Pose:
    """Subtle alive floating hold with exact C0 continuity at u=0 and u=1."""
    if hold_seconds < 0.20:
        return _Pose(x=0.0, y=0.0, scale=1.0, rotation=rest_tilt, opacity=1.0)
    # Half-sine envelope guarantees exact (0, 0, 1.0, rest_tilt) at both start and end of hold
    cycles = max(1.0, round(hold_seconds / 0.9))
    env = math.sin(math.pi * u)
    wave = math.sin(cycles * math.pi * u)
    y = -size * 0.032 * min(phys, 1.3) * wave * env
    x = side * size * 0.012 * min(phys, 1.3) * math.sin(2.0 * math.pi * u) * env
    rot = rest_tilt + (-side * 2.2 * rot_i) * wave * env
    scale = 1.0 + 0.018 * wave * env
    return _Pose(x=x, y=y, scale=scale, rotation=rot, opacity=1.0)


def _eval_exit(
    u: float,
    *,
    start_pose: _Pose,
    style: str,
    out_dir: float,
    size: float,
    phys: float,
    rot_i: float,
    arc_var: float,
) -> _Pose:
    """Velocity-driven curved fly-out with SYNCHRONIZED PARALLEL opacity fade-out (u in [0, 1])."""
    # Parallel fade starts immediately at u=0 and reaches exact 0.0 at u=1
    # Smooth ease-out fade curve so emoji stays legible at launch then melts away as it accelerates
    opacity = _clamp(1.0 - (u**1.55), 0.0, 1.0)
    accel = u * u  # constant acceleration physics (x = 1/2 a t^2)
    smooth = u * u * (3.0 - 2.0 * u)

    if style == "fade_out":
        return _Pose(
            x=start_pose.x,
            y=start_pose.y - size * 0.18 * phys * smooth,
            scale=start_pose.scale * (1.0 - 0.10 * smooth),
            rotation=start_pose.rotation + out_dir * 4.0 * rot_i * smooth,
            opacity=opacity,
        )

    if style == "throw_out":
        # Accelerating fling diagonally out of frame with natural gravity curve
        dx = out_dir * size * 1.35 * phys * arc_var * (0.25 * u + 0.75 * accel)
        dy = -size * 0.85 * phys * u + size * 0.28 * phys * accel
        return _Pose(
            x=start_pose.x + dx,
            y=start_pose.y + dy,
            scale=start_pose.scale * (1.0 - 0.22 * (u**1.4)),
            rotation=start_pose.rotation + out_dir * 34.0 * rot_i * (u**1.5),
            opacity=opacity,
        )

    if style == "spin_out":
        dx = out_dir * size * 1.05 * phys * arc_var * (u**1.7)
        dy = -size * 0.78 * phys * (u**1.6)
        return _Pose(
            x=start_pose.x + dx,
            y=start_pose.y + dy,
            scale=start_pose.scale * (1.0 - 0.34 * (u**1.5)),
            rotation=start_pose.rotation + out_dir * 115.0 * rot_i * (u**1.8),
            opacity=opacity,
        )

    if style == "drop_out":
        # Gravity-driven downward fall with nose-dive spin and simultaneous fade
        dx = out_dir * size * 0.42 * phys * u
        dy = size * 1.25 * phys * accel
        return _Pose(
            x=start_pose.x + dx,
            y=start_pose.y + dy,
            scale=start_pose.scale * (1.0 - 0.18 * (u**1.4)),
            rotation=start_pose.rotation + out_dir * 26.0 * rot_i * (u**1.6),
            opacity=opacity,
        )

    if style == "pop_out":
        # Quick anticipation pop (+6%) then tuck & lift out with parallel fade
        anticipation = 0.06 * math.sin(math.pi * min(u / 0.35, 1.0)) if u < 0.35 else 0.0
        tuck = max(0.0, (u - 0.20) / 0.80)
        return _Pose(
            x=start_pose.x + out_dir * size * 0.32 * phys * accel,
            y=start_pose.y - size * 0.62 * phys * (u**1.7),
            scale=max(0.25, start_pose.scale * (1.0 + anticipation - 0.42 * (tuck**1.7))),
            rotation=start_pose.rotation + out_dir * 18.0 * rot_i * (u**1.5),
            opacity=opacity,
        )

    # Default: "arc_out" (graceful accelerating curved arc upward-outward with spin & parallel fade)
    dx = out_dir * size * 0.95 * phys * arc_var * (0.20 * u + 0.80 * accel)
    dy = -size * 0.98 * phys * arc_var * (0.25 * u + 0.75 * (u**1.9))
    return _Pose(
        x=start_pose.x + dx,
        y=start_pose.y + dy,
        scale=start_pose.scale * (1.0 - 0.24 * (u**1.5)),
        rotation=start_pose.rotation + out_dir * 26.0 * rot_i * (u**1.6),
        opacity=opacity,
    )


def compile_sticker_physics(params: EmojiPhysicsParams) -> tuple[Track, ...]:
    """Synthesize frame-exact unified physics tracks (X, Y, SCALE, ROTATION, OPACITY).

    All five properties share one single frame-snapped timeline from ``start`` to ``gone``,
    guaranteeing synchronized parallel fade-in, curved physics entrance, damped bounce
    settling, alive hold, and parallel velocity-driven fly-out + fade-out.
    """
    fps = params.fps
    duration = params.duration
    start = min(max(params.start, Fraction(0)), duration)
    frame_step = Fraction(1, 1) / fps

    speed = _clamp(params.animation_speed, 0.5, 2.0)
    phys = _clamp(params.physics_intensity, 0.2, 2.0)
    rot_i = _clamp(params.rotation_intensity, 0.0, 2.0)
    bounce_i = _clamp(params.bounce_intensity, 0.0, 2.0)

    entry_style = (
        params.entry_style if params.entry_style in STICKER_ENTRANCE_STYLES else "throw_in"
    )
    if entry_style in ("", "pop_in"):
        entry_style = "throw_in"
    exit_style = params.exit_style if params.exit_style in STICKER_EXIT_STYLES else "arc_out"
    if not exit_style:
        exit_style = "fade_out" if entry_style == "fade_in" else "arc_out"

    # Gone one frame before clip end so final rendered frame is cleanly empty
    gone = max(duration - frame_step, start + frame_step * 4)
    gone = min(gone, duration)
    room = max(gone - start, frame_step * 4)

    base_enter = Fraction(2, 5)  # 0.40s ideal throw + bounce settle
    if entry_style in ("impact", "fast_fly"):
        base_enter = Fraction(17, 50)  # 0.34s snappier impact/speed
    elif entry_style == "drop_in":
        base_enter = Fraction(11, 25)  # 0.44s allows clean gravity multi-bounce
    base_exit = Fraction(3, 10)  # 0.30s smooth accelerating arc + parallel fade

    enter_s = min(
        max(Fraction(round(float(base_enter) / speed * 1000), 1000), Fraction(1, 5)),
        room * Fraction(9, 20),
    )
    exit_s = min(
        max(Fraction(round(float(base_exit) / speed * 1000), 1000), Fraction(9, 50)),
        room * Fraction(7, 20),
    )
    settle_t = start + enter_s
    out_t = max(settle_t, gone - exit_s)

    start_f = round(start * fps)
    gone_f = max(start_f + 2, round(gone * fps))
    if Fraction(gone_f) / fps > duration:
        gone_f = max(start_f + 2, int(duration * fps) - 1)

    side, exit_dir, arc_var, bounce_var = _side_and_variation(
        params.seed, params.emoji_index, params.emoji_count, params.outward_side
    )
    eff_bounce = bounce_i * bounce_var
    size = float(max(params.width_px, params.height_px, 64))
    rest_tilt = side * 6.0 * rot_i
    # Ensure fade-in completes smoothly within ~0.10s (and <= 32% of entrance) during throw
    fade_end_u = min(0.32, 0.09 / max(float(enter_s), 0.15))

    t_start = float(start)
    t_settle = float(settle_t)
    t_out = float(out_t)
    t_gone = float(Fraction(gone_f) / fps)
    enter_span = max(t_settle - t_start, 1e-4)
    hold_span = max(t_out - t_settle, 0.0)
    exit_span = max(t_gone - t_out, 1e-4)

    # Evaluate exact pose at hold end so exit starts with zero discontinuity
    hold_end_pose = _eval_hold(
        1.0,
        hold_seconds=hold_span,
        size=size,
        phys=phys,
        rot_i=rot_i,
        rest_tilt=rest_tilt,
        side=side,
    )

    poses: list[tuple[Fraction, _Pose]] = []
    # Hidden before start_f if emoji enters after frame 0
    initial_pose = _eval_enter(
        0.0,
        style=entry_style,
        side=side,
        size=size,
        phys=phys,
        rot_i=rot_i,
        bounce_i=eff_bounce,
        rest_tilt=rest_tilt,
        arc_var=arc_var,
        fade_end_u=fade_end_u,
    )
    if start_f > 0:
        poses.append(
            (
                Fraction(0),
                _Pose(
                    x=initial_pose.x,
                    y=initial_pose.y,
                    scale=initial_pose.scale,
                    rotation=initial_pose.rotation,
                    opacity=0.0,
                ),
            )
        )

    for f in range(start_f, gone_f + 1):
        t_frac = Fraction(f) / fps
        t = float(t_frac)
        if f == start_f:
            pose = _Pose(
                x=initial_pose.x,
                y=initial_pose.y,
                scale=initial_pose.scale,
                rotation=initial_pose.rotation,
                opacity=0.0,
            )
        elif f == gone_f:
            pose = _eval_exit(
                1.0,
                start_pose=hold_end_pose,
                style=exit_style,
                out_dir=exit_dir,
                size=size,
                phys=phys,
                rot_i=rot_i,
                arc_var=arc_var,
            )
            pose = _Pose(x=pose.x, y=pose.y, scale=pose.scale, rotation=pose.rotation, opacity=0.0)
        elif t < t_settle:
            u = _clamp((t - t_start) / enter_span, 0.0, 1.0)
            pose = _eval_enter(
                u,
                style=entry_style,
                side=side,
                size=size,
                phys=phys,
                rot_i=rot_i,
                bounce_i=eff_bounce,
                rest_tilt=rest_tilt,
                arc_var=arc_var,
                fade_end_u=fade_end_u,
            )
        elif t < t_out:
            u = _clamp((t - t_settle) / max(hold_span, 1e-4), 0.0, 1.0)
            pose = _eval_hold(
                u,
                hold_seconds=hold_span,
                size=size,
                phys=phys,
                rot_i=rot_i,
                rest_tilt=rest_tilt,
                side=side,
            )
        else:
            u = _clamp((t - t_out) / exit_span, 0.0, 1.0)
            pose = _eval_exit(
                u,
                start_pose=hold_end_pose,
                style=exit_style,
                out_dir=exit_dir,
                size=size,
                phys=phys,
                rot_i=rot_i,
                arc_var=arc_var,
            )
        poses.append((t_frac, pose))

    def _build_track(prop: Prop, getter: str) -> Track:
        raw = [(t, round(float(getattr(p, getter)), 4)) for t, p in poses]
        # Compress runs of identical interior values (e.g. steady opacity=1.0 during hold)
        # while always keeping the first, last, and transition boundary keyframes!
        kept: list[Keyframe] = []
        n = len(raw)
        for i, (t, val) in enumerate(raw):
            if i == 0 or i == n - 1:
                kept.append(Keyframe(local_at=_r(t), value=val, easing="linear"))
                continue
            prev_v = raw[i - 1][1]
            next_v = raw[i + 1][1]
            if val == prev_v and val == next_v:
                continue
            kept.append(Keyframe(local_at=_r(t), value=val, easing="linear"))
        return Track(target=params.element_id, prop=prop, keyframes=tuple(kept))

    return (
        _build_track(Prop.X, "x"),
        _build_track(Prop.Y, "y"),
        _build_track(Prop.SCALE, "scale"),
        _build_track(Prop.ROTATION, "rotation"),
        _build_track(Prop.OPACITY, "opacity"),
    )
