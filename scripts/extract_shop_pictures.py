"""Product pictures from a recorded shop session (when the shop's own files cannot be fetched).

    uv run python scripts/extract_shop_pictures.py --project ~/Downloads/pyroteam-store

Reads ``00_kontext/shop-capture.json`` (written by ``extract_shop_capture.py``): for every cart
product with a product page in the recording, the frames of that visit are scored (sharpness of
the picture area; a cart drawer over the page blurs and greys it) and the product photo is cut
from the best one: the largest object on the page's light background in the left picture column,
never the embedded video (dark, 16:9) or a badge at the edge. Upscaled 3x (Lanczos) and written
as ``03_pck/<product>.png``; the pipeline makes the clean cut-out (background removal) when it
imports the folder. Each picture's frame time is written back into the JSON (provenance).

Limit: a 1280x720 capture shows the photo at about 300 px; the result is soft at full screen.
The shop's own picture (``extract_shop_capture.py --fetch-pages``) is preferred when reachable.
"""

import argparse
import json
import re
import subprocess
import unicodedata
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

#: The picture column of a product page (fractions of the frame).
COLUMN = (0.09, 0.14, 0.57, 0.98)
MIN_AREA = 0.012  # of the frame
UPSCALE = 3
#: Seconds kept away from a visit's edges (the address bar grid step of the capture).
EDGE = 2.5


_SIZES = {"groß", "gross", "klein", "mini", "xl"}


def slug(text: str) -> str:
    """File-name form that keeps umlauts (the spoken name is matched against it)."""
    t = unicodedata.normalize("NFC", text).casefold()
    return re.sub(r"[^\w]+", "-", t).strip("-")


def spoken_key(name: str) -> str:
    """The words a speaker says for a product: no brand, nothing from the first number on
    ("Argento Orchid 13-Schuss-Feuerwerk-Batterie" -> "Orchid", "Albert King of Bling 100-..."
    -> "King of Bling"): the pipeline shows a picture when ALL words of its file name are spoken."""
    words = name.split()
    # a number, an abbreviation ("Cal.") or a size word ends the name
    cut = next(
        (
            i
            for i, w in enumerate(words)
            if re.match(r"\d", w) or w.endswith(".") or w.casefold() in _SIZES
        ),
        len(words),
    )
    words = words[:cut]
    return " ".join(words[1:] if len(words) > 1 else words)


def frame(video: Path, t: float, tmp: Path) -> np.ndarray:
    subprocess.run(
        [  # noqa: S607
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-ss",
            f"{t:.2f}",
            "-i",
            str(video),
            "-frames:v",
            "1",
            str(tmp),
        ],
        check=True,
    )
    return np.asarray(Image.open(tmp).convert("RGB"))


def product_box(img: np.ndarray) -> tuple[tuple[int, int, int, int] | None, float, bool]:
    """The product photo's box in the picture column, a quality score (0 = none) and whether
    the product is cut (by the column edge or a sticky header)."""
    h, w = img.shape[:2]
    x0, y0, x1, y1 = (
        int(COLUMN[0] * w),
        int(COLUMN[1] * h),
        int(COLUMN[2] * w),
        int(COLUMN[3] * h),
    )
    col = img[y0:y1, x0:x1].astype(np.int16)
    bg = np.median(np.concatenate([col[:4].reshape(-1, 3), col[:, :4].reshape(-1, 3)]), axis=0)
    if bg.min() < 200:  # the page is greyed by a drawer, or not a product page
        return None, 0.0, False
    ink = np.abs(col - bg).max(axis=2) > 28
    ink = ndimage.binary_closing(ink, iterations=4)
    lab, _ = ndimage.label(ink)
    best, score, cut = None, 0.0, False
    for i, sl in enumerate(ndimage.find_objects(lab), start=1):
        if sl is None:
            continue
        bh, bw = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
        area = float((lab[sl] == i).sum()) / (w * h)
        if area < MIN_AREA or bw > 0.42 * w or bh < 0.12 * h:
            continue  # tiny bits, the embedded video, a text line
        patch = col[sl].mean(axis=2)
        if patch.mean() < 60 and bw / max(bh, 1) > 1.5:
            continue  # a dark wide block: the video player
        touches = sl[0].start <= 1 or sl[0].stop >= col.shape[0] - 1
        # cut by a sticky page header (or the fold): a straight edge inked across the box
        # (a whole product's top and bottom are contours, never one full row)
        blob = lab[sl] == i
        touches = touches or max(blob[0].mean(), blob[-1].mean()) >= 0.8
        sharp = float(ndimage.laplace(patch).var())
        # a cut product (the page scrolled) is a last resort: any whole one wins
        s = area * (0.05 if touches else 1.0) * min(1.0, sharp / 400.0)
        if s > score:
            best = (x0 + sl[1].start, y0 + sl[0].start, x0 + sl[1].stop, y0 + sl[0].stop)
            score = s
            cut = touches
    return best, score, cut


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--only", nargs="*", default=[], help="product names or file keys to redo")
    a = ap.parse_args()
    meta_path = a.project / "00_kontext" / "shop-capture.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    video = Path(meta["recording"])
    tmp = a.project / "03_pck" / ".frame.png"
    for p in meta["products"]:
        wanted = not a.only or p["name"] in a.only or slug(spoken_key(p["name"])) in a.only
        if not p.get("page_seen") or not wanted:
            print("no page:", p["name"])
            continue
        # every visit of the product's page; the address bar is read on a grid, so a visit's
        # edges may still show the page before or after it: keep EDGE seconds away from them
        spans = [(v[1], v[2]) for v in meta.get("visits", []) if v[0] == p["page"] and not v[3]]
        spans = spans or [tuple(p["page_seen"])]
        best: tuple[float, np.ndarray, tuple[int, int, int, int]] | None = None
        cut = True
        # first well inside the visit; when every frame there shows the product cut (the page
        # was scrolled), the visit's edges too (they may show the neighbour page: the box
        # finder still has to find a whole product there)
        for edge in (EDGE, 0.5):
            if best is not None and not cut:
                break
            times = [t for t0, t1 in spans for t in np.arange(t0 + edge, t1 - edge, 0.75)]
            for t in times:
                img = frame(video, float(t), tmp)
                box, s, was_cut = product_box(img)
                if box is not None and (best is None or s > best[0]):
                    best, cut = (s, img, box), was_cut
                    best_t = float(t)
        if best is None:
            print("no clean picture:", p["name"])
            continue
        _, img, (x0, y0, x1, y1) = best
        pad = 6
        crop = Image.fromarray(img[max(0, y0 - pad) : y1 + pad, max(0, x0 - pad) : x1 + pad])
        crop = crop.resize((crop.width * UPSCALE, crop.height * UPSCALE), Image.LANCZOS)
        out = a.project / "03_pck" / f"{slug(spoken_key(p['name']))}.png"
        crop.save(out)
        p["picture"] = str(out)
        p["picture_source"] = (
            f"screen recording {video.name} at {best_t:.2f} s, box {x0},{y0},{x1},{y1}"
        )
        print(f"{p['name']}: {out.name} ({crop.width}x{crop.height}) from {best_t:.1f} s")
    tmp.unlink(missing_ok=True)
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
