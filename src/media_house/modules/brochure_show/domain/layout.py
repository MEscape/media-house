"""Reading a brochure page: which runs are product names, prices and pack sizes, which picture
belongs to which product, and what box frames each product.

The rules follow how retail brochures are typeset, not one retailer:

* A product NAME is a line followed on the same line by a footnote marker ("Orc (3)") or ending
  in a trademark sign ("Wunderbar®"), or a line that spells a name the caller already knows
  (the brief's facts table). A name broken over two lines (soft hyphen) is joined.
* A PRICE is set large: "19,99" or "280,-" in one run, or the euros, the comma and the cents
  as three runs ("19" "," "99" with the cents raised).
* A name takes the nearest price BELOW it in its own column; each price belongs to one name.
* The product PICTURE is the embedded raster between the name and the price that overlaps the
  product's column most; a picture the designer already cut out (soft mask) is preferred.
  Page-sized backgrounds, QR codes and effect thumbnails are never product pictures.

Every product gets a ``focus`` box (name, picture, price and pack line together): the area the
camera frames when the product is talked about.
"""

import re
from collections.abc import Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from difflib import SequenceMatcher

from media_house.modules.brochure_show.domain.assign import FORBIDDEN, assign
from media_house.modules.brochure_show.domain.model import (
    Box,
    BrochureItem,
    BrochurePage,
    ImageBlock,
    PagePrimitives,
    PriceTag,
    TextRun,
)
from media_house.modules.brochure_show.domain.names import fold, slug

#: a footnote mark set after a name: "(3)", "**", or one capital letter ("K", Lidl's category)
_MARKER = re.compile(r"^(?:\(\d\)|\*{1,3}|[A-Z])$")
_TRADEMARK = re.compile(r"[®™]\s*$")
_ONE_RUN_PRICE = re.compile(r"^(?:je\s+)?(\d{1,4})[,.](\d{2}|-{1,2}|\u2013)\*{0,2}$")
_EUROS = re.compile(r"^\d{1,4}$")
_CENTS = re.compile(r"^(\d{2}|-{1,2}|\u2013)\*{0,2}$")
_PACK = re.compile(
    r"^\d[\d.]*\s*(Schuss|Stück|Stk\.?|Teile|Raketen|Böller|Artikel|tlg\.?|Fontänen)\b", re.I
)
_ARTICLE = re.compile(r"Art\.?\s*(\d{6,})")
_PAGE_NUMBER = re.compile(r"^\d{1,3}$")
#: A name line is at least this much taller than the page's lower-quartile body line.
_NAME_OVER_BODY = 1.2
_SET = re.compile(r"sortiment", re.I)
#: Body-text signs a product name never has (quantities with units, "ca.", colons).
_NOT_A_NAME = re.compile(r"\bca\.|:|\bNEM\b|\d\s*(g|sek|m)\b", re.I)
#: Line endings that join the next line without a space (PDF soft hyphen, U+00AD, hyphen).
_SOFT_HYPHENS = ("\x02", "\xad", "-")

#: A price is set at least this tall (share of the page height); body text is about 0.007.
_PRICE_MIN_H = 0.02
#: A price sits below its name, at most this far (share of page height).
_PRICE_MAX_BELOW = 0.62
_PRICE_MAX_ABOVE = 0.03
#: How far (share of page width) a price's centre may sit beside its name's centre: a name set
#: top right may have its price top left, at a cost.
_PRICE_MAX_SIDE = 0.8
#: Cost of leaving a name without price / picture (a pair dearer than this is not made).
_PRICE_LEAVE = 1.4
_PICTURE_LEAVE = 2.6
#: A cut-out that covers less of its own box than this is decoration (sparks, smoke).
_MIN_SOLIDITY = 0.42
#: Pictures: smaller ones are icons, QR codes and effect thumbnails; larger are backgrounds.
_PICTURE_MIN_AREA = 0.012
_PICTURE_MAX_AREA = 0.30
#: Square-ish small pictures beside a price are QR codes / effect thumbnails.
_THUMB_MAX_AREA = 0.022


def clean(text: str) -> str:
    """The run's text as a reader would say it: soft hyphens joined, no line breaks."""
    text = text.replace("\x02\r\n", "").replace("\x02", "").replace("\xad", "")
    return " ".join(text.replace("\r\n", " ").replace("\xa0", " ").split())


