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
from numpy.typing import NDArray
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

from media_house.modules.thumbnail_design.application.ports import (
    Colours,
    StudioRenderReport,
    StudioScene,
)
from media_house.modules.thumbnail_design.domain.composer import (
    HEIGHT,
    MARGIN,
    STUDIO_BAR_THICKNESS,
    TEXT_TILT,
    TIMESTAMP_ZONE,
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
VERSION: Final = "9"
_BAR_THICKNESS: Final = STUDIO_BAR_THICKNESS
_GRID_STEP: Final = 96
#: Italic slant of the words (x shift per y).
_SHEAR: Final = 0.21
_WARM_GLOW: Final = (1.0, 0.84, 0.42)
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
        canvas = _background(
            comp, c, _file(scene, comp.plate_ref, "plate") if comp.plate_ref else None
        )
        _bars(canvas, c)
        cancellation.raise_if_cancelled()
        boxes: dict[str, Box] = {}
        coverage: dict[str, Array] = {}
        totals: dict[str, float] = {}
        for layer in comp.layers:
            cancellation.raise_if_cancelled()
            drawn = _draw_layer(canvas, layer, scene)
            if drawn is not None:
                boxes[layer.name], coverage[layer.name], totals[layer.name] = drawn
            if layer.kind is LayerKind.REACTION:
                _bars(canvas, c, left_only=True)
        text_px = 0
        if comp.caption is not None and comp.text_box is not None:
            text_px, boxes["text"], coverage["text"] = _words(
                canvas, comp, scene, comp.caption, comp.text_box
            )
        head = _head_box(comp, coverage.get("reaction"))
        if head is not None:
            boxes["reaction:head"] = head
        measures = _measure(canvas, comp, coverage, head)
        measures |= _visibility(comp, coverage, totals)
        measures |= _bar_collisions(comp, coverage, c)
        out = Image.fromarray((np.clip(canvas, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")
        destination.parent.mkdir(parents=True, exist_ok=True)
        buffer = io.BytesIO()  # one write: many small writes are slow on watched disks
        out.save(buffer, format="PNG", compress_level=4)
        destination.write_bytes(buffer.getvalue())
        return StudioRenderReport(out.width, out.height, boxes, text_px, measures)

    def palette(self, source: Path) -> tuple[str, ...]:
        return _palette(source)

    def inspect(self, source: Path) -> dict[str, float]:
        try:
            with Image.open(source) as im:
                rgb = im.convert("RGB")
        except OSError as exc:
            raise InputUnusable("reference", "the file cannot be read") from exc
        return picture_stats(np.asarray(rgb, np.float32) / np.float32(255))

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


def _background(comp: Composition, c: Colours, plate: Path | None) -> Array:
    """Black, a real fireworks plate (when there is one), the grid, and a subtle blue glow.

    The plate fills the frame (no empty black void) but stays behind a darkening and the grid,
    so the channel's "black grid + blue glow" look still reads. A warm light behind the hero
    makes it the brightest thing in the picture.
    """
    yy, xx = np.mgrid[0:HEIGHT:2, 0:WIDTH:2].astype(np.float32)
    fx, fy = comp.focus
    r = np.hypot((xx - fx) / (WIDTH * 0.48), (yy - fy) / (HEIGHT * 0.7))
    glow = _up2(np.exp(-(r**2) * 1.3).astype(np.float32) * (0.3 + 0.7 * comp.glow))
    core = _up2(np.exp(-(r**2) * 4.0).astype(np.float32) * comp.glow)
    angle = np.arctan2(yy - fy, xx - fx)
    rays = _up2(
        ((0.5 + 0.5 * np.cos(angle * 22)) ** 10 * np.clip(r / 0.4, 0, 1) * np.exp(-r * 1.0)).astype(
            np.float32
        )
    )
    halo = _up2(np.exp(-(r**2) * 9.0).astype(np.float32))
    vig = np.hypot((xx - WIDTH / 2) / (WIDTH / 2), (yy - HEIGHT / 2) / (HEIGHT / 2))
    vignette = _up2((1 - 0.35 * np.clip((vig - 0.7) / 0.8, 0, 1) ** 1.4).astype(np.float32))
    # a deep navy, not dead black: the grid look stays dark but the set reads as lit space
    base = np.array([0.034, 0.05, 0.105], np.float32)
    blue = np.array(px.hex_rgb(c.blue), np.float32)
    light = px.hex_rgb(c.blue_light)
    canvas = np.broadcast_to(base, (HEIGHT, WIDTH, 3)).astype(np.float32).copy()
    if plate is not None:
        canvas = _with_plate(canvas, plate, comp.plate_mirror, comp.focus)
    canvas = canvas + (blue * 0.45)[None, None, :] * glow[..., None]
    # a strong glow (> 0.5) lifts the whole set to the reference's royal blue (the 2026-11-23
    # "500 EUR" thumbnail: mid blue about #0A3A75 with a bright halo, dark only at the rim)
    lift = max(0.0, comp.glow - 0.5) / 0.5
    if lift > 0:
        wide = _up2(np.exp(-(r**2) * 0.40).astype(np.float32))
        royal = np.array([0.035, 0.25, 0.60], np.float32)
        canvas = canvas + royal[None, None, :] * (wide * 0.82 * lift)[..., None]
    canvas = px.screen(canvas, light, core * 0.30)
    # the channel's speed rays, toned down, and a warm light right behind the hero
    canvas = px.screen(canvas, light, rays * np.float32(0.12 * comp.glow + 0.04))
    canvas = px.screen(canvas, (1.0, 0.93, 0.78), halo * np.float32(0.18 + 0.22 * comp.intensity))
    strength = 0.10 + 0.30 * np.clip(glow, 0, 1)
    canvas = px.screen(canvas, (0.45, 0.62, 0.95), _grid() * strength)
    canvas *= vignette[..., None]
    return np.asarray(np.clip(canvas, 0, 1), np.float32)


def _with_plate(canvas: Array, path: Path, mirror: bool, focus: tuple[float, float]) -> Array:
    """The plate cover-fitted, darkened, brightest behind the content, dim behind the face."""
    try:
        with Image.open(path) as im:
            src = im.convert("RGB")
    except OSError as exc:
        raise InputUnusable("plate", "the file cannot be read") from exc
    scale = max(WIDTH / src.width, HEIGHT / src.height)
    src = src.resize(
        (round(src.width * scale), round(src.height * scale)), Image.Resampling.BILINEAR
    )
    left, top = (src.width - WIDTH) // 2, (src.height - HEIGHT) // 2
    plate = np.asarray(src.crop((left, top, left + WIDTH, top + HEIGHT)), np.float32) / 255
    if mirror:
        plate = plate[:, ::-1]
    xs = np.linspace(0, 1, WIDTH, dtype=np.float32)[None, :]
    content = xs if focus[0] >= WIDTH / 2 else 1 - xs
    weight = (0.40 + 0.60 * np.clip((content - 0.2) / 0.5, 0, 1))[..., None]
    return np.asarray(1 - (1 - canvas) * (1 - plate * weight * 0.95), np.float32)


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


def _bars(canvas: Array, c: Colours, *, left_only: bool = False) -> None:
    """The channel's silver diagonal corner bars (banner motif), behind every subject.

    ``left_only`` draws just the bottom-left bar again, over the reaction (the reference's
    figure ends at that bar), without a second shadow.
    """
    colour, mask, shade = _bar_layer(c.silver_light, c.silver_mid, c.silver_dark)
    if left_only:
        keep = slice(0, WIDTH // 2)
        m = mask[:, keep]
        canvas[:, keep] = colour[:, keep] * m[..., None] + canvas[:, keep] * (1 - m[..., None])
        return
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
) -> tuple[Box, Array, float]:
    """Rotate, shadow and place a fitted layer, kept inside the frame (nothing is cut off)."""
    h0, w0 = a.shape
    rgb, a = px.rotate(rgb, a, layer.rotation)
    h, w = a.shape
    x, y = _position(h0, w0, layer.box, layer.anchor)
    x -= (w - w0) // 2
    y -= (h - h0) // 2
    x, y = _inside(a, x, y)
    return _place(canvas, rgb, a, x, y, shadow)


def _inside(a: Array, x: int, y: int) -> tuple[int, int]:
    """Shift a layer so its visible pixels stay ``MARGIN`` inside the frame (when they fit)."""
    rows = np.nonzero((a > 0.05).any(axis=1))[0]
    cols = np.nonzero((a > 0.05).any(axis=0))[0]
    if rows.size == 0:
        return x, y
    bx0, bx1, by0, by1 = int(cols[0]), int(cols[-1]) + 1, int(rows[0]), int(rows[-1]) + 1
    if bx1 - bx0 <= WIDTH - 2 * MARGIN:
        x = min(max(x, MARGIN - bx0), WIDTH - MARGIN - bx1)
    if by1 - by0 <= HEIGHT - 2 * MARGIN:
        y = min(max(y, MARGIN - by0), HEIGHT - MARGIN - by1)
    return x, y


def _place(
    canvas: Array,
    rgb: Array,
    a: Array,
    x: int,
    y: int,
    shadow: tuple[float, float, float, float] | None,
) -> tuple[Box, Array, float]:
    if shadow is not None:
        dx, dy, sigma, opacity = shadow
        px.darken(canvas, _shadow(a, dx=dx, dy=dy, sigma=sigma, opacity=opacity), x, y)
    box = px.place(canvas, rgb, a, x, y)
    cover = np.zeros((HEIGHT, WIDTH), np.float32)
    _stamp(cover, a, x, y)
    ys, xs = np.nonzero(cover > 0.2)
    drawn = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1) if ys.size else box
    return drawn, cover, float((a > 0.5).sum())


def _stamp(cover: Array, a: Array, x: int, y: int) -> None:
    h, w = a.shape
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, WIDTH), min(y + h, HEIGHT)
    if x0 < x1 and y0 < y1:
        region = cover[y0:y1, x0:x1]
        np.maximum(region, a[y0 - y : y1 - y, x0 - x : x1 - x], out=region)


def _draw_layer(canvas: Array, layer: Layer, scene: StudioScene) -> tuple[Box, Array, float] | None:
    comp = scene.composition
    c = scene.colours
    k = layer.kind
    punch = comp.intensity
    if k is LayerKind.SPARKS:
        _sparks(canvas, layer, c)
        return None
    if k is LayerKind.STICKER:  # the owner's own element: as it is, with a white sticker edge
        rgb, a = _fit(*_picture(_file(scene, _ref(layer), "sticker"), "sticker"), layer.box)
        rgb, a = _glow(rgb, a, spread=5, sigma=8, opacity=0.9, colour=_WHITE)
        return _put(canvas, rgb, a, layer, shadow=(10, 16, 16, 0.5))
    if k is LayerKind.LOGO:
        rgb, a = _fit(*_picture(_file(scene, _ref(layer), "logo"), "logo"), layer.box.inset(0.04))
        rgb, a = _glow(rgb, a, spread=6, sigma=12, opacity=0.9, colour=_WHITE)
        return _put(canvas, rgb, a, layer, shadow=(10, 16, 18, 0.5))
    if k is LayerKind.PAGE:  # a brochure page as it is (never cut out), turned a little
        rgb, a = _fit(*_picture(_file(scene, _ref(layer), "page"), "page"), layer.box)
        rgb, a = _keystone(rgb, a, 0.12)
        rgb = _punch(rgb, 0.03 + 0.05 * punch)
        rgb, a = _glow(rgb, a, spread=3, sigma=34, opacity=0.6, colour=px.hex_rgb(c.blue_light))
        return _put(canvas, rgb, a, layer, shadow=(18, 26, 26, 0.6))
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
            elif layer.conceal is Concealment.MOSAIC:
                rgb = _mosaic(rgb, a)
            # a thin light edge and a wide warm back light (the reference's gold glow), not a
            # thick white sticker outline
            rgb, a = _glow(rgb, a, spread=4, sigma=6, opacity=0.8, colour=(1.0, 0.97, 0.88))
            rgb, a = _glow(
                rgb, a, spread=2, sigma=44, opacity=0.55 + 0.35 * punch, colour=_WARM_GLOW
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


def _keystone(rgb: Array, a: Array, squeeze: float) -> tuple[Array, Array]:
    """A flat page turned away to the right: the far edge is ``squeeze`` shorter (perspective)."""
    h, w = a.shape
    inset = h * squeeze / 2
    dst = ((0.0, 0.0), (w, inset), (w, h - inset), (0.0, h))  # where the page's corners go
    src = ((0.0, 0.0), (w, 0.0), (w, h), (0.0, h))
    rows: list[list[float]] = []
    rhs: list[float] = []
    for (x, y), (u, v) in zip(dst, src, strict=True):
        rows.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        rhs.append(u)
        rows.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        rhs.append(v)
    coef = tuple(float(c) for c in np.linalg.solve(np.array(rows, float), np.array(rhs, float)))

    def warp(plane: Array) -> Array:
        im = Image.fromarray(np.ascontiguousarray(plane, np.float32), mode="F")
        out = im.transform((w, h), Image.Transform.PERSPECTIVE, coef, Image.Resampling.BICUBIC)
        return np.asarray(out, np.float32)

    alpha = np.clip(warp(a), 0, 1)
    premultiplied = np.stack([warp(rgb[..., i] * a) for i in range(3)], axis=-1)
    colour = premultiplied / np.maximum(alpha, 1e-3)[..., None]
    return np.asarray(np.clip(colour, 0, 1), np.float32), alpha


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


def _mosaic(rgb: Array, a: Array, blocks: int = 20) -> Array:
    """Pixelated: the picture's colours and shape stay, the details (names, faces) are gone.

    ``blocks`` squares along the longer side; every square is the alpha-weighted mean of its
    pixels, so the cut-out's edge never bleeds dark into the colours. The coarse squares get
    a faint darker seam, like the censoring in a video editor.
    """
    h, w = a.shape
    size = max(6, round(max(h, w) / blocks))
    ph, pw = -(-h // size) * size, -(-w // size) * size
    weight = np.pad(a, ((0, ph - h), (0, pw - w)))
    colour = np.pad(rgb, ((0, ph - h), (0, pw - w), (0, 0))) * weight[..., None]
    cells = (ph // size, size, pw // size, size)
    mass = weight.reshape(cells).sum(axis=(1, 3))
    mean = colour.reshape(*cells, 3).sum(axis=(1, 3)) / np.maximum(mass, 1e-6)[..., None]
    out = np.repeat(np.repeat(mean, size, axis=0), size, axis=1)[:h, :w]
    seam = np.zeros((h, w), np.float32)
    seam[::size] = 1.0
    seam[:, ::size] = 1.0
    out = out * (1.0 - 0.10 * seam[..., None])
    return np.asarray(np.clip(out, 0, 1), np.float32)


def _partial(rgb: Array, a: Array) -> Array:
    soft = np.stack([ndimage.gaussian_filter(rgb[..., i], 6) for i in range(3)], axis=-1)
    lum = soft.mean(axis=2, keepdims=True)
    return np.asarray(np.clip((lum * 0.6 + soft * 0.4) * 0.28, 0, 1), np.float32)


def _cut_at_bar(a: Array, x: int, y: int) -> Array:
    """Nothing of a figure shows below the bottom-left bar's centre line (the bar covers it)."""
    (bx, by), _ = BARS[0]
    cols = np.arange(a.shape[1], dtype=np.float32) + x
    rows = np.arange(a.shape[0], dtype=np.float32)[:, None] + y
    line = by + (cols - bx) * BAR_SLOPE
    return np.asarray(a * np.clip(line[None, :] - rows, 0.0, 1.0), np.float32)


def _clear_hair_spill(rgb: Array, a: Array) -> tuple[Array, Array]:
    """Remove the flat grey of the photo backdrop that background removal leaves between curls.

    Only the head region (top third of the figure) near the outline is touched, and only pixels
    that are light and nearly neutral: hair is brown and skin is warm, so neither matches.
    """
    h = a.shape[0]
    sat = rgb.max(axis=2) - rgb.min(axis=2)
    lum = rgb.mean(axis=2)
    region = np.zeros(a.shape, bool)
    region[: round(h * 0.34)] = True
    scale = h / 2048  # the numbers below were tuned on a 2048 px figure
    near = ndimage.distance_transform_edt(a > 0.05) < 70 * scale
    spill = (sat < 0.14) & (lum > 0.50) & region & near & (a > 0)
    spill = ndimage.binary_closing(spill, iterations=2)
    spill = ndimage.binary_dilation(spill, iterations=3) & region & near & (sat < 0.22)
    keep = 1.0 - ndimage.gaussian_filter(spill.astype(np.float32), 1.2)
    return rgb, np.asarray(a * np.clip(keep, 0, 1), np.float32)


def _reaction(canvas: Array, layer: Layer, scene: StudioScene) -> tuple[Box, Array, float]:
    """The reaction scaled to the box HEIGHT (big head, chest cut by the frame), head centred
    on the box's centre line, the top of the hair at the box top."""
    c = scene.colours
    rgb, a = _picture(_file(scene, _ref(layer), "reaction"), "reaction")
    rgb, a = _clear_hair_spill(rgb, a)
    if layer.mirror:
        rgb, a = rgb[:, ::-1].copy(), a[:, ::-1].copy()
    h, w = a.shape
    scale = layer.box.h / h
    if w * scale > WIDTH * 0.62:  # wide poses (arms out) must not swallow the content side
        scale = WIDTH * 0.62 / w
    rgb, a = px.resize(rgb, a, max(8, round(w * scale)))
    my, mx = np.mgrid[0 : a.shape[0], 0 : a.shape[1]].astype(np.float32)
    head = a[: max(1, a.shape[0] // 4)]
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
    x = round(layer.box.cx - centre * a.shape[1])
    y = round(layer.box.y0)
    h0 = a.shape[0]
    lift = max(0.0, scene.composition.glow - 0.5) / 0.5  # the reference's wide white-blue halo
    rgb, a = _glow(
        rgb,
        a,
        spread=5 + 5 * lift,
        sigma=12 + 16 * lift,
        opacity=0.85 + 0.15 * lift,
        colour=_WHITE,
    )
    pad = (a.shape[0] - h0) // 2
    if x - pad < WIDTH // 2:  # a face on the left ends at the bottom-left bar (the reference)
        a = _cut_at_bar(a, x - pad, y - pad)
    return _place(canvas, rgb, a, x - pad, y - pad, (18, 10, 28, 0.55))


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
    # the reference's bursts: a gold core running out into magenta / violet / amber tips
    gold = (255, 214, 120)
    pink = ((255, 70, 190), (190, 90, 255), (255, 150, 40))[seed % 3]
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
                width=max(3, size // 170),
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
    halo = np.stack([ndimage.gaussian_filter(light[..., i], size / 45) for i in range(3)], -1)
    light = np.clip(light * 1.0 + halo * 2.2, 0, 1)
    x, y = round(layer.box.x0), round(layer.box.y0)
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + size, WIDTH), min(y + size, HEIGHT)
    if x0 >= x1 or y0 >= y1:
        return
    part = light[y0 - y : y1 - y, x0 - x : x1 - x]
    canvas[y0:y1, x0:x1] = 1 - (1 - canvas[y0:y1, x0:x1]) * (1 - part)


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

    # the band adds ~15 % and the tilt a little: the whole layer must fit the box
    room = box.w / (1.2 if comp.text_band else 1.05)
    while size > 60 and width_at(size) > room:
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
        ox = band_w - w - round(w * 0.03)  # the band runs out to the left, not under the chip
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
    tilt += comp.text_rotation
    layer_rgb, layer_a = px.rotate(layer_rgb, layer_a, tilt)
    lh, lw = layer_a.shape
    x = round(box.cx - lw / 2)
    y = round(box.cy - lh / 2)
    x, y = _inside(layer_a, x, y)
    # the band's frayed end must not run under YouTube's duration chip (bottom right)
    cols = np.nonzero((layer_a > 0.05).any(axis=0))[0]
    if cols.size and y + lh > TIMESTAMP_ZONE[1] and x + int(cols[-1]) > TIMESTAMP_ZONE[0] - 10:
        x = max(MARGIN - int(cols[0]), TIMESTAMP_ZONE[0] - 10 - int(cols[-1]))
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


#: The review grid (``domain.review``) and the size every picture is measured at, so a
#: render and a reference picture of any size give comparable numbers.
_GRID: Final = (3, 4)
_STATS_SIZE: Final = (640, 360)


def picture_stats(rgb: Array, subjects: Array | None = None) -> dict[str, float]:
    """Statistics of a flat picture: light, colourfulness (Hasler-Suesstrunk style), near-black
    share, edge detail, and the same per cell of a 4x3 grid (plus subject cover when known)."""
    im = Image.fromarray((np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")
    small = np.asarray(im.resize(_STATS_SIZE, Image.Resampling.LANCZOS), np.float32) / np.float32(
        255
    )
    luma = _luma(small)
    edge = np.hypot(ndimage.sobel(luma, 1), ndimage.sobel(luma, 0))
    rg = small[..., 0] - small[..., 1]
    yb = 0.5 * (small[..., 0] + small[..., 1]) - small[..., 2]

    def colour(sl: tuple[slice, slice]) -> float:
        a, b = rg[sl], yb[sl]
        return float(np.hypot(a.std(), b.std()) + 0.3 * np.hypot(a.mean(), b.mean()))

    everything = (slice(None), slice(None))
    out = {
        "luma_mean": float(luma.mean()),
        "colourfulness": colour(everything),
        "dark_share": float((luma < 0.07).mean()),
        "detail_mean": float(edge.mean()),
    }
    sub = None
    if subjects is not None:
        sub_im = Image.fromarray((np.clip(subjects, 0, 1) * 255).astype(np.uint8), "L")
        sub = np.asarray(sub_im.resize(_STATS_SIZE, Image.Resampling.BILINEAR), np.float32) / 255
    rows, cols = _GRID
    h, w = luma.shape
    for r in range(rows):
        for c in range(cols):
            sl = (
                slice(r * h // rows, (r + 1) * h // rows),
                slice(c * w // cols, (c + 1) * w // cols),
            )
            out[f"cell:{r}{c}:detail"] = float(edge[sl].mean())
            out[f"cell:{r}{c}:colour"] = colour(sl)
            out[f"cell:{r}{c}:luma"] = float(luma[sl].mean())
            if sub is not None:
                out[f"cell:{r}{c}:subject"] = float((sub[sl] > 0.5).mean())
    return out


def _head_box(comp: Composition, cover: Array | None) -> Box | None:
    """The head of the drawn reaction: from the top of the hair down to the neck (the
    narrowest row between 12 % and 50 % of the figure's height), the middle 90 % of its width."""
    layer = comp.layer("reaction")
    if layer is None or cover is None:
        return None
    mask = cover > 0.5
    rows = np.nonzero(mask.any(axis=1))[0]
    if rows.size < 8:
        return None
    top = int(rows[0])
    full = max(layer.box.h, float(rows[-1] - top))
    lo, hi = top + int(full * 0.12), min(HEIGHT - 1, top + int(full * 0.5))
    widths = mask.sum(axis=1).astype(np.float32)
    neck = top + int(full * 0.3)
    if hi > lo + 4:
        smooth = ndimage.uniform_filter1d(widths[lo:hi], 9)
        neck = lo + int(np.argmin(smooth))
    band = mask[top:neck]
    xs = np.nonzero(band)[1]
    if xs.size == 0:
        return None
    x0, x1 = np.percentile(xs, (5, 95))
    return int(x0), top, int(x1) + 1, neck


def _ring_contrast(luma: Array, m: NDArray[np.bool_], near: int, far: int) -> float:
    ring = ndimage.binary_dilation(m, iterations=far) & ~ndimage.binary_dilation(m, iterations=near)
    if not m.any() or not ring.any():
        return 0.0
    return float(min(1.0, abs(luma[m].mean() - luma[ring].mean()) * 2.2 + luma[ring].std()))


def _measure(
    canvas: Array, comp: Composition, cover: dict[str, Array], head: Box | None = None
) -> dict[str, float]:
    """Facts of the finished picture for the review (shares of the frame, light, colour,
    density per region, readability at 160 px)."""
    luma = _luma(canvas)
    total = float(WIDTH * HEIGHT)
    subjects = np.zeros((HEIGHT, WIDTH), np.float32)
    for plane in cover.values():
        np.maximum(subjects, plane, out=subjects)
    background = subjects < 0.1
    out: dict[str, float] = {
        "background_luma": float(luma[background].mean()) if background.any() else 0.0,
        "subject_share": float((subjects > 0.5).sum() / total),
        # dark, structure-less frame: what reads as "empty" in the feed
        "empty_share": float((luma < 0.07).sum() / total),
    }
    out |= picture_stats(canvas, subjects)
    if background.any():
        out["background_cool"] = float((canvas[..., 2] - canvas[..., 0])[background].mean())
    if head is not None and "reaction" in cover:
        x0, y0, x1, y1 = head
        face = cover["reaction"][max(0, y0) : y1, max(0, x0) : x1] > 0.5
        if face.any():
            out["face_luma"] = float(luma[max(0, y0) : y1, max(0, x0) : x1][face].mean())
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
        if m.any():
            # beyond the hero's own glow: does the lit object stand off the set?
            out["hero_separation"] = _ring_contrast(luma, m, 34, 70)
            out["hero_luma"] = float(luma[m].mean())
            out["hero_warmth"] = float((canvas[..., 0] - canvas[..., 2])[m].mean())
            # the same separation in a 160 px tile: does the focal point survive downscaling?
            k = WIDTH // 160
            tiny_luma = luma[: HEIGHT - HEIGHT % k, :].reshape(HEIGHT // k, k, WIDTH // k, k)
            tiny_luma = tiny_luma.mean(axis=(1, 3))
            tiny_m = m[: HEIGHT - HEIGHT % k, :].reshape(HEIGHT // k, k, WIDTH // k, k)
            tiny_m = tiny_m.mean(axis=(1, 3)) > 0.5
            out["mobile_hero_contrast"] = _ring_contrast(tiny_luma, tiny_m, 1, 3)
    if "text" in cover:
        m = cover["text"] > 0.5
        ring = ndimage.binary_dilation(m, iterations=10) & ~m
        if m.any() and ring.any():
            out["text_contrast"] = float(
                min(1.0, abs(luma[m].mean() - luma[ring].mean()) * 2.0 + 0.2)
            )
        if "reaction" in cover:
            body = cover["reaction"] > 0.5
            ys = np.nonzero(body.any(axis=1))[0]
            if ys.size:  # only the head counts: words over the chest are the reference look
                body[ys[0] + int((ys[-1] - ys[0]) * 0.45) :] = False
            overlap = body & m
            out["text_over_face"] = float(overlap.sum() / max(1, int(m.sum())))
    elements = [layer for layer in comp.layers if layer.kind is not LayerKind.SPARKS]
    out["layer_count"] = float(len(elements) + (1 if comp.caption else 0))
    return out


#: Layers whose being cut off or covered is a defect (the face bleeds off the frame on purpose).
_MUST_SHOW: Final = (
    LayerKind.PRODUCT,
    LayerKind.PAGE,
    LayerKind.LOGO,
    LayerKind.MYSTERY_BOX,
    LayerKind.PRICE_TAG,
    LayerKind.RANK_BADGE,
    LayerKind.QUESTION,
    LayerKind.VERSUS,
    LayerKind.WARNING,
    LayerKind.ARROW,
    LayerKind.STICKER,
)


def _bar_collisions(comp: Composition, cover: dict[str, Array], c: Colours) -> dict[str, float]:
    """``bar:<layer>``: the share of a must-show layer lying on a silver corner bar."""
    _, bars, _ = _bar_layer(c.silver_light, c.silver_mid, c.silver_dark)
    out: dict[str, float] = {}
    for layer in comp.layers:
        plane = cover.get(layer.name)
        if plane is None or layer.kind not in _MUST_SHOW:
            continue
        mine = plane > 0.5
        total = int(mine.sum())
        if total:
            out[f"bar:{layer.name}"] = float((mine & (bars > 0.5)).sum() / total)
    return out


def _visibility(
    comp: Composition, cover: dict[str, Array], totals: dict[str, float]
) -> dict[str, float]:
    """``visible:<layer>``: the share of each must-show layer that is in the frame and not
    covered by a layer drawn after it (the words count as drawn last)."""
    out: dict[str, float] = {}
    names = [layer.name for layer in comp.layers if layer.name in cover]
    above = cover["text"].copy() if "text" in cover else np.zeros((HEIGHT, WIDTH), np.float32)
    for name in reversed(names):
        layer = comp.layer(name)
        if layer is not None and layer.kind in _MUST_SHOW and totals.get(name, 0.0) > 0:
            mine = cover[name] > 0.5
            covered = mine & (above > 0.5)
            out[f"visible:{name}"] = float((mine.sum() - covered.sum()) / totals[name])
        np.maximum(above, cover[name], out=above)
    return out
