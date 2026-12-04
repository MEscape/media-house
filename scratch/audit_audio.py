"""Measure what a rendered Short sounds like (a bench, not a product; nobody can listen here):

    .venv/Scripts/python scratch/audit_audio.py out.mp4 [--stems voice.wav music.wav sfx.wav]

* loudness: integrated LUFS, true peak, loudness range of the whole mix;
* balance over time: short-term loudness (3 s) of the mix, and of each stem when given, so a music or SFX
  that sits near the voice shows as a small gap;
* sync: audio onsets (energy rises) against the picture's cuts and card entrances (frame-difference
  spikes): the offset of the nearest onset to each visual event, in milliseconds (negative = sound first).
"""

import argparse
import json
import re
import subprocess
from pathlib import Path

import numpy as np

SR = 16000
HOP = 80  # 5 ms


def _ff(*args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", *args], capture_output=True, check=False)


def loudness(path: Path) -> dict[str, float]:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "loudnorm=I=-14:TP=-1:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True, check=False)
    m = json.loads(re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S).group(0))
    return {k: float(m[k]) for k in ("input_i", "input_tp", "input_lra")}


def pcm(path: Path) -> np.ndarray:
    raw = _ff("-i", str(path), "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-").stdout
    return np.frombuffer(raw, dtype=np.float32)


def short_term(x: np.ndarray, win: float = 3.0, step: float = 1.0) -> list[tuple[float, float]]:
    out = []
    n, s = int(win * SR), int(step * SR)
    for i in range(0, max(1, len(x) - n + 1), s):
        seg = x[i : i + n]
        ms = float(np.mean(seg * seg)) + 1e-12
        out.append((i / SR, -0.691 + 10 * np.log10(ms)))
    return out


def onsets(x: np.ndarray) -> list[float]:
    """Energy rises: the moment the 5 ms RMS jumps well above the previous 100 ms."""
    n = len(x) // HOP
    rms = np.sqrt(np.mean(x[: n * HOP].reshape(n, HOP) ** 2, axis=1)) + 1e-9
    db = 20 * np.log10(rms)
    found: list[float] = []
    for i in range(20, n):
        ref = np.max(db[i - 20 : i - 2])
        if db[i] - ref > 9 and db[i] > -50 and (not found or i * HOP / SR - found[-1] > 0.15):
            found.append(i * HOP / SR)
    return found


def visual_events(path: Path, fps: int = 25) -> list[float]:
    raw = _ff("-i", str(path), "-an", "-vf", f"fps={fps},scale=64:112,format=gray", "-f", "rawvideo", "-").stdout
    frames = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 64 * 112).astype(np.float32)
    d = np.mean(np.abs(np.diff(frames, axis=0)), axis=1)
    thr = max(6.0, float(np.percentile(d, 96)))
    ev = [i / fps for i in range(1, len(d)) if d[i] > thr and d[i] >= d[i - 1] and (i + 1 >= len(d) or d[i] >= d[i + 1])]
    out: list[float] = []
    for t in ev:
        if not out or t - out[-1] > 0.25:
            out.append(t)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("video", type=Path)
    ap.add_argument("--stems", nargs="*", type=Path, default=[])
    a = ap.parse_args()
    print("mix:", {k: round(v, 1) for k, v in loudness(a.video).items()})
    x = pcm(a.video)
    print("peak dBFS:", round(20 * np.log10(float(np.max(np.abs(x))) + 1e-9), 1))
    for name, p in [("mix", a.video), *[(s.stem, s) for s in a.stems]]:
        st = short_term(pcm(p) if p != a.video else x)
        print(f"short-term LUFS {name}:", " ".join(f"{v:.0f}" for _, v in st))
    on = onsets(x)
    vis = visual_events(a.video)
    print(f"audio onsets: {len(on)}, visual events: {len(vis)}")
    offs = []
    for t in vis:
        near = min(on, key=lambda o: abs(o - t), default=None)
        if near is not None and abs(near - t) < 0.5:
            offs.append((t, round((near - t) * 1000)))
    print("visual event -> nearest audio onset (ms; negative = sound before the picture):")
    print(" ".join(f"{t:.1f}s:{o:+d}" for t, o in offs))
    if offs:
        vals = np.array([o for _, o in offs])
        print("median", int(np.median(vals)), "ms; sound earlier than -80 ms:", int(np.sum(vals < -80)), "of", len(vals))


if __name__ == "__main__":
    main()
