"""Scene parts: the data-driven pieces a planner glues together (kind ``SCENE``).

A scene part is a named piece of scene code (``skins/sc_<name>.js``) plus a JSON spec built from
data: the number ledger, the spoken words, the supplied pictures. The planner decides WHICH part,
WITH WHAT data and WHEN; the part decides how it is drawn. Nothing about the content is fixed in
the part: item counts, labels, values and the moments things happen (``beats``) all come from the
spec. Pure: no I/O.

Each part has a stage:

* ``side``: beside the speaker, in the free band on the side the layout picks;
* ``band``: a wide strip in the lower part of the picture (address bar, key line, toast);
* ``full``: a designed full-screen scene (search interface, data world, timeline).
"""

import json

from media_house.modules.motion_graphics_engine.domain.profile import JsonValue
from media_house.modules.motion_graphics_engine.domain.scene_part_model import (
    ScenePart,
    Stage,
    part,
)
from media_house.modules.motion_graphics_engine.domain.scene_parts_catalog import CATALOG_PARTS
from media_house.modules.motion_graphics_engine.domain.scene_parts_catalog.shorts import SHORTS_LOOK

_p = part

S, B, F = Stage.SIDE, Stage.BAND, Stage.FULL

#: Every scene part the engine can draw. ``beats`` (optional in every spec) are local seconds
#: of the moments the speech reaches the part's items, so the part acts on the words.
SCENE_PARTS: dict[str, ScenePart] = {
    p.name: p
    for p in (
        _p("stat", S, ("label", "value"), "one measure that counts up; optional compare rows"),
        _p("cart", S, ("to",), "running basket total with an added item toast"),
        _p("price_ladder", S, ("rungs",), "products by price, the current rung lit"),
        _p("bars", S, ("bars",), "horizontal bars of one measure; ghost bar for a delta"),
        _p("spec_card", S, ("title", "rows"), "product facts; empty rows collapse"),
        _p("rank", S, ("index", "total", "name"), "chapter card 'Batterie n/N' with step strip"),
        _p("source_tag", B, ("text",), "source or estimate footnote chip"),
        _p("date_chip", S, ("date",), "dated chip (deadline, start)"),
        _p("stamp", S, ("text",), "a rule stated once, stamped"),
        _p("equation", S, ("terms", "result"), "walk-through of a computation"),
        _p("stopwatch", S, ("seconds",), "a duration that runs up"),
        _p("barcode", S, ("rate", "seconds"), "shots as ticks at their real rate"),
        _p("spectrum", S, ("left", "right", "items"), "two poles, items placed between"),
        _p("redaction", S, ("hint",), "a redacted teaser for a later reveal"),
        _p("clock", S, ("time",), "the alarm-clock motif, optionally struck through"),
        _p("keyword", B, ("text",), "a key line set in type"),
        _p("url_bar", B, ("url",), "an address bar that types the address"),
        _p("coupon", B, ("code",), "a discount code typed into a ticket, optional value badge"),
        _p("toast", S, ("text",), "a UI toast (added, saved)"),
        _p("packshot", S, ("name",), "a supplied product picture, cleanly cut out", (1, 1)),
        _p("silhouette", S, ("label",), "the next product as a dark silhouette", (1, 1)),
        _p("search", F, ("query",), "generic search interface that types the query"),
        _p("two_lane", F, ("lanes",), "two timelines, before and now"),
        _p("matrix", F, ("columns", "rows"), "products x measures, winners marked"),
        _p("scatter", F, ("x", "y", "points"), "2x2 map of two measures per item"),
        _p("waterfall", F, ("steps",), "parts that add up to a total"),
        _p("leaderboard", F, ("categories",), "winner per category"),
        _p("lineup", F, ("products",), "all products side by side", (1, 8)),
        _p("title", F, ("title",), "a full-screen title"),
    )
}
# The catalog parts (``scene_parts_catalog/``): one module per family, same design system.
SCENE_PARTS.update({p.name: p for p in CATALOG_PARTS if p.name not in SCENE_PARTS})

__all__ = [
    "SCENE_PARTS",
    "SHORTS_LOOK",
    "ScenePart",
    "Stage",
    "scene_problems",
    "scene_spec",
    "skin_of",
]


def skin_of(component: str) -> str:
    return f"sc_{component}"


def scene_problems(component: str, spec_text: str, images: int) -> list[str]:
    """Every reason a scene order cannot be drawn (empty = valid)."""
    part = SCENE_PARTS.get(component)
    if part is None:
        return [f"scene part {component!r} unknown; choose one of {sorted(SCENE_PARTS)}"]
    try:
        spec = json.loads(spec_text)
    except ValueError as exc:
        return [f"scene spec is not JSON: {exc}"]
    if not isinstance(spec, dict):
        return ["scene spec must be a JSON object"]
    problems = [
        f"scene {component}: spec key {k!r} is required"
        for k in part.required
        if spec.get(k) in (None, "", [], {})
    ]
    low, high = part.images
    if not low <= images <= high:
        problems.append(f"scene {component}: needs {low}-{high} pictures, got {images}")
    return problems


def scene_spec(spec_text: str) -> dict[str, JsonValue]:
    """The parsed spec (a valid order's; ``{}`` when it does not parse)."""
    try:
        spec = json.loads(spec_text)
    except ValueError:
        return {}
    return spec if isinstance(spec, dict) else {}
