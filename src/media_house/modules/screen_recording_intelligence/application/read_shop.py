"""Use case: read a recorded shop session back into facts (pages, cart lines, totals).

Cost-aware: the address bar alone is read every ``url_step`` seconds (a thin strip, fast), the
whole frame only where it matters: every second of a cart page (its rows scroll by) and one
frame per product page. Account and checkout pages are private: never read, reported as spans
so an edit can keep them out of the picture.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from media_house.modules.screen_recording_intelligence.application.ports import TextReader
from media_house.modules.screen_recording_intelligence.domain.model import Rect, TextBox
from media_house.modules.screen_recording_intelligence.domain.shop import (
    CartLine,
    PageVisit,
    cart_adds,
    cart_lines,
    cart_totals,
    explain_changes,
    fold,
    merge_cart,
    page_visits,
)

#: Where a browser's address bar is (top strip of the frame).
ADDRESS_BAR = Rect(0.0, 0.0, 1.0, 0.12)
#: Where a shop's cart drawer opens (right side under the address bar).
CART_DRAWER = Rect(0.6, 0.1, 1.0, 1.0)
_CART_WORDS = ("warenkorb", "cart", "basket")
#: Listing pages (search, category): not a product page.
_LISTINGS = ("search", "suche", "feuerwerk/", "kategorie", "category")


@dataclass(frozen=True, slots=True)
class ReadShopCommand:
    path: Path
    duration: float
    #: the shop's domain as typed in the address bar ("pyroteam-store.de")
    domain: str
    url_step: float = 2.0


@dataclass(frozen=True, slots=True)
class ShopProductPage:
    url: str
    t0: float
    t1: float
    #: the product name the page shows (breadcrumb's last part or the largest title), "" if unread
    title: str


@dataclass(frozen=True, slots=True)
class ShopCapture:
    visits: tuple[PageVisit, ...]
    lines: tuple[CartLine, ...]
    #: the summary of the LAST cart page seen (after a code, if one was entered)
    totals: dict[str, Fraction]
    #: the summary when the cart was first opened
    first_totals: dict[str, Fraction]
    products: tuple[ShopProductPage, ...]
    #: (t0, t1) where the recording shows no shop page or a private one: never use as picture
    unusable: tuple[tuple[float, float], ...]
    #: sum of the lines equals the cart's subtotal (the self-check of the reading)
    lines_match_subtotal: bool
    #: every change of the cart summary over time: (time, subtotal) in the order seen
    subtotals: tuple[tuple[float, Fraction], ...] = ()
    #: what explains each later change (a code, one more of a product), see ``explain_changes``
    changes: tuple[str, ...] = ()
    #: recording seconds where a product was put into the cart (the click), see ``cart_adds``
    cart_adds: tuple[float, ...] = ()


def _title(boxes: Sequence[TextBox]) -> str:
    crumb = next((b.text for b in boxes if "/" in b.text and "startseite" in fold(b.text)), "")
    if crumb:
        return crumb.split("/")[-1].strip()
    big = sorted(boxes, key=lambda b: -(b.rect.y1 - b.rect.y0))
    return big[0].text.strip() if big else ""


class ReadShopCapture:
    def __init__(self, reader: TextReader) -> None:
        self._reader = reader

    def cart_adds(self, path: Path, visit: PageVisit) -> tuple[float, ...]:
        """Seconds of a product page visit where the product was put into the cart (the cart
        drawer opens), read once per second in the drawer's region only."""
        seconds = [float(visit.t0) + i for i in range(int(visit.t1 - visit.t0) + 1)]
        drawer = self._reader.read(path, seconds, region=CART_DRAWER)
        return cart_adds(
            [(t, " ".join(b.text for b in drawer if b.t0 <= t <= b.t1)) for t in seconds]
        )

    def execute(self, cmd: ReadShopCommand) -> ShopCapture:
        times = [round(i * cmd.url_step, 3) for i in range(int(cmd.duration / cmd.url_step) + 1)]
        bar = self._reader.read(cmd.path, times, region=ADDRESS_BAR)
        reads = [
            (t, next((b.text for b in bar if b.t0 <= t <= b.t1 and cmd.domain in b.text), ""))
            for t in times
        ]
        visits = page_visits(reads, cmd.domain, step=cmd.url_step)
        unusable: list[tuple[float, float]] = []
        last = 0.0
        for v in visits:
            if v.t0 > last + 1e-6:
                unusable.append((last, v.t0))
            if v.private:
                unusable.append((v.t0, v.t1))
            last = v.t1
        if last < cmd.duration:
            unusable.append((last, cmd.duration))
        carts = [v for v in visits if not v.private and any(w in v.url for w in _CART_WORDS)]
        lines: list[CartLine] = []
        totals_by_visit: list[dict[str, Fraction]] = []
        subtotals: list[tuple[float, Fraction]] = []
        for v in carts:
            seen: dict[str, Fraction] = {}
            frame_times = [float(v.t0) + i for i in range(int(v.t1 - v.t0))]
            boxes = self._reader.read(cmd.path, frame_times)
            for t in frame_times:
                now = [b for b in boxes if b.t0 <= t <= b.t1]
                lines += cart_lines(now)
                found = cart_totals(now)
                seen.update(found)
                sub = found.get("subtotal")
                if sub is not None and (not subtotals or subtotals[-1][1] != sub):
                    subtotals.append((t, sub))
            totals_by_visit.append(seen)
        merged = merge_cart(lines)
        products: list[ShopProductPage] = []
        adds: list[float] = []
        for v in visits:
            path = v.url.split("/", 1)[1] if "/" in v.url else ""
            if v.private or v in carts or not path or any(k in path for k in _LISTINGS):
                continue
            mid = round((v.t0 + v.t1) / 2)
            boxes = self._reader.read(cmd.path, [float(mid)])
            products.append(ShopProductPage(v.url, v.t0, v.t1, _title(boxes)))
            adds += self.cart_adds(cmd.path, v)
        first = totals_by_visit[0] if totals_by_visit else {}
        final = next((t for t in reversed(totals_by_visit) if t), {})
        subtotal = first.get("subtotal")
        return ShopCapture(
            visits=visits,
            lines=merged,
            totals=final,
            first_totals=first,
            products=tuple(products),
            unusable=tuple(unusable),
            subtotals=tuple(subtotals),
            changes=explain_changes(merged, tuple(s for _, s in subtotals)),
            cart_adds=tuple(sorted(adds)),
            lines_match_subtotal=subtotal is not None
            and sum((x.total for x in merged), Fraction(0)) == subtotal,
        )