@dataclass(frozen=True, slots=True)
class _Name:
    text: str
    box: Box


def read_page(
    page: PagePrimitives, known_names: Sequence[str] = (), prefix: str = ""
) -> BrochurePage:
    aspect = page.width_pt / page.height_pt if page.height_pt else 1.0
    kept = [r for r in page.runs if clean(r.text)]
    runs = tuple(TextRun(clean(r.text), r.box) for r in kept)
    broken = {i for i, r in enumerate(kept) if r.text.rstrip().endswith(_SOFT_HYPHENS)}
    names = _names(runs, known_names, broken)
    prices = _prices(runs)
    packs = [r for r in runs if _PACK.match(r.text) and r.box.h >= 0.009]
    pairing = _pair_prices(names, prices)
    sets = {k for k, n in enumerate(names) if _SET.search(" ".join((*_heading(n, runs), n.text)))}
    pictures = _pair_pictures(names, pairing, page.images, aspect, sets)
    items: list[BrochureItem] = []
    seen: set[str] = set()
    repeated = {fold(n.text) for n in names if sum(fold(m.text) == fold(n.text) for m in names) > 1}
    for n_index, name in enumerate(names):
        price = pairing.get(n_index)
        picture = pictures.get(n_index)
        pack = _pack_for(price, packs)
        details = _details(name, runs)
        article = next((m.group(1) for d in details if (m := _ARTICLE.search(d))), "")
        title = _unquoted(name.text)
        variant = _variant(name, runs) if fold(title) in repeated else ""
        if variant:
            title = f"{title} {variant}"  # the variant line set under the name, in bold
        focus = name.box
        for b in (price.box if price else None, picture.box if picture else None, pack):
            if b is not None:
                focus = focus.union(b if isinstance(b, Box) else b.box)
        base = f"{prefix}p{page.index + 1:02d}-{slug(title)}"
        note = "" if price else _price_note(name, runs)
        item_id, k = base, 2
        while item_id in seen:
            item_id, k = f"{base}-{k}", k + 1
        seen.add(item_id)
        items.append(
            BrochureItem(
                item_id=item_id,
                page=page.index,
                name=title,
                name_box=name.box,
                focus=focus.grown(0.012).clamped(),
                price=price,
                picture=picture.box if picture else None,
                picture_index=picture.index if picture else None,
                picture_alpha=picture.alpha if picture else False,
                picture_clipped=picture is not None and _cut_off(picture),
                article=article,
                details=details,
                pack=pack.text if pack else "",
                price_note=note,
            )
        )
    return BrochurePage(
        index=page.index,
        label=_label(runs),
        aspect=aspect,
        items=tuple(items),
        runs=runs,
    )


# --------------------------------------------------------------------------- #
# Names
# --------------------------------------------------------------------------- #
def _same_line(a: Box, b: Box) -> bool:
    return abs(a.cy - b.cy) < max(a.h, b.h) * 0.75 and -0.01 < b.x - a.right < 0.03


