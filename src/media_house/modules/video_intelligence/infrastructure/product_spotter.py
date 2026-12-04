"""Where in a long recording a named product is held up, in focus and in the middle of a tall crop.

The speaker names a product and lifts it toward the camera; the recording is wide and the product
is small in it. Seconds around the moment the product is named are read frame by frame, and for
each frame a few tall (9:16) crops are compared with the product's description by CLIP (OpenAI
ViT-B/32 weights, MIT licence, the model the video analysis already uses): a crop that shows the
firework box close and large beats one that shows the speaker or the room. The best crop is
refined by moving and resizing it, and sharper crops win ties (a box in motion is blurred).
Nothing here touches the recording.
"""

import re
import tempfile
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

import numpy as np

from media_house.core.application.ports import ProcessRunner, ProcessSpec
from media_house.modules.video_intelligence.application.contracts import ProductSpot
from media_house.modules.video_intelligence.domain.values import DeviceKind
from media_house.modules.video_intelligence.infrastructure.clip_engines import ClipRuntime
from media_house.modules.video_intelligence.infrastructure.rapidocr_text import RapidOcrStillEngine

_REPO = "openai/clip-vit-base-patch32"
_ASPECT = 9 / 16
_SIDE = 224
#: What a good crop looks like, and what a bad one looks like.
_GOOD = (
    "a close-up photo of the firework box {name}",
    "a colourful firework battery package held up to the camera",
)
_BAD = (
    "a young man sitting in a room",
    "a person's face and a black hoodie",
    "an empty white wall and a shelf",
    "a blurry photo of a moving hand",
)


def _tokens(text: str) -> list[str]:
    """The words of a product name that can be read on a box: letters and digits, four or more."""
    return [w for w in (re.sub(r"[^\w]", "", t.lower()) for t in text.split()) if len(w) >= 4]


def crop_box(cx: float, cy: float, height: float, aspect_of_frame: float) -> tuple[float, ...]:
    """The 9:16 crop with centre (cx, cy) and ``height`` as (x0, y0, x1, y1) fractions of the
    frame, moved inside it."""
    half_h = height / 2
    half_w = height * _ASPECT / aspect_of_frame / 2
    x0 = min(max(cx - half_w, 0.0), 1.0 - 2 * half_w)
    y0 = min(max(cy - half_h, 0.0), 1.0 - 2 * half_h)
    return x0, y0, x0 + 2 * half_w, y0 + 2 * half_h


def _square(picture: Any) -> Any:
    """``picture`` (an RGB array) centred on a grey square, so the model sees all of a tall crop."""
    h, w = picture.shape[:2]
    side = max(h, w)
    out = np.full((side, side, 3), 128, dtype=np.uint8)
    top, left = (side - h) // 2, (side - w) // 2
    out[top : top + h, left : left + w] = picture
    return out


def _sharpness(gray: Any) -> float:
    """How sharp a grey picture is: the variance of its second differences, 0..1."""
    if gray.shape[0] < 3 or gray.shape[1] < 3:
        return 0.0
    lap = gray[1:-1, 1:-1] * 4 - gray[:-2, 1:-1] - gray[2:, 1:-1] - gray[1:-1, :-2] - gray[1:-1, 2:]
    return float(min(1.0, np.var(lap) / 400.0))


