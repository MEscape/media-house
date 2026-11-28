"""The brochure as data: pages, the products printed on them, and where each one sits.

Coordinates are shares (0-1) of the page, origin top left, so a layout survives any render
resolution. Everything here is pure: the PDF reader (infrastructure) turns a file into
``PagePrimitives``; ``layout.read_page`` turns those into ``BrochurePage``s.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class Box:
    """An axis-aligned rectangle as shares of the page (x, y = top left)."""

    x: float
    y: float
    w: float
    h: float

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def bottom(self) -> float:
        return self.y + self.h

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def cy(self) -> float:
        return self.y + self.h / 2

    @property
    def area(self) -> float:
        return max(self.w, 0.0) * max(self.h, 0.0)

    def union(self, other: "Box") -> "Box":
        x0, y0 = min(self.x, other.x), min(self.y, other.y)
        x1, y1 = max(self.right, other.right), max(self.bottom, other.bottom)
        return Box(x0, y0, x1 - x0, y1 - y0)

    def intersection(self, other: "Box") -> float:
        w = min(self.right, other.right) - max(self.x, other.x)
        h = min(self.bottom, other.bottom) - max(self.y, other.y)
        return w * h if w > 0 and h > 0 else 0.0

    def covered_by(self, other: "Box") -> float:
        """Share of this box that lies inside ``other``."""
        return self.intersection(other) / self.area if self.area > 0 else 0.0

    def grown(self, dx: float, dy: float | None = None) -> "Box":
        dy = dx if dy is None else dy
        return Box(self.x - dx, self.y - dy, self.w + 2 * dx, self.h + 2 * dy)

    def clamped(self) -> "Box":
        x0, y0 = min(max(self.x, 0.0), 1.0), min(max(self.y, 0.0), 1.0)
        x1, y1 = min(max(self.right, 0.0), 1.0), min(max(self.bottom, 0.0), 1.0)
        return Box(x0, y0, max(x1 - x0, 0.0), max(y1 - y0, 0.0))


@dataclass(frozen=True, slots=True)
class TextRun:
    """One run of the PDF text layer (a line or a part of one) with its box."""

    text: str
    box: Box


@dataclass(frozen=True, slots=True)
class ImageBlock:
    """An embedded raster picture of the page. ``alpha`` = it carries its own soft mask (a
    picture the designer already cut out); ``px`` its pixel size in the file."""

    index: int
    box: Box
    px_w: int
    px_h: int
    alpha: bool
    #: Share of the visible box the picture covers (a packshot ~0.8, a spark burst ~0.2).
    solidity: float = 1.0
    #: Share of each edge of the visible box (left, top, right, bottom) that is solid: a
    #: straight cut where the picture was clipped.
    edges: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)


@dataclass(frozen=True, slots=True)
class PagePrimitives:
    """What a PDF reader sees on one page: text runs and embedded pictures."""

    index: int
    width_pt: float
    height_pt: float
    runs: tuple[TextRun, ...]
    images: tuple[ImageBlock, ...]


@dataclass(frozen=True, slots=True)
class PriceTag:
    """A printed price: ``cents`` (9999 = 99,99 EUR), its box and the text as printed."""

    cents: int
    text: str
    box: Box


@dataclass(frozen=True, slots=True)
class BrochureItem:
    """One product as printed.

    ``focus`` is the area the camera frames when it is talked about (name, picture and price
    together); ``picture`` the product photo's box (None when no picture belongs to it);
    ``article`` the retailer's article number when printed (a stable identity across
    brochures)."""

    item_id: str
    page: int
    name: str
    name_box: Box
    focus: Box
    price: PriceTag | None = None
    picture: Box | None = None
    picture_index: int | None = None
    picture_alpha: bool = False
    #: The picture runs off the page (the PDF shows the product cut off).
    picture_clipped: bool = False
    article: str = ""
    details: tuple[str, ...] = ()
    #: Pack size line as printed ("36 Schuss", "4 Stück", "15 Teile").
    pack: str = ""
    #: What the brochure prints instead of a price ("Preis folgt").
    price_note: str = ""


@dataclass(frozen=True, slots=True)
class BrochurePage:
    index: int
    #: Page number as printed in the footer ("13"), "" when none is printed.
    label: str
    #: Width / height of the page.
    aspect: float
    items: tuple[BrochureItem, ...] = ()
    #: The page's text runs (cleaned): what else is printed (order forms, opening times).
    runs: tuple[TextRun, ...] = ()


@dataclass(frozen=True, slots=True)
class Brochure:
    """A whole brochure. ``brochure_id`` is the content hash of the PDF (stable identity)."""

    brochure_id: str
    title: str
    pages: tuple[BrochurePage, ...] = field(default_factory=tuple)

    def item(self, item_id: str) -> BrochureItem | None:
        for p in self.pages:
            for i in p.items:
                if i.item_id == item_id:
                    return i
        return None

    @property
    def items(self) -> tuple[BrochureItem, ...]:
        return tuple(i for p in self.pages for i in p.items)


@dataclass(frozen=True, slots=True)
class ProductPicture:
    """A product's picture saved from the PDF: the PNG, its 64-bit difference hash (hex) and
    whether it carries the designer's own cut-out (soft mask)."""

    path: str
    dhash: str
    alpha: bool


def hamming(a: str, b: str) -> int:
    """Bits that differ between two hex hashes (64 = nothing alike)."""
    try:
        return bin(int(a, 16) ^ int(b, 16)).count("1")
    except ValueError:
        return 64
