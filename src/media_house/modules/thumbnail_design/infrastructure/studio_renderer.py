"""The Thumbnail Studio look in pixels: Pillow + numpy, float32 compositing, one PNG per design.

The look (owner, 2026-11-15): a black grid background with a SUBTLE blue glow behind the hero,
the channel's silver diagonal corner bars (top right, bottom left) on every picture, products
as glowing stickers, the creator reaction lifted and rim-lit, and the words of the owner's
reference thumbnail: huge italic caps, white plus one accent part, on a dry-brush band, rising
slightly to the right. Every colour comes from the channel style (``Colours``); the composition
comes from ``domain.composer``: this file only draws what it is told, layer by layer.
"""

import io
import math
from functools import lru_cache
from pathlib import Path
from typing import Final

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

from media_house.modules.thumbnail_design.application.ports import (
    Colours,
    StudioRenderReport,
    StudioScene,
)
from media_house.modules.thumbnail_design.domain.composer import (
    HEIGHT,
    TEXT_TILT,
    WIDTH,
    Anchor,
    Composition,
    Layer,
    LayerKind,
    Rect,
)
from media_house.modules.thumbnail_design.domain.design import Caption, Concealment
from media_house.modules.thumbnail_design.domain.errors import InputUnusable
from media_house.modules.thumbnail_design.domain.layout import BAR_SLOPE, BARS
from media_house.modules.thumbnail_design.domain.qc import Box
from media_house.modules.thumbnail_design.infrastructure import pixels as px
from media_house.shared.concurrency import CancellationToken

Array = px.Array

NAME: Final = "studio_thumbnail"
#: Bump when the pixels change for the same design: stored thumbnails are then re-rendered.
VERSION: Final = "1"
_BAR_THICKNESS: Final = 44
_GRID_STEP: Final = 96
#: Italic slant of the words (x shift per y).
_SHEAR: Final = 0.21
_WARM_GLOW: Final = (1.0, 0.92, 0.58)
_WHITE: Final = (1.0, 1.0, 1.0)
_INK: Final = (0.035, 0.035, 0.06)


def _font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size)


def _rgb8(colour: tuple[float, float, float]) -> tuple[int, int, int]:
    return round(colour[0] * 255), round(colour[1] * 255), round(colour[2] * 255)


def _luma(rgb: Array) -> Array:
    return np.asarray(rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32), np.float32)


def accent_rgb(c: Colours, accent: str) -> tuple[float, float, float]:
    return px.hex_rgb(
        {"yellow": c.highlight, "red": c.red, "green": c.green, "blue": c.blue_light}.get(
            accent, c.highlight
        )
    )


