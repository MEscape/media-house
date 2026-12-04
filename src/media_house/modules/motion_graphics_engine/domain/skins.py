"""Craft skins: hand-authored scene code for graphics the planner already decided.

The planner and layout engine keep deciding WHAT is shown, WHERE (zone, safe areas, subject
avoidance) and WHEN (timing, events the sound design locks to).  A skin only replaces HOW the
frames are drawn: layered, choreographed scene code (anticipation, overshoot, alive holds,
varied exits, texture) instead of a flat panel with a pop-in.  Pure: no I/O, no Qt.

``plan_skin`` turns one built graphic into ``SkinPlan(skin, params)``; ``params`` is plain JSON
(the moment's parameter schema), the same input always gives the same params.
"""

import hashlib
import json
from dataclasses import dataclass
from fractions import Fraction

from media_house.core.domain import Rational
from media_house.modules.motion_graphics_engine.domain.model import (
    CompiledAnimation,
    Composition,
    FrameSpan,
    GraphicRequest,
    StyleFacts,
)
from media_house.modules.motion_graphics_engine.domain.profile import JsonValue
from media_house.modules.motion_graphics_engine.domain.scene_parts import (
    SCENE_PARTS,
    scene_spec,
    skin_of,
)
from media_house.modules.motion_graphics_engine.domain.values import (
    ChartKind,
    EventKind,
    GraphicKind,
)

#: Bump when a skin's scene code or params change: it is part of the render identity.
SKINS_VERSION = 30  # 30: class_mosaic replaces the class ladder and tag; 28: class card ticker + sparks; 27: class visual with colour badge, year bar, rolling counters, recap grid; 26: own SVG pictures removed again; 25: rules_board; 24: category_ladder; 23: illustration_pop + illustration_scene (own vector pictures, illus_kit.js), credit chip centred; 22: part_recap keeps grid and sparks around the window; 21: window_card (a recording small on the black grid); 20: part_recap sparks + true timecodes; 19: part_recap (the previous part recap, one fixed graphic); 18: part_rewind timecode runs back from the previous part's length (span); 17: cinema_bars + part_rewind (long-form creator parts); 14: parts stay off the face and the caption band (banner 4-20 %, slam top, minis low); 13: brochure zoom follows the marked block; 12: Shorts parts family + starburst price on the hero card; 11: a Short hero card: wide product box; 10: a Short's hero card carries rank and price and leaves the caption band free; 9: larger full-screen parts; 8: a Short part is a full-screen card on the dark grid; 7: lower stage; 6: VFX overlays draw on a tall canvas in portrait; 5: a portrait scene part draws in the planner's centred zone; 4: a portrait frame has no side, parts sit in the middle; money rain fills the height; 3  # 3: channel ground with ember glow, light search window on it, coupon, delivery

_DEFAULT_COLOURS = {
    "red": "#C4131A",
    "yellow": "#F4DE19",
    "black": "#0B0B0D",
    "white": "#FFFFFF",
    "fire": "#FF7A1A",
    "charcoal": "#1B1B20",
}
#: palette name in the style -> colour role of the skin code
_COLOUR_NAMES = {
    "red": "brand_red",
    "yellow": "accent_yellow",
    "black": "black",
    "white": "white",
    "fire": "fire_hot",
    "charcoal": "charcoal",
}
#: (family prefix, weight) of the faces a skin draws with, by role
_FACES = {
    "display": ("bangers", 400),
    "heavy": ("anton", 400),
    "body": ("poppins", 800),
    "text": ("poppins", 700),
    "regular": ("poppins", 400),
}


@dataclass(frozen=True, slots=True, kw_only=True)
class SkinPlan:
    skin: str
    params: dict[str, JsonValue]

    def digest(self) -> str:
        blob = json.dumps(
            {"v": SKINS_VERSION, "skin": self.skin, "params": self.params},
            sort_keys=True,
            separators=(",", ":"),
        )
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()


#: Skins that draw the same kinds in the clean information style (feel ``clean``).
_CLEAN = {"counter": "clean_stat", "rank_slam": "clean_rank", "sticker": "clean_panel"}


