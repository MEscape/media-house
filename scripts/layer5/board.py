"""Reference board: frames from different videos side by side, each with its own label.

    python scripts/layer5/board.py OUT.jpg [--cols 4] [--width 480] \
        "ref NY hook=C:/x/ref.mp4@12.5" "v0 hook=C:/x/v0.mp4@3.0" ...

Each item is ``LABEL=VIDEO@SECONDS``.  Used for judge calibration (reference frames vs v0 frames
of the same story function) and for ``side_by_side`` checks of a pass against the reference board.
"""

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

FONT = "C\\:/Windows/Fonts/arial.ttf"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("items", nargs="+")
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--width", type=int, default=480)
    a = ap.parse_args()
    h = round(a.width * 9 / 16)
    with tempfile.TemporaryDirectory() as tmp:
        tiles = []
        for i, item in enumerate(a.items):
            label, rest = item.split("=", 1)
            video, at = rest.rsplit("@", 1)
            tile = str(Path(tmp) / f"{i:03d}.png")
            safe = label.replace("'", "").replace(":", " ")
            vf = (f"scale={a.width}:{h}:force_original_aspect_ratio=decrease,pad={a.width}:{h}:(ow-iw)/2:(oh-ih)/2,"
                  f"drawtext=fontfile='{FONT}':text='{safe}':x=6:y=6:fontsize=18:fontcolor=white:box=1:boxcolor=black@0.65")
            p = subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", at, "-i", video, "-frames:v", "1", "-vf", vf, tile],
                               capture_output=True)
            if p.returncode:
                sys.exit(p.stderr.decode(errors="ignore"))
            tiles.append(tile)
        rows = -(-len(tiles) // a.cols)
        layout = "|".join(f"{(i % a.cols) * a.width}_{(i // a.cols) * h}" for i in range(len(tiles)))
        cmd = ["ffmpeg", "-y", "-v", "error"]
        for t in tiles:
            cmd += ["-i", t]
        cmd += ["-filter_complex", f"xstack=inputs={len(tiles)}:layout={layout}:fill=black", "-frames:v", "1", "-q:v", "3", a.out]
        p = subprocess.run(cmd, capture_output=True)
        if p.returncode:
            sys.exit(p.stderr.decode(errors="ignore"))
    print(f"board {a.out}: {len(tiles)} frames, {rows} rows")


if __name__ == "__main__":
    main()
