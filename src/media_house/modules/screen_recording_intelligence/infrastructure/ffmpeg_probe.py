"""Measure a screen recording with FFmpeg and numpy.

One FFmpeg run writes grayscale frames at ``sample_rate`` to a raw file. The *static* part of the
recording (taskbar, tab strip, address bar: pixels that never change) is found from the temporal
standard deviation; the rest is the page. Per sample: change against the previous sample, vertical
scroll (row-profile shift), the cursor (the small compact blob that moves while the page is still),
brightness, and whether the page layout is present (a recorder window or the desktop at the start
does not match it). Nothing here reads text; ``TextReader`` does.
"""

import json
from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from scipy import ndimage

from media_house.core.application.ports import ProcessRunner, ProcessSpec
from media_house.modules.screen_recording_intelligence.domain.model import (
    FrameSample,
    Measurements,
    Rect,
)

_STATIC_BAND = 6.0
_STATIC_SHARE = 0.9
_LAYOUT_MATCH = 0.85
#: A sample belongs to the page layout when its top and bottom strips (tab strip, address bar,
#: taskbar) differ from the typical ones by less than this (gray levels).
_LAYOUT_SIGNATURE = 8.0
_ROW_STATIC = 0.55
_MAX_STD_FRAMES = 400
_CURSOR_MAX = 0.06


def _frames(raw: Path, h: int, w: int) -> NDArray[np.uint8]:
    size = h * w
    n = raw.stat().st_size // size
    return np.memmap(raw, dtype=np.uint8, mode="r", shape=(n, h, w))


def content_rect(static_mask: NDArray[np.bool_]) -> Rect | None:
    """The bounding box of the non-static region, trimming thin static-looking noise."""
    h, w = static_mask.shape
    moving = ~static_mask
    rows = np.where(moving.mean(axis=1) > 0.15)[0]
    cols = np.where(moving.mean(axis=0) > 0.15)[0]
    if rows.size == 0 or cols.size == 0:
        return None
    return Rect(
        float(cols[0]) / w, float(rows[0]) / h, float(cols[-1] + 1) / w, float(rows[-1] + 1) / h
    )


def _scroll(prev: NDArray[np.float32], cur: NDArray[np.float32], max_shift: int) -> int:
    """Shift (rows) of ``cur`` against ``prev`` by the best match of the row profiles."""
    a, b = prev.mean(axis=1), cur.mean(axis=1)
    base = float(np.abs(a - b).mean())
    best, best_s = base, 0
    for s in range(-max_shift, max_shift + 1):
        if s == 0:
            continue
        d = float(np.abs(a[s:] - b[:-s]).mean() if s > 0 else np.abs(a[:s] - b[-s:]).mean())
        if d < best:
            best, best_s = d, s
    return best_s if best < base * 0.6 and base > 0.3 else 0


def _cursor(prev: NDArray[np.float32], cur: NDArray[np.float32]) -> tuple[float, float] | None:
    diff = np.abs(cur - prev) > 40.0
    if diff.mean() > 0.01 or not diff.any():
        return None
    lab, n = ndimage.label(diff)
    if n == 0:
        return None
    h, w = diff.shape
    best: tuple[float, tuple[float, float]] | None = None
    for i, sl in enumerate(ndimage.find_objects(lab), start=1):
        if sl is None:
            continue
        hh, ww = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
        if hh > _CURSOR_MAX * h or ww > _CURSOR_MAX * w:
            continue
        area = float((lab[sl] == i).sum())
        if area < 6:
            continue
        # the blob that exists in the new frame is brighter-or-darker than the old one there
        score = float(np.abs(cur[sl] - prev[sl]).mean())
        pos = ((sl[1].start + ww / 2) / w, (sl[0].start + hh / 2) / h)
        if best is None or score > best[0]:
            best = (score, pos)
    return best[1] if best else None


