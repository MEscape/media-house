"""Look at a rendered brochure show where the plan says something happens.

Reads the show report (``brochure_show_<id>.json``, written next to the stage render) and a video
(the stage render itself, or the delivered video: pass ``--offset`` if the delivery starts with
an intro the stage does not cover). Writes contact sheets: one frame per camera move (half a
second after it starts, when the move has landed) and one per focus moment, captioned with the
time, the shot and the products the plan wanted, plus the plan's own findings as Markdown.

    uv run python scripts/brochure_show_qc.py REPORT.json VIDEO.mp4 --out DIR [--offset 0]
"""

import argparse
import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

_COLS = 4
_W = 480


def _frame(video: Path, at: float, out: Path) -> Image.Image | None:
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-ss", f"{max(at, 0):.3f}", "-i", str(video),  # noqa: S607
         "-frames:v", "1", "-vf", f"scale={_W}:-2", str(out)],
        check=False,
    )  # fmt: skip
    return Image.open(out).convert("RGB") if out.is_file() else None


def _sheet(cells: list[tuple[Image.Image, str]], path: Path) -> None:
    if not cells:
        return
    h = cells[0][0].height + 44
    rows = (len(cells) + _COLS - 1) // _COLS
    sheet = Image.new("RGB", (_COLS * _W, rows * h), (20, 20, 24))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for k, (im, text) in enumerate(cells):
        x, y = (k % _COLS) * _W, (k // _COLS) * h
        sheet.paste(im, (x, y))
        draw.text((x + 6, y + im.height + 4), text[:78], fill=(240, 240, 240), font=font)
        draw.text((x + 6, y + im.height + 20), text[78:156], fill=(200, 200, 200), font=font)
    sheet.save(path, quality=88)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("report", type=Path)
    ap.add_argument("video", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--offset", type=float, default=0.0, help="video time of stage time 0")
    ap.add_argument("--max", type=int, default=48, help="frames per sheet")
    args = ap.parse_args()
    report = json.loads(args.report.read_text(encoding="utf-8"))
    args.out.mkdir(parents=True, exist_ok=True)
    tmp = args.out / "frames"
    tmp.mkdir(exist_ok=True)
    shots = [s for s in report["shots"] if s["end"] - s["start"] > 0.5]
    cells: list[tuple[Image.Image, str]] = []
    sheets = 0
    for k, s in enumerate(shots):
        at = min(s["start"] + 1.4, s["end"] - 0.1) + args.offset
        im = _frame(args.video, at, tmp / f"s{k:04d}.jpg")
        if im is None:
            continue
        items = ", ".join(s["items"]) or "-"
        caption = f"{at:7.1f}s {s['mode']:5s} {s['sheet']} | {items} ({s['why']})"
        cells.append((im, caption))
        if len(cells) == args.max:
            _sheet(cells, args.out / f"shots_{sheets:02d}.jpg")
            cells, sheets = [], sheets + 1
    _sheet(cells, args.out / f"shots_{sheets:02d}.jpg")
    focus = []
    for k, f in enumerate(report["focuses"]):
        at = f["start"] + 1.2 + args.offset
        im = _frame(args.video, at, tmp / f"f{k:03d}.jpg")
        if im is not None:
            focus.append((im, f"{at:7.1f}s FOCUS {f['item']}"))
    _sheet(focus, args.out / "focus.jpg")
    lines = ["# Brochure show QC", "", f"report: `{args.report}`", f"video: `{args.video}`", ""]
    counts = (len(report["mentions"]), len(report["shots"]), len(report["focuses"]))
    lines.append(f"- {counts[0]} mentions, {counts[1]} shots, {counts[2]} focus moments, ")
    lines.append(f"- {len(report['art'])} product pictures")
    kinds: dict[str, int] = {}
    for a in report["art"]:
        kinds[a["kind"]] = kinds.get(a["kind"], 0) + 1
    lines += [f"- product pictures by source: {kinds}", "", "## Findings", ""]
    for f in report.get("findings", []):
        at = f["t"] + args.offset
        lines.append(f"- {at:7.1f}s [{f['severity']}] {f['check']}: {f['message']}")
    (args.out / "qc.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