def _names(runs: Sequence[TextRun], known: Sequence[str], broken: set[int]) -> list[_Name]:
    found: list[_Name] = []
    used: set[int] = set()
    markers = [r for r in runs if _MARKER.match(r.text)]
    known_folded = [fold(k) for k in known if fold(k)]
    # names are set larger than the body text (the description lines carry markers too)
    body = sorted(r.box.h for r in runs if len(r.text) >= 15)
    least = body[len(body) // 4] * _NAME_OVER_BODY if body else 0.0
    for i, r in enumerate(runs):
        if _MARKER.match(r.text) or len(r.text) < 2 or r.box.h < max(least, 0.008):
            continue
        if _NOT_A_NAME.search(r.text):
            continue
        text = _TRADEMARK.sub("", r.text).strip()
        marked = any(_same_line(r.box, m.box) for m in markers) or bool(_TRADEMARK.search(r.text))
        if not marked and not _is_known(text, known_folded):
            continue
        # a footnote marker at the START of a line is the footer legend, not a name
        if text.startswith("(") or len(text) > 48:
            continue
        box = r.box
        quoted = _quoted(i, runs, used)
        if quoted is not None:
            # the name is what the brochure quotes ("WECO Batterie „Daybreak“")
            text, box = quoted[0].strip(_OPEN_QUOTES + _CLOSE_QUOTES + " "), quoted[1]
        # the line above in the same type continues the name ("Wolken-" / "kratzer")
        for j, above in enumerate([] if quoted is not None else runs):
            if j == i or j in used:
                continue
            b = above.box
            if (
                abs(b.h - box.h) < box.h * 0.3
                and 0 <= box.y - b.bottom < box.h * 0.8
                and b.x < box.right
                and box.x < b.right
                and not _MARKER.match(above.text)
            ):
                joined = above.text.rstrip("-")
                text = (joined + ("" if j in broken else " ") + text).strip()
                box = b.union(box)
                used.add(j)
                break
        used.add(i)
        if not _NOT_A_NAME.search(text) and "NEM" not in text:
            found.append(_Name(text, box))
    # a name repeated in a much smaller setting (an order-form line) is not a second product;
    # the same name set alike twice is two variants ("Superböller 1" / "Superböller 1 Tiger Bomb")
    kept: list[_Name] = []
    for n in sorted(found, key=lambda n: -n.box.h):
        twin = next((k for k in kept if fold(k.text) == fold(n.text)), None)
        if twin is not None and n.box.h < twin.box.h * 0.75:
            continue
        kept.append(n)
    return sorted(kept, key=lambda n: (round(n.box.y, 3), n.box.x))


_OPEN_QUOTES = "\u201e\u201a\u00bb"
_CLOSE_QUOTES = '\u201c\u201d\u2019\u00ab"'


def _unquoted(text: str) -> str:
    """A quote mark without its partner (the opening one sat in another run) is dropped."""
    opens, closes = (sum(text.count(q) for q in qs) for qs in (_OPEN_QUOTES, _CLOSE_QUOTES))
    if opens and closes:
        return text
    return " ".join("".join(c for c in text if c not in _OPEN_QUOTES + _CLOSE_QUOTES).split())


def _quoted(i: int, runs: Sequence[TextRun], used: set[int]) -> tuple[str, Box] | None:
    """A quoted name ending in run ``i``: „Daybreak“, or „Black Moon / Burn“ over two lines."""
    text = runs[i].text
    close = max((text.rfind(q) for q in _CLOSE_QUOTES), default=-1)
    open_ = max((text.find(q) for q in _OPEN_QUOTES if q in text), default=-1)
    if close <= 0 and open_ < 0:
        return None
    if 0 <= open_ < close:
        return text[open_ + 1 : close].strip(), runs[i].box
    if close <= 0:
        return None
    box = runs[i].box
    # the opening quote earlier on the same line: „Snap / & / Sparkle“ set as three runs
    left = sorted(
        (
            j
            for j, r in enumerate(runs)
            if j != i
            and j not in used
            and abs(r.box.cy - box.cy) < box.h * 0.5
            and box.x - 0.2 < r.box.right <= box.x + 0.005
        ),
        key=lambda j: -runs[j].box.x,
    )
    parts = [text[:close].strip()]
    for j in left:
        if runs[j].box.right < box.x - 0.03:
            break  # a gap: the next run left is another column
        r = runs[j]
        start = max((r.text.find(q) for q in _OPEN_QUOTES if q in r.text), default=-1)
        parts.insert(0, r.text[start + 1 :].strip() if start >= 0 else r.text.strip())
        box = r.box.union(box)
        if start >= 0:
            used.update(left[: left.index(j) + 1])
            return " ".join(p for p in parts if p), box
    box = runs[i].box
    for j, above in enumerate(runs):
        b = above.box
        if j == i or j in used or not (0 <= box.y - b.bottom < box.h * 0.9):
            continue
        if abs(b.x - box.x) > 0.02:
            continue
        start = max((above.text.find(q) for q in _OPEN_QUOTES if q in above.text), default=-1)
        if start >= 0:
            used.add(j)
            return f"{above.text[start + 1 :].strip()} {text[:close].strip()}".strip(), b.union(box)
    return None


def _is_known(text: str, known: Sequence[str]) -> bool:
    f = fold(text)
    return bool(f) and any(f == k or SequenceMatcher(None, f, k).ratio() >= 0.9 for k in known)


# --------------------------------------------------------------------------- #
# Prices
# --------------------------------------------------------------------------- #
def _cents(euros: str, cents: str) -> int:
    return int(euros) * 100 + (int(cents) if cents.isdigit() else 0)


def _prices(runs: Sequence[TextRun]) -> list[PriceTag]:
    out: list[PriceTag] = []
    used: set[int] = set()
    for i, r in enumerate(runs):
        if r.box.h < _PRICE_MIN_H or i in used:
            continue
        if m := _ONE_RUN_PRICE.match(r.text):
            out.append(PriceTag(_cents(m.group(1), m.group(2)), r.text, r.box))
            used.add(i)
            continue
        if not _EUROS.match(r.text):
            continue
        comma = next(
            (
                j
                for j, c in enumerate(runs)
                if j not in used
                and c.text == ","
                and 0 <= c.box.x - r.box.right < 0.02
                and r.box.y <= c.box.cy <= r.box.bottom + 0.01
            ),
            None,
        )
        if comma is None:
            continue
        c_box = runs[comma].box
        cents = next(
            (
                j
                for j, c in enumerate(runs)
                if j not in used
                and _CENTS.match(c.text)
                and 0 <= c.box.x - c_box.x < 0.03
                and abs(c.box.y - r.box.y) < r.box.h * 0.6
            ),
            None,
        )
        if cents is None:
            continue
        box = r.box.union(c_box).union(runs[cents].box)
        out.append(PriceTag(_cents(r.text, runs[cents].text), f"{r.text},{runs[cents].text}", box))
        used.update({i, comma, cents})
    return out


def _pair_prices(names: Sequence[_Name], prices: Sequence[PriceTag]) -> dict[int, PriceTag]:
    """Each name takes one price: below it, preferably in its own column; optimal per page."""
    cost: list[list[float]] = []
    for n in names:
        row: list[float] = []
        for p in prices:
            dy = p.box.y - n.box.bottom
            dx = abs(p.box.cx - n.box.cx)
            # a price tag never starts above its own name, unless it sits beside it on the right
            beside = p.box.x > n.box.right - 0.05 and p.box.y > n.box.y - 0.06
            above = p.box.y < n.box.y and not beside
            low = -0.07 if beside else -_PRICE_MAX_ABOVE
            if above or not low <= dy <= _PRICE_MAX_BELOW or dx > _PRICE_MAX_SIDE:
                row.append(FORBIDDEN)
            else:
                row.append(max(dy, 0.0) + 1.5 * dx)
        cost.append(row)
    return {ni: prices[pi] for ni, pi in assign(cost, _PRICE_LEAVE).items()}


def _pack_for(price: PriceTag | None, packs: Sequence[TextRun]) -> TextRun | None:
    if price is None:
        return None
    near = [
        p
        for p in packs
        if abs(p.box.cx - price.box.cx) < 0.12 and -0.07 < p.box.y - price.box.y < 0.02
    ]
    return min(near, key=lambda p: abs(p.box.bottom - price.box.y), default=None)


# --------------------------------------------------------------------------- #
# Pictures
# --------------------------------------------------------------------------- #
def _is_thumbnail(img: ImageBlock, aspect: float) -> bool:
    ratio = img.box.w * aspect / img.box.h if img.box.h else 0.0
    # a rounded photo tile ("zum Video") has a mask too, but it fills its box
    tile = not img.alpha or img.solidity > 0.95
    return img.box.area < _THUMB_MAX_AREA and 0.6 < ratio < 1.7 and tile


def _pair_pictures(
    names: Sequence[_Name],
    prices: dict[int, PriceTag],
    images: Sequence[ImageBlock],
    aspect: float,
    sets: AbstractSet[int] = frozenset(),
) -> dict[int, ImageBlock]:
    """Each product takes the picture that lies most inside its zone (its name and price with a
    margin); optimal per page, so two neighbours never fight over one picture."""
    candidates = [
        img
        for img in images
        if _PICTURE_MIN_AREA <= img.box.clamped().area <= _PICTURE_MAX_AREA
        and not _is_thumbnail(img, aspect)
        and img.solidity >= _MIN_SOLIDITY  # a spark or smoke burst behind products
    ]
    # an assortment alone among many pictures (a cover set shown as its parts) has no packshot
    shown_as_parts = sets if len(candidates) >= 3 * len(names) else frozenset()
    cost: list[list[float]] = []
    for ni, n in enumerate(names):
        price = prices.get(ni)
        core = n.box.union(price.box) if price else Box(n.box.x, n.box.y, n.box.w, 0.25)
        # the picture may stand beside the name/price column (a wide box on the other half)
        # the picture stands beside, below (Sonderpreis) or above (Lidl) the name and price
        zone = Box(core.x - 0.45, core.y - 0.38, core.w + 0.9, core.h + 0.68)
        row: list[float] = []
        for img in candidates:
            if ni in shown_as_parts:
                row.append(FORBIDDEN)
                continue
            box = img.box.clamped()
            share = box.covered_by(zone)
            if share < 0.3:
                row.append(FORBIDDEN)
                continue
            distance = ((box.cx - core.cx) ** 2 + ((box.cy - core.cy) / aspect) ** 2) ** 0.5
            near = 1.0 - min(distance / 0.6, 1.0)
            cut_out = img.alpha and img.solidity <= 0.95
            score = share + near + (0.25 if cut_out else 0.0) + min(box.area / 0.1, 1.0) * 0.8
            row.append(3.0 - score)
        cost.append(row)
    return {ni: candidates[ci] for ni, ci in assign(cost, _PICTURE_LEAVE).items()}


# --------------------------------------------------------------------------- #
# Details and page label
# --------------------------------------------------------------------------- #
def _heading(name: _Name, runs: Sequence[TextRun]) -> tuple[str, ...]:
    """The lines set right above the name in its column: maker and kind ("NICO",
    "Feuerwerkssortiment")."""
    above = [
        r
        for r in runs
        if 0 <= name.box.y - r.box.bottom < 0.03
        and abs(r.box.x - name.box.x) < 0.03
        and not _MARKER.match(r.text)
    ]
    return tuple(r.text for r in sorted(above, key=lambda r: r.box.y))


def _details(name: _Name, runs: Sequence[TextRun]) -> tuple[str, ...]:
    """The description lines set under the name, top to bottom, until a gap."""
    below = sorted(
        (
            r
            for r in runs
            if r.box.y >= name.box.bottom - 0.002
            and name.box.x - 0.03 <= r.box.x <= name.box.x + 0.12
            and r.box.h < name.box.h * 0.9
            and not _MARKER.match(r.text)
        ),
        key=lambda r: r.box.y,
    )
    out: list[str] = []
    last = name.box.bottom
    for r in below:
        if r.box.y - last > 0.03 or len(out) >= 8:
            break
        out.append(r.text)
        last = max(last, r.box.bottom)
    return tuple(out)


def _cut_off(img: ImageBlock) -> bool:
    """The product is shown cut off: its picture meets a page edge with a straight, solid
    edge there (the page cut it; a box standing on the page edge has no such straight line)."""
    near = 0.012
    left, top, right, bottom = img.edges
    b = img.box
    at_page_edge = (
        (b.x < near and left > 0.6)
        or (b.y < near and top > 0.6)
        or (b.right > 1 - near and right > 0.6)
        or (b.bottom > 1 - near and bottom > 0.6)
    )
    # a clip path inside the page: one or two ruler-straight edges whose opposite edge is not
    # (a box shot front-on is straight on all four sides)
    straight = [e > 0.88 for e in img.edges]
    opposite = (straight[0] != straight[2]) or (straight[1] != straight[3])
    return at_page_edge or (img.alpha and 1 <= sum(straight) <= 2 and opposite)


def _price_note(name: _Name, runs: Sequence[TextRun]) -> str:
    """A printed "Preis folgt" tag beside or below the name (a price not yet announced)."""
    for r in runs:
        if fold(r.text) != "preis" or r.box.h < 0.009:
            continue
        near = -0.06 < r.box.y - name.box.y < 0.12 and -0.05 < r.box.x - name.box.x < 0.35
        below = [q for q in runs if fold(q.text) == "folgt" and 0 <= q.box.y - r.box.y < 0.04]
        if near and below:
            return "Preis folgt"
    return ""


def _variant(name: _Name, runs: Sequence[TextRun]) -> str:
    """A short line right under a repeated name, set nearly as large ("Tiger Bomb")."""
    for r in runs:
        gap = r.box.y - name.box.bottom
        if (
            0 <= gap < 0.012
            and r.box.h >= name.box.h * 0.7
            and len(r.text.split()) <= 3
            and r.box.x < name.box.right
            and name.box.x < r.box.right
        ):
            return r.text
    return ""


def _label(runs: Sequence[TextRun]) -> str:
    corners = [
        r
        for r in runs
        if _PAGE_NUMBER.match(r.text)
        and r.box.y > 0.96
        and (r.box.x < 0.12 or r.box.right > 0.88)
        and r.box.h < 0.012
    ]
    return corners[0].text if corners else ""
