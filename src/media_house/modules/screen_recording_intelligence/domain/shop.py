"""What a recorded online shop shows: pages visited, cart lines, cart totals. Pure.

A creator records the shop while filling the cart; this reads the facts back from the text on
screen (OCR boxes, normalised 0..1 to the frame) so the video can show the CURRENT prices and
quantities instead of a script's older figures:

* ``page_visits``: the address bar over time -> which page was open when (shop pages only;
  another window in front is a gap, an account or checkout page is marked private).
* ``cart_lines``: one cart row per "Stückpreis" anchor: name (left of it, one or two lines),
  unit price (right of it), quantity (the lone number between the minus and plus buttons) and
  the line total (the right-most price on the row). A row is only kept when unit x quantity =
  total (to the cent), so an OCR slip cannot invent a price.
* ``merge_cart``: the rows of every frame of a scrolling cart, one per product.
* ``cart_totals``: label/amount pairs of the summary (Zwischensumme, USt., Rabatt ...).

Nothing here knows a shop: the anchors are the German shop words most systems use; a shop with
other words simply yields no rows (and the caller says so).
"""

import re
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher
from fractions import Fraction
from itertools import pairwise

from media_house.modules.screen_recording_intelligence.domain.model import TextBox

_PRICE = re.compile(r"(?<![\d,.])(\d{1,3}(?:\.\d{3})*|\d+),(\d{2})(?!\d)")
_PRIVATE = ("mein-konto", "mein-ko", "bestellvo", "checkout", "kasse", "login", "account", "konto")
_UNIT_ANCHORS = ("stückpreis", "stuckpreis", "einzelpreis")
_TOTAL_LABELS = {
    "zwischensumme": "subtotal",
    "gesamtsumme": "total",
    "gesamtbetrag": "total",
    "summe": "total",
    "ust": "vat",
    "mwst": "vat",
    "rabatt": "discount",
    "gutschein": "voucher",
    "guthaben": "credit",
    "versand": "shipping",
}


def parse_price(text: str) -> Fraction | None:
    """``'4,50 € *'`` -> 9/2; ``'1.299,95'`` -> 129995/100; no comma-cents -> ``None``."""
    m = _PRICE.search(text.replace(" ", ""))
    if m is None:
        return None
    return Fraction(int(m.group(1).replace(".", "")) * 100 + int(m.group(2)), 100)


def fold(text: str) -> str:
    """Lower case, no accents, single spaces (for matching names across frames)."""
    t = unicodedata.normalize("NFKD", text.casefold())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w]+", " ", t).split())


@dataclass(frozen=True, slots=True)
class PageVisit:
    url: str
    t0: float
    t1: float
    private: bool = False


def page_visits(
    reads: Sequence[tuple[float, str]], domain: str, *, step: float = 1.0
) -> tuple[PageVisit, ...]:
    """Consecutive address-bar reads of the same shop page as one visit. ``reads``: (time, the
    address text read at that time, "" when none). A read without the shop domain (another
    window in front) ends the visit."""
    out: list[PageVisit] = []
    cur: tuple[str, float] | None = None
    last = 0.0
    for t, text in sorted(reads):
        url = _url(text, domain)
        if cur is not None and url != cur[0]:
            out.append(_visit(cur[0], cur[1], t))
            cur = None
        if url and cur is None:
            cur = (url, t)
        last = t
    if cur is not None:
        out.append(_visit(cur[0], cur[1], last + step))
    return tuple(out)


def _url(text: str, domain: str) -> str:
    low = text.strip().casefold()
    i = low.find(domain.casefold())
    if i < 0:
        return ""
    url = re.split(r"\s", low[i:])[0]
    return url.rstrip(":.…×")  # noqa: RUF001 (a cut-off read, the tab close mark)


def _visit(url: str, t0: float, t1: float) -> PageVisit:
    path = url.split("/", 1)[1] if "/" in url else ""
    return PageVisit(url, t0, t1, private=any(p in path for p in _PRIVATE))


@dataclass(frozen=True, slots=True)
class CartLine:
    name: str
    unit_price: Fraction
    quantity: int
    total: Fraction
    t: float


