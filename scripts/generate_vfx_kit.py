"""Generate the procedural VFX overlay kit (no licence, deterministic, seeded).

    uv run python scripts/generate_vfx_kit.py [--out DIR] [--only NAME ...]

Every overlay is 1080x1920 at 30000/1001 fps on pure black: put it on a track above the picture
with blend mode **Screen** (black drops out, nothing else to key). Float32 maths, triangular dither
before the 8-bit encode (no banding). Same seed = same file. Writes ``vfx/index.json`` beside them.
"""

import argparse
import json
import subprocess
import sys
from collections.abc import Callable, Iterator
from pathlib import Path

import numpy as np
from PIL import Image

W, H = 1080, 1920
FPS_NUM, FPS_DEN = 30000, 1001
FPS = FPS_NUM / FPS_DEN
DEFAULT_OUT = Path.home() / "Documents" / "MediaHouseAssets" / "vfx"

_Y, _X = np.mgrid[0:H, 0:W].astype(np.float32)
_CX, _CY = W / 2, H / 2
_R = np.hypot(_X - _CX, _Y - _CY)
_THETA = np.arctan2(_Y - _CY, _X - _CX)
_RMAX = float(np.hypot(_CX, _CY))


def _smooth(x: np.ndarray, a: float, b: float) -> np.ndarray:
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _soft(shape_lowres: np.ndarray) -> np.ndarray:
    """Upscale a low-res float field to full size (cheap, smooth glow)."""
    img = Image.fromarray(shape_lowres.astype(np.float32), mode="F")
    return np.asarray(img.resize((W, H), Image.Resampling.BICUBIC), dtype=np.float32)


def _rgb(mono: np.ndarray, colour: tuple[float, float, float]) -> np.ndarray:
    return mono[..., None] * np.asarray(colour, dtype=np.float32)


Frames = Iterator[np.ndarray]


def impact_flash(n: int = 12) -> Frames:
    for i in range(n):
        t = i / (n - 1)
        core = (1 - t) ** 3
        glow = np.clip(1 - _R / _RMAX, 0, 1) ** 1.5
        yield _rgb(core * (0.55 + 0.45 * glow), (1.0, 0.97, 0.92))


def shockwave(n: int = 24) -> Frames:
    for i in range(n):
        t = i / (n - 1)
        radius = _RMAX * 1.05 * (1 - (1 - t) ** 2.2)
        fade = (1 - t) ** 1.4
        out = np.zeros((H, W, 3), np.float32)
        for ch, off in enumerate((-9.0, 0.0, 9.0)):  # chromatic fringe
            width = 20 + 60 * t
            ring = np.exp(-(((_R - radius - off) / width) ** 2))
            out[..., ch] = ring * fade
        yield out * np.array([1.0, 0.95, 0.9], np.float32)


def speed_lines(n: int = 21, seed: int = 7) -> Frames:
    rng = np.random.default_rng(seed)
    bins = 220
    for i in range(n):
        t = i / (n - 1)
        if i % 2 == 0:
            amp = rng.random(bins).astype(np.float32)
        idx = ((_THETA + np.pi) / (2 * np.pi) * bins).astype(np.int32) % bins
        line = _smooth(amp[idx], 0.55, 0.9)
        inner = _smooth(_R, 260 + 340 * t, 620 + 420 * t)  # the centre stays clear (the face)
        yield _rgb(line * inner * (1 - t) ** 0.8, (1.0, 1.0, 1.0))


