"""Craft metrics of one rendered graphic (a MOV/MP4 with alpha): what the eye sees as motion quality.

    python scripts/layer5/motion_probe.py GRAPHIC.mov [--fps 30] [--out metrics.json]

Per frame (downscaled to 480 px wide) it measures the opaque area (alpha > 16), the alpha bounding
box and the colour change against the previous frame.  From that:

* ``visible_s``            seconds with any opaque pixel
* ``enter_s``/``exit_s``   time from first opaque pixel to 90 % of the settled area / last 10 % to gone
* ``overshoot``            peak area / settled area during entry (1.0 = no overshoot, pops are 1.1-1.4)
* ``longest_static_s``     longest stretch (while visible) where nothing changes (mean |diff| < eps)
* ``alive_hold``           share of the hold in which something moves (idle motion; 0 = a dead hold)
* ``motion_energy``        mean |diff| over the visible time (relative richness of motion)
* ``distinct_phases``      number of separate motion bursts (anticipation, hit, settle, exit...)
* ``exit_kind``            "fade" when the area stays while alpha drops, else "move" (shape/position leaves)

Needs ffmpeg/ffprobe on PATH and numpy.  Measured, never judged.
"""

import argparse
import json
import subprocess
import sys

import numpy as np

W = 480
EPS = 0.35  # mean abs colour change per pixel (0-255) below which a frame counts as static


def frames(path: str) -> tuple[np.ndarray, float]:
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate",
                        "-of", "csv=p=0", path], capture_output=True, text=True)
    w, h, rate = p.stdout.strip().split(",")
    num, den = rate.split("/")
    fps = float(num) / float(den)
    ow, oh = int(w), int(h)
    sw, sh = W, max(2, round(W * oh / ow / 2) * 2)
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-vf", f"scale={sw}:{sh}", "-pix_fmt", "rgba", "-f", "rawvideo", "-"]
    raw = subprocess.run(cmd, capture_output=True).stdout
    n = len(raw) // (sw * sh * 4)
    return np.frombuffer(raw[: n * sw * sh * 4], dtype=np.uint8).reshape(n, sh, sw, 4), fps


def probe(path: str, fps: float | None = None) -> dict:
    arr, native = frames(path)
    fps = fps or native
    alpha = arr[..., 3]
    area = (alpha > 16).mean(axis=(1, 2))
    rgba = arr.astype(np.float32)
    rgba[..., :3] *= (alpha[..., None] / 255.0)  # premultiplied: invisible pixels do not count as change
    diff = np.zeros(len(arr))
    diff[1:] = np.abs(rgba[1:] - rgba[:-1]).mean(axis=(1, 2, 3))
    vis = np.where(area > 0.0005)[0]
    if len(vis) == 0:
        return {"error": "nothing opaque"}
    a, b = int(vis[0]), int(vis[-1])
    seg_area, seg_diff = area[a : b + 1], diff[a : b + 1]
    n = len(seg_area)
    settled = float(np.median(seg_area[n // 3 : 2 * n // 3]))
    reach = int(np.argmax(seg_area >= 0.9 * settled)) if settled > 0 else 0
    back = int(np.argmax(seg_area[::-1] >= 0.9 * settled)) if settled > 0 else 0
    entry = seg_area[: max(reach, 1) + int(fps * 0.5)]
    overshoot = float(entry.max() / settled) if settled > 0 else 1.0
    static = seg_diff < EPS
    longest = run = 0
    for s in static:
        run = run + 1 if s else 0
        longest = max(longest, run)
    hold = seg_diff[reach : max(reach + 1, n - back)]
    alive = float((hold >= EPS).mean()) if len(hold) else 0.0
    moving = (seg_diff >= EPS).astype(int)
    phases = int(((moving[1:] == 1) & (moving[:-1] == 0)).sum() + (moving[0] == 1))
    tail = seg_area[-max(back, 2):]
    kind = "fade" if tail.size and tail.min() > 0.7 * settled else "move"
    return {
        "frames": int(len(arr)), "fps": round(fps, 3), "visible_s": round(n / fps, 3),
        "enter_s": round(reach / fps, 3), "exit_s": round(back / fps, 3), "overshoot": round(overshoot, 3),
        "longest_static_s": round(longest / fps, 3), "alive_hold": round(alive, 3),
        "motion_energy": round(float(seg_diff.mean()), 3), "distinct_phases": phases, "exit_kind": kind,
        "settled_area": round(settled, 4),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("graphic"); ap.add_argument("--fps", type=float); ap.add_argument("--out")
    a = ap.parse_args()
    m = probe(a.graphic, a.fps)
    text = json.dumps(m, indent=2)
    print(text)
    if a.out:
        open(a.out, "w", encoding="utf-8").write(text)


if __name__ == "__main__":
    sys.exit(main())
