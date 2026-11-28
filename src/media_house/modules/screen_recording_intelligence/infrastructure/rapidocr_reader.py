"""Read the text of a recording at given times with RapidOCR (CPU, models ship in the wheel)."""

import threading
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from media_house.core.application.ports import ProcessRunner, ProcessSpec
from media_house.modules.screen_recording_intelligence.domain.model import Rect, TextBox

_MERGE_IOU = 0.6
#: From this many whole-second times on, frames are decoded in one pass.
_BATCH_FROM = 12


def _norm(text: str) -> str:
    return " ".join(text.casefold().split())


class RapidOcrTextReader:
    def __init__(self, runner: ProcessRunner, scratch: Path, ffmpeg: str = "ffmpeg") -> None:
        self._runner = runner
        self._scratch = scratch
        self._ffmpeg = ffmpeg
        self._engine: Any = None
        self._lock = threading.Lock()

    def _engine_once(self) -> Any:
        with self._lock:
            if self._engine is None:
                from rapidocr import RapidOCR

                self._engine = RapidOCR()
            return self._engine

    def _frame(self, path: Path, t: float) -> Path:
        out = self._scratch / f"{path.stem}_ocr_{round(t * 1000):08d}.png"
        if not out.exists():
            self._runner.run(
                ProcessSpec(
                    self._ffmpeg,
                    [
                        "-v",
                        "error",
                        "-y",
                        "-ss",
                        f"{t:.3f}",
                        "-i",
                        str(path),
                        "-frames:v",
                        "1",
                        str(out),
                    ],
                    timeout_seconds=120.0,
                    check=True,
                )
            )
        return out

    def _batch(self, path: Path, times: list[float]) -> None:
        """Many whole-second times: decode the recording ONCE at 1 fps into the per-time frame
        files (one seek per frame costs 10-20 s on a long recording under load)."""
        todo = [
            t
            for t in times
            if not (self._scratch / f"{path.stem}_ocr_{round(t * 1000):08d}.png").exists()
        ]
        if len(todo) < _BATCH_FROM or any(abs(t - round(t)) > 1e-6 for t in todo):
            return
        tmp = self._scratch / f"{path.stem}_fps1"
        tmp.mkdir(parents=True, exist_ok=True)
        if not any(tmp.iterdir()):
            self._runner.run(
                ProcessSpec(
                    self._ffmpeg,
                    ["-v", "error", "-y", "-i", str(path), "-vf", "fps=1:round=down",
                     str(tmp / "%06d.png")],
                    timeout_seconds=7200.0,
                    check=True,
                )
            )  # fmt: skip
        for t in todo:
            src = tmp / f"{round(t) + 1:06d}.png"  # frame n holds second n-1
            if src.exists():
                src.replace(self._scratch / f"{path.stem}_ocr_{round(t * 1000):08d}.png")

    def read(
        self, path: Path, times: list[float], *, region: Rect | None = None
    ) -> tuple[TextBox, ...]:
        self._scratch.mkdir(parents=True, exist_ok=True)
        engine = self._engine_once()
        self._batch(path, times)
        rows: list[tuple[float, TextBox]] = []
        for t in sorted(times):
            png = self._frame(path, t)
            full = Image.open(png).convert("RGB")
            w, h = full.size
            ox, oy = 0, 0
            if region is not None:  # read a part only (an address bar is fast to read)
                ox, oy = round(region.x0 * w), round(region.y0 * h)
                full = full.crop((ox, oy, round(region.x1 * w), round(region.y1 * h)))
            img = np.ascontiguousarray(np.asarray(full))
            out = engine(img)
            if out is None or out.boxes is None or out.txts is None:
                continue
            for quad, text, score in zip(out.boxes, out.txts, out.scores, strict=True):
                xs = [p[0] + ox for p in quad]
                ys = [p[1] + oy for p in quad]
                rect = Rect(min(xs) / w, min(ys) / h, max(xs) / w, max(ys) / h)
                rows.append((t, TextBox(t, t, rect, str(text), float(score))))
        return _merge(rows)


def _merge(rows: list[tuple[float, TextBox]]) -> tuple[TextBox, ...]:
    """The same text in the same place at consecutive reads is one box with a longer life."""
    open_boxes: list[TextBox] = []
    done: list[TextBox] = []
    times = sorted({t for t, _ in rows})
    step = min((b - a for a, b in pairwise(times)), default=1.0)
    for t in times:
        now = [b for tt, b in rows if tt == t]
        still: list[TextBox] = []
        for b in now:
            match = next(
                (
                    o
                    for o in open_boxes
                    if _norm(o.text) == _norm(b.text) and o.rect.iou(b.rect) >= _MERGE_IOU
                ),
                None,
            )
            if match is not None:
                open_boxes.remove(match)
                still.append(
                    TextBox(
                        match.t0, t, match.rect, match.text, min(match.confidence, b.confidence)
                    )
                )
            else:
                still.append(b)
        done.extend(open_boxes)
        open_boxes = still
    done.extend(open_boxes)
    _ = step
    return tuple(sorted(done, key=lambda b: (b.t0, b.rect.y0)))