def _yc(b: TextBox) -> float:
    return (b.rect.y0 + b.rect.y1) / 2


def cart_lines(boxes: Sequence[TextBox]) -> tuple[CartLine, ...]:
    """The cart rows readable in one frame (see the module text for the layout read)."""
    out: list[CartLine] = []
    for a in boxes:
        if not any(k in fold(a.text) for k in _UNIT_ANCHORS):
            continue
        row = [b for b in boxes if b is not a and abs(_yc(b) - _yc(a)) < 0.045]
        unit = next(
            (
                p
                for b in sorted(row, key=lambda b: b.rect.x0)
                if a.rect.x1 - 0.005 <= b.rect.x0 <= a.rect.x1 + 0.06
                and (p := parse_price(b.text)) is not None
            ),
            None,
        )
        qty_box = next(
            (
                b
                for b in sorted(row, key=lambda b: b.rect.x0)
                if b.text.strip().isdigit() and a.rect.x1 + 0.04 <= b.rect.x0 <= a.rect.x1 + 0.16
            ),
            None,
        )
        # the line total is the NEXT price right of the quantity (a summary column further
        # right is another box: "von 15,39 €" must never become a line total)
        totals = [
            (b.rect.x0, p)
            for b in row
            if "€" in b.text
            and b.rect.x0 > (qty_box.rect.x1 if qty_box else a.rect.x1 + 0.12)
            and (p := parse_price(b.text)) is not None
        ]
        if qty_box is None or not totals:
            continue
        qty = int(qty_box.text.strip())
        total = min(totals)[1]
        if unit is None and qty:
            unit = total / qty
        if unit is None or qty <= 0 or abs(unit * qty - total) > Fraction(1, 100):
            continue
        name_boxes = sorted(
            (
                b
                for b in boxes
                if b.rect.x1 <= a.rect.x0 + 0.005
                and b.rect.x0 >= a.rect.x0 - 0.22
                and a.rect.y0 - 0.05 <= _yc(b) <= a.rect.y1 + 0.075
                and not b.text.lstrip().startswith(("•", "·", "-"))
                and not re.fullmatch(r"\S+\.\w+/\S*", b.text.strip())  # the address bar
                and parse_price(b.text) is None
            ),
            key=lambda b: (b.rect.y0, b.rect.x0),
        )
        name = " ".join(b.text.strip() for b in name_boxes)
        name = re.sub(r"-\s+(?=[A-ZÄÖÜ])", "-", name)  # "10-Schuss- Feuerwerk" -> joined
        if name:
            out.append(CartLine(name, unit, qty, total, a.t0))
    return tuple(out)


#: A name read with fewer words is a fragment (a row cut by the frame edge): it never merges.
_MIN_NAME_WORDS = 3
#: One word read this similar (OCR slips: "Ratterie" for "Batterie") is the same word.
_SAME_WORD = 0.75


def _same_product(a: str, b: str) -> bool:
    short, long = sorted((a, b), key=len)
    if len(short.split()) < _MIN_NAME_WORDS:
        return False
    if long.startswith(short) or long.endswith(short):
        return True
    # a misread letter: same words but one, and that one nearly the same ("Ratterie");
    # "Aeon" / "Aidos" differ by a whole word: two products
    ta, tb = a.split(), b.split()
    if len(ta) != len(tb):
        return False
    diff = [(x, y) for x, y in zip(ta, tb, strict=True) if x != y]
    return len(diff) <= 1 and all(
        SequenceMatcher(None, x, y).ratio() >= _SAME_WORD for x, y in diff
    )


def merge_cart(lines: Iterable[CartLine]) -> tuple[CartLine, ...]:
    """One line per product over all frames: the same name (or one cut off by the frame edge,
    or misread by a letter) with the same unit price is one product; the most complete name
    and the latest reading win. Fragments too short to name a product, and fragments of a name
    already kept, are dropped."""
    kept: list[CartLine] = []
    for line in sorted(lines, key=lambda x: x.t):
        f = fold(line.name)
        hit = next(
            (
                i
                for i, k in enumerate(kept)
                if k.unit_price == line.unit_price and _same_product(fold(k.name), f)
            ),
            None,
        )
        if hit is None:
            kept.append(line)
            continue
        old = kept[hit]
        name = old.name if len(old.name) >= len(line.name) else line.name
        kept[hit] = CartLine(name, line.unit_price, line.quantity, line.total, line.t)
    names = [fold(k.name) for k in kept]
    return tuple(
        k
        for k, n in zip(kept, names, strict=True)
        if len(n.split()) >= _MIN_NAME_WORDS
        and not any(o != n and (o.startswith(n) or o.endswith(n)) for o in names)
    )