def _leak(colours: list[tuple[float, float, float]], seed: int) -> Callable[[int], Frames]:
    def make(n: int = 45) -> Frames:
        rng = np.random.default_rng(seed)
        blobs = [
            (
                rng.random() * 2 - 0.5,
                rng.random() * 2 - 0.5,
                rng.normal(0, 0.25, 2),
                0.5 + rng.random() * 0.5,
                colours[k % len(colours)],
            )
            for k in range(5)
        ]
        h, w = H // 8, W // 8
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        for i in range(n):
            t = i / (n - 1)
            env = np.sin(np.pi * t) ** 1.6
            out = np.zeros((h, w, 3), np.float32)
            for bx, by, vel, size, col in blobs:
                cx, cy = (bx + vel[0] * t) * w, (by + vel[1] * t) * h
                g = np.exp(-(((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * (size * w * 0.55) ** 2)))
                out += g[..., None] * np.asarray(col, np.float32)
            big = np.stack([_soft(out[..., c]) for c in range(3)], -1)
            yield np.clip(big, 0, 1.2) * env * 0.6

    return make


def sparks(n: int = 36, seed: int = 11) -> Frames:
    rng = np.random.default_rng(seed)
    cnt = 160
    ang = rng.uniform(np.pi * 1.05, np.pi * 1.95, cnt)  # fan upwards from bottom centre
    spd = rng.uniform(500, 1500, cnt)
    life = rng.uniform(0.5, 1.0, cnt)
    heat = rng.random(cnt)
    ox, oy = W / 2, H * 0.78
    for i in range(n):
        t = i / FPS
        frame = np.zeros((H, W, 3), np.float32)
        for k in range(cnt):
            for sub in range(5):  # motion streak
                tt = max(t - sub * 0.012, 0)
                x = ox + np.cos(ang[k]) * spd[k] * tt
                y = oy + np.sin(ang[k]) * spd[k] * tt + 900 * tt * tt
                a = max(0.0, 1 - tt / life[k]) * (1 - sub / 5)
                xi, yi = int(x), int(y)
                if a <= 0 or not (6 <= xi < W - 6 and 6 <= yi < H - 6):
                    continue
                col = np.array([1.0, 0.55 + 0.4 * heat[k], 0.15 + 0.5 * heat[k] ** 2], np.float32)
                yy, xx = np.mgrid[-5:6, -5:6]
                g = np.exp(-(xx**2 + yy**2) / 5.0).astype(np.float32)
                frame[yi - 5 : yi + 6, xi - 5 : xi + 6] += g[..., None] * col * a
        yield np.clip(frame, 0, 1.2)


def alarm_pulse(n: int = 36) -> Frames:
    edge = _smooth(_R / _RMAX, 0.35, 1.0)
    for i in range(n):
        t = i / (n - 1)
        beat = max(0.0, np.sin(t * np.pi * 3)) ** 2 * (1 - 0.3 * t)
        yield _rgb(edge * beat * 0.9, (1.0, 0.08, 0.05))


def flare_sweep(n: int = 30) -> Frames:
    for i in range(n):
        t = i / (n - 1)
        x = -0.3 * W + 1.6 * W * t
        streak = np.exp(-(((_Y - H * 0.42) / 5.0) ** 2)) * np.exp(-(((_X - x) / 520.0) ** 2))
        halo = np.exp(-(((_Y - H * 0.42) / 80.0) ** 2)) * np.exp(-(((_X - x) / 260.0) ** 2)) * 0.35
        yield _rgb(streak + halo, (0.55, 0.75, 1.0)) * np.sin(np.pi * t)


def vignette_punch(n: int = 18) -> Frames:
    ring = _smooth(_R / _RMAX, 0.55, 1.05)
    for i in range(n):
        t = i / (n - 1)
        yield _rgb(ring * np.sin(np.pi * t) ** 0.8 * 0.55, (0.9, 0.95, 1.0))


def dust(n: int = 90, seed: int = 3) -> Frames:
    rng = np.random.default_rng(seed)
    cnt = 90
    px, py = rng.random(cnt) * W, rng.random(cnt) * H
    vx, vy = rng.normal(0, 14, cnt), rng.normal(-22, 8, cnt)
    size, tw = rng.uniform(1.5, 4.0, cnt), rng.random(cnt) * 6.28
    for i in range(n):
        t = i / FPS
        frame = np.zeros((H, W, 3), np.float32)
        for k in range(cnt):
            xi, yi = int(px[k] + vx[k] * t) % W, int(py[k] + vy[k] * t) % H
            r = int(size[k] * 2) + 1
            if r < xi < W - r and r < yi < H - r:
                yy, xx = np.mgrid[-r : r + 1, -r : r + 1]
                g = np.exp(-(xx**2 + yy**2) / (size[k] ** 2)).astype(np.float32)
                frame[yi - r : yi + r + 1, xi - r : xi + r + 1] += g[..., None] * (
                    0.35 + 0.3 * np.sin(t * 2.5 + tw[k])
                )
        yield np.clip(frame, 0, 1) * np.array([1.0, 0.95, 0.85], np.float32)


KIT: dict[str, tuple[Callable[[], Frames], dict[str, object]]] = {
    "impact_flash": (
        impact_flash,
        {"use": "hit / reveal / hard cut accent", "tags": ["flash", "impact"]},
    ),
    "shockwave": (
        shockwave,
        {"use": "LAUT, BOOM, explosion, big number", "tags": ["ring", "boom", "loud"]},
    ),
    "speed_lines": (
        speed_lines,
        {"use": "zoom punch, shock, fast cut", "tags": ["lines", "shock", "manga"]},
    ),
    "light_leak_warm": (
        _leak([(1.0, 0.45, 0.12), (1.0, 0.75, 0.25)], 21),
        {"use": "soft transition, nostalgia, warm cut", "tags": ["leak", "transition"]},
    ),
    "light_leak_cool": (
        _leak([(0.2, 0.55, 1.0), (0.6, 0.35, 1.0)], 22),
        {"use": "tech / night transition", "tags": ["leak", "transition"]},
    ),
    "light_leak_fire": (
        _leak([(1.0, 0.2, 0.05), (1.0, 0.6, 0.1)], 23),
        {"use": "pyro / fire transition", "tags": ["leak", "fire", "transition"]},
    ),
    "sparks_burst": (
        sparks,
        {"use": "firework / pyro accent, price drop", "tags": ["sparks", "pyro"]},
    ),
    "alarm_pulse": (
        alarm_pulse,
        {"use": "FALSCH, WARNUNG, danger, mistake", "tags": ["red", "warning", "wrong"]},
    ),
    "flare_sweep": (
        flare_sweep,
        {"use": "product shine, title reveal", "tags": ["flare", "shine"]},
    ),
    "vignette_punch": (
        vignette_punch,
        {"use": "emphasis beat on a spoken keyword", "tags": ["vignette", "emphasis"]},
    ),
    "dust_float": (dust, {"use": "ambient texture over long holds", "tags": ["dust", "ambient"]}),
}


def encode(frames: Frames, dest: Path) -> int:
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{W}x{H}",
        "-r",
        f"{FPS_NUM}/{FPS_DEN}",
        "-i",
        "-",
        "-c:v",
        "libx264",
        "-preset",
        "slow",
        "-crf",
        "12",
        "-pix_fmt",
        "yuv420p",
        "-color_range",
        "tv",
        "-movflags",
        "+faststart",
        str(dest),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    stdin = proc.stdin
    if stdin is None:
        raise SystemExit("ffmpeg has no stdin")
    rng = np.random.default_rng(0)
    count = 0
    for f in frames:
        dither = (rng.random((H, W, 1), np.float32) + rng.random((H, W, 1), np.float32) - 1.0) / 255
        stdin.write((np.clip(f + dither, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())
        count += 1
    stdin.close()
    if proc.wait() != 0:
        raise SystemExit(f"ffmpeg failed for {dest.name}")
    return count


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--only", nargs="*", default=None)
    args = ap.parse_args(argv)
    index = []
    for name, (fn, meta) in KIT.items():
        if args.only and name not in args.only:
            continue
        dest = args.out / "overlays" / f"{name}.mp4"
        frames = encode(fn(), dest)
        print(f"{name}: {frames} frames, {dest.stat().st_size // 1024} KB")
        index.append(
            {
                "name": name,
                "file": f"overlays/{name}.mp4",
                "frames": frames,
                "seconds": round(frames / FPS, 3),
                "blend": "screen",
                "size": [W, H],
                "licence": "generated by scripts/generate_vfx_kit.py (no third party)",
                **meta,
            }
        )
    idx = args.out / "index.json"
    old = json.loads(idx.read_text(encoding="utf-8")) if idx.exists() else {"overlays": []}
    merged = {e["name"]: e for e in old["overlays"]} | {e["name"]: e for e in index}
    idx.write_text(json.dumps({"overlays": list(merged.values())}, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
