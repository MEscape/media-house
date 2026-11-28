"""The facts table of a shop order video, generated from what the recording shows.

    uv run python scripts/shop_facts_table.py --capture 00_kontext/shop-capture.json \
        [--shop-data scratch/pyroteam-shop/shop-data.json] --out 00_kontext/fakten.md

Prices, quantities and totals come ONLY from the screen recording (``extract_shop_capture.py``):
what the creator pays. Non-price data (burn time, calibre) may come from an earlier read of the
shop's product pages (``fetch_shop_data.py``), matched by name; the shot count is read from the
product name ("13-Schuss"). Every derived figure (price per shot) is computed here, rounded to
cents, and labelled as computed. The table is the "number truth" the motion-graphics composer
draws from (``docs/opportunity-engine/scene-parts.md``).
"""

import argparse
import json
import re
import sys
import unicodedata
from fractions import Fraction
from pathlib import Path

VAT = Fraction(119, 100)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_shop_pictures import slug, spoken_key  # noqa: E402


def euro(x: Fraction) -> str:
    cents = round(x * 100)
    return f"{cents // 100:,}".replace(",", ".") + f",{cents % 100:02d} €"


def words(text: str) -> set[str]:
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().casefold()
    return {w for w in re.split(r"[^a-z0-9]+", t) if len(w) > 2 and not w.isdigit()}


_GENERIC = {
    "feuerwerk",
    "batterie",
    "schuss",
    "schachtel",
    "beutel",
    "feuerwerkverbund",
    "teiliges",
}


def short_name(name: str) -> str:
    """The name the pipeline gives the product's picture (``03_pck/<spoken key>.png`` ->
    "King Of Bling"): the table row and the picture must carry the same name."""
    return " ".join(w.capitalize() for w in slug(spoken_key(name)).split("-") if w)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--capture", type=Path, required=True)
    ap.add_argument("--shop-data", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument(
        "--resolve",
        action="append",
        default=[],
        help="NAME=REASON: a cart change the arithmetic leaves open (same unit price) was this"
        " product;"
        " the reason (e.g. what the creator says) is written into the table's source line",
    )
    a = ap.parse_args()
    cap = json.loads(a.capture.read_text(encoding="utf-8"))
    shop = json.loads(a.shop_data.read_text(encoding="utf-8"))["articles"] if a.shop_data else []
    resolved = dict(r.split("=", 1) for r in a.resolve)
    rows = []
    for p in cap["products"]:
        unit, qty = Fraction(p["unit_gross"]), int(p["quantity"])
        if p["name"] in resolved:
            qty += 1  # the later cart change (see --resolve and the source line)
        shots = re.search(r"(\d+)-Schuss", p["name"])
        n = int(shots.group(1)) if shots else None
        key = words(spoken_key(p["name"])) - _GENERIC  # without the brand: "Albert" names many
        match = max(shop, key=lambda s: len(key & words(s["name"])), default=None)
        if match is not None and len(key & words(match["name"])) < 1:
            match = None
        burn = match.get("burn_seconds") if match else None
        cal = match.get("caliber_mm") if match else None
        rows.append(
            [
                short_name(p["name"]),
                euro(unit),
                str(qty),
                str(n) if n else "",
                f"{euro(unit / n)} pro Schuss" if n else "",
                f"{burn} s" if burn else "",
                f"{cal} mm" if cal else "",
            ]
        )
    first, final = cap.get("first_totals", {}), cap.get("totals", {})
    total_items = sum(int(p["quantity"]) for p in cap["products"]) + len(resolved)
    lines = [
        "## Fakten-Tabelle (Screen Recording, Bruttopreise inkl. 19 % USt.)",
        "",
        f"Quelle: {Path(cap['recording']).name}, Warenkorb; Zeilen geprüft"
        " (Stückpreis mal Menge = Summe, Summe aller Zeilen = Zwischensumme:"
        f" {cap.get('lines_match_subtotal')}). Preis pro Schuss gerechnet."
        + "".join(f" Später +1 {n}: {why}." for n, why in resolved.items()),
        "",
        "| Artikel | Preis | Menge | Schuss | Preis pro Schuss | Brenndauer | Kaliber |",
        "| --- | --- | --- | --- | --- | --- | --- |",
        *("| " + " | ".join(r) + " |" for r in rows),
        "",
        "| Größe | Wert |",
        "| --- | --- |",
        f"| Artikel im Warenkorb | {len(rows)} verschiedene, {total_items} Packungen |",
    ]
    seq = [Fraction(v) for _, v in cap.get("subtotals", [])]
    changes = cap.get("changes", [])
    if seq:
        lines.append(f"| Zwischensumme vor Rabattcode | {euro(seq[0])} |")
        for value, why in zip(seq[1:], changes, strict=False):
            if why.startswith("code"):
                lines.append(f"| Zwischensumme mit Rabattcode | {euro(value)} |")
                lines.append(f"| Ersparnis durch den Rabattcode | {euro(seq[0] - value)} |")
            else:
                label = why.split(" (")[0]
                if label.startswith("+1 one of") and resolved:
                    label = "+1 " + short_name(next(iter(resolved)))
                lines.append(f"| Endstand Warenkorb mit Rabattcode ({label}) | {euro(value)} |")
    elif "subtotal" in first:
        lines.append(f"| Zwischensumme | {euro(Fraction(first['subtotal']))} |")
    if "vat" in final:
        lines.append(f"| darin Umsatzsteuer (19 %), Endstand | {euro(Fraction(final['vat']))} |")
    a.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
