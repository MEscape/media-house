"""Tests for physics-based emoji animations, multi-emoji collision avoidance & PNG stickers."""

import time
from fractions import Fraction
from pathlib import Path

import pytest

from media_house.core.domain import Rational
from media_house.modules.motion_graphics_engine.application.ports import (
    FontAsset,
    ImageAsset,
    Scene,
)
from media_house.modules.motion_graphics_engine.domain.emoji_physics import (
    EmojiPhysicsParams,
    compile_sticker_physics,
)
from media_house.modules.motion_graphics_engine.domain.engine import build
from media_house.modules.motion_graphics_engine.domain.model import (
    GraphicContent,
    TimedEmoji,
)
from media_house.modules.motion_graphics_engine.domain.values import (
    ElementType,
    GraphicKind,
    Origin,
    Prop,
)
from media_house.modules.motion_graphics_engine.infrastructure.composition import compose_html
from tests.unit.motion_graphics_engine.helpers import request, settings
from tests.unit.motion_graphics_engine.test_emoji_and_overlay_direction import (
    WORDS,
    built_v2,
    caption,
    facts_v2,
    metrics_v2,
)

R = Rational


def _f(r: Rational) -> Fraction:
    return Fraction(r.numerator, r.denominator)


@pytest.mark.parametrize(
    "entry_style",
    [
        "throw_in",
        "pop_bounce",
        "spin_in",
        "impact",
        "drop_in",
        "burst_up",
        "fast_fly",
        "gentle_drop",
    ],
)
def test_every_physics_entrance_style_has_parallel_fade_and_smooth_settle(entry_style: str) -> None:
    tracks = compile_sticker_physics(
        EmojiPhysicsParams(
            element_id="cap.emoji0",
            seed="group-1",
            emoji_index=0,
            emoji_count=1,
            start=Fraction(3, 10),
            duration=Fraction(2, 1),
            fps=Fraction(30, 1),
            width_px=140,
            height_px=140,
            entry_style=entry_style,
            exit_style="arc_out",
        )
    )
    by_prop = {t.prop: t.keyframes for t in tracks}
    assert set(by_prop) == {Prop.X, Prop.Y, Prop.SCALE, Prop.ROTATION, Prop.OPACITY}

    # Opacity fades IN from 0 -> 1 in parallel with motion, holds at 1, and fades OUT 1 -> 0
    op = by_prop[Prop.OPACITY]
    assert op[0].value == 0.0 and op[-1].value == 0.0
    assert any(0.0 < k.value < 1.0 for k in op[:6]), f"{entry_style}: fade-in must be progressive"
    assert any(k.value == 1.0 for k in op), f"{entry_style}: must reach full opacity"
    assert any(0.0 < k.value < 1.0 for k in op[-8:]), f"{entry_style}: fade-out must be progressive"

    # Movement happens IN PARALLEL with fade-out (position & rotation change during exit frames!)
    exit_start_t = next(_f(k.local_at) for k in reversed(op[:-1]) if k.value == 1.0)
    y_during_exit = [k.value for k in by_prop[Prop.Y] if _f(k.local_at) >= exit_start_t]
    rot_during_exit = [k.value for k in by_prop[Prop.ROTATION] if _f(k.local_at) >= exit_start_t]
    assert max(y_during_exit) - min(y_during_exit) > 10.0, "must physically move while fading out"
    assert max(rot_during_exit) - min(rot_during_exit) > 5.0, "must rotate while fading out"

    # Curved 2D motion: both X and Y move during entrance!
    assert max(abs(k.value) for k in by_prop[Prop.X]) > 5.0
    assert max(abs(k.value) for k in by_prop[Prop.Y]) > 20.0