def skin_name(request: GraphicRequest, feel: str = "comic") -> str | None:
    """Which skin draws this request, or ``None`` (the flat template stays).

    ``feel`` ``clean`` swaps a comic skin for its clean twin where one exists (information
    graphics); brand moments and kinds without a twin keep their skin.
    """
    name = _skin_for(request)
    if name is not None and feel == "clean":
        return _CLEAN.get(name, name)
    return name


def _skin_for(request: GraphicRequest) -> str | None:
    kind, c = request.kind, request.content
    if kind is GraphicKind.SCENE:
        return skin_of(c.headline) if c.headline in SCENE_PARTS else None
    if kind is GraphicKind.RANK_CARD:
        return "product_showcase" if c.variant == "intro" else "rank_slam"
    if kind is GraphicKind.SPEC_CARD:
        return "product_showcase" if c.variant == "showcase" else "spec_instruments"
    if kind is GraphicKind.PRICE_TAG:
        return "price_swing"
    if kind is GraphicKind.STRIKE_VALUE:
        return "strike_stamp"
    if kind in (
        GraphicKind.CALLOUT,
        GraphicKind.LOWER_THIRD,
        GraphicKind.TEXT_PANEL,
        GraphicKind.HIGHLIGHT_PANEL,
        GraphicKind.DEADLINE_CHIP,
    ):
        return "sticker"
    if kind is GraphicKind.CHART and c.chart is ChartKind.COUNTER:
        return "counter"
    if kind is GraphicKind.TIMELINE:
        return "timeline_ribbon"
    if kind is GraphicKind.COMPARISON_MATRIX:
        return "matrix_board"
    if kind is GraphicKind.URL_CARD:
        return "url_card"
    if kind is GraphicKind.PRODUCT_STICKER and c.variant != "gallery":
        return "product_sticker"
    if kind is GraphicKind.SILHOUETTE_TEASER:
        return "silhouette_teaser"
    return None


#: A small graphic's zone is sized for a flat tag; a skin with layers and motion needs room to read.
#: In a landscape talking picture the speaker holds the middle, so a small zone grows into the
#: free band on ITS side (outer edge fixed), never across the middle.
_GROW = 1.8
_BAND = 0.37
_MARGIN = 0.03


def room_for_skin(composition: Composition) -> dict[str, JsonValue]:
    """The zone a skin draws in: the planner's rectangle, grown into its side band when it is a
    small landscape zone (full-frame cards, portrait and wide zones keep the planner's own)."""
    r, w, h = composition.rect, composition.width, composition.height
    if composition.kind is GraphicKind.SCENE and not composition.full_frame:
        if composition.zone == "lower_third_band":  # a wide strip low in the picture
            return {
                "left": round(0.06 * w), "top": round(0.68 * h),
                "width": round(0.88 * w), "height": round(0.22 * h),
            }  # fmt: skip
        if w > h:  # landscape: the free band beside the speaker (a portrait frame has none: the
            # planner's own zone, the centred stage, is the room)
            width, height = round(0.33 * w), round(0.66 * h)
            left_side = r.left + r.width / 2 < w / 2
            left = round(0.035 * w) if left_side else round(w - 0.035 * w - width)
            return {"left": left, "top": round(0.17 * h), "width": width, "height": height}
    if composition.kind is GraphicKind.COMPARISON_MATRIX:  # the five products side by side: big
        return {
            "left": round(0.07 * w), "top": round(0.12 * h),
            "width": round(0.86 * w), "height": round(0.76 * h),
        }  # fmt: skip
    plain: dict[str, JsonValue] = {
        "left": r.left, "top": r.top, "width": r.width, "height": r.height,
    }  # fmt: skip
    if composition.full_frame or h >= w or r.width > 0.35 * w:
        return plain
    width = round(min(max(r.width * _GROW, 0.28 * w), _BAND * w - _MARGIN * w))
    height = round(min(max(r.height * _GROW, 0.34 * h), 0.6 * h))
    left_side = r.left + r.width / 2 < w / 2
    left = round(_MARGIN * w) if left_side else round(w - _MARGIN * w - width)
    top = round(min(max(r.top + r.height / 2 - height / 2, 0.04 * h), 0.96 * h - height))
    return {"left": left, "top": top, "width": width, "height": height}


