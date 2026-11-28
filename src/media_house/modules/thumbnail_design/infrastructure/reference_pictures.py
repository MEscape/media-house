"""Identity references from a cut-out: the person on flat grey, and a head close-up.

The owner's photos are wide action-cam shots: the face is a small part of the frame. A head
close-up gives the image model several times more face pixels, and the flat grey removes the
room it would otherwise copy.
"""

from pathlib import Path
from typing import Final

import numpy as np
from PIL import Image

from media_house.modules.thumbnail_design.domain.errors import InputUnusable

_GREY: Final = (200, 200, 200, 255)
_MAX_SIDE: Final = 1024


def _load(cutout: Path) -> Image.Image:
    try:
        with Image.open(cutout) as im:
            return im.convert("RGBA")
    except OSError as exc:
        raise InputUnusable("reaction", "the cut-out cannot be read") from exc


def _grey(rgba: Image.Image) -> Image.Image:
    flat = Image.new("RGBA", rgba.size, _GREY)
    flat.alpha_composite(rgba)
    return flat.convert("RGB")


def _save(image: Image.Image, destination: Path, side: int) -> Path:
    image.thumbnail((side, side))
    destination.parent.mkdir(parents=True, exist_ok=True)
    image.save(destination, format="JPEG", quality=92)
    return destination


def head_box(alpha: np.ndarray) -> tuple[int, int, int, int] | None:
    """Head-and-shoulders box from a person mask (top of the mask = top of the hair)."""
    mask = alpha > 0.5
    rows = np.nonzero(mask.any(axis=1))[0]
    if rows.size == 0:
        return None
    height = mask.shape[0]
    top = int(rows[0])
    band = mask[top + int(height * 0.03) : top + int(height * 0.09)]
    cols = np.nonzero(band.any(axis=0))[0]
    if band.size == 0 or cols.size == 0:
        return None
    head_w = float(np.median(band.sum(axis=1)))
    head_h = head_w * 1.35
    cx = (cols[0] + cols[-1]) / 2
    y0, y1 = top - 0.18 * head_h, top + 1.75 * head_h
    w = (y1 - y0) * 0.85
    return round(cx - w / 2), round(y0), round(cx + w / 2), round(y1)


class PillowReferencePictures:
    def on_grey(self, cutout: Path, destination: Path) -> Path:
        rgba = _load(cutout)
        box = rgba.getchannel("A").getbbox()
        if box is not None:
            rgba = rgba.crop(box)
        return _save(_grey(rgba), destination, _MAX_SIDE)

    def head(self, cutout: Path, destination: Path) -> Path:
        rgba = _load(cutout)
        box = head_box(np.asarray(rgba.getchannel("A"), np.float32) / 255)
        if box is None:
            raise InputUnusable("reaction", "no person found in the photo")
        flat = Image.new("RGBA", rgba.size, _GREY)
        flat.alpha_composite(rgba)
        return _save(flat.crop(box).convert("RGB"), destination, 768)
