"""Picture treatments that follow the graphics: focus blur and full-frame backgrounds.

* Focus blur: while a graphic that wants the viewer's attention (a chart, a list, a comparison, a
  timeline, a product sticker held large in the middle) is on screen over the talking picture,
  the main picture blurs: in fast and eased when
  the graphic arrives, out fast when it leaves. Small graphics (stickers, price tags, labels,
  captions, a counting figure in a side callout zone) never blur the picture, and a full-frame
  card hides it anyway.
* Background footage: a full-frame card plays over a muted clip of the given footage (a looping
  plate such as fireworks), each card from a different point of it, so repeats never look alike.
"""

from collections.abc import Sequence
from dataclasses import replace
from fractions import Fraction

from media_house.core.domain import Rational
from media_house.modules.edit_plan_compiler.domain.facts import AssetFacts
from media_house.modules.edit_plan_compiler.domain.model import BlurKey, OverlayItem, VideoItem
from media_house.modules.edit_plan_compiler.domain.punch import crop_in
from media_house.modules.edit_plan_compiler.domain.timing import fr
from media_house.modules.edit_plan_compiler.domain.values import (
    FULL_FRAME_ZONE,
    OVERLAY_ZONE,
    ItemOrigin,
)

#: Graphic kinds that take the stage: the picture behind them blurs.
FOCUS_KINDS = frozenset(
    {
        "comparison",
        "comparison_matrix",
        "feature_list",
        "step_list",
        "timeline",
        "chart",
        "spec_card",
    }
)
_RAMP_IN = Fraction(1, 4)
_RAMP_OUT = Fraction(1, 5)
#: Focus graphics closer than this stay one blurred span (no flicker between them).
_BRIDGE = Fraction(1, 2)
#: Successive full-frame cards start this far apart in the background footage.
_BACKGROUND_STEP = Fraction(37)
#: How far a plate is cropped in (about its top-centre): the bottom 14 % of a stock clip, where
#: its uploader's watermark sits, is out of the picture.
_PLATE_ZOOM = 1.16


def focus_blur(
    video: Sequence[VideoItem],
    overlays: Sequence[OverlayItem],
    size: float,
    fps: Fraction,
    card_blur: float = 0.0,
) -> tuple[VideoItem, ...]:
    """Blur keys on every main-picture clip a focus graphic is shown over (``size`` 0 = off).

    ``card_blur`` > 0 also blurs the picture while a screen recording floats over it as a card:
    the card then stands on a soft ambient fill, not on a sharp head peeking around it."""
    cards = _card_spans(video) if card_blur > 0 else []
    if size <= 0 and not cards:
        return tuple(video)
    spans = _merge(_spans(overlays) if size > 0 else [], cards)
    size = max(size, card_blur if cards else 0.0)
    if not spans:
        return tuple(video)
    out: list[VideoItem] = []
    for v in video:
        keys = _keys(v, spans, size, fps) if v.layer == 0 and fr(v.speed) == 1 else ()
        out.append(v if not keys else _with_blur(v, keys))
    return tuple(out)


def _spans(overlays: Sequence[OverlayItem]) -> list[tuple[Fraction, Fraction]]:
    found = sorted(
        (fr(o.timeline_start), fr(o.timeline_end))
        for o in overlays
        if o.origin is ItemOrigin.GRAPHICS
        and (o.kind in FOCUS_KINDS or (o.kind == "product_sticker" and o.zone == "card_safe"))
        and o.zone not in (FULL_FRAME_ZONE, OVERLAY_ZONE)
        and not o.zone.startswith("callout")  # a figure beside the speaker: the speaker stays sharp
    )
    return _merge(found, [])


def _card_spans(video: Sequence[VideoItem]) -> list[tuple[Fraction, Fraction]]:
    """Where a screen recording floats over the main picture as a card."""
    return [
        (fr(v.timeline_start), fr(v.timeline_end))
        for v in video
        if v.layer >= 1 and any(r.strategy in ("screen_card", "screen_page") for r in v.reframe)
    ]


def _merge(
    first: Sequence[tuple[Fraction, Fraction]], second: Sequence[tuple[Fraction, Fraction]]
) -> list[tuple[Fraction, Fraction]]:
    merged: list[tuple[Fraction, Fraction]] = []
    for a, b in sorted([*first, *second]):
        if merged and a <= merged[-1][1] + _BRIDGE:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    return merged


