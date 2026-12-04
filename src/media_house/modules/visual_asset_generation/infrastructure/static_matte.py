"""A matte of whatever moves in front of a locked-off camera, without a model per frame.

A salient-object model (BiRefNet, through the library's ``RembgSegmenter``) is exact but takes
seconds per frame on a CPU. A locked-off shot needs it only a few times: on a handful of sampled
frames the model cuts out the person, the pixels it leaves are the empty scene, their median over
the samples is a clean plate, and every frame's matte is then "what differs from the plate",
cleaned up. The result is a gray mask video (white = the person); the vfx_engine showcase
composite takes it as a plain file to keep the person sharp while the rest of the window is a
mosaic. The footage is never touched.
"""

import tempfile
from pathlib import Path

import cv2
import numpy as np
from numpy.typing import NDArray

from media_house.core.application.ports import ProcessRunner, ProcessSpec
from media_house.modules.visual_asset_generation.infrastructure.rembg_segmenter import (
    RembgSegmenter,
)

_FPS = 15
_SIZE = (480, 270)
_MODEL = "birefnet-general-lite"
#: Frames the model cuts out (one per ~second) to build the clean plate.
_PLATE_SAMPLES = 14
#: A pixel differs from the plate by more than this (0..255, after a blur) = something moved in.
_DIFF = 30
#: How far (px at the working size) from where the model ever saw the person a difference still
#: counts: the lights of a PC or a shadow on the floor are not the person.
_NEAR = 40


def _frames(
    runner: ProcessRunner, footage: Path, start: float, duration: float, fps: float, work: Path
) -> list[NDArray[np.uint8]]:
    folder = work / f"f{fps:g}"
    folder.mkdir()
    runner.run(
        ProcessSpec(
            "ffmpeg",
            ["-y", "-loglevel", "error", "-ss", f"{start:.3f}", "-t", f"{duration:.3f}",
             "-i", str(footage), "-an", "-vf", f"fps={fps:g},scale={_SIZE[0]}:{_SIZE[1]}",
             str(folder / "%04d.png")],
            check=True,
            timeout_seconds=600,
        )
    )  # fmt: skip
    return [cv2.imread(str(p)) for p in sorted(folder.glob("*.png"))]


def _cut_out(frames: list[NDArray[np.uint8]]) -> list[NDArray[np.uint8]]:
    """The model's foreground matte (0/255) of each frame, at the working size."""
    from PIL import Image

    segmenter = RembgSegmenter()
    out = []
    for f in frames:
        image = Image.fromarray(cv2.cvtColor(f, cv2.COLOR_BGR2RGB))
        matte = segmenter.matte(image, _MODEL)
        out.append(((matte > 0.5).astype(np.uint8)) * 255)
    return out


def clean_plate(
    frames: list[NDArray[np.uint8]], mattes: list[NDArray[np.uint8]]
) -> NDArray[np.uint8]:
    """The empty scene: the median, per pixel, of the samples where the person is not."""
    stack = np.stack(frames).astype(np.float32)  # (n, h, w, 3)
    grown = [cv2.dilate(m, np.ones((21, 21), np.uint8)) for m in mattes]
    hidden = np.stack(grown)[..., None] > 0  # (n, h, w, 1)
    stack[np.broadcast_to(hidden, stack.shape)] = np.nan
    with np.errstate(all="ignore"):
        plate = np.nanmedian(stack, axis=0)
    gaps = np.isnan(plate).any(axis=2)  # the person was there in every sample
    plate = np.nan_to_num(plate).astype(np.uint8)
    if gaps.any():
        plate = cv2.inpaint(plate, gaps.astype(np.uint8) * 255, 7, cv2.INPAINT_TELEA)
    return plate


def person_mask(
    frame: NDArray[np.uint8], plate: NDArray[np.uint8], reach: NDArray[np.uint8]
) -> NDArray[np.uint8]:
    """What differs from the plate near where the person has been, as a clean 0/255 blob mask
    (small specks and holes gone)."""
    diff = cv2.absdiff(cv2.GaussianBlur(frame, (9, 9), 0), cv2.GaussianBlur(plate, (9, 9), 0))
    moved = ((diff.max(axis=2) > _DIFF) & (reach > 0)).astype(np.uint8) * 255
    moved = cv2.morphologyEx(moved, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    moved = cv2.morphologyEx(moved, cv2.MORPH_CLOSE, np.ones((11, 11), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(moved)
    keep = np.zeros_like(moved)
    floor = 0.004 * moved.size
    for i in range(1, count):
        if stats[i, cv2.CC_STAT_AREA] >= floor:
            keep[labels == i] = 255
    # a dark hoodie matches a dark floor: fill every hole inside a blob
    contours, _ = cv2.findContours(keep, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    filled = np.zeros_like(keep)
    cv2.drawContours(filled, contours, -1, 255, thickness=-1)
    return cv2.dilate(filled, np.ones((9, 9), np.uint8))


def render_person_matte(
    *, runner: ProcessRunner, footage: Path, start: float, duration: float, out: Path
) -> Path:
    """Write a gray mask video (ffv1, the footage's frame rate, 1920x1080) of the person."""
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp)
        samples = _frames(runner, footage, start, duration, _PLATE_SAMPLES / duration, work)
        mattes = _cut_out(samples)
        plate = clean_plate(samples, mattes)
        reach = cv2.dilate(
            np.maximum.reduce(mattes),
            cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * _NEAR + 1,) * 2),
        )
        frames = _frames(runner, footage, start, duration, _FPS, work)
        masks = work / "masks"
        masks.mkdir()
        for i, f in enumerate(frames, start=1):
            cv2.imwrite(str(masks / f"{i:04d}.png"), person_mask(f, plate, reach))
        runner.run(
            ProcessSpec(
                "ffmpeg",
                ["-y", "-loglevel", "error", "-framerate", str(_FPS), "-i", str(masks / "%04d.png"),
                 "-vf", "scale=1920:1080:flags=bicubic,gblur=sigma=5,fps=30000/1001,format=gray",
                 "-c:v", "ffv1", str(out)],
                check=True,
                timeout_seconds=600,
            )
        )  # fmt: skip
    return out
