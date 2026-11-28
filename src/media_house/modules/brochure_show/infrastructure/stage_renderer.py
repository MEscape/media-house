"""Draws the brochure show frame by frame and encodes it (OpenCV + NumPy, FFmpeg).

Layers, back to front: the background plate (FFmpeg decodes it blurred, dimmed and vignetted),
the shadow and glow of the brochure, the brochure sheet(s) through the camera, the product
focus (the scene behind blurs and dims, the cut-out rises out of the page with the same glow,
the info card slides in), the face cam (never blurred) with its rim, glow and shadow, and the
small brand chips. Compositing is float32 throughout; the only 8-bit step is the delivery
encode. Every frame is a pure function of the plan, the look and the frame number, so chunks
render in parallel processes and concatenate losslessly.
"""

import math
from collections import OrderedDict
from collections.abc import Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from numpy.typing import NDArray
from PIL import Image, ImageDraw, ImageFont

from media_house.core.application.ports.process_runner import (
    ByteStream,
    ProcessSpec,
    ProcessStreams,
)
from media_house.core.infrastructure.process import SubprocessRunner, SubprocessStreams
from media_house.modules.brochure_show.domain.look import Look, Rect
from media_house.modules.brochure_show.domain.model import Box
from media_house.modules.brochure_show.domain.motion import (
    Camera,
    FrameState,
    ease_out_back,
    frame_state,
    smootherstep,
)
from media_house.modules.brochure_show.domain.stage import StagePlan
from media_house.shared.errors import ExternalSystemError

#: float32 pictures; OpenCV returns loosely typed arrays, so the alias stays loose.
type F32 = NDArray[Any]

#: Page texture height in pixels (sharp text at the closest zoom).
TEXTURE_HEIGHT = 3600


@dataclass(frozen=True, slots=True)
class CamSource:
    """Timeline [start, end) shows ``path`` from ``source_start`` (seconds); ``crop`` is the
    face cam window in the source (x, y, w, h in pixels)."""

    start: float
    end: float
    path: str
    source_start: float
    crop: tuple[int, int, int, int]
    #: Per-channel multipliers that settle the recording's colour on the show's (another day,
    #: another light); (1, 1, 1) leaves it alone.
    gain: tuple[float, float, float] = (1.0, 1.0, 1.0)


@dataclass(frozen=True, slots=True)
class FocusArt:
    """A product's cut-out (RGBA PNG) and its card lines (name, price, details, source)."""

    item_id: str
    cutout: str
    name: str
    price: str
    details: tuple[str, ...]
    source: str
    page: int
    picture: Box
    #: The price as the retailer printed it (a PNG cut from the brochure); "" = none.
    price_art: str = ""


@dataclass(frozen=True, slots=True)
class SheetSource:
    key: str
    pdf: str
    pages: tuple[int, ...]
    #: Chip shown top left while the sheet is on stage ("Prospekt MV · Seite 12-13").
    chip: str


@dataclass(frozen=True, slots=True)
class RenderJob:
    plan: StagePlan
    look: Look
    fps_num: int
    fps_den: int
    first_frame: int
    frames: int
    cams: tuple[CamSource, ...]
    sheets: tuple[SheetSource, ...]
    focus_art: tuple[FocusArt, ...]
    plate: str
    font_bold: str
    font_regular: str
    logo: str
    out: str
    crf: int = 14


