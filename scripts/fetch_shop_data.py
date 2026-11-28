"""Read the articles of a brief from the shop's own product pages: price, shots, caliber, effects.

Example:
    python scripts/fetch_shop_data.py --articles scratch/pyroteam-shop/articles.json \
        --out scratch/pyroteam-shop/shop-data.json

``articles.json`` is a list of ``{"name": ..., "query": ..., "qty": 1}`` (optionally ``"url"``
to pin the product page); ``name`` is the brief's own spelling. Each article is looked up with
the shop's search, the first hit whose URL carries every word of ``match`` (default: the
query) is taken, and its page is read. Nothing is
guessed: a field the page does not state stays ``null`` and the article is listed under
``unmatched`` or ``incomplete`` so a person sees it.

The shop shows gross prices; the net price is gross / 1.19 rounded to cents, and the page text
that proves each value is kept as ``quotes`` (the app stores it as the fact's source).
Transport is ``curl``: the shop answers Python's own HTTP client with 403. One request per second.
"""

import argparse
import html
import json
import re
import subprocess
import sys
import time
import urllib.parse
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

BASE = "https://pyroteam-store.de"
VAT = 1.19


def fetch(url: str) -> str:
    time.sleep(1.0)
    run = subprocess.run(
        ["curl", "-sL", "-m", "40", "-A", "Mozilla/5.0", url],  # noqa: S607
        capture_output=True,
        check=False,
    )
    return run.stdout.decode("utf-8", "replace")


def text_of(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def search(query: str) -> list[str]:
    page = fetch(f"{BASE}/?qs={urllib.parse.quote_plus(query)}")
    urls: list[str] = []
    for m in re.finditer(r'itemtype="https://schema.org/Product"', page):
        seg = page[m.start() : m.start() + 6000]
        u = re.search(r'itemprop="url"[^>]*?(?:content|href)="([^"]*)"', seg)
        if u and u.group(1) not in urls:
            urls.append(u.group(1))
    return urls


def _words(value: str) -> list[str]:
    folded = value.casefold().replace("ö", "oe").replace("ä", "ae").replace("ü", "ue")
    return [w for w in re.split(r"[^a-z0-9]+", folded) if w]


def read_page(url: str) -> dict[str, Any]:
    page = fetch(url)
    title = re.search(r"<title[^>]*>([^<]*)</title>", page)
    price = re.search(r'itemprop="price"[^>]*content="([0-9.]+)"', page)
    attrs: dict[str, str] = {}
    for m in re.finditer(
        r'<td class="h6">([^<]+?):</td>\s*<td class="attr-characteristic">(.*?)</td>', page, re.S
    ):
        attrs[text_of(m.group(1))] = text_of(m.group(2))
    tech: dict[str, str] = {}
    for m in re.finditer(r"<li>\s*<strong>([^<]+?):</strong>\s*(.*?)</li>", page, re.S):
        tech[text_of(m.group(1))] = text_of(m.group(2))
    effects = re.search(r"<h3>Effekte und Features</h3>\s*<p>(.*?)</p>", page, re.S)
    intro = re.search(r"<h2[^>]*>[^<]*</h2>\s*<p>(.*?)</p>", page, re.S)
    image = re.search(r'property="og:image" content="([^"]+)"', page)
    return {
        "url": url,
        "title": text_of(title.group(1)) if title else "",
        "gross": float(price.group(1)) if price else None,
        "attributes": attrs,
        "technical": tech,
        "effects_text": text_of(effects.group(1)) if effects else "",
        "intro": text_of(intro.group(1)) if intro else "",
        "image": image.group(1) if image else "",
    }


def number(value: str | None, unit: str) -> int | None:
    if not value:
        return None
    m = re.search(rf"(\d+)\s*{unit}", value, re.I)
    return int(m.group(1)) if m else None


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--articles", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    wanted = json.loads(args.articles.read_text(encoding="utf-8"))
    rows: list[dict[str, Any]] = []
    unmatched: list[str] = []
    incomplete: list[str] = []
    for item in wanted:
        need = _words(item.get("match", item["query"]))
        chosen: str | None = item.get("url")
        for url in () if chosen else search(item["query"]):
            if all(w in _words(urllib.parse.unquote(url)) for w in need):
                chosen = url
                break
        if chosen is None:
            unmatched.append(item["name"])
            print(f"  NO MATCH  {item['name']}")
            continue
        page = read_page(chosen)
        tech, attrs = page["technical"], page["attributes"]
        gross = page["gross"]
        shots = number(attrs.get("Schussanzahl") or tech.get("Schussanzahl"), r"(?:schuss)?") or (
            int(m.group(1)) if (m := re.search(r"(\d+)", tech.get("Schussanzahl", ""))) else None
        )
        row = {
            "name": item["name"],
            "qty": item.get("qty", 1),
            **{k: v for k, v in item.items() if k.startswith("brief_")},
            **page,
            "net": round(gross / VAT, 2) if gross is not None else None,
            "shots": shots,
            "caliber_mm": number(attrs.get("Kaliber"), "mm"),
            "burn_seconds": number(attrs.get("Brenndauer"), "Sekunde"),
            "category": attrs.get("Kategorie", "") or tech.get("Kategorie", ""),
            "nem_g": number(attrs.get("NEM"), "g"),
            "height_m": number(
                (
                    m.group(0)
                    if (m := re.search(r"\d+\s*m\s*Effekth", page["effects_text"]))
                    else ""
                ),
                "m",
            ),
            "launch": attrs.get("Abschuss", ""),
            "effects": tech.get("Effekte", ""),
            "maker": tech.get("Hersteller", ""),
        }
        rows.append(row)
        missing = [k for k in ("gross", "shots", "effects_text") if not row[k]]
        if missing:
            incomplete.append(f"{item['name']}: {', '.join(missing)}")
        print(f"  ok  {item['name']:<46} {gross} € gross, {shots} shots  <- {chosen}")
    out = {
        "fetched_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "source": BASE,
        "vat": VAT,
        "articles": rows,
        "unmatched": unmatched,
        "incomplete": incomplete,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"{len(rows)} read, {len(unmatched)} unmatched, {len(incomplete)} incomplete -> {args.out}"
    )
    return 0 if not unmatched else 1


if __name__ == "__main__":
    raise SystemExit(main())
