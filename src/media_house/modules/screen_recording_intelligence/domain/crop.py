"""Content region and crop: crop to what the page shows, not to recorder, taskbar or tabs."""

from collections.abc import Sequence
from statistics import median

from media_house.modules.screen_recording_intelligence.domain.model import (
    CropPlan,
    CropSegment,
    FrameSample,
    Measurements,
    Rect,
)

_SAME = 0.92
_MIN_SEGMENT_S = 1.0
_SOFT_WARN = 1.15


def _median_rect(rects: Sequence[Rect]) -> Rect:
    return Rect(
        median(r.x0 for r in rects),
        median(r.y0 for r in rects),
        median(r.x1 for r in rects),
        median(r.y1 for r in rects),
    )


def content_segments(samples: Sequence[FrameSample], sample_rate: float) -> list[CropSegment]:
    """Runs of samples whose content rectangle stays (nearly) the same."""
    segs: list[tuple[float, float, list[Rect]]] = []
    for s in samples:
        if s.content is None:
            continue
        if segs and segs[-1][2][-1].iou(s.content) >= _SAME:
            t0, _t1, rects = segs[-1]
            rects.append(s.content)
            segs[-1] = (t0, s.t + 1.0 / sample_rate, rects)
        else:
            segs.append((s.t, s.t + 1.0 / sample_rate, [s.content]))
    out = [(a, b, _median_rect(r), len(r)) for a, b, r in segs]
    total = sum(n for *_x, n in out) or 1
    # drop blips shorter than the minimum, merging them into the previous segment
    merged: list[CropSegment] = []
    for a, b, rect, n in out:
        if b - a < _MIN_SEGMENT_S and merged:
            last = merged[-1]
            merged[-1] = CropSegment(last.t0, b, last.rect, last.confidence)
            continue
        merged.append(CropSegment(a, b, rect, round(n / total, 3)))
    return merged


def plan_crop(m: Measurements, *, out_width: int, zoom: float = 1.0) -> tuple[CropPlan, float]:
    """The crop segments, and the recording time at which the main page layout first shows."""
    segs = content_segments(m.samples, m.sample_rate)
    if not segs:
        full = Rect(0.0, 0.0, 1.0, 1.0)
        return (
            CropPlan(
                (CropSegment(0.0, m.duration, full, 0.0),),
                softness=1.0,
                warnings=("no content region found: the whole frame is used",),
            ),
            0.0,
        )
    main = max(segs, key=lambda s: s.t1 - s.t0)
    start = next((s.t0 for s in segs if s.rect.iou(main.rect) >= _SAME), main.t0)
    warnings: list[str] = []
    if start > 0.5:
        warnings.append(f"the first {start:.1f} s do not show the page (recorder or desktop)")
    src_px = main.rect.w * m.width
    soft = (out_width / zoom) / src_px if src_px > 0 else 1.0
    if soft > _SOFT_WARN:
        warnings.append(f"planned zoom needs {soft:.2f}x upscaling of the crop: soft picture")
    return CropPlan(tuple(segs), softness=round(soft, 3), warnings=tuple(warnings)), start
