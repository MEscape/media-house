"""PDF pages, text runs and embedded pictures through PDFium (``pypdfium2``, Apache-2.0/BSD).

Optional dependency group ``documents``. A page is read as text runs (the text layer's own
rectangles) and image objects (their placement on the page, pixel size and whether they carry a
soft mask). Rendering keeps the page's own colours; nothing is re-encoded mid-way.
"""

from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray
from PIL import Image, ImageDraw

from media_house.modules.brochure_show.domain.model import (
    Box,
    ImageBlock,
    PagePrimitives,
    ProductPicture,
    TextRun,
)
from media_house.shared.errors import ExternalSystemError


def _pdfium() -> Any:
    try:
        import pypdfium2 as pdfium
    except ImportError as exc:  # optional group "documents"
        raise ExternalSystemError(
            "pypdfium2 is not installed",
            user_message="PDF-Leser fehlt: 'uv sync --extra documents' ausführen.",
        ) from exc
    return pdfium


class PdfiumBrochureReader:
    """Reads brochure PDFs. Every call opens the file anew (PDFium handles are not shared
    between threads)."""

    def page_count(self, path: Path) -> int:
        doc = _pdfium().PdfDocument(str(path))
        try:
            return len(doc)
        finally:
            doc.close()

    def primitives(self, path: Path) -> list[PagePrimitives]:
        pdfium = _pdfium()
        import pypdfium2.raw as raw

        doc = pdfium.PdfDocument(str(path))
        try:
            pages: list[PagePrimitives] = []
            for index in range(len(doc)):
                page = doc[index]
                w, h = page.get_size()
                tp = page.get_textpage()
                runs: list[TextRun] = []
                for k in range(tp.count_rects()):
                    left, bottom, right, top = tp.get_rect(k)
                    text = tp.get_text_bounded(left, bottom, right, top)
                    if text.strip():
                        runs.append(
                            TextRun(
                                text,
                                Box(
                                    left / w, (h - top) / h, (right - left) / w, (top - bottom) / h
                                ),
                            )
                        )
                images: list[ImageBlock] = []
                for k, obj in enumerate(page.get_objects(max_depth=4)):
                    if obj.type != raw.FPDF_PAGEOBJ_IMAGE:
                        continue
                    left, bottom, right, top = obj.get_bounds()
                    px_w, px_h = obj.get_px_size()
                    placed = Box(left / w, (h - top) / h, (right - left) / w, (top - bottom) / h)
                    visible = _visible(obj)
                    images.append(
                        ImageBlock(
                            index=k,
                            box=placed if visible is None else _inside(placed, visible[:4]),
                            px_w=int(px_w),
                            px_h=int(px_h),
                            alpha=visible is not None,
                            solidity=1.0 if visible is None else visible[4],
                            edges=(0.0, 0.0, 0.0, 0.0) if visible is None else visible[5],
                        )
                    )
                pages.append(PagePrimitives(index, float(w), float(h), tuple(runs), tuple(images)))
                tp.close()
                page.close()
            return pages
        except Exception as exc:  # PDFium raises its own error types
            raise ExternalSystemError(f"cannot read PDF {path}: {exc}") from exc
        finally:
            doc.close()

    def render_page(self, path: Path, index: int, height_px: int) -> Image.Image:
        """The page as an RGB picture ``height_px`` tall (vector text stays sharp)."""
        doc = _pdfium().PdfDocument(str(path))
        try:
            page = doc[index]
            _, h = page.get_size()
            image: Image.Image = page.render(scale=height_px / h).to_pil().convert("RGB")
            page.close()
            return image
        finally:
            doc.close()

    def save_picture(
        self, path: Path, page_index: int, object_index: int, out: Path
    ) -> ProductPicture:
        picture = self.picture(path, page_index, object_index)
        alpha = picture.getchannel("A")
        low, _ = alpha.getextrema()
        bbox = alpha.point(lambda a: 255 if a > 24 else 0).getbbox()
        picture = picture.crop(bbox) if bbox else picture
        out.parent.mkdir(parents=True, exist_ok=True)
        picture.save(out)
        opaque = isinstance(low, (int, float)) and low >= 250
        return ProductPicture(str(out), dhash(picture), not opaque)

    def save_price(self, path: Path, page_index: int, box: Box, out: Path) -> Path | None:
        """The retailer's own printed price (digits, asterisk, the tag or plain colour behind
        them) cut out of the page at a sharp size: the brochure's price design, not ours.

        The crop grows from the digits outwards while the ring around it stays ONE flat
        colour: a red tag stops at its own edge, a plain blue page grows to a small margin.
        A price on a photo (a ring that is never flat) has no usable plate: ``None``."""
        doc = _pdfium().PdfDocument(str(path))
        try:
            page = doc[page_index]
            _, height_pt = page.get_size()
            scale = min(max(3.0, 150.0 / max(box.h * height_pt, 1.0)), 10.0)
            full: Image.Image = page.render(scale=scale).to_pil().convert("RGB")
            page.close()
        finally:
            doc.close()
        crop = price_plate(full, box)
        if crop is None:
            return None
        out.parent.mkdir(parents=True, exist_ok=True)
        crop.save(out)
        return out

    def picture(self, path: Path, page_index: int, object_index: int) -> Image.Image:
        """One embedded picture in its own pixels, RGBA with the designer's soft mask applied."""
        pdfium = _pdfium()
        import pypdfium2.raw as raw

        doc = pdfium.PdfDocument(str(path))
        try:
            page = doc[page_index]
            for k, obj in enumerate(page.get_objects(max_depth=4)):
                if k == object_index and obj.type == raw.FPDF_PAGEOBJ_IMAGE:
                    image: Image.Image = obj.get_bitmap(render=True).to_pil().convert("RGBA")
                    return image
            raise ExternalSystemError(f"no picture {object_index} on page {page_index}")
        finally:
            doc.close()


