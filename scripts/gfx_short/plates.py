"""Procedural plates and cut-outs for the graphics-first Shorts (paper, dark grid, packshot cut-outs)."""

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 1920


def _noise(rng: np.random.Generator, scale: int) -> np.ndarray:
    small = rng.random((H // scale + 2, W // scale + 2)).astype(np.float32)
    return np.asarray(Image.fromarray(small).resize((W, H), Image.Resampling.BICUBIC), dtype=np.float32)


def paper(seed: int = 3) -> Image.Image:
    """Crumpled paper: ridged noise, embossed with a light from the top left, warm vignette."""
    rng = np.random.default_rng(seed)
    height = sum(abs(_noise(rng, s) - 0.5) * a for s, a in ((420, 1.0), (160, 0.7), (60, 0.35), (22, 0.12)))
    gy, gx = np.gradient(height)
    light = (gx + gy) * 38.0
    grain = (rng.random((H, W)).astype(np.float32) - 0.5) * 6.0
    base = np.array([240, 234, 222], np.float32)
    img = base[None, None, :] + (light + grain)[..., None] * np.array([1.0, 1.0, 1.05], np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    v = np.hypot((xx - W / 2) / (W * 0.75), (yy - H / 2) / (H * 0.7))
    img *= (1.0 - 0.22 * np.clip(v, 0, 1) ** 2)[..., None]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))


def dark(seed: int = 5) -> Image.Image:
    """THE channel background: a black grid (the engine's 'dark grid' plate) with a faint warm glow rising
    from the bottom edge and a soft vignette. Used behind every full-frame scene of every Short."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    img = np.zeros((H, W, 3), np.float32)
    img[...] = np.array([7, 7, 11], np.float32)
    bottom = np.clip((yy - H * 0.55) / (H * 0.45), 0, 1) ** 2.2
    img += bottom[..., None] * np.array([46, 20, 6], np.float32)           # ember glow, low and quiet
    top = np.clip(1 - yy / (H * 0.5), 0, 1) ** 2
    img += top[..., None] * np.array([8, 10, 22], np.float32)
    minor = ((xx % 60) < 1.5) | ((yy % 60) < 1.5)
    major = ((xx % 240) < 2.5) | ((yy % 240) < 2.5)
    img += minor[..., None] * np.array([13, 14, 20], np.float32)
    img += major[..., None] * np.array([22, 24, 34], np.float32)
    img += (rng.random((H, W, 1)).astype(np.float32) - 0.5) * 3.0
    v = np.hypot((xx - W / 2) / (W * 0.8), (yy - H / 2) / (H * 0.7))
    img *= (1.0 - 0.35 * np.clip(v, 0, 1) ** 2)[..., None]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))


def cutout(src: str, out: str, size: int = 1000, thresh: int = 22) -> None:
    """Remove a white studio background: flood fill from the corners, keep inner whites."""
    im = Image.open(src).convert("RGBA")
    if im.getchannel("A").getextrema()[0] < 250:  # already transparent
        im.thumbnail((size, size), Image.Resampling.LANCZOS)
        im.save(out)
        return
    rgb = im.convert("RGB")
    marker = (255, 0, 255)
    for pt in ((0, 0), (rgb.width - 1, 0), (0, rgb.height - 1), (rgb.width - 1, rgb.height - 1)):
        ImageDraw.floodfill(rgb, pt, marker, thresh=thresh)
    a = np.asarray(rgb)
    bg = (a[..., 0] == 255) & (a[..., 1] == 0) & (a[..., 2] == 255)
    alpha = Image.fromarray(np.where(bg, 0, 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3)).filter(
        ImageFilter.GaussianBlur(1.2))
    im.putalpha(alpha)
    im.thumbnail((size, size), Image.Resampling.LANCZOS)
    im.save(out)
