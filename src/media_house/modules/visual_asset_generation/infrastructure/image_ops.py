"""Pixel operations on float32 arrays in [0, 1]. Pure functions, no I/O.

Colour convention: ``rgb`` is *straight* (not multiplied by alpha) unless a name says
``premultiplied``. Alpha is always ``(H, W)``.
"""

import numpy as np
from numpy.typing import NDArray
from PIL import Image
from scipy import ndimage
from scipy.spatial import ConvexHull, QhullError

type Array = NDArray[np.float32]

_EIGHT_CONNECTED = np.ones((3, 3), dtype=bool)
#: Components smaller than this share of the largest one are specks, not parts of the subject.
_SPECK_RATIO = 0.001
_SPECK_MIN_PIXELS = 16
#: Enclosed holes smaller than this share of the subject are matting errors, not product holes.
_HOLE_RATIO = 0.002
#: Alpha below/above these is snapped to 0/1 so near-invisible haze does not widen the crop.
_LEVEL_LOW, _LEVEL_HIGH = 0.03, 0.97
_VISIBLE = 2.0 / 255.0
#: Pixels this close to the solid core get their colour from it (background fringe zone).
_FRINGE_WIDTH = 4.0
#: Enlarging more than this factor smooths the matte first.
_SMOOTH_UPSCALE_FROM = 1.5


def clean_matte(matte: Array) -> Array:
    """Conservative clean-up of an AI matte: drop specks, fill tiny holes, smooth only the edge.

    Never erodes: every pixel the model kept stays (thin cables, handles and text survive).
    """
    solid = matte >= 0.5
    if not solid.any():
        return matte
    labels, count = ndimage.label(solid, structure=_EIGHT_CONNECTED)
    areas = np.bincount(labels.ravel(), minlength=count + 1)[1:]
    keep_ids = np.flatnonzero(areas >= max(_SPECK_MIN_PIXELS, _SPECK_RATIO * areas.max())) + 1
    kept = np.isin(labels, keep_ids)
    # Keep the soft rim around kept regions; clear everything farther away.
    support = ndimage.binary_dilation(kept, iterations=2)
    result = np.where(support, matte, 0.0).astype(np.float32)

    hole_labels, hole_count = ndimage.label(ndimage.binary_fill_holes(kept) & ~kept)
    if hole_count:
        hole_areas = np.bincount(hole_labels.ravel(), minlength=hole_count + 1)[1:]
        small = np.flatnonzero(hole_areas <= _HOLE_RATIO * kept.sum()) + 1
        result = np.where(np.isin(hole_labels, small), 1.0, result).astype(np.float32)

    # Smooth the transition band only: halve toward a light blur so contours stay put.
    band = ndimage.binary_dilation((result > 0.02) & (result < 0.98))
    blurred = ndimage.gaussian_filter(result, 0.8)
    result = np.where(band, 0.5 * result + 0.5 * blurred, result)
    levelled = np.clip((result - _LEVEL_LOW) / (_LEVEL_HIGH - _LEVEL_LOW), 0.0, 1.0)
    return np.asarray(levelled, dtype=np.float32)


#: A packshot mask whose area is less than this share of its convex hull lost parts of the
#: product (a white lid on a white shop page); measured: good packshots 0.86-1.0, the
#: Pyrodrohne box with its lid missing 0.42.
_SOLIDITY_OK = 0.75
#: The border counts as a flat background when this share of it is one colour.
_FLAT_BORDER = 0.8
#: Per-channel distance to the background colour that still is background.
_BG_TOLERANCE = 0.04