#: How far the crop may reach beyond the digits (multiples of their height): at least a margin,
#: at most this much (a tag is never larger).
_PLATE_MARGIN = 0.18
_PLATE_MAX = 0.55
#: A price on a plain page keeps only this much around its digits (not the lines beside it).
_TIGHT = 0.1
#: Right of the digits the asterisk / "€" marker sits.
_PLATE_TAIL = 0.3
#: A ring is a plate when few of its pixels sit next to a sharp edge (a gradient or a flat colour
#: has none; text, a photo, the edge of a tag has); the next ring is another colour above this.
_BUSY_SHARE = 0.06
_EDGE = 14.0
_STEP = 30.0


def _ring(pixels: NDArray[np.uint8]) -> tuple[NDArray[np.float32], float]:
    """Mean colour of the outer 2 px band and the share of its pixels at a sharp edge."""
    bands = [
        pixels[:2],
        pixels[-2:],
        pixels[:, :2].transpose(1, 0, 2),
        pixels[:, -2:].transpose(1, 0, 2),
    ]
    flat = np.concatenate([b.reshape(-1, 3) for b in bands]).astype(np.float32)
    along = np.concatenate(
        [np.abs(np.diff(b.astype(np.float32), axis=1)).max(axis=2).ravel() for b in bands]
    )
    return flat.mean(axis=0), float((along > _EDGE).mean())


def price_plate(page: Image.Image, box: Box) -> Image.Image | None:
    """The price crop with rounded corners (RGBA), or ``None`` without a plate."""
    pw, ph = page.size
    x0, y0, x1, y1 = box.x * pw, box.y * ph, box.right * pw, box.bottom * ph
    h = max(y1 - y0, 1.0)
    pixels = np.asarray(page)

    def cut(grow: float) -> NDArray[np.uint8]:
        left, top = int(max(x0 - grow * h, 0)), int(max(y0 - grow * h, 0))
        right = int(min(x1 + (grow + _PLATE_TAIL) * h, pw))
        bottom = int(min(y1 + grow * h, ph))
        return pixels[top:bottom, left:right]

    grow = _PLATE_MARGIN
    colour, busy = _ring(cut(grow))
    if busy > _BUSY_SHARE:
        return None
    best = grow
    bounded = False
    while grow + 0.06 <= _PLATE_MAX:
        grow += 0.06
        ring, busy = _ring(cut(grow))
        if busy > _BUSY_SHARE or float(np.abs(ring - colour).max()) > _STEP:
            bounded = True  # left the plate: the next ring is another colour or no longer calm
            break
        colour, best = ring, grow
    if not bounded:
        best = _TIGHT  # the plate is the page itself: the digits and their tight margin
    tile = Image.fromarray(cut(best))
    mask = Image.new("L", tile.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, tile.width - 1, tile.height - 1), radius=int(h * 0.3), fill=255
    )
    tile = tile.convert("RGBA")
    tile.putalpha(mask)
    return tile


def dhash(picture: Image.Image) -> str:
    """64-bit difference hash of the picture on white (transparency does not change it)."""
    ground = Image.new("RGBA", picture.size, (255, 255, 255, 255))
    ground.alpha_composite(picture.convert("RGBA"))
    small = ground.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    px = list(small.getdata())
    bits = 0
    for row in range(8):
        for col in range(8):
            bits = (bits << 1) | int(px[row * 9 + col] > px[row * 9 + col + 1])
    return f"{bits:016x}"


def _visible(
    obj: Any,
) -> tuple[float, float, float, float, float, tuple[float, float, float, float]] | None:
    """For a picture with a soft mask: the share (x0, y0, x1, y1) of its pixels that is not
    transparent (a cut-out product sits in a larger transparent canvas). None = opaque."""
    try:
        bitmap = obj.get_bitmap(render=True).to_pil()
    except Exception:  # noqa: BLE001 - an unreadable picture is treated as opaque
        return None
    if bitmap.mode != "RGBA":
        return None
    alpha = bitmap.getchannel("A")
    low, _ = alpha.getextrema()
    if low >= 250:
        return None
    bbox = alpha.point(lambda a: 255 if a > 24 else 0).getbbox()
    if bbox is None:
        # fully transparent: shows nothing (never a product)
        return 0.0, 0.0, 1.0, 1.0, 0.0, (0.0, 0.0, 0.0, 0.0)
    w, h = bitmap.size
    inside = alpha.crop(bbox)
    histogram = inside.histogram()
    covered = sum(n for value, n in enumerate(histogram) if value > 128)
    solidity = covered / max(inside.size[0] * inside.size[1], 1)
    iw, ih = inside.size
    lines = (
        inside.crop((0, 0, 1, ih)),
        inside.crop((0, 0, iw, 1)),
        inside.crop((iw - 1, 0, iw, ih)),
        inside.crop((0, ih - 1, iw, ih)),
    )
    edges = tuple(
        sum(n for v, n in enumerate(e.histogram()) if v > 200) / max(e.size[0] * e.size[1], 1)
        for e in lines
    )
    return (
        bbox[0] / w,
        bbox[1] / h,
        bbox[2] / w,
        bbox[3] / h,
        solidity,
        (
            edges[0],
            edges[1],
            edges[2],
            edges[3],
        ),
    )


def _inside(placed: Box, share: tuple[float, float, float, float]) -> Box:
    """The part ``share`` of a placed picture (assumes an unrotated placement)."""
    x0, y0, x1, y1 = share
    return Box(
        placed.x + x0 * placed.w,
        placed.y + y0 * placed.h,
        (x1 - x0) * placed.w,
        (y1 - y0) * placed.h,
    )