class ClipProductSpotter:
    """Finds the best spot of a product in a recording: the name read on the box (RapidOCR),
    else the crop CLIP finds most like a box held up (both adapters of this module)."""

    def __init__(
        self,
        runner: ProcessRunner,
        clip: ClipRuntime,
        ocr: RapidOcrStillEngine,
        allow_downloads: bool = False,
    ) -> None:
        self._runner = runner
        self._clip = clip
        self._ocr = ocr
        self._downloads = allow_downloads
        self._texts: dict[str, np.ndarray[Any, Any]] = {}

    def _read(self, path: Path, name: str) -> tuple[float, float, float, float] | None:
        """Where the product's name is written in the picture, if it can be read: (centre x,
        centre y, width of the lettering, confidence), all 0..1 of the picture."""
        (w, h), lines = self._ocr.read(path)
        wanted = _tokens(name)
        best: tuple[float, float, float, float] | None = None
        for text, conf, (x0, y0, x1, y1) in lines:
            word = re.sub(r"[^\w]", "", text.lower())
            if not word or not any(
                SequenceMatcher(None, t, word).ratio() >= 0.8 or (len(word) >= 5 and t in word)
                for t in wanted
            ):
                continue
            width = (x1 - x0) / w
            if best is None or width * conf > best[2] * best[3]:
                best = ((x0 + x1) / 2 / w, (y0 + y1) / 2 / h, width, conf)
        return best

    def _text(self, name: str) -> np.ndarray[Any, Any]:
        if name not in self._texts:
            prompts = [p.format(name=name) for p in _GOOD] + list(_BAD)
            self._texts[name] = np.asarray(
                self._clip.encode_texts(prompts, DeviceKind.CPU, self._downloads), dtype=np.float32
            )
        return self._texts[name]

    def _score(self, crops: list[Any], name: str) -> list[float]:
        """The share of CLIP's belief that each crop shows the product (not the room or speaker)."""
        squares = [_square(np.asarray(crop)) for crop in crops]
        feats = np.asarray(
            self._clip.encode_images(squares, DeviceKind.CPU, self._downloads), dtype=np.float32
        )
        logits = 100.0 * feats @ self._text(name).T
        probs = np.exp(logits - logits.max(axis=1, keepdims=True))
        probs /= probs.sum(axis=1, keepdims=True)
        return [float(p[: len(_GOOD)].sum()) for p in probs]

    def spot(
        self,
        take: Path,
        around: float,
        name: str,
        *,
        before: float = 0.8,
        after: float = 4.0,
        step: float = 0.5,
        ffmpeg: str = "ffmpeg",
    ) -> ProductSpot:
        """The best moment within ``before``..``after`` seconds of ``around`` and its crop."""
        from PIL import Image

        start = max(0.0, around - before)
        with tempfile.TemporaryDirectory() as tmp:
            self._runner.run(
                ProcessSpec(
                    ffmpeg,
                    ["-y", "-loglevel", "error", "-ss", f"{start:.3f}",
                     "-t", f"{before + after:.3f}", "-i", str(take), "-an",
                     "-vf", f"fps=1/{step},scale=960:-2", "-q:v", "3", f"{tmp}/f%03d.jpg"],
                    check=True,
                    timeout_seconds=300,
                )
            )  # fmt: skip
            files = sorted(Path(tmp).glob("f*.jpg"))
            frames = [Image.open(p).convert("RGB") for p in files]
            read = [(i, self._read(p, name)) for i, p in enumerate(files)]
        if not frames:
            return ProductSpot(around, 0.5, 0.5, 1.0, 0.0)
        ratio = frames[0].width / frames[0].height

        def cut(frame: Any, cx: float, cy: float, height: float) -> Any:
            x0, y0, x1, y1 = crop_box(cx, cy, height, ratio)
            w, h = frame.size
            return frame.crop((round(x0 * w), round(y0 * h), round(x1 * w), round(y1 * h)))

        # the name read on the box itself settles which article it is and that it is in focus
        seen = [(i, r) for i, r in read if r is not None and r[3] >= 0.6]
        if seen:
            i, (tx, ty, tw, conf) = max(seen, key=lambda t: t[1][2] * t[1][3])
            # the lettering is about two thirds of the box's width
            height = min(1.0, max(0.5, tw / 0.65 * ratio / _ASPECT))
            return ProductSpot(start + i * step, tx, ty, height, 1.0 + conf)
        # stage 1: a few crops of every frame, tall and medium
        coarse = [(0.2, 0.5, 1.0), (0.5, 0.5, 1.0), (0.8, 0.5, 1.0),
                  (0.3, 0.55, 0.65), (0.5, 0.55, 0.65), (0.7, 0.55, 0.65)]  # fmt: skip
        candidates = [(i, c) for i in range(len(frames)) for c in coarse]
        scores = self._score([cut(frames[i], *c) for i, c in candidates], name)
        best_i, best_c = max(zip(candidates, scores, strict=True), key=lambda t: t[1])[0]
        # stage 2: move and resize the best crop
        fine = [
            (min(1.0, max(0.0, best_c[0] + dx)), min(1.0, max(0.0, best_c[1] + dy)),
             min(1.0, best_c[2] * k))
            for k in (0.8, 1.0, 1.25)
            for dx in (-0.08, 0.0, 0.08)
            for dy in (-0.08, 0.0, 0.08)
        ]  # fmt: skip
        crops = [cut(frames[best_i], *c) for c in fine]
        fine_scores = self._score(crops, name)
        sharp = [
            _sharpness(np.asarray(crop.convert("L").resize((96, 170)), dtype=np.float32))
            for crop in crops
        ]
        total = [s * (0.7 + 0.3 * q) for s, q in zip(fine_scores, sharp, strict=True)]
        pick = max(range(len(fine)), key=lambda k: total[k])
        cx, cy, height = fine[pick]
        return ProductSpot(start + best_i * step, cx, cy, height, total[pick])