class StudioThumbnailRenderer:
    def identity(self) -> dict[str, str]:
        return {"name": NAME, "version": VERSION}

    def render(
        self, scene: StudioScene, destination: Path, cancellation: CancellationToken
    ) -> StudioRenderReport:
        comp = scene.composition
        c = scene.colours
        canvas = _background(comp, c)
        if comp.plate_ref is not None:
            _plate(canvas, _file(scene, comp.plate_ref, "plate"), comp.focus)
        _bars(canvas, c)
        cancellation.raise_if_cancelled()
        boxes: dict[str, Box] = {}
        coverage: dict[str, Array] = {}
        for layer in comp.layers:
            cancellation.raise_if_cancelled()
            drawn = _draw_layer(canvas, layer, scene)
            if drawn is not None:
                boxes[layer.name], coverage[layer.name] = drawn
        text_px = 0
        if comp.caption is not None and comp.text_box is not None:
            text_px, boxes["text"], coverage["text"] = _words(
                canvas, comp, scene, comp.caption, comp.text_box
            )
        measures = _measure(canvas, comp, coverage)
        out = Image.fromarray((np.clip(canvas, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")
        destination.parent.mkdir(parents=True, exist_ok=True)
        buffer = io.BytesIO()  # one write: many small writes are slow on watched disks
        out.save(buffer, format="PNG", compress_level=4)
        destination.write_bytes(buffer.getvalue())
        return StudioRenderReport(out.width, out.height, boxes, text_px, measures)

    def palette(self, source: Path) -> tuple[str, ...]:
        return _palette(source)

    def preview(self, source: Path, destination: Path, width: int) -> Path:
        with Image.open(source) as im:
            rgb = im.convert("RGB")
        small = rgb.resize((width, round(rgb.height * width / rgb.width)), Image.Resampling.LANCZOS)
        destination.parent.mkdir(parents=True, exist_ok=True)
        small.save(destination, format="PNG")
        return destination


def _palette(source: Path) -> tuple[str, ...]:
    """Saturated colours by how much of the picture they cover (6-bit buckets)."""
    try:
        with Image.open(source) as im:
            small = im.convert("RGB").resize((160, 90))
    except OSError as exc:
        raise InputUnusable("reference", "the file cannot be read") from exc
    rgb = np.asarray(small, np.float32).reshape(-1, 3) / 255
    mx, mn = rgb.max(axis=1), rgb.min(axis=1)
    sat = (mx - mn) / np.maximum(mx, 1e-6)
    keep = rgb[(sat > 0.45) & (mx > 0.35)]
    if keep.size == 0:
        return ()
    buckets = (keep * 7.99).astype(np.int32)
    keys, counts = np.unique(
        buckets[:, 0] * 64 + buckets[:, 1] * 8 + buckets[:, 2], return_counts=True
    )
    out = []
    for key in keys[np.argsort(-counts)][:5]:
        members = keep[(buckets[:, 0] * 64 + buckets[:, 1] * 8 + buckets[:, 2]) == key].mean(axis=0)
        out.append("#{:02X}{:02X}{:02X}".format(*(round(float(v) * 255) for v in members)))
    return tuple(out)


def _ref(layer: Layer) -> str:
    if layer.ref is None:
        raise InputUnusable(layer.kind.value, "no picture was chosen")
    return layer.ref


def _file(scene: StudioScene, ref: str, role: str) -> Path:
    path = scene.files.get(ref)
    if path is None:
        raise InputUnusable(role, "the picture is missing")
    return path


# --- background ---------------------------------------------------------------------------------


@lru_cache(maxsize=1)
def _grid() -> Array:
    grid = Image.new("L", (WIDTH, HEIGHT), 0)
    draw = ImageDraw.Draw(grid)
    for gx in range(-24, WIDTH, _GRID_STEP):
        draw.line([(gx, 0), (gx, HEIGHT)], fill=255, width=2)
    for gy in range(-30, HEIGHT, _GRID_STEP):
        draw.line([(0, gy), (WIDTH, gy)], fill=255, width=2)
    lines = ndimage.gaussian_filter(np.asarray(grid, np.float32) / 255, 0.6)
    lines.setflags(write=False)
    return np.asarray(lines, np.float32)


def _up2(a: Array) -> Array:
    """Half-resolution plane back to full size (smooth fields only)."""
    return np.asarray(np.repeat(np.repeat(a, 2, axis=0), 2, axis=1)[:HEIGHT, :WIDTH], np.float32)


def _background(comp: Composition, c: Colours) -> Array:
    """Near-black, a flat grid, and a soft blue glow behind the hero (strength ``comp.glow``)."""
    yy, xx = np.mgrid[0:HEIGHT:2, 0:WIDTH:2].astype(np.float32)
    fx, fy = comp.focus
    r = np.hypot((xx - fx) / (WIDTH * 0.42), (yy - fy) / (HEIGHT * 0.62))
    glow = _up2(np.exp(-(r**2) * 1.6).astype(np.float32) * (0.25 + 0.75 * comp.glow))
    core = _up2(np.exp(-(r**2) * 5.0).astype(np.float32) * comp.glow)
    angle = np.arctan2(yy - fy, xx - fx)
    rays = _up2(
        ((0.5 + 0.5 * np.cos(angle * 22)) ** 10 * np.clip(r / 0.5, 0, 1) * np.exp(-r * 1.2)).astype(
            np.float32
        )
    )
    vig = np.hypot((xx - WIDTH / 2) / (WIDTH / 2), (yy - HEIGHT / 2) / (HEIGHT / 2))
    vignette = _up2((1 - 0.55 * np.clip((vig - 0.6) / 0.8, 0, 1) ** 1.4).astype(np.float32))
    base = np.array([0.012, 0.016, 0.03], np.float32)
    blue = np.array(px.hex_rgb(c.blue), np.float32)
    light = px.hex_rgb(c.blue_light)
    canvas = base[None, None, :] + (blue * 0.55)[None, None, :] * glow[..., None]
    canvas = px.screen(canvas, light, core * 0.35)
    # faint light streaks out of the glow (the channel's speed rays, toned right down)
    canvas = px.screen(canvas, light, rays * np.float32(0.10 * comp.glow))
    strength = 0.07 + 0.30 * np.clip(glow, 0, 1)
    canvas = px.screen(canvas, (0.45, 0.62, 0.95), _grid() * strength)
    canvas *= vignette[..., None]
    return np.asarray(np.clip(canvas, 0, 1), np.float32)


def _plate(canvas: Array, path: Path, focus: tuple[float, float]) -> None:
    try:
        with Image.open(path) as im:
            fw = np.asarray(im.convert("RGB").resize((WIDTH, HEIGHT)), np.float32) / 255
    except OSError as exc:
        raise InputUnusable("plate", "the file cannot be read") from exc
    yy, xx = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32)
    r = np.hypot((xx - focus[0]) / (WIDTH * 0.45), (yy - focus[1]) / (HEIGHT * 0.7))
    mask = np.clip(1.2 - r, 0, 1) ** 1.5 * 0.85
    canvas[:] = 1 - (1 - canvas) * (1 - fw * mask[..., None])


@lru_cache(maxsize=4)
def _bar_layer(light_hex: str, mid_hex: str, dark_hex: str) -> tuple[Array, Array, Array]:
    """(silver colour, mask, shadow) of both corner bars; the same for every thumbnail."""
    yy, xx = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32)
    light, mid, dark = (np.array(px.hex_rgb(v), np.float32) for v in (light_hex, mid_hex, dark_hex))
    colour = np.zeros((HEIGHT, WIDTH, 3), np.float32)
    mask_all = np.zeros((HEIGHT, WIDTH), np.float32)
    for p0, p1 in BARS:
        mask = px.bar_mask((WIDTH, HEIGHT), p0, p1, _BAR_THICKNESS)
        t = ((yy - (p0[1] + (xx - p0[0]) * BAR_SLOPE)) / _BAR_THICKNESS + 0.5).clip(0, 1)[..., None]
        silver = np.where(
            t < 0.5, light * (1 - t * 2) + mid * t * 2, mid * (2 - t * 2) + dark * (t * 2 - 1)
        ).astype(np.float32)
        colour = np.where(mask[..., None] > 0, silver, colour)
        mask_all = np.maximum(mask_all, mask)
    shade = _shadow(mask_all, dx=0, dy=8, sigma=10, opacity=0.6)
    for a in (colour, mask_all, shade):
        a.setflags(write=False)
    return colour, mask_all, shade


def _bars(canvas: Array, c: Colours) -> None:
    """The channel's silver diagonal corner bars (banner motif), behind every subject."""
    colour, mask, shade = _bar_layer(c.silver_light, c.silver_mid, c.silver_dark)
    canvas *= 1 - shade[..., None]
    canvas[:] = colour * mask[..., None] + canvas * (1 - mask[..., None])


# --- fast soft effects (big blurs at low resolution; the result is smooth anyway) -------------


def _blur(a: Array, sigma: float) -> Array:
    if sigma <= 6:
        return np.asarray(
            ndimage.gaussian_filter(a, sigma, truncate=3.0, mode="constant"), np.float32
        )
    f = max(2, int(sigma / 3))
    h, w = a.shape
    small = np.asarray(
        Image.fromarray(np.ascontiguousarray(a, np.float32), mode="F").resize(
            (max(1, w // f), max(1, h // f)), Image.Resampling.BOX
        ),
        np.float32,
    )
    small = ndimage.gaussian_filter(small, sigma / f, truncate=3.0, mode="constant")
    big = Image.fromarray(np.asarray(small, np.float32), mode="F").resize(
        (w, h), Image.Resampling.BILINEAR
    )
    return np.asarray(big, np.float32)


def _glow(
    rgb: Array,
    alpha: Array,
    *,
    spread: float,
    sigma: float,
    opacity: float,
    colour: tuple[float, float, float],
) -> tuple[Array, Array]:
    """``pixels.glow`` with the blur done by ``_blur`` (same look, a fraction of the time)."""
    pad = int(spread + 3 * sigma) + 4
    rgb = np.pad(rgb, ((pad, pad), (pad, pad), (0, 0)))
    alpha = np.pad(alpha, pad)
    if spread > 0:
        distance = ndimage.distance_transform_edt(alpha < 0.5)
        grown = np.maximum(alpha, np.clip(spread + 1.0 - distance, 0.0, 1.0)).astype(np.float32)
    else:
        grown = alpha
    halo = np.clip(_blur(grown, sigma) * opacity, 0, 1)
    behind = halo * (1.0 - alpha)
    out_a = alpha + behind
    pre = rgb * alpha[..., None] + np.asarray(colour, np.float32) * behind[..., None]
    safe = np.where(out_a > 1e-6, out_a, 1.0)[..., None]
    return np.clip(pre / safe, 0, 1).astype(np.float32), np.clip(out_a, 0, 1).astype(np.float32)


def _shadow(alpha: Array, *, dx: float, dy: float, sigma: float, opacity: float) -> Array:
    h, w = alpha.shape
    moved = np.zeros_like(alpha)
    ix, iy = round(dx), round(dy)
    ys, yd = (slice(0, h - iy), slice(iy, h)) if iy >= 0 else (slice(-iy, h), slice(0, h + iy))
    xs, xd = (slice(0, w - ix), slice(ix, w)) if ix >= 0 else (slice(-ix, w), slice(0, w + ix))
    moved[yd, xd] = alpha[ys, xs]
    return np.asarray(np.clip(_blur(moved, sigma) * opacity, 0, 1), np.float32)


# --- layers -------------------------------------------------------------------------------------


def _picture(path: Path, role: str) -> tuple[Array, Array]:
    try:
        rgb, a = px.load_rgba(path)
    except OSError as exc:
        raise InputUnusable(role, "the file cannot be read") from exc
    rgb, a = px.crop_visible(rgb, a)
    if a.max() <= 0:
        raise InputUnusable(role, "nothing is left after background removal")
    return rgb, a


def _fit(rgb: Array, a: Array, box: Rect) -> tuple[Array, Array]:
    h, w = a.shape
    scale = min(box.w / w, box.h / h)
    return px.resize(rgb, a, max(8, round(w * scale)))


def _position(h: int, w: int, box: Rect, anchor: Anchor) -> tuple[int, int]:
    x = round(box.cx - w / 2)
    y = round(box.y1 - h) if anchor is Anchor.BOTTOM else round(box.cy - h / 2)
    return x, y


def _put(
    canvas: Array,
    rgb: Array,
    a: Array,
    layer: Layer,
    *,
    shadow: tuple[float, float, float, float] | None = (14, 22, 20, 0.55),
) -> tuple[Box, Array]:
    """Rotate, shadow and place a fitted layer; returns the drawn box and its canvas coverage."""
    h0, w0 = a.shape
    rgb, a = px.rotate(rgb, a, layer.rotation)
    h, w = a.shape
    x, y = _position(h0, w0, layer.box, layer.anchor)
    x -= (w - w0) // 2
    y -= (h - h0) // 2
    if shadow is not None:
        dx, dy, sigma, opacity = shadow
        px.darken(canvas, _shadow(a, dx=dx, dy=dy, sigma=sigma, opacity=opacity), x, y)
    box = px.place(canvas, rgb, a, x, y)
    cover = np.zeros((HEIGHT, WIDTH), np.float32)
    _stamp(cover, a, x, y)
    ys, xs = np.nonzero(cover > 0.2)
    drawn = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1) if ys.size else box
    return drawn, cover


def _stamp(cover: Array, a: Array, x: int, y: int) -> None:
    h, w = a.shape
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, WIDTH), min(y + h, HEIGHT)
    if x0 < x1 and y0 < y1:
        region = cover[y0:y1, x0:x1]
        np.maximum(region, a[y0 - y : y1 - y, x0 - x : x1 - x], out=region)


def _draw_layer(canvas: Array, layer: Layer, scene: StudioScene) -> tuple[Box, Array] | None:
    comp = scene.composition
    c = scene.colours
    k = layer.kind
    punch = comp.intensity
    if k is LayerKind.SPARKS:
        _sparks(canvas, layer, c)
        return None
    if k is LayerKind.LOGO:
        rgb, a = _fit(*_picture(_file(scene, _ref(layer), "logo"), "logo"), layer.box.inset(0.04))
        rgb, a = _glow(rgb, a, spread=6, sigma=12, opacity=0.9, colour=_WHITE)
        return _put(canvas, rgb, a, layer, shadow=(10, 16, 18, 0.5))
    if k is LayerKind.PRODUCT:
        rgb, a = _fit(
            *_picture(_file(scene, _ref(layer), "product"), "product"), layer.box.inset(0.05)
        )
        rgb = _punch(rgb, 0.04 + 0.10 * punch)
        if layer.conceal is Concealment.SILHOUETTE:
            rgb = _silhouette(a)
            rgb, a = _glow(rgb, a, spread=5, sigma=10, opacity=1.0, colour=px.hex_rgb(c.blue_light))
            rgb, a = _glow(rgb, a, spread=2, sigma=4, opacity=1.0, colour=_WHITE)
        else:
            if layer.conceal is Concealment.PARTIAL:
                rgb = _partial(rgb, a)
            rgb, a = _glow(rgb, a, spread=8, sigma=8, opacity=0.95, colour=_WHITE)
            rgb, a = _glow(
                rgb, a, spread=0, sigma=34, opacity=0.35 + 0.4 * punch, colour=_WARM_GLOW
            )
        return _put(canvas, rgb, a, layer)
    if k is LayerKind.MYSTERY_BOX:
        rgb, a = _mystery_box(scene)
        rgb, a = _fit(rgb, a, layer.box.inset(0.05))
        rgb, a = _glow(rgb, a, spread=6, sigma=14, opacity=0.95, colour=_WHITE)
        return _put(canvas, rgb, a, layer)
    if k is LayerKind.REACTION:
        return _reaction(canvas, layer, scene)
    drawn = _element(layer, scene)
    if drawn is None:
        return None
    rgb, a = _fit(*drawn, layer.box)
    return _put(canvas, rgb, a, layer, shadow=(8, 14, 10, 0.6))


def _punch(rgb: Array, amount: float) -> Array:
    lum = rgb.mean(axis=2, keepdims=True)
    sat = np.clip(lum + (rgb - lum) * (1.0 + amount * 1.5), 0, 1).astype(np.float32)
    return px.contrast(sat, amount)


def _silhouette(a: Array) -> Array:
    h, w = a.shape
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    top = np.array([0.10, 0.11, 0.14], np.float32)
    bottom = np.array([0.01, 0.01, 0.02], np.float32)
    return np.broadcast_to(top * (1 - yy) + bottom * yy, (h, w, 3)).astype(np.float32).copy()


def _partial(rgb: Array, a: Array) -> Array:
    soft = np.stack([ndimage.gaussian_filter(rgb[..., i], 6) for i in range(3)], axis=-1)
    lum = soft.mean(axis=2, keepdims=True)
    return np.asarray(np.clip((lum * 0.6 + soft * 0.4) * 0.28, 0, 1), np.float32)


def _reaction(canvas: Array, layer: Layer, scene: StudioScene) -> tuple[Box, Array]:
    c = scene.colours
    rgb, a = _picture(_file(scene, _ref(layer), "reaction"), "reaction")
    if layer.mirror:
        rgb, a = rgb[:, ::-1].copy(), a[:, ::-1].copy()
    rgb, a = _fit(rgb, a, layer.box)
    my, mx = np.mgrid[0 : a.shape[0], 0 : a.shape[1]].astype(np.float32)
    head = a[: max(1, a.shape[0] * 2 // 5)]
    cols = head.sum(axis=0)
    centre = float((cols * np.arange(cols.size)).sum() / max(float(cols.sum()), 1e-6)) / a.shape[1]
    face = np.exp(
        -(((mx / a.shape[1] - centre) / 0.22) ** 2 + ((my / a.shape[0] - 0.30) / 0.20) ** 2)
    )
    rgb = np.clip(rgb ** (0.93 - 0.10 * face[..., None]), 0, 1).astype(np.float32)
    rgb = _punch(rgb, 0.05 + 0.08 * scene.composition.intensity)
    # rim light from the glow side (the content side)
    towards_right = layer.box.cx < WIDTH / 2
    side = mx / a.shape[1]
    weight = (
        np.clip((side - 0.35) / 0.4, 0, 1) if towards_right else np.clip((0.65 - side) / 0.4, 0, 1)
    )
    rim = px.inner_rim(a, 12) * weight
    rgb = px.screen(rgb, px.hex_rgb(c.blue_light), (rim * 0.8).astype(np.float32))
    rgb, a = _glow(rgb, a, spread=5, sigma=12, opacity=0.85, colour=_WHITE)
    return _put(canvas, rgb, a, layer, shadow=(18, 10, 28, 0.55))


# --- drawn elements -----------------------------------------------------------------------------


def _layer(size: tuple[int, int], draw: object) -> tuple[Array, Array]:
    return px.rgba_layer(size, draw)


def _element(layer: Layer, scene: StudioScene) -> tuple[Array, Array] | None:
    c = scene.colours
    font = scene.font
    k = layer.kind
    ink = (*_rgb8(_INK), 255)
    if k is LayerKind.ARROW:
        w, h = 660, 380

        def arrow(d: ImageDraw.ImageDraw, _im: Image.Image) -> None:
            shaft = h * 0.36
            head = w * 0.42
            pts = [
                (30, h / 2 - shaft / 2),
                (w - head, h / 2 - shaft / 2),
                (w - head, 30),
                (w - 30, h / 2),
                (w - head, h - 30),
                (w - head, h / 2 + shaft / 2),
                (30, h / 2 + shaft / 2),
            ]
            d.polygon(pts, fill=(255, 255, 255, 255), outline=ink, width=16)

        rgb, a = _layer((w, h), arrow)
        if not layer.points_right:
            rgb, a = rgb[:, ::-1].copy(), a[:, ::-1].copy()
        return rgb, a
    if k is LayerKind.PRICE_TAG:
        size = 150
        f = _font(font, size)
        tw = int(ImageDraw.Draw(Image.new("L", (1, 1))).textlength(layer.text, font=f))
        w, h = tw + 120, 230

        def tag(d: ImageDraw.ImageDraw, _im: Image.Image) -> None:
            d.rounded_rectangle(
                [8, 8, w - 8, h - 8],
                60,
                fill=(*_rgb8(px.hex_rgb(c.highlight)), 255),
                outline=ink,
                width=14,
            )
            d.text((w / 2, h / 2 + 6), layer.text, font=f, anchor="mm", fill=ink)

        return _layer((w, h), tag)
    if k is LayerKind.RANK_BADGE:
        s = 400

        def badge(d: ImageDraw.ImageDraw, _im: Image.Image) -> None:
            d.ellipse([10, 10, s - 10, s - 10], fill=(0xF6, 0xC3, 0x2A, 255), outline=ink, width=16)
            d.ellipse([46, 46, s - 46, s - 46], outline=(0xFF, 0xE9, 0x8A, 255), width=10)
            size = 230 if len(layer.text) <= 2 else 150
            d.text((s / 2, s / 2 + 8), layer.text, font=_font(font, size), anchor="mm", fill=ink)

        return _layer((s, s), badge)
    if k is LayerKind.QUESTION:
        s = 600
        on_dark = layer.text == "on_dark"
        fill = (255, 255, 255, 255) if on_dark else (*_rgb8(px.hex_rgb(c.red)), 255)
        stroke = ink if on_dark else (255, 255, 255, 255)

        def mark(d: ImageDraw.ImageDraw, _im: Image.Image) -> None:
            d.text(
                (s / 2, s / 2),
                "?",
                font=_font(font, 520),
                anchor="mm",
                fill=fill,
                stroke_width=22,
                stroke_fill=stroke,
            )

        return _layer((s, s), mark)
    if k is LayerKind.VERSUS:
        w, h = 520, 380

        def vs(d: ImageDraw.ImageDraw, _im: Image.Image) -> None:
            d.text(
                (w / 2, h / 2),
                "VS",
                font=_font(font, 300),
                anchor="mm",
                fill=(255, 255, 255, 255),
                stroke_width=24,
                stroke_fill=(*_rgb8(px.hex_rgb(c.red)), 255),
            )

        return _layer((w, h), vs)
    if k is LayerKind.WARNING:
        s = 420

        def warn(d: ImageDraw.ImageDraw, _im: Image.Image) -> None:
            pts = [(s / 2, 20), (s - 20, s - 40), (20, s - 40)]
            d.polygon(pts, fill=(*_rgb8(px.hex_rgb(c.highlight)), 255), outline=ink, width=20)
            d.text((s / 2, s * 0.6), "!", font=_font(font, 250), anchor="mm", fill=ink)

        return _layer((s, s), warn)
    return None


def _mystery_box(scene: StudioScene) -> tuple[Array, Array]:
    """A black box in three-quarter view with a white "?" on both visible sides."""
    s = 900
    top = [(450, 60), (840, 230), (450, 400), (60, 230)]
    left = [(60, 230), (450, 400), (450, 860), (60, 690)]
    right = [(450, 400), (840, 230), (840, 690), (450, 860)]
    f = _font(scene.font, 300)

    def cube(d: ImageDraw.ImageDraw, _im: Image.Image) -> None:
        d.polygon(top, fill=(0x22, 0x22, 0x26, 255))
        d.polygon(left, fill=(0x0C, 0x0C, 0x0E, 255))
        d.polygon(right, fill=(0x05, 0x05, 0x06, 255))
        for pts in (top, left, right):
            d.line([*pts, pts[0]], fill=(0x3A, 0x3A, 0x40, 255), width=4)
        d.text((255, 560), "?", font=f, anchor="mm", fill=(255, 255, 255, 255))
        d.text((645, 560), "?", font=f, anchor="mm", fill=(255, 255, 255, 255))

    return _layer((s, s), cube)


def _sparks(canvas: Array, layer: Layer, c: Colours) -> None:
    """A firework burst (deterministic per layer), screened onto the background."""
    size = max(32, round(layer.box.w))
    seed = sum(ord(ch) * (i + 1) for i, ch in enumerate(layer.name))
    rng = np.random.default_rng(seed)
    im = Image.new("RGB", (size, size), (0, 0, 0))
    d = ImageDraw.Draw(im)
    cx = cy = size / 2
    gold = (255, 205, 110)
    pink = (255, 120, 200) if seed % 2 else (255, 170, 80)
    for i in range(70):
        angle = i / 70 * math.tau + rng.uniform(-0.04, 0.04)
        length = size / 2 * rng.uniform(0.55, 0.98)
        steps = 14
        for s in range(steps):
            t0, t1 = s / steps, (s + 0.7) / steps
            mix = t0
            col = tuple(int(gold[j] * (1 - mix) + pink[j] * mix) for j in range(3))
            fade = (1 - t0) ** 0.4
            col = tuple(int(v * fade) for v in col)
            d.line(
                [
                    (
                        cx + math.cos(angle) * length * t0,
                        cy + math.sin(angle) * length * t0 + 6 * t0 * t0 * size / 100,
                    ),
                    (
                        cx + math.cos(angle) * length * t1,
                        cy + math.sin(angle) * length * t1 + 6 * t1 * t1 * size / 100,
                    ),
                ],
                fill=col,
                width=max(2, size // 260),
            )
        d.ellipse(
            [
                cx + math.cos(angle) * length - 3,
                cy + math.sin(angle) * length - 3,
                cx + math.cos(angle) * length + 3,
                cy + math.sin(angle) * length + 3,
            ],
            fill=(255, 235, 200),
        )
    light = np.asarray(im, np.float32) / 255
    halo = np.stack([ndimage.gaussian_filter(light[..., i], size / 60) for i in range(3)], -1)
    light = np.clip(light * 0.9 + halo * 1.4, 0, 1)
    x, y = round(layer.box.x0), round(layer.box.y0)
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + size, WIDTH), min(y + size, HEIGHT)
    if x0 >= x1 or y0 >= y1:
        return
    part = light[y0 - y : y1 - y, x0 - x : x1 - x]
    canvas[y0:y1, x0:x1] = 1 - (1 - canvas[y0:y1, x0:x1]) * (1 - part * 0.85)


# --- words --------------------------------------------------------------------------------------


def _smooth_noise(n: int, scale: float, rng: np.random.Generator) -> Array:
    raw = rng.normal(0, 1, n + 64).astype(np.float32)
    sm = ndimage.gaussian_filter1d(raw, scale)[32 : 32 + n]
    return np.asarray(sm / (np.abs(sm).max() + 1e-6), np.float32)


def _brush(width: int, height: int, seed: int) -> Array:
    """A dry-brush stroke mask: ragged edges, streaky body, frayed ends."""
    rng = np.random.default_rng(seed)
    top = height * 0.16 + _smooth_noise(width, 30, rng) * height * 0.07
    bot = height * 0.86 + _smooth_noise(width, 30, rng) * height * 0.07
    yy = np.arange(height, dtype=np.float32)[:, None]
    body = np.clip((yy - top[None, :]) / 3, 0, 1) * np.clip((bot[None, :] - yy) / 3, 0, 1)
    rows = 0.80 + 0.20 * _smooth_noise(height, 2.5, rng)
    streak = np.clip(rows[:, None] + 0.1 * _smooth_noise(width, 80, rng)[None, :], 0, 1)
    # frayed ends: each row stops at its own place
    xs = np.arange(width, dtype=np.float32)[None, :]
    left_end = width * (0.02 + 0.10 * (0.5 + 0.5 * _smooth_noise(height, 1.5, rng)))[:, None]
    right_end = width * (1 - (0.02 + 0.14 * (0.5 + 0.5 * _smooth_noise(height, 1.5, rng))))[:, None]
    ends = np.clip((xs - left_end) / (width * 0.05), 0, 1) * np.clip(
        (right_end - xs) / (width * 0.07), 0, 1
    )
    return np.asarray(np.clip(body * streak * ends, 0, 1), np.float32)


def _gradient_fill(
    mask: Array,
    top: tuple[float, float, float],
    bottom: tuple[float, float, float],
    y0: float,
    y1: float,
) -> Array:
    h, w = mask.shape
    t = np.clip((np.arange(h, dtype=np.float32) - y0) / max(1.0, y1 - y0), 0, 1)[:, None, None]
    colour = np.asarray(top, np.float32) * (1 - t) + np.asarray(bottom, np.float32) * t
    return np.broadcast_to(colour, (h, w, 3)).astype(np.float32).copy()


def _plane(img: Image.Image) -> Array:
    return np.asarray(np.asarray(img, np.float32) / np.float32(255), np.float32)


def _scaled(
    colour: tuple[float, float, float], k: float, add: float = 0.0
) -> tuple[float, float, float]:
    r, g, b = (min(1.0, v * k + add) for v in colour)
    return r, g, b


def _shear(img: Image.Image, shear: float) -> Image.Image:
    w, h = img.size
    extra = int(abs(shear) * h) + 2
    return img.transform(
        (w + extra, h),
        Image.Transform.AFFINE,
        (1, shear, -extra if shear > 0 else 0, 0, 1, 0),
        resample=Image.Resampling.BICUBIC,
    )


def _words(
    canvas: Array, comp: Composition, scene: StudioScene, caption: Caption, box: Rect
) -> tuple[int, Box, Array]:
    c = scene.colours
    runs = caption.runs()
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    lines = len(runs)
    size = int(box.h / (lines * 0.92 + 0.08) * 1.12)

    def width_at(sz: int) -> float:
        f = _font(scene.font, sz)
        return max(sum(probe.textlength(t, font=f) for t, _ in line) for line in runs) + _SHEAR * sz

    while size > 60 and width_at(size) > box.w:
        size -= 4
    f = _font(scene.font, size)
    cap_top, cap_bottom = f.getbbox("H")[1], f.getbbox("H")[3]
    cap = cap_bottom - cap_top
    line_h = round(cap * 1.18)
    pad = round(size * 0.35)
    width = int(width_at(size)) + 2 * pad
    height = line_h * lines + 2 * pad
    fill_mask = Image.new("L", (width, height), 0)
    accent_mask = Image.new("L", (width, height), 0)
    stroke_mask = Image.new("L", (width, height), 0)
    stroke = max(5, round(size * 0.035))
    for i, line in enumerate(runs):
        line_w = sum(probe.textlength(t, font=f) for t, _ in line)
        x = (width - line_w) / 2
        y = pad + i * line_h - cap_top
        for text, accent in line:
            target = accent_mask if accent else fill_mask
            ImageDraw.Draw(target).text((x, y), text, font=f, fill=255)
            ImageDraw.Draw(stroke_mask).text(
                (x, y), text, font=f, fill=255, stroke_width=stroke, stroke_fill=255
            )
            x += probe.textlength(text, font=f)
    planes = [_shear(m, _SHEAR) for m in (fill_mask, accent_mask, stroke_mask)]
    fm, am, sm = (_plane(p) for p in planes)
    h, w = fm.shape
    white = _gradient_fill(fm, (1.0, 1.0, 1.0), (0.84, 0.86, 0.9), pad, pad + line_h * lines)
    acc = accent_rgb(c, comp.accent)
    acc_dark = _scaled(acc, 0.78)
    accent_fill = _gradient_fill(am, _scaled(acc, 1.08, 0.05), acc_dark, pad, pad + line_h * lines)
    rgb = np.zeros((h, w, 3), np.float32) + np.asarray(_INK, np.float32)
    rgb = rgb * (1 - fm[..., None]) + white * fm[..., None]
    rgb = rgb * (1 - am[..., None]) + accent_fill * am[..., None]
    a = np.clip(np.maximum(sm, np.maximum(fm, am)), 0, 1)
    # the brush band behind the words (accent colour), when the design wants it
    layer_rgb = np.zeros((h, w, 3), np.float32)
    layer_a = np.zeros((h, w), np.float32)
    if comp.text_band:
        band_h = round(cap * 0.82)
        band_w = round(w * 1.12)
        band = _brush(band_w, band_h, seed=len(caption.caps[0]) * 31 + 7)
        big_h = max(h, band_h)
        big_rgb = np.zeros((big_h, band_w, 3), np.float32)
        big_a = np.zeros((big_h, band_w), np.float32)
        by = pad + (lines - 1) * line_h + round(cap * 0.40)
        by = min(max(0, by), big_h - band_h)
        big_a[by : by + band_h] = band * 0.95
        big_rgb[by : by + band_h] = _gradient_fill(band, _scaled(acc, 1.05), acc_dark, 0, band_h)
        ox = (band_w - w) // 2 - round(w * 0.04)
        # words OVER band
        wa = a
        big_rgb[:h, ox : ox + w] = rgb * wa[..., None] + big_rgb[:h, ox : ox + w] * (
            1 - wa[..., None]
        )
        big_a[:h, ox : ox + w] = wa + big_a[:h, ox : ox + w] * (1 - wa)
        layer_rgb, layer_a = big_rgb, big_a
    else:
        layer_rgb, layer_a = rgb, a
    tilt = TEXT_TILT if comp.text_position.value == "bottom" else TEXT_TILT * 0.7
    layer_rgb, layer_a = px.rotate(layer_rgb, layer_a, tilt)
    lh, lw = layer_a.shape
    x = round(box.cx - lw / 2)
    y = round(box.cy - lh / 2)
    soft = _shadow(layer_a, dx=0, dy=size * 0.05, sigma=size * 0.06, opacity=0.75)
    hard = _shadow(layer_a, dx=size * 0.02, dy=size * 0.035, sigma=1.5, opacity=0.55)
    px.darken(canvas, np.maximum(soft, hard), x, y)
    drawn = px.place(canvas, layer_rgb, layer_a, x, y)
    cover = np.zeros((HEIGHT, WIDTH), np.float32)
    _stamp(cover, layer_a, x, y)
    ys, xs = np.nonzero(cover > 0.2)
    found = (
        (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1) if ys.size else drawn
    )
    return int(cap), found, cover


# --- measurements -------------------------------------------------------------------------------


def _measure(canvas: Array, comp: Composition, cover: dict[str, Array]) -> dict[str, float]:
    """Facts of the finished picture for the score (shares of the frame, luminance contrasts)."""
    luma = _luma(canvas)
    total = float(WIDTH * HEIGHT)
    subjects = np.zeros((HEIGHT, WIDTH), np.float32)
    for plane in cover.values():
        np.maximum(subjects, plane, out=subjects)
    out: dict[str, float] = {
        "background_luma": float(luma[subjects < 0.1].mean()) if (subjects < 0.1).any() else 0.0,
        "subject_share": float((subjects > 0.5).sum() / total),
    }
    hero = next(
        (
            layer.name
            for layer in reversed(comp.layers)
            if layer.kind in (LayerKind.PRODUCT, LayerKind.MYSTERY_BOX)
        ),
        None,
    )
    if "reaction" in cover:
        out["face_share"] = float((cover["reaction"] > 0.5).sum() / total)
    if hero is not None and hero in cover:
        m = cover[hero] > 0.5
        out["hero_share"] = float(m.sum() / total)
        ring = ndimage.binary_dilation(m, iterations=24) & ~ndimage.binary_dilation(m, iterations=6)
        if m.any() and ring.any():
            out["hero_separation"] = float(
                min(1.0, abs(luma[m].mean() - luma[ring].mean()) * 2.2 + luma[ring].std())
            )
    if "text" in cover:
        m = cover["text"] > 0.5
        ring = ndimage.binary_dilation(m, iterations=10) & ~m
        if m.any() and ring.any():
            out["text_contrast"] = float(
                min(1.0, abs(luma[m].mean() - luma[ring].mean()) * 2.0 + 0.2)
            )
        if "reaction" in cover:
            overlap = (cover["reaction"] > 0.5) & m
            out["text_over_face"] = float(overlap.sum() / max(1, int(m.sum())))
    elements = [layer for layer in comp.layers if layer.kind is not LayerKind.SPARKS]
    out["layer_count"] = float(len(elements) + (1 if comp.caption else 0))
    return out