class FfmpegRecordingProbe:
    def __init__(
        self, runner: ProcessRunner, scratch: Path, ffmpeg: str = "ffmpeg", ffprobe: str = "ffprobe"
    ) -> None:
        self._runner = runner
        self._scratch = scratch
        self._ffmpeg = ffmpeg
        self._ffprobe = ffprobe

    def _info(self, path: Path) -> tuple[int, int, float]:
        res = self._runner.run(
            ProcessSpec(
                self._ffprobe,
                [
                    "-v",
                    "error",
                    "-select_streams",
                    "v:0",
                    "-show_entries",
                    "stream=width,height:format=duration",
                    "-of",
                    "json",
                    str(path),
                ],
                timeout_seconds=60.0,
                check=True,
            )
        )
        d = json.loads(res.stdout)
        st = d["streams"][0]
        return int(st["width"]), int(st["height"]), float(d["format"]["duration"])

    def measure(self, path: Path, *, sample_rate: float = 4.0, width: int = 480) -> Measurements:
        src_w, src_h, duration = self._info(path)
        w = width - width % 2
        h = round(w * src_h / src_w)
        h -= h % 2
        self._scratch.mkdir(parents=True, exist_ok=True)
        raw = self._scratch / f"{path.stem}_{w}x{h}_{sample_rate:g}.raw"
        if not raw.exists():
            self._runner.run(
                ProcessSpec(
                    self._ffmpeg,
                    [
                        "-v",
                        "error",
                        "-y",
                        "-i",
                        str(path),
                        "-vf",
                        f"fps={sample_rate},scale={w}:{h}:flags=area",
                        "-pix_fmt",
                        "gray",
                        "-f",
                        "rawvideo",
                        str(raw),
                    ],
                    timeout_seconds=3600.0,
                    check=True,
                )
            )
        frames = _frames(raw, h, w)
        n = frames.shape[0]
        step = max(1, n // _MAX_STD_FRAMES)
        sub = np.asarray(frames[::step], dtype=np.float32)
        sub = _on_layout(sub, h)
        median = np.median(sub, axis=0)
        # static = the pixel sits at its median in nearly every sample (a recorder window or a
        # video at the start must not turn the browser chrome into 'content')
        static = (np.abs(sub - median) < _STATIC_BAND).mean(axis=0) >= _STATIC_SHARE
        rect = content_rect(static)
        static_rows = static.mean(axis=1)
        bands = _bands(static_rows, h)
        samples: list[FrameSample] = []
        prev = np.asarray(frames[0], dtype=np.float32)
        r0, r1 = (0, h) if rect is None else (int(rect.y0 * h), max(int(rect.y1 * h), 1))
        c0, c1 = (0, w) if rect is None else (int(rect.x0 * w), max(int(rect.x1 * w), 1))
        max_shift = max(2, (r1 - r0) // 3)
        for k in range(n):
            cur = np.asarray(frames[k], dtype=np.float32)
            if k == 0:
                change, dy, cur_xy = 0.0, 0.0, None
            else:
                change = float(np.abs(cur - prev).mean() / 255.0)
                dy = (
                    float(_scroll(prev[r0:r1, c0:c1], cur[r0:r1, c0:c1], max_shift)) * src_h / h
                    if change > 0.01
                    else 0.0
                )
                cur_xy = _cursor(prev, cur) if change < 0.01 else None
            match = float((np.abs(cur - median) < 12.0)[static].mean()) if static.any() else 1.0
            samples.append(
                FrameSample(
                    t=round(k / sample_rate, 3),
                    change=round(change, 5),
                    scroll_dy=dy,
                    cursor=cur_xy,
                    content=rect if match >= _LAYOUT_MATCH else None,
                    brightness=round(float(cur.mean() / 255.0), 3),
                )
            )
            prev = cur
        return Measurements(
            width=src_w,
            height=src_h,
            duration=duration,
            sample_rate=sample_rate,
            samples=tuple(samples),
            static_bands=bands,
        )


def _on_layout(sub: NDArray[np.float32], h: int) -> NDArray[np.float32]:
    """The samples that show the page layout. A recorder window or the desktop before and after
    the page (on a short capture a fifth or more of the samples) must not decide which pixels
    are static: the typical strips decide, the samples that differ are left out."""
    top, bottom = max(1, h // 10), max(1, h // 14)
    sig = np.concatenate([sub[:, :top].mean(axis=2), sub[:, h - bottom :].mean(axis=2)], axis=1)
    near = np.abs(sig - np.median(sig, axis=0)).mean(axis=1) < _LAYOUT_SIGNATURE
    return sub[near] if near.sum() >= max(8, int(0.3 * len(sub))) else sub


def _bands(static_rows: NDArray[np.float64], h: int) -> tuple[Rect, ...]:
    out: list[Rect] = []
    start: int | None = None
    for i, v in enumerate(static_rows):
        if v >= _ROW_STATIC and start is None:
            start = i
        elif v < _ROW_STATIC and start is not None:
            if i - start >= max(2, h // 60):
                out.append(Rect(0.0, start / h, 1.0, i / h))
            start = None
    if start is not None and len(static_rows) - start >= max(2, h // 60):
        out.append(Rect(0.0, start / h, 1.0, 1.0))
    return tuple(out)