@pytest.mark.parametrize(
    "exit_style",
    ["arc_out", "throw_out", "spin_out", "drop_out", "pop_out", "fade_out"],
)
def test_every_exit_style_fades_in_parallel_and_finishes_cleanly(exit_style: str) -> None:
    tracks = compile_sticker_physics(
        EmojiPhysicsParams(
            element_id="cap.emoji0",
            seed="group-exit",
            emoji_index=0,
            emoji_count=1,
            start=Fraction(1, 5),
            duration=Fraction(2, 1),
            fps=Fraction(30, 1),
            width_px=130,
            height_px=130,
            entry_style="throw_in",
            exit_style=exit_style,
        )
    )
    by_prop = {t.prop: t.keyframes for t in tracks}
    op = by_prop[Prop.OPACITY]
    assert op[-1].value == 0.0
    assert _f(op[-1].local_at) < Fraction(2, 1)
    # Parallel fade-out has intermediate opacity values (not an abrupt 1 -> 0 cut)
    exit_vals = [k.value for k in op[-10:]]
    assert any(0.05 < v < 0.95 for v in exit_vals)
    if exit_style == "drop_out":
        assert by_prop[Prop.Y][-1].value > 50.0  # drops downward under gravity
    elif exit_style == "spin_out":
        assert abs(by_prop[Prop.ROTATION][-1].value) > 50.0


def test_bounce_intensity_controls_spring_overshoot() -> None:
    soft = compile_sticker_physics(
        EmojiPhysicsParams(
            element_id="e",
            seed="s",
            emoji_index=0,
            emoji_count=1,
            start=Fraction(0),
            duration=Fraction(2),
            fps=Fraction(30),
            width_px=120,
            height_px=120,
            entry_style="pop_bounce",
            bounce_intensity=0.2,
        )
    )
    bouncy = compile_sticker_physics(
        EmojiPhysicsParams(
            element_id="e",
            seed="s",
            emoji_index=0,
            emoji_count=1,
            start=Fraction(0),
            duration=Fraction(2),
            fps=Fraction(30),
            width_px=120,
            height_px=120,
            entry_style="pop_bounce",
            bounce_intensity=1.6,
        )
    )
    max_soft = max(k.value for t in soft if t.prop is Prop.SCALE for k in t.keyframes)
    max_bouncy = max(k.value for t in bouncy if t.prop is Prop.SCALE for k in t.keyframes)
    assert max_bouncy > max_soft + 0.08


def test_drop_in_falls_from_above_and_bounces() -> None:
    tracks = compile_sticker_physics(
        EmojiPhysicsParams(
            element_id="e",
            seed="drop",
            emoji_index=0,
            emoji_count=1,
            start=Fraction(0),
            duration=Fraction(2),
            fps=Fraction(30),
            width_px=120,
            height_px=120,
            entry_style="drop_in",
            bounce_intensity=1.2,
        )
    )
    y_vals = [k.value for t in tracks if t.prop is Prop.Y for k in t.keyframes]
    assert y_vals[0] < -80.0  # starts above target


def test_multi_emoji_collision_avoidance_and_opposite_trajectories() -> None:
    e0 = TimedEmoji(
        emoji="📈",
        after_word=0,
        local_start=R(1, 5),
        entry="burst_up",
        exit="arc_out",
        placement="above",
    )
    e1 = TimedEmoji(
        emoji="💸",
        after_word=2,
        local_start=R(7, 20),
        entry="throw_in",
        exit="throw_out",
        placement="above",
    )
    b = built_v2(caption(e0, e1))
    assert b.usable, b.issues
    assert b.composition is not None and b.animation is not None
    elems = {e.id: e for e in b.composition.elements}
    text, s0, s1 = elems["g1.text"], elems["g1.emoji0"], elems["g1.emoji1"]

    # Zero bounding-box collision between emojis and caption text, all inside portrait safe zone!
    assert not s0.rect.overlaps(s1.rect), f"emojis overlap: {s0.rect} vs {s1.rect}"
    assert not s0.rect.overlaps(text.rect), (
        f"emoji0 overlaps caption text: {s0.rect} vs {text.rect}"
    )
    assert not s1.rect.overlaps(text.rect), (
        f"emoji1 overlaps caption text: {s1.rect} vs {text.rect}"
    )

    band = facts_v2().zone("caption_band")
    assert band is not None
    for elem in (text, s0, s1):
        assert elem.rect.left >= band.left
        assert elem.rect.right <= band.left + band.width
        assert elem.rect.top >= band.top
        assert elem.rect.bottom <= band.top + band.height

    # Opposite horizontal throw directions so dual emojis look organic, not robotic
    x0 = next(
        t.keyframes[0].value
        for t in b.animation.tracks
        if (t.target, t.prop) == ("g1.emoji0", Prop.X)
    )
    x1 = next(
        t.keyframes[0].value
        for t in b.animation.tracks
        if (t.target, t.prop) == ("g1.emoji1", Prop.X)
    )
    assert x0 * x1 < 0, f"expected opposite entrance arcs, got x0={x0}, x1={x1}"