def solidity(mask: NDArray[np.bool_]) -> float:
    """Mask area / area of its convex hull (1 = a convex box, low = parts missing)."""
    if not mask.any():
        return 0.0
    ys, xs = np.nonzero(mask)
    pts = np.c_[xs, ys][:: max(1, len(xs) // 20000)].astype(np.float64)
    try:
        hull = ConvexHull(pts).volume
    except QhullError:
        return 1.0
    return float(min(1.0, mask.sum() / max(hull, 1.0)))


def solidify(matte: Array, flat_rgb: Array) -> tuple[Array, str]:
    """A product packshot is one solid object: every hole inside it is filled, and when the
    model lost a large part of it (low solidity) on a flat shop background, everything that is
    not that background colour (flooded in from the border) joins the mask. The outer rim of
    the added part is cut back two pixels so no background fringe appears. Returns the matte
    and what was done (for the cut-out's report)."""
    hard = matte >= 0.5
    if not hard.any():
        return matte, "empty"
    filled = ndimage.binary_fill_holes(hard)
    notes = []
    if (filled & ~hard).any():
        notes.append(f"holes filled {(filled & ~hard).mean():.3f}")
    before = solidity(filled)
    if before < _SOLIDITY_OK:
        border = np.concatenate([flat_rgb[0], flat_rgb[-1], flat_rgb[:, 0], flat_rgb[:, -1]])
        ref = np.median(border, axis=0)
        share = float((np.abs(border - ref).max(axis=1) <= _BG_TOLERANCE).mean())
        if share >= _FLAT_BORDER:
            near = np.abs(flat_rgb - ref).max(axis=2) <= _BG_TOLERANCE
            labels, _ = ndimage.label(near)
            edge = np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))
            background = np.isin(labels, edge[edge > 0])
            subject = ndimage.binary_opening(~background, iterations=2)
            subject = ndimage.binary_erosion(subject, iterations=2)
            union = ndimage.binary_fill_holes(filled | subject)
            after = solidity(union)
            if after > before:
                filled = union
                notes.append(f"flat background: solidity {before:.2f} -> {after:.2f}")
            else:
                notes.append(f"solidity {before:.2f}: flat background did not help")
        else:
            notes.append(f"solidity {before:.2f}, background not flat ({share:.2f})")
    added = ndimage.gaussian_filter((filled & ~hard).astype(np.float32), 0.8)
    out = np.maximum(matte, np.where(filled, np.maximum(added, (filled & ~hard)), 0.0))
    return np.asarray(np.clip(out, 0.0, 1.0), dtype=np.float32), "; ".join(notes) or "solid"


def mask_bbox(alpha: Array, threshold: float) -> tuple[int, int, int, int] | None:
    """``(left, top, right, bottom)`` (right/bottom exclusive) of pixels above ``threshold``."""
    ys, xs = np.nonzero(alpha > threshold)
    if ys.size == 0:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def visible_bbox(alpha: Array) -> tuple[int, int, int, int] | None:
    return mask_bbox(alpha, _VISIBLE)


def decontaminate(rgb: Array, alpha: Array) -> Array:
    """Replace the colour of soft edge pixels with the nearest solid subject colour.

    Removes background-coloured fringes (white/dark halos) that the matte lets through.
    """
    core = ndimage.binary_erosion(alpha >= 0.95)
    if core.sum() < _SPECK_MIN_PIXELS:
        core = alpha >= 0.95
    if not core.any() or core.all():
        return rgb
    distance, indices = ndimage.distance_transform_edt(~core, return_indices=True)
    nearest = rgb[indices[0], indices[1]]
    # Only the thin rim: wide semi-transparent areas keep their own colour (no streaks).
    replace = ~core & (distance <= _FRINGE_WIDTH)
    return np.asarray(np.where(replace[..., None], nearest, rgb), dtype=np.float32)


def resize(rgb: Array, alpha: Array, size: tuple[int, int]) -> tuple[Array, Array]:
    """Lanczos resize of colour and alpha as separate planes.

    Colour is safe to resample on its own because ``decontaminate`` already extended clean
    subject colour past the edge; premultiplying instead lets Lanczos ringing skew the colour
    of low-alpha edge pixels.
    """
    width, height = size
    upscaling = width / alpha.shape[1] > _SMOOTH_UPSCALE_FROM
    if upscaling:  # a low-res matte would otherwise show stair-steps along the contour
        alpha = ndimage.gaussian_filter(alpha, 1.2)
    planes = [rgb[..., 0], rgb[..., 1], rgb[..., 2], alpha]
    resized = [
        np.asarray(Image.fromarray(c, mode="F").resize((width, height), Image.Resampling.LANCZOS))
        for c in planes
    ]
    out_rgb = np.clip(np.stack(resized[:3], axis=-1), 0.0, 1.0)
    out_alpha = np.clip(resized[3], 0.0, 1.0)
    if upscaling:  # re-sharpen the softened contour with a smoothstep around 0.5
        t = np.clip((out_alpha - 0.2) / 0.6, 0.0, 1.0)
        out_alpha = t * t * (3.0 - 2.0 * t)
    return out_rgb.astype(np.float32), out_alpha.astype(np.float32)


def make_glow(alpha: Array, *, spread: float, sigma: float, opacity: float) -> Array:
    """Glow alpha from the subject silhouette: grow by ``spread`` px, blur, scale by opacity."""
    distance = ndimage.distance_transform_edt(alpha < 0.5)
    grown = np.maximum(alpha, np.clip(spread + 1.0 - distance, 0.0, 1.0))
    if sigma > 0:
        grown = ndimage.gaussian_filter(grown, sigma, truncate=3.0, mode="constant")
    return np.asarray(np.clip(grown * opacity, 0.0, 1.0), dtype=np.float32)


