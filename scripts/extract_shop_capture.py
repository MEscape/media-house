"""Read a recorded shop session into the project: the cart as facts, one packshot per product.

    uv run python scripts/extract_shop_capture.py RECORDING --domain pyroteam-store.de \
        --project ~/Downloads/pyroteam-store [--fetch-pages]

What it does (nothing is typed by hand, nothing is guessed):

1. ``screen_recording_intelligence.ReadShopCapture`` reads the recording: the address bar every
   2 s (which page when; account/checkout pages are private), every second of the cart pages
   (rows: name, unit price, quantity, line total; kept only if unit x quantity = total) and the
   cart summary. The lines must add up to the cart's subtotal, else the run says so.
2. ``--fetch-pages``: each product page the recording visited is read from the shop (same
   reader as ``fetch_shop_data.py``) for the technical data (shots, calibre, burn time, effect
   text) and its product picture; the PRICES always come from the recording (they are what the
   creator paid). A page that cannot be read keeps the recording's facts only.
3. Writes ``00_kontext/shop-capture.json`` (every fact with its source: recording time or page
   URL) and the pictures to ``03_pck/<product>.<ext>`` (the pipeline names a picture after its
   file and shows it when the name is spoken).
"""

import argparse
import json
import re
import subprocess
import sys
import unicodedata
from fractions import Fraction
from pathlib import Path

from media_house.bootstrap.application import Application, StartupOptions
from media_house.modules.screen_recording_intelligence.application.contracts import (
    PageVisit,
    ReadShopCapture,
    ReadShopCommand,
)
from media_house.shared.configuration import Environment

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_shop_data import read_page

VAT = Fraction(119, 100)


def slug(text: str) -> str:
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t.casefold()).strip("-")


def euro(x: Fraction) -> str:
    cents = round(x * 100)
    return f"{cents // 100:,}".replace(",", ".") + f",{cents % 100:02d} €"


def duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],  # noqa: S607
        capture_output=True, text=True, check=True,
    )  # fmt: skip
    return float(out.stdout.strip())


def _key(name: str) -> set[str]:
    return {w for w in slug(name).split("-") if len(w) > 2 and not w.isdigit()}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    ap = argparse.ArgumentParser()
    ap.add_argument("recording", type=Path)
    ap.add_argument("--domain", required=True)
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--home", type=Path, default=Path.home() / ".media_house_scratch" / "shop")
    ap.add_argument("--fetch-pages", action="store_true")
    ap.add_argument("--url-step", type=float, default=2.0, help="seconds between address-bar reads")
    ap.add_argument(
        "--adds-only",
        action="store_true",
        help="keep the stored capture, only (re)read the add-to-cart clicks of its product pages",
    )
    a = ap.parse_args()
    app = Application.start(
        StartupOptions(
            env={}, home=a.home, environment=Environment.DEVELOPMENT, shared_installs=True
        )
    )
    if a.adds_only:
        target = a.project / "00_kontext" / "shop-capture.json"
        stored = json.loads(target.read_text(encoding="utf-8"))
        pages = {q["page"] for q in stored["products"] if q.get("page")}
        reader = app.container.resolve(ReadShopCapture)
        try:
            adds = sorted(
                t
                for url, t0, t1, private in stored["visits"]
                if url in pages and not private
                for t in reader.cart_adds(a.recording, PageVisit(url, t0, t1))
            )
        finally:
            app.shutdown()
        stored["cart_adds"] = adds
        target.write_text(json.dumps(stored, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(adds)} add-to-cart clicks: {adds}")
        return 0
    try:
        cap = app.container.resolve(ReadShopCapture).execute(
            ReadShopCommand(a.recording, duration(a.recording), a.domain, url_step=a.url_step)
        )
    finally:
        app.shutdown()
    print(f"{len(cap.visits)} page visits, {len(cap.lines)} cart lines, totals {cap.totals}")
    print("lines add up to the subtotal:", cap.lines_match_subtotal)
    for c in cap.changes:
        print("cart change:", c)
    pages = {p.url: p for p in cap.products}
    products = []
    for line in cap.lines:
        words = _key(line.name)
        page = max(
            pages.values(),
            key=lambda p: len(words & _key(p.url.rsplit("/", 1)[-1])),
            default=None,
        )
        if page is not None and len(words & _key(page.url.rsplit("/", 1)[-1])) < 2:
            page = None
        item = {
            "name": line.name,
            "quantity": line.quantity,
            "unit_gross": str(line.unit_price),
            "unit_net": str(round(line.unit_price / VAT, 2)),
            "total_gross": str(line.total),
            "source": f"screen recording {a.recording.name} at {line.t:.0f} s (cart)",
            "page": page.url if page else "",
            "page_seen": [page.t0, page.t1] if page else [],
        }
        if a.fetch_pages and page is not None:
            try:
                shop = read_page("https://" + page.url)
                item["shop"] = {
                    k: shop[k]
                    for k in ("title", "attributes", "technical", "effects_text", "image")
                }
                if shop.get("image"):
                    ext = Path(shop["image"]).suffix or ".jpg"
                    target = a.project / "03_pck" / f"{slug(line.name)}{ext}"
                    subprocess.run(
                        [  # noqa: S607
                            "curl",
                            "-sL",
                            "-m",
                            "40",
                            "-A",
                            "Mozilla/5.0",
                            "-o",
                            str(target),
                            shop["image"],
                        ],
                        check=True,
                    )
                    item["picture"] = str(target)
                    item["picture_source"] = shop["image"]
            except (subprocess.CalledProcessError, KeyError, ValueError) as exc:
                item["shop_error"] = str(exc)
        products.append(item)
        print(
            f"{line.quantity:2d} x {euro(line.unit_price):>9} = {euro(line.total):>9}  {line.name}"
            f"{'  [page]' if page else ''}{'  [picture]' if 'picture' in item else ''}"
        )
    out = {
        "recording": str(a.recording),
        "domain": a.domain,
        "lines_match_subtotal": cap.lines_match_subtotal,
        "first_totals": {k: str(v) for k, v in cap.first_totals.items()},
        "totals": {k: str(v) for k, v in cap.totals.items()},
        "subtotals": [[t, str(v)] for t, v in cap.subtotals],
        "changes": list(cap.changes),
        "products": products,
        "unusable_spans": [list(s) for s in cap.unusable],
        "visits": [[v.url, v.t0, v.t1, v.private] for v in cap.visits],
        "cart_adds": list(cap.cart_adds),
    }
    target = a.project / "00_kontext" / "shop-capture.json"
    if target.exists():  # pictures cut earlier (extract_shop_pictures.py) stay with their product
        old = {
            q["name"]: q for q in json.loads(target.read_text(encoding="utf-8")).get("products", [])
        }
        for q in out["products"]:
            for k in ("picture", "picture_source"):
                if k in old.get(q["name"], {}) and k not in q:
                    q[k] = old[q["name"]][k]
    target.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("written", target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