def _keys(
    v: VideoItem, spans: Sequence[tuple[Fraction, Fraction]], size: float, fps: Fraction
) -> list[tuple[Fraction, float, str]]:
    """(seconds into the clip, blur size, curve into the key), strictly increasing."""
    start, last = fr(v.timeline_start), fr(v.timeline_start) + Fraction(max(v.frames - 1, 0)) / fps
    keys: list[tuple[Fraction, float, str]] = []

    def add(at: Fraction, value: float, curve: str) -> None:
        at = min(max(at, start), last) - start
        if keys and at <= keys[-1][0]:
            return
        keys.append((at, value, curve))

    for a, b in spans:
        if b <= start or a >= last:
            continue
        if a > start:
            add(a, 0.0, "hold")
            add(a + _RAMP_IN, size, "ease_out")
        else:
            add(start, size, "hold")
        if b < last:
            add(max(b - _RAMP_OUT, a + _RAMP_IN), size, "linear")
            add(b, 0.0, "ease_in")
        else:
            add(last, size, "linear")
    return keys


def _with_blur(v: VideoItem, keys: Sequence[tuple[Fraction, float, str]]) -> VideoItem:
    source_start = fr(v.source_start)
    return replace(
        v,
        blur=tuple(
            BlurKey(source_time=_rational(source_start + at), size=value, interpolation=curve)
            for at, value, curve in keys
        ),
    )


def backgrounds(
    overlays: Sequence[OverlayItem], footage: AssetFacts | None
) -> tuple[VideoItem, ...]:
    """A muted cover clip of ``footage`` under every full-frame graphic. Stock plates carry their
    uploader's watermark along the bottom edge, so each shows the top part of the picture only."""
    if footage is None or footage.duration is None:
        return ()
    length = fr(footage.duration)
    out: list[VideoItem] = []
    cards = sorted(
        (o for o in overlays if o.zone == FULL_FRAME_ZONE),
        key=lambda o: (fr(o.timeline_start), o.item_id),
    )
    for index, o in enumerate(cards):
        seconds = fr(o.timeline_end) - fr(o.timeline_start)
        room = length - seconds
        if room < 0:
            continue
        offset = (_BACKGROUND_STEP * index) % room if room > 0 else Fraction(0)
        plate = VideoItem(
            item_id=f"v:background:{o.source_ref}",
            unit_id=o.unit_id,
            clip_id=f"background:{o.source_ref}",
            track_id="",
            origin=ItemOrigin.EDIT,
            asset_id=footage.asset_id,
            original_asset_id=footage.asset_id,
            source_start=_rational(offset),
            source_end=_rational(offset + seconds),
            source_start_frame=None,
            timeline_start=o.timeline_start,
            timeline_end=o.timeline_end,
            start_frame=o.start_frame,
            end_frame=o.end_frame,
            speed=Rational(1, 1),
            layer=1,
            section_id=o.section_id,
            beat_id=None,
            source_frame_rate=footage.frame_rate,
            source_variable_rate=footage.frame_rate_variable,
        )
        out.append(crop_in(plate, _PLATE_ZOOM, (0.5, 0.0), "plate"))
    return tuple(out)


def stage_plate(
    footage: AssetFacts | None, spans: Sequence[tuple[float, float]], fps: Fraction
) -> tuple[VideoItem, ...]:
    """A rendered stage (a brochure show) that covers the main picture where it runs: one cover
    clip per span, the plate's own time equal to the timeline's, frame-aligned."""
    if footage is None or footage.duration is None:
        return ()
    length = fr(footage.duration)
    out: list[VideoItem] = []
    for k, (a, b) in enumerate(spans):
        first = round(Fraction(str(a)) * fps)
        last = min(round(Fraction(str(b)) * fps), int(length * fps))
        if last <= first:
            continue
        start, end = Fraction(first) / fps, Fraction(last) / fps
        out.append(
            VideoItem(
                item_id=f"v:stage:{k}",
                unit_id="unit:stage",
                clip_id=f"stage:{k}",
                track_id="",
                origin=ItemOrigin.EDIT,
                asset_id=footage.asset_id,
                # the stage is rendered from the anchor recording: it traces to it
                original_asset_id=footage.original_asset_id or footage.asset_id,
                source_start=_rational(start),
                source_end=_rational(end),
                source_start_frame=first,
                timeline_start=_rational(start),
                timeline_end=_rational(end),
                start_frame=first,
                end_frame=last,
                speed=Rational(1, 1),
                layer=1,
                section_id=None,
                beat_id=None,
                source_frame_rate=footage.frame_rate,
                source_variable_rate=footage.frame_rate_variable,
            )
        )
    return tuple(out)


def _rational(value: Fraction) -> Rational:
    return Rational(value.numerator, value.denominator)