def composite_over_glow(
    rgb: Array,
    alpha: Array,
    glow_alpha: Array,
    glow_color: tuple[float, float, float],
) -> tuple[Array, Array]:
    """Subject OVER glow. Where the subject is opaque the glow contributes exactly nothing."""
    color = np.asarray(glow_color, dtype=np.float32)
    behind = glow_alpha * (1.0 - alpha)
    out_alpha = alpha + behind
    premultiplied = rgb * alpha[..., None] + color * behind[..., None]
    safe = np.where(out_alpha > 1e-6, out_alpha, 1.0)[..., None]
    out_rgb = np.where(out_alpha[..., None] > 1e-6, premultiplied / safe, color)
    return np.clip(out_rgb, 0.0, 1.0).astype(np.float32), np.clip(out_alpha, 0.0, 1.0)


# --- enhancement of a clean cutout (straight colour, alpha in [0, 1]) ---------------------------


def grow(alpha: Array, width: float) -> Array:
    """The silhouette widened by ``width`` px with a one-pixel soft edge (a stroke's coverage)."""
    distance = ndimage.distance_transform_edt(alpha < 0.5)
    return np.asarray(np.maximum(alpha, np.clip(width + 0.5 - distance, 0.0, 1.0)), np.float32)


def soft_shadow(alpha: Array, *, dx: float, dy: float, sigma: float, opacity: float) -> Array:
    shifted = ndimage.shift(alpha, (dy, dx), order=1, mode="constant", cval=0.0)
    if sigma > 0:
        shifted = ndimage.gaussian_filter(shifted, sigma, truncate=3.0, mode="constant")
    return np.asarray(np.clip(shifted * opacity, 0.0, 1.0), dtype=np.float32)


def inner_rim(alpha: Array, width: float) -> Array:
    """Weight 1 at the silhouette edge fading to 0 at ``width`` px inside; 0 outside."""
    inside = ndimage.distance_transform_edt(alpha >= 0.5)
    return np.asarray(alpha * np.clip(1.0 - inside / width, 0.0, 1.0), dtype=np.float32)


def screen(rgb: Array, color: tuple[float, float, float], weight: Array) -> Array:
    """Light added the way a screen blend adds it (never darker, never past white)."""
    light = np.asarray(color, dtype=np.float32) * weight[..., None]
    return np.asarray(1.0 - (1.0 - rgb) * (1.0 - light), dtype=np.float32)


def contrast(rgb: Array, amount: float) -> Array:
    return np.asarray(np.clip((rgb - 0.5) * (1.0 + amount) + 0.5, 0.0, 1.0), dtype=np.float32)


def rotate(rgb: Array, alpha: Array, degrees: float) -> tuple[Array, Array]:
    """Bicubic rotation on premultiplied planes (no dark fringe), canvas grown to fit."""
    planes = [rgb[..., c] * alpha for c in range(3)] + [alpha]
    turned = [
        np.asarray(
            Image.fromarray(p, mode="F").rotate(
                degrees, resample=Image.Resampling.BICUBIC, expand=True, fillcolor=0.0
            ),
            dtype=np.float32,
        )
        for p in planes
    ]
    out_alpha = np.clip(turned[3], 0.0, 1.0)
    safe = np.where(out_alpha > 1e-6, out_alpha, 1.0)[..., None]
    out_rgb = np.clip(np.stack(turned[:3], axis=-1) / safe, 0.0, 1.0)
    return out_rgb.astype(np.float32), out_alpha.astype(np.float32)


def over(
    top_rgb: Array,
    top_alpha: Array,
    bottom_rgb: Array,
    bottom_alpha: Array,
) -> tuple[Array, Array]:
    """Porter-Duff OVER on straight colour. Opaque top pixels stay exactly as they were."""
    behind = bottom_alpha * (1.0 - top_alpha)
    out_alpha = top_alpha + behind
    premultiplied = top_rgb * top_alpha[..., None] + bottom_rgb * behind[..., None]
    safe = np.where(out_alpha > 1e-6, out_alpha, 1.0)[..., None]
    out_rgb = np.where(out_alpha[..., None] > 1e-6, premultiplied / safe, top_rgb)
    return np.clip(out_rgb, 0.0, 1.0).astype(np.float32), np.clip(out_alpha, 0.0, 1.0)


def solid(shape: tuple[int, int], color: tuple[float, float, float]) -> Array:
    return np.broadcast_to(np.asarray(color, dtype=np.float32), (*shape, 3)).copy()