def _seconds(r: Rational | Fraction) -> float:
    return float(Fraction(r.numerator, r.denominator))


def _colours(facts: StyleFacts) -> dict[str, JsonValue]:
    out: dict[str, JsonValue] = {}
    for role, name in _COLOUR_NAMES.items():
        try:
            out[role] = facts.hex(name)
        except KeyError:
            out[role] = _DEFAULT_COLOURS[role]
    return out


def face_roles(facts: StyleFacts) -> dict[str, str]:
    """Role -> key of a face the style ships (first face when the family is not there)."""
    keys = [f.key for f in facts.faces]
    found: dict[str, str] = {}
    for role, (prefix, weight) in _FACES.items():
        exact = [f.key for f in facts.faces if f.key.startswith(prefix) and f.weight == weight]
        loose = [k for k in keys if k.startswith(prefix)]
        found[role] = (exact or loose or keys or ["unknown"])[0]
    return found


def _impact(animation: CompiledAnimation, duration: float) -> float:
    peaks = [e for e in animation.events if e.kind is EventKind.ENTER_PEAK]
    at = min((_seconds(e.local_at) for e in peaks), default=0.28)
    return round(min(max(at, 0.12), max(duration * 0.5, 0.12)), 3)


def _seed(request_id: str) -> int:
    return int(hashlib.sha256(request_id.encode("utf-8")).hexdigest()[:8], 16)


def _local_beats(spec: dict[str, JsonValue], impact: float) -> dict[str, JsonValue]:
    """Beats the planner gives relative to the fully-in moment (``beats_at``, the spoken words)
    -> the part's local seconds (``beats``); the same for matrix winners (``winner_beats``)."""
    out = dict(spec)
    rel = spec.get("beats_at")
    if isinstance(rel, list):
        out["beats"] = [round(impact + float(b), 3) for b in rel if isinstance(b, (int, float))]
    wins = spec.get("winner_beats")
    if isinstance(wins, list):
        moved: list[JsonValue] = []
        for w in wins:
            at = w.get("at") if isinstance(w, dict) else None
            if isinstance(w, dict) and isinstance(at, (int, float)):
                moved.append({**w, "at": round(impact + float(at), 3)})
        out["winner_beats"] = moved
    return out


def plan_skin(
    request: GraphicRequest,
    composition: Composition,
    animation: CompiledAnimation,
    frames: FrameSpan,
    facts: StyleFacts,
    *,
    rank_label: str = "Platz",
    feel: str = "comic",
) -> SkinPlan | None:
    """The skin and its parameters for one built graphic (``None`` = no skin for this kind)."""
    name = skin_name(request, feel)
    if name is None:
        return None
    c = request.content
    duration = round(_seconds(frames.duration), 4)
    params: dict[str, JsonValue] = {
        "w": composition.width,
        "h": composition.height,
        "zone": room_for_skin(composition),
        "full": composition.full_frame or name == "matrix_board",
        "portrait": composition.height > composition.width,
        "duration": duration,
        "impact": _impact(animation, duration),
        "seed": _seed(request.request_id),
        "colors": _colours(facts),
        "fonts": dict(face_roles(facts)),
        "content": {
            "headline": c.headline,
            "body": list(c.body),
            "highlight": list(c.highlight),
            "eyebrow": c.eyebrow,
            "variant": c.variant,
            "rank": c.rank,
            "price": c.price_text,
            "specs": [[s.label, s.value] for s in c.specs],
            "data": [[d.label, d.value.numerator / d.value.denominator, d.unit] for d in c.data],
            "rows": [list(r) for r in c.rows],
            "rank_label": rank_label.upper(),
            "scene": _local_beats(scene_spec(c.scene), _impact(animation, duration))
            if request.kind is GraphicKind.SCENE
            else {},
        },
    }
    if request.kind is GraphicKind.SCENE:
        params["side"] = (
            "left"
            if composition.rect.left + composition.rect.width / 2 < composition.width / 2
            else "right"
        )
    return SkinPlan(skin=name, params=params)