# --------------------------------------------------------------------------- #
# Entry points
# --------------------------------------------------------------------------- #
def render(job: RenderJob, workers: int = 6) -> Path:
    """Render ``job`` in ``workers`` parallel chunks and join them into ``job.out``."""
    out = Path(job.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    per = math.ceil(job.frames / max(workers, 1))
    chunks = [
        replace(
            job,
            first_frame=job.first_frame + k * per,
            frames=min(per, job.frames - k * per),
            out=str(out.with_name(f"{out.stem}.part{k:02d}.mp4")),
        )
        for k in range(workers)
        if job.frames - k * per > 0
    ]
    with ProcessPoolExecutor(max_workers=len(chunks)) as pool:
        parts = list(pool.map(render_chunk, chunks))
    listing = out.with_name(f"{out.stem}.parts.txt")
    listing.write_text("".join(f"file '{Path(p).name}'\n" for p in parts), encoding="utf-8")
    SubprocessRunner().run(
        ProcessSpec(
            "ffmpeg",
            ["-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(listing),
             "-c", "copy", "-movflags", "+faststart", str(out)],
            check=True,
        )
    )  # fmt: skip
    for p in parts:
        Path(p).unlink(missing_ok=True)
    listing.unlink(missing_ok=True)
    return out


def render_chunk(job: RenderJob) -> str:
    """One chunk of frames into its own file (runs in a worker process)."""
    cv2.setNumThreads(2)
    streams = SubprocessStreams()
    painter = _Painter(job)
    fps = job.fps_num / job.fps_den
    w, h = job.look.width, job.look.height
    encoder = streams.open(
        ProcessSpec(
            "ffmpeg",
            ["-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
             "-r", f"{job.fps_num}/{job.fps_den}", "-i", "-", "-c:v", "libx264",
             "-preset", "fast", "-crf", str(job.crf), "-pix_fmt", "yuv420p",
             "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
             "-g", "60", job.out],
        ),
        stdin=True,
    )  # fmt: skip
    plate = _PlateReader(streams, job.plate, job.look, job.first_frame / fps)
    cams = _CamReader(streams, job.cams, fps)
    try:
        for n in range(job.frames):
            t = (job.first_frame + n) / fps
            encoder.write(painter.paint(t, plate.next(), cams.at(t)).tobytes())
    finally:
        code = encoder.close()
        plate.close()
        cams.close()
    if code != 0:
        raise ExternalSystemError(f"encoding {job.out} failed (exit {code})")
    return job.out


# --------------------------------------------------------------------------- #
# Readers
# --------------------------------------------------------------------------- #
class _PlateReader:
    """The background plate, looped, blurred, dimmed and vignetted by FFmpeg (half size: it is
    soft, and glow and shadow join it there)."""

    def __init__(self, streams: ProcessStreams, path: str, look: Look, start: float) -> None:
        w, h = look.width // 2, look.height // 2
        self._size = (w, h)
        self._still = _gradient_size(w, h)
        self._stream: ByteStream | None = None
        if not path:
            return
        level = look.plate_brightness
        vf = (
            f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}:(iw-ow)/2:0,"
            f"gblur=sigma={look.plate_blur / 2},"
            f"colorlevels=romax={level}:gomax={level}:bomax={level},vignette=angle=PI/4.2"
        )
        self._stream = streams.open(
            ProcessSpec(
                "ffmpeg",
                ["-v", "error", "-stream_loop", "-1", "-ss", f"{start % 60:.3f}", "-i", path,
                 "-an", "-vf", vf, "-r", "30000/1001", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
            ),
            stdout=True,
        )  # fmt: skip

    def next(self) -> F32:
        if self._stream is None:
            return self._still.copy()
        w, h = self._size
        raw = self._stream.read(w * h * 3)
        if len(raw) < w * h * 3:
            return self._still.copy()
        return np.frombuffer(raw, np.uint8).reshape(h, w, 3).astype(np.float32) / 255.0

    def close(self) -> None:
        if self._stream is not None:
            self._stream.kill()


def _gradient_size(w: int, h: int) -> F32:
    y = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
    top = np.array([0.06, 0.07, 0.11], np.float32)
    low = np.array([0.02, 0.02, 0.03], np.float32)
    out: F32 = np.broadcast_to(top + (low - top) * y, (h, w, 3)).copy()
    return out


class _CamReader:
    """Face cam frames: one FFmpeg reader per timeline span, cropped to the cam window. A
    reader is reopened only when the timeline jumps (a new span, or a chunk's first frame)."""

    def __init__(self, streams: ProcessStreams, cams: Sequence[CamSource], fps: float) -> None:
        self._streams = streams
        self._cams = sorted(cams, key=lambda c: c.start)
        self._fps = fps
        #: (span index, reader, next local frame)
        self._open: tuple[int, ByteStream, int] | None = None
        self._last: F32 | None = None

    def at(self, t: float) -> F32 | None:
        k = next((i for i, c in enumerate(self._cams) if c.start <= t + 1e-6 < c.end), None)
        if k is None:
            return self._last
        cam = self._cams[k]
        local = round((t - cam.start) * self._fps)
        if self._open is None or self._open[0] != k or self._open[2] != local:
            self._close()
            x, y, w, h = cam.crop
            ss = cam.source_start + local / self._fps
            stream = self._streams.open(
                ProcessSpec(
                    "ffmpeg",
                    ["-v", "error", "-ss", f"{ss:.4f}", "-i", cam.path, "-an",
                     "-vf", f"crop={w}:{h}:{x}:{y}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                ),
                stdout=True,
            )  # fmt: skip
            self._open = (k, stream, local)
        k_open, stream, nxt = self._open
        _, _, w, h = cam.crop
        raw = stream.read(w * h * 3)
        self._open = (k_open, stream, nxt + 1)
        if len(raw) == w * h * 3:
            frame = np.frombuffer(raw, np.uint8).reshape(h, w, 3).astype(np.float32) / 255.0
            if cam.gain != (1.0, 1.0, 1.0):
                frame = np.clip(frame * np.array(cam.gain, np.float32), 0.0, 1.0)
            self._last = frame
        return self._last

    def _close(self) -> None:
        if self._open is not None:
            self._open[1].kill()
            self._open = None

    def close(self) -> None:
        self._close()


# --------------------------------------------------------------------------- #
# Painter
# --------------------------------------------------------------------------- #
class _Painter:
    """Background, glow and shadow are drawn at half size (they are soft anyway) and scaled up
    once; the sharp layers (sheet, cut-out, card, face cam) are blended only inside their own
    rectangles at full size. All blending runs in float32 OpenCV calls."""

    def __init__(self, job: RenderJob) -> None:
        self._job = job
        self._look = job.look
        self._sheets = {s.key: s for s in job.sheets}
        self._textures: OrderedDict[str, list[NDArray[np.uint8]]] = OrderedDict()
        self._art = {a.item_id: a for a in job.focus_art}
        self._cutouts: dict[str, F32] = {}
        self._cards: dict[str, F32] = {}
        self._chips: dict[str, F32] = {}
        self._fonts = (job.font_bold, job.font_regular)
        self._logo = (
            _load_rgba(job.logo, int(job.look.brand[2]), int(job.look.brand[2]))
            if job.logo
            else None
        )
        self._masks: dict[tuple[int, int, int], F32] = {}
        self._colour = np.array(job.look.glow_rgb, np.float32) / 255.0

    # --- textures ---------------------------------------------------------------------
    def _texture(self, key: str) -> list[NDArray[np.uint8]]:
        if key in self._textures:
            self._textures.move_to_end(key)
            return self._textures[key]
        from media_house.modules.brochure_show.infrastructure.pdfium_reader import (
            PdfiumBrochureReader,
        )

        src = self._sheets[key]
        reader = PdfiumBrochureReader()
        pages = [
            np.asarray(reader.render_page(Path(src.pdf), p, TEXTURE_HEIGHT)) for p in src.pages
        ]
        base = np.hstack(pages) if len(pages) > 1 else pages[0]
        levels = [np.ascontiguousarray(base)]
        for _ in range(2):
            b = levels[-1]
            levels.append(
                cv2.resize(b, (b.shape[1] // 2, b.shape[0] // 2), interpolation=cv2.INTER_AREA)
            )
        self._textures[key] = levels
        while len(self._textures) > 3:
            self._textures.popitem(last=False)
        return levels

    # --- one frame --------------------------------------------------------------------
    def paint(self, t: float, plate: F32, cam: F32 | None) -> NDArray[Any]:
        """``plate`` is the background at HALF size."""
        look = self._look
        state = frame_state(self._job.plan, look, t)
        hw, hh = look.width // 2, look.height // 2
        sheets = self._sheet_layers(state)
        cover = np.zeros((hh, hw), np.float32)
        for _rgb, alpha, (x, y) in sheets:
            _max_into(cover, _half(alpha), x // 2, y // 2)
        bg = self._soft_light(plate, cover, look.glow_strength * 0.8)
        frame: F32 = cv2.resize(bg, (look.width, look.height), interpolation=cv2.INTER_LINEAR)
        for rgb, alpha, (x, y) in sheets:
            _blend_into(frame, rgb, alpha, x, y)
        if state.focus is not None and state.focus.amount > 0.001:
            frame = self._focus(frame, state)
        self._chip(frame, state)
        if cam is not None:
            self._cam(frame, cam, state.cam)
        out: NDArray[Any] = cv2.convertScaleAbs(frame, alpha=255.0)
        return out

    def _soft_light(self, base: F32, cover: F32, strength: float, scale: float = 0.5) -> F32:
        """The design's one shadow and one glow around ``cover`` on ``base`` (both drawn at
        ``scale`` of the frame: radii shrink with it)."""
        look = self._look
        if float(cover.max()) <= 0.0:
            return base
        # the light is far softer than a pixel: work it out at half of the given size
        h, w = cover.shape
        small = cv2.resize(cover, (max(w // 2, 1), max(h // 2, 1)), interpolation=cv2.INTER_AREA)
        q = scale / 2
        shadow = cv2.GaussianBlur(small, (0, 0), look.shadow_radius * q)
        shadow = np.roll(shadow, int(look.shadow_offset * q), axis=0)
        glow = cv2.GaussianBlur(small, (0, 0), look.glow_radius * q)
        outside = 1.0 - small
        dark = cv2.resize(1.0 - look.shadow_strength * shadow * outside, (w, h))
        lit = cv2.resize(glow * outside * np.float32(strength), (w, h))
        out = cv2.multiply(base, cv2.merge([dark, dark, dark]))
        g = cv2.merge([lit * c for c in self._colour])
        result: F32 = out + g - cv2.multiply(out, g)  # screen
        return result

    def _sheet_layers(self, state: FrameState) -> list[tuple[F32, F32, tuple[int, int]]]:
        """Each sheet layer as (rgb, alpha) inside the stage rectangle, with its position."""
        look = self._look
        sx, sy, sw, sh = state.stage
        x0, y0 = round(sx), round(sy)
        w = min(round(sw), look.width - x0)
        h = min(round(sh), look.height - y0)
        stage_mask = self._round_mask(w, h, int(look.radius))
        out: list[tuple[F32, F32, tuple[int, int]]] = []
        for layer in state.layers:
            levels = self._texture(layer.sheet.key)
            cam = layer.camera
            ox = sx + sw / 2 + layer.shift + state.drift[0]
            oy = sy + sh / 2 + state.drift[1]
            ratio = TEXTURE_HEIGHT / cam.scale
            level = min(max(math.floor(math.log2(max(ratio, 1.0))), 0), 2)
            tex = levels[level]
            k = cam.scale / (TEXTURE_HEIGHT / (2**level))
            left = ox - cam.cx * cam.scale - x0
            top = oy - cam.cy * cam.scale - y0
            m = np.array([[k, 0.0, left], [0.0, k, top]], np.float32)
            warped = cv2.warpAffine(tex, m, (w, h), flags=cv2.INTER_LINEAR)
            card = _rect_alpha((w, h), left, top, layer.sheet.width * cam.scale, cam.scale)
            alpha: F32 = card * stage_mask * np.float32(layer.opacity)
            rgb: F32 = warped.astype(np.float32) * np.float32(1.0 / 255.0)
            out.append((rgb, alpha, (x0, y0)))
        return out

    def _round_mask(self, w: int, h: int, r: int) -> F32:
        key = (w, h, r)
        if key not in self._masks:
            w, h = max(w, 1), max(h, 1)
            m = np.zeros((h, w), np.uint8)
            r = max(min(r, w // 2, h // 2), 0)
            cv2.rectangle(m, (r, 0), (w - 1 - r, h - 1), 255, -1)
            cv2.rectangle(m, (0, r), (w - 1, h - 1 - r), 255, -1)
            for cx, cy in ((r, r), (w - 1 - r, r), (r, h - 1 - r), (w - 1 - r, h - 1 - r)):
                cv2.circle(m, (cx, cy), r, 255, -1, lineType=cv2.LINE_AA)
            self._masks[key] = m.astype(np.float32) / 255.0
            if len(self._masks) > 64:
                self._masks.pop(next(iter(self._masks)))
        return self._masks[key]

    def _lit_window(self, frame: F32, cover: F32, x: int, y: int, strength: float) -> None:
        """Shadow and glow of one object (``cover`` at full size placed at x, y), worked out
        in a window around it at half size."""
        look = self._look
        h, w = cover.shape
        margin = int(look.shadow_radius * 3 + look.shadow_offset)
        wx0, wy0 = max(x - margin, 0) // 2 * 2, max(y - margin, 0) // 2 * 2
        wx1 = min(x + w + margin, look.width) // 2 * 2
        wy1 = min(y + h + margin, look.height) // 2 * 2
        if wx1 <= wx0 or wy1 <= wy0:
            return
        window = frame[wy0:wy1, wx0:wx1]
        small = np.zeros(((wy1 - wy0) // 2, (wx1 - wx0) // 2), np.float32)
        _max_into(small, _half(cover), (x - wx0) // 2, (y - wy0) // 2)
        lit = self._soft_light(window[::2, ::2].copy(), small, strength)
        base = window[::2, ::2]
        # the change the light makes, scaled up and applied to the sharp window
        ratio = cv2.resize(lit - base, (wx1 - wx0, wy1 - wy0), interpolation=cv2.INTER_LINEAR)
        np.add(window, ratio, out=window)

    # --- focus ------------------------------------------------------------------------
    def _focus(self, frame: F32, state: FrameState) -> F32:
        look = self._look
        focus = state.focus
        if focus is None:
            return frame
        a = focus.amount
        art = self._art.get(focus.focus.item_id)
        sigma = look.focus_blur * a
        if sigma > 0.3:
            q = 4
            small = cv2.resize(
                frame, (look.width // q, look.height // q), interpolation=cv2.INTER_AREA
            )
            small = cv2.GaussianBlur(small, (0, 0), sigma / q)
            blurred = cv2.resize(small, (look.width, look.height), interpolation=cv2.INTER_LINEAR)
            frame = cv2.addWeighted(frame, 1.0 - a, blurred, a, 0.0)
        frame = frame * np.float32(1.0 - look.focus_dim * a)
        if art is None:
            return frame
        partner = self._art.get(focus.focus.partner_id) if focus.focus.partner_id else None
        hx, hy, hw, hh = look.hero
        if partner is None:
            cx, cy, _cw, _ch = look.card
            self._product(frame, state, art, look.hero, (cx, cy), a, focus.age)
            return frame
        # two products side by side (one battery, two names): each with its own card below
        half = (hw + look.card[2]) / 2 - 12
        left = (hx - 40, hy, half, hh * 0.62)
        right = (hx - 40 + half + 24, hy, half, hh * 0.62)
        card_y = hy + hh * 0.64
        self._product(frame, state, art, left, (left[0] + 10, card_y), a, focus.age)
        self._product(frame, state, partner, right, (right[0] + 10, card_y), a, focus.age + 0.3)
        return frame

    def _product(
        self,
        frame: F32,
        state: FrameState,
        art: FocusArt,
        hero: Rect,
        card_at: tuple[float, float],
        a: float,
        age: float,
    ) -> None:
        """One product out of the page: the cut-out rises into ``hero``, its card slides in."""
        look = self._look
        cut = self._cutout(art)
        ch, cw = cut.shape[:2]
        hx, hy, hw, hh = hero
        fit = min(hw / cw, hh / ch, 2.2)
        end = (hx + (hw - cw * fit) / 2, hy + (hh - ch * fit) / 2, cw * fit, ch * fit)
        start = self._on_screen(state, art) or end
        p = ease_out_back(a, 1.15) if age < look.focus_in + 0.05 else smootherstep(a)
        rect = (
            start[0] + (end[0] - start[0]) * p,
            start[1] + (end[1] - start[1]) * p,
            max(start[2] + (end[2] - start[2]) * p, 4.0),
            max(start[3] + (end[3] - start[3]) * p, 4.0),
        )
        bob = math.sin(2 * math.pi * age / 4.2) * 5.0 * a
        x, y, w, h = rect[0], rect[1] + bob, rect[2], rect[3]
        iw, ih = max(round(w), 1), max(round(h), 1)
        img = cv2.resize(
            cut, (iw, ih), interpolation=cv2.INTER_AREA if iw < cw else cv2.INTER_CUBIC
        )
        img = np.clip(img, 0.0, 1.0)
        opacity = np.float32(min(1.0, a * 1.6))
        self._lit_window(frame, img[..., 3] * opacity, round(x), round(y), look.glow_strength)
        _blend_into(frame, img[..., :3], img[..., 3] * opacity, round(x), round(y))
        card = self._card(art)
        slide = (1.0 - smootherstep(min(1.0, a * 1.3))) * 120.0
        _paste(
            frame,
            card,
            (card_at[0] + slide, card_at[1], card.shape[1], card.shape[0]),
            a,
            exact=True,
        )

    def _on_screen(self, state: FrameState, art: FocusArt) -> Rect | None:
        """Where the product's picture is on screen right now (it rises out of the page)."""
        for layer in state.layers:
            if art.page not in layer.sheet.pages:
                continue
            b = layer.sheet.to_sheet(art.page, art.picture)
            sx, sy, sw, sh = state.stage
            cam: Camera = layer.camera
            ox = sx + sw / 2 + layer.shift + state.drift[0]
            oy = sy + sh / 2 + state.drift[1]
            return (
                ox + (b.x - cam.cx) * cam.scale,
                oy + (b.y - cam.cy) * cam.scale,
                b.w * cam.scale,
                b.h * cam.scale,
            )
        return None

    def _cutout(self, art: FocusArt) -> F32:
        if art.item_id not in self._cutouts:
            img = Image.open(art.cutout).convert("RGBA")
            # a standardised cut-out sits on a padded canvas: frame the product itself
            bbox = img.getchannel("A").point(lambda a: 255 if a > 16 else 0).getbbox()
            img = img.crop(bbox) if bbox else img
            self._cutouts[art.item_id] = np.asarray(img).astype(np.float32) / 255.0
        return self._cutouts[art.item_id]

    def _card(self, art: FocusArt) -> F32:
        if art.item_id not in self._cards:
            self._cards[art.item_id] = _info_card(art, self._look, self._fonts)
        return self._cards[art.item_id]

    # --- face cam and chips -----------------------------------------------------------
    def _cam(self, frame: F32, cam: F32, rect: Rect) -> None:
        look = self._look
        x, y, w, h = (round(v) for v in rect)
        mask = self._round_mask(w, h, int(look.radius))
        self._lit_window(frame, mask, x, y, look.glow_strength)
        ch, cw = cam.shape[:2]
        scale = max(w / cw, h / ch)
        rw, rh = max(round(cw * scale), w), max(round(ch * scale), h)
        resized = cv2.resize(
            cam, (rw, rh), interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC
        )
        ox, oy = (rw - w) // 2, (rh - h) // 2
        picture = np.ascontiguousarray(resized[oy : oy + h, ox : ox + w])
        rim = np.ascontiguousarray((mask - _erode(mask, int(look.rim))).clip(0.0, 1.0))
        colour = np.ascontiguousarray(np.broadcast_to(self._colour, picture.shape), np.float32)
        picture = _mix(picture, colour, rim)
        _blend_into(frame, picture, mask, x, y)

    def _chip(self, frame: F32, state: FrameState) -> None:
        """The retailer's logo top left and, beside it, which brochure and page is shown."""
        look = self._look
        x, y = look.brand[0], look.brand[1]
        size = int(look.brand[2])
        if self._logo is not None:
            logo = self._logo
            _paste(frame, logo, (x, y, logo.shape[1], logo.shape[0]), 1.0, exact=True)
            x += logo.shape[1] + 18
        src = self._sheets.get(state.shot.sheet.key)
        if src is None or not src.chip:
            return
        if src.key not in self._chips:
            self._chips[src.key] = _text_chip(src.chip, look, self._fonts[0], 30)
        chip = self._chips[src.key]
        top = y + (size - chip.shape[0]) / 2
        _paste(frame, chip, (x, top, chip.shape[1], chip.shape[0]), 1.0, exact=True)


# --------------------------------------------------------------------------- #
# Drawing helpers
# --------------------------------------------------------------------------- #
def _rect_alpha(size: tuple[int, int], x: float, y: float, w: float, h: float) -> F32:
    """An anti-aliased rectangle mask (edges at sub-pixel positions)."""
    sw, sh = size
    xs = np.arange(sw, dtype=np.float32) + 0.5
    ys = np.arange(sh, dtype=np.float32) + 0.5
    ax = np.clip(np.minimum(xs - x, x + w - xs) + 0.5, 0.0, 1.0)
    ay = np.clip(np.minimum(ys - y, y + h - ys) + 0.5, 0.0, 1.0)
    out: F32 = (ay[:, None] * ax[None, :]).astype(np.float32)
    return out


def _half(a: F32) -> F32:
    out: F32 = cv2.resize(
        a, (max(a.shape[1] // 2, 1), max(a.shape[0] // 2, 1)), interpolation=cv2.INTER_AREA
    )
    return out


def _max_into(dst: F32, src: F32, x: int, y: int) -> None:
    h, w = src.shape[:2]
    x0, y0 = max(x, 0), max(y, 0)
    x1, y1 = min(x + w, dst.shape[1]), min(y + h, dst.shape[0])
    if x1 > x0 and y1 > y0:
        part = dst[y0:y1, x0:x1]
        np.maximum(part, src[y0 - y : y1 - y, x0 - x : x1 - x], out=part)


def _mix(a: F32, b: F32, w: F32) -> F32:
    """``a`` where ``w`` = 0, ``b`` where ``w`` = 1 (per pixel)."""
    w = np.ascontiguousarray(w, np.float32)
    out: F32 = cv2.blendLinear(b, a, w, np.float32(1.0) - w)
    return out


def _blend_into(frame: F32, rgb: F32, alpha: F32, x: int, y: int) -> None:
    """``rgb`` over the frame at (x, y) with per-pixel ``alpha``, clipped to the frame."""
    h, w = alpha.shape
    x0, y0 = max(x, 0), max(y, 0)
    x1, y1 = min(x + w, frame.shape[1]), min(y + h, frame.shape[0])
    if x1 <= x0 or y1 <= y0:
        return
    a = np.ascontiguousarray(alpha[y0 - y : y1 - y, x0 - x : x1 - x])
    src = np.ascontiguousarray(rgb[y0 - y : y1 - y, x0 - x : x1 - x], np.float32)
    region = np.ascontiguousarray(frame[y0:y1, x0:x1])
    frame[y0:y1, x0:x1] = _mix(region, src, a)


def _erode(mask: F32, px: int) -> F32:
    if px <= 0:
        return mask
    k = np.ones((2 * px + 1, 2 * px + 1), np.uint8)
    return cv2.erode(mask, k)


def _paste(frame: F32, rgba: F32, rect: Rect, opacity: float, *, exact: bool = False) -> None:
    """Composite an RGBA float image into ``rect`` (resized unless ``exact``)."""
    x, y, w, h = rect
    iw, ih = max(round(w), 1), max(round(h), 1)
    img = (
        rgba
        if exact
        else cv2.resize(
            rgba, (iw, ih), interpolation=cv2.INTER_AREA if iw < rgba.shape[1] else cv2.INTER_CUBIC
        )
    )
    alpha = img[..., 3] * np.float32(opacity)
    _blend_into(frame, img[..., :3], alpha, round(x), round(y))


def _load_rgba(path: str, max_w: int, max_h: int) -> F32:
    img = Image.open(path).convert("RGBA")
    img.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
    return np.asarray(img).astype(np.float32) / 255.0


def _font(path: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


def _text_chip(text: str, look: Look, font_path: str, size: int) -> F32:
    font = _font(font_path, size)
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    left, top, right, bottom = probe.textbbox((0, 0), text, font=font)
    pad_x, pad_y = 22, 12
    w, h = int(right - left) + 2 * pad_x, int(bottom - top) + 2 * pad_y
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(
        (0, 0, w - 1, h - 1),
        radius=h // 2,
        fill=(*look.panel_rgb, 215),
        outline=(*look.glow_rgb, 200),
        width=2,
    )
    d.text((pad_x - left, pad_y - top), text, font=font, fill=(*look.ink_rgb, 255))
    return np.asarray(img).astype(np.float32) / 255.0


def _info_card(art: FocusArt, look: Look, fonts: tuple[str, str]) -> F32:
    """Name, price (the brochure's own figure), details and source on one panel."""
    _, _, w, _ = look.card
    w = int(w)
    bold, regular = fonts
    small = _font(regular, 26)
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    # the name at the largest size that fits two lines (a long compound word shrinks)
    name_size = 40
    name_font = _font(bold, name_size)
    while name_size > 22 and (
        len(_wrap(art.name, name_font, w - 48, probe)) > 2
        or any(
            probe.textlength(x, font=name_font) > w - 48
            for x in _wrap(art.name, name_font, w - 48, probe)
        )
    ):
        name_size -= 2
        name_font = _font(bold, name_size)
    src_size = 21
    src_font = _font(regular, src_size)
    source_lines = [x.strip() for x in art.source.split("·") if x.strip()][:2]
    while src_size > 14 and any(probe.textlength(x, font=src_font) > w - 48 for x in source_lines):
        src_size -= 1
        src_font = _font(regular, src_size)
    size = 96
    price_font = _font(bold, size)
    while size > 40 and probe.textlength(art.price, font=price_font) > w - 88:
        size -= 4
        price_font = _font(bold, size)
    name_lines = _wrap(art.name, name_font, w - 48, probe)[:2]
    line_h = int(name_size * 1.25)
    detail_lines = [d for d in art.details if d][:3]
    src_h = int(src_size * 1.35)
    printed = _printed_price(art, w - 40)
    price_h = (printed.height + 14) if printed is not None else (118 if art.price else 0)
    h = 36 + len(name_lines) * line_h + 20 + price_h + len(detail_lines) * 36
    h += 24 + len(source_lines) * src_h
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(
        (0, 0, w - 1, h - 1),
        radius=int(look.radius),
        fill=(*look.panel_rgb, 232),
        outline=(*look.glow_rgb, 170),
        width=2,
    )
    y = 30
    for line in name_lines:
        d.text((24, y), line, font=name_font, fill=(*look.ink_rgb, 255))
        y += line_h
    y += 14
    if printed is not None:
        # the retailer's own price design, cut from its brochure
        img.alpha_composite(printed, (20, y))
        y += printed.height + 14
    elif art.price:
        # no printed plate to copy: plain figures in the house glow colour, no tag colour that
        # could be mistaken for a competing retailer's price flag
        d.text((24, y + 2), art.price, font=price_font, fill=(*look.glow_rgb, 255))
        y += 122
    for line in detail_lines:
        d.text((24, y), line, font=small, fill=(220, 222, 228, 255))
        y += 36
    y = h - 18 - len(source_lines) * src_h
    for line in source_lines:
        d.text((24, y), line, font=src_font, fill=(170, 174, 184, 255))
        y += src_h
    return np.asarray(img).astype(np.float32) / 255.0


def _printed_price(art: FocusArt, max_w: int) -> Image.Image | None:
    """The brochure's own price picture, scaled to the card (at most 120 px tall)."""
    if not art.price_art:
        return None
    try:
        img = Image.open(art.price_art).convert("RGBA")
    except OSError:
        return None
    scale = min(max_w / img.width, 120 / img.height)
    return img.resize(
        (max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.Resampling.LANCZOS
    )


def _wrap(
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    width: int,
    d: ImageDraw.ImageDraw,
) -> list[str]:
    words, lines, line = text.split(), [], ""
    for word in words:
        trial = f"{line} {word}".strip()
        if d.textlength(trial, font=font) <= width or not line:
            line = trial
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


class FfmpegStageRenderer:
    """The ``StageRenderer`` port: paints in worker processes, encodes with FFmpeg."""

    def render(
        self,
        *,
        plan: StagePlan,
        look: Look,
        fps: tuple[int, int],
        frames: int,
        cams: Sequence[tuple[float, float, Path, float, tuple[int, int, int, int]]],
        sheets: Sequence[tuple[str, Path, tuple[int, ...], str]],
        focus_art: Sequence[tuple[str, Path, str, str, tuple[str, ...], str, int, Box]],
        price_art: Mapping[str, Path] | None = None,
        cam_gains: Sequence[tuple[float, float, float]] | None = None,
        plate: Path | None,
        fonts: tuple[Path | None, Path | None],
        logo: Path | None,
        out: Path,
        workers: int,
    ) -> Path:
        tmp = out.with_name(out.stem + ".rendering.mp4")
        job = RenderJob(
            plan=plan,
            look=look,
            fps_num=fps[0],
            fps_den=fps[1],
            first_frame=0,
            frames=frames,
            cams=tuple(
                CamSource(a, b, str(p), s, c, (cam_gains[k] if cam_gains else (1.0, 1.0, 1.0)))
                for k, (a, b, p, s, c) in enumerate(cams)
            ),
            sheets=tuple(SheetSource(k, str(p), pages, chip) for k, p, pages, chip in sheets),
            focus_art=tuple(
                FocusArt(i, str(c), n, pr, d, src, pg, box, str((price_art or {}).get(i, "")))
                for i, c, n, pr, d, src, pg, box in focus_art
            ),
            plate=str(plate or ""),
            font_bold=str(fonts[0] or ""),
            font_regular=str(fonts[1] or ""),
            logo=str(logo or ""),
            out=str(tmp),
        )
        render(job, workers)
        tmp.replace(out)
        return out