def cart_totals(boxes: Sequence[TextBox]) -> dict[str, Fraction]:
    """Summary amounts of one frame by kind (``subtotal``, ``vat``, ``total`` ...)."""
    out: dict[str, Fraction] = {}
    for a in boxes:
        low = fold(a.text)
        kind = next(
            (v for k, v in _TOTAL_LABELS.items() if low.startswith(k) or f" {k}" in low), None
        )
        if kind is None:
            continue
        price = next(
            (
                p
                for b in sorted(boxes, key=lambda b: b.rect.x0)
                if b is not a
                and abs(_yc(b) - _yc(a)) < 0.02
                and b.rect.x0 > a.rect.x1
                and "€" in b.text
                and (p := parse_price(b.text)) is not None
            ),
            None,
        )
        if price is not None:
            out.setdefault(kind, price)
    return out


#: Discounts a cart code typically gives (a change by exactly this share is the code).
_CODE_RATES = tuple(Fraction(k, 100) for k in (5, 10, 15, 20, 25, 30))


def _eur(x: Fraction) -> str:
    return f"{float(x):.2f} €".replace(".", ",")


def explain_changes(lines: Sequence[CartLine], subtotals: Sequence[Fraction]) -> tuple[str, ...]:
    """Why the cart subtotal changed between readings, when the arithmetic proves it: a code
    (the new subtotal is the old one minus a round percentage) or one more / one fewer of a
    product (the difference, before any code already applied, is exactly its unit price).
    Unexplained changes are said as such; nothing is guessed."""
    out: list[str] = []
    rate = Fraction(0)
    for old, new in pairwise(subtotals):
        hit = next((r for r in _CODE_RATES if abs(old * (1 - r) - new) <= Fraction(1, 100)), None)
        if hit is not None and rate == 0:
            rate = hit
            out.append(f"code: -{int(hit * 100)} % ({_eur(old)} -> {_eur(new)})")
            continue
        gross = (new - old) / (1 - rate)
        who = [ln for ln in lines if abs(abs(gross) - ln.unit_price) <= Fraction(1, 100)]
        names = sorted({ln.name for ln in who})
        sign = "+1" if gross > 0 else "-1"
        if len(names) == 1:
            out.append(f"{sign} {names[0]} ({_eur(old)} -> {_eur(new)})")
        elif names:
            out.append(
                f"{sign} one of {' / '.join(names)} (same unit price; {_eur(old)} -> {_eur(new)})"
            )
        else:
            out.append(f"unexplained change ({_eur(old)} -> {_eur(new)})")
    return tuple(out)


#: Buttons of a shop's cart drawer / "added" layer (two of them on screen = the drawer is open).
_DRAWER: tuple[str, ...] = (
    "zur kasse", "weiter einkaufen", "zum warenkorb", "in den warenkorb gelegt", "im warenkorb",
    "gesamtsumme", "checkout", "continue shopping", "view cart", "added to cart", "subtotal",
)  # fmt: skip


def cart_adds(reads: Sequence[tuple[float, str]], *, lead: float = 0.6) -> tuple[float, ...]:
    """When a product was put into the cart: the cart drawer appears (two of its buttons read)
    after a read without it. The click on "In den Warenkorb" happens just before the drawer
    shows (``lead`` seconds, the shop's reaction time at one read per second)."""
    out: list[float] = []
    was = False
    for t, text in sorted(reads):
        folded = fold(text)
        now = sum(w in folded for w in _DRAWER) >= 2
        if now and not was:
            out.append(round(max(0.0, t - lead), 3))
        was = now
    return tuple(out)
