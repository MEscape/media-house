"""Fetch licensed stock B-roll (Pexels / Pixabay API) into MediaHouseAssets/broll.

    set PEXELS_API_KEY=...        (free: https://www.pexels.com/api/)
    set PIXABAY_API_KEY=...       (free: https://pixabay.com/api/docs/)
    uv run python scripts/fetch_stock_broll.py [--per-query 3] [--categories reaction_shocked ...]

Only what both licences allow is taken (commercial use, no attribution needed). Portrait clips are
preferred, HD minimum, nothing is re-downloaded, ``broll/index.json`` records source and licence.
The Shorts rule applies: a clip must carry no text or watermark: check each pick once by eye.
"""

import argparse
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path.home() / "Documents" / "MediaHouseAssets" / "broll"
QUERIES = Path(__file__).resolve().parents[1] / "catalog" / "broll_queries.json"
UA = {"User-Agent": "media-house-asset-fetch/1.0"}
LICENCES = {
    "pexels": ("Pexels License", "https://www.pexels.com/license/"),
    "pixabay": ("Pixabay Content License", "https://pixabay.com/service/license-summary/"),
}


def _get(url: str, headers: dict[str, str] | None = None) -> bytes:
    req = urllib.request.Request(url, headers={**UA, **(headers or {})})  # noqa: S310 (https APIs only)
    with urllib.request.urlopen(req, timeout=60) as r:  # noqa: S310
        return r.read()


def pexels(query: str, key: str, n: int) -> list[dict]:
    url = "https://api.pexels.com/videos/search?" + urllib.parse.urlencode(
        {"query": query, "orientation": "portrait", "size": "medium", "per_page": n * 3}
    )
    out = []
    for v in json.loads(_get(url, {"Authorization": key}))["videos"]:
        files = [
            f for f in v["video_files"] if f["file_type"] == "video/mp4" and f["width"] >= 1080
        ]
        if not files:
            continue
        best = min(files, key=lambda f: f["width"])  # smallest file that is still full HD wide
        out.append(
            {
                "id": f"pexels-{v['id']}",
                "link": best["link"],
                "page": v["url"],
                "author": v["user"]["name"],
                "duration": v["duration"],
                "tags": query,
                "width": best["width"],
                "height": best["height"],
            }
        )
    return out[:n]


def pixabay(query: str, key: str, n: int) -> list[dict]:
    url = "https://pixabay.com/api/videos/?" + urllib.parse.urlencode(
        {"key": key, "q": query, "per_page": n * 3, "safesearch": "true"}
    )
    out = []
    for v in json.loads(_get(url))["hits"]:
        large = v["videos"].get("large") or v["videos"].get("medium")
        if not large or (large["height"] < 1080 and large["width"] < 1080):
            continue
        out.append(
            {
                "id": f"pixabay-{v['id']}",
                "link": large["url"],
                "page": v["pageURL"],
                "author": v["user"],
                "duration": v["duration"],
                "tags": v["tags"],
                "width": large["width"],
                "height": large["height"],
            }
        )
    return out[:n]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-query", type=int, default=3)
    ap.add_argument("--categories", nargs="*", default=None)
    args = ap.parse_args(argv)
    sources = []
    if os.environ.get("PEXELS_API_KEY"):
        sources.append(("pexels", pexels, os.environ["PEXELS_API_KEY"]))
    if os.environ.get("PIXABAY_API_KEY"):
        sources.append(("pixabay", pixabay, os.environ["PIXABAY_API_KEY"]))
    if not sources:
        print("set PEXELS_API_KEY and/or PIXABAY_API_KEY (both are free)", file=sys.stderr)
        return 2
    cats = json.loads(QUERIES.read_text(encoding="utf-8"))["categories"]
    idx_path = ROOT / "index.json"
    index = json.loads(idx_path.read_text(encoding="utf-8")) if idx_path.exists() else {"clips": []}
    known = {c["file"] for c in index["clips"]}
    for cat, queries in cats.items():
        if args.categories and cat not in args.categories:
            continue
        for q in queries:
            for name, search, key in sources:
                try:
                    hits = search(q, key, args.per_query)
                except Exception as e:  # noqa: BLE001
                    print(f"! {name} '{q}': {e}", file=sys.stderr)
                    continue
                for h in hits:
                    slug = re.sub(r"[^a-z0-9]+", "-", q.lower()).strip("-")
                    rel = f"broll/{cat}/{h['id']}-{slug}.mp4"
                    if rel in known:
                        continue
                    dest = ROOT.parent / rel
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(_get(h["link"]))
                    lic, lic_url = LICENCES[name]
                    index["clips"].append(
                        {
                            "file": rel,
                            "category": cat,
                            "title": q,
                            "tags": [q, *str(h["tags"]).split(", ")],
                            "source": name,
                            "source_page_url": h["page"],
                            "author": h["author"],
                            "licence_name": lic,
                            "licence_url": lic_url,
                            "commercial_use": True,
                            "attribution_required": False,
                            "width": h["width"],
                            "height": h["height"],
                            "duration_seconds": h["duration"],
                            "bytes": dest.stat().st_size,
                        }
                    )
                    known.add(rel)
                    print("ok", rel)
                    time.sleep(0.5)
    ROOT.mkdir(parents=True, exist_ok=True)
    idx_path.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
