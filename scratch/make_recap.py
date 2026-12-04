"""Make the recap clip of an earlier video from its YouTube captions.

    .venv/Scripts/python scratch/make_recap.py PART1.mp4 PART1.de-orig.json3 OUT.mp4 \
        [--count 6] [--lead 3.2] [--window 330 110 1260 709]

The best lines of the earlier part (money, numbers, the shop, superlatives, questions: see
``vfx_engine.domain.highlights``) become fast cuts, in the order they were said, each cut snapped
to a quiet instant so no word is clipped. The clip plays under the ``part_recap`` graphic.
"""

import argparse
import json
import re
from pathlib import Path

from media_house.core.infrastructure.process import SubprocessRunner
from media_house.modules.vfx_engine.domain.highlights import Line, pick_highlights, score_line
from media_house.modules.vfx_engine.infrastructure.recap_render import (
    RecapCut,
    cut_lines,
    envelope,
    render_recap,
)


def captions(path: Path) -> tuple[list[Line], list[float]]:
    """Sentences and every word's start (seconds) from a YouTube ``json3`` caption file."""
    words: list[tuple[float, str]] = []
    for event in json.loads(path.read_text(encoding="utf-8"))["events"]:
        base = event.get("tStartMs", 0) / 1000
        for seg in event.get("segs", ()):
            text = seg.get("utf8", "").replace("\n", " ").strip()
            if text and not text.startswith("["):
                words.append((base + seg.get("tOffsetMs", 0) / 1000, text))
    words.sort()
    lines: list[Line] = []
    current: list[tuple[float, str]] = []
    for w in words:
        current.append(w)
        if re.search(r"[.?!]$", w[1]):
            lines.append(Line(current[0][0], w[0] + 0.4, " ".join(t for _, t in current)))
            current = []
    return lines, [t for t, _ in words]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("footage", type=Path)
    ap.add_argument("captions", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--count", type=int, default=6)
    ap.add_argument("--lead", type=float, default=3.2)
    ap.add_argument("--window", type=int, nargs=4, default=(330, 110, 1260, 709))
    a = ap.parse_args()
    runner = SubprocessRunner()
    lines, words = captions(a.captions)
    moments = pick_highlights(lines, count=a.count)
    chosen = [ln for ln in lines if any(abs(ln.start - m.start) < 1e-6 for m in moments)]
    for ln in chosen:
        print(f"  {ln.start:6.1f}s score {score_line(ln.text):.1f}: {ln.text[:70]}")
    level = envelope(runner, a.footage)
    cuts: list[RecapCut] = cut_lines(level, chosen, words)
    total = sum(c.length for c in cuts)
    print(f"{len(cuts)} cuts, {total:.1f} s (+{a.lead} s lead-in)")
    render_recap(
        runner=runner, footage=a.footage, cuts=cuts, out=a.out, window=tuple(a.window),
        lead=a.lead,
    )  # fmt: skip
    at, marks = 0.0, []
    for c in cuts:
        marks.append([round(at, 2), round(c.start)])
        at += c.length
    spec = {"marks": marks, "lead": a.lead, "length": round(a.lead + total, 2)}
    a.out.with_suffix(".json").write_text(json.dumps(spec), encoding="utf-8")
    print(a.out, json.dumps(spec))


if __name__ == "__main__":
    main()