@pytest.mark.parametrize("placement", ["left", "right", "above", "keyword"])
def test_caption_aware_placements_stay_inside_portrait_safe_zone(placement: str) -> None:
    emoji = TimedEmoji(
        emoji="💶",
        after_word=1,
        local_start=R(2, 5),
        entry="pop_bounce",
        exit="arc_out",
        placement=placement,
    )
    b = built_v2(caption(emoji))
    assert b.usable, b.issues
    assert b.composition is not None
    elems = {e.id: e for e in b.composition.elements}
    text, sticker = elems["g1.text"], elems["g1.emoji0"]
    assert not sticker.rect.overlaps(text.rect)
    if placement == "left":
        assert sticker.rect.right <= text.rect.left
    elif placement == "right":
        assert sticker.rect.left >= text.rect.right


def test_png_sticker_renders_as_high_res_image_element_in_html() -> None:
    png_key = "emoji_png_1f525"
    req = request(
        GraphicKind.CAPTION,
        GraphicContent(
            words=WORDS,
            emojis=(
                TimedEmoji(
                    emoji="🔥",
                    after_word=1,
                    local_start=R(2, 5),
                    entry="throw_in",
                    exit="arc_out",
                    placement="above",
                    image_asset_id=png_key,
                ),
            ),
            look="word_group",
        ),
        seconds=2,
        origin=Origin.CAPTION,
    )
    b = build(req, facts_v2(), metrics_v2(), {png_key: (256, 256)}, settings())
    assert b.usable, b.issues
    comp, anim, frames = b.parts()
    sticker = next(e for e in comp.elements if e.id == "g1.emoji0")
    assert sticker.type is ElementType.IMAGE
    assert sticker.image_asset_id == png_key

    fonts = tuple(
        FontAsset(key=k, family=k, weight=400, path=Path(f"{k}.ttf"), sha256="0" * 64)
        for k in sorted(metrics_v2())
    )
    html = compose_html(
        Scene(
            composition=comp,
            animation=anim,
            fps=frames.fps,
            frames=frames.frames,
            easings=facts_v2().easings,
            fonts=fonts,
            images=(ImageAsset(asset_id=png_key, path=Path("1f525.png"), checksum="a" * 64),),
        )
    )
    assert 'src="images/emoji_png_1f525.png"' in html


def test_physics_compilation_performance_for_30_caption_groups() -> None:
    t0 = time.perf_counter()
    for i in range(30):
        compile_sticker_physics(
            EmojiPhysicsParams(
                element_id=f"g{i}.emoji0",
                seed=f"cap-{i}",
                emoji_index=0,
                emoji_count=1,
                start=Fraction(1, 5),
                duration=Fraction(2, 1),
                fps=Fraction(30, 1),
                width_px=136,
                height_px=136,
                entry_style="throw_in",
                exit_style="arc_out",
            )
        )
    elapsed = time.perf_counter() - t0
    assert elapsed < 0.5, f"30 physics compilations took {elapsed:.3f}s (expected < 0.5s)"
