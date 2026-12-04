"""The owner's fixes to a finished Short, applied to the graphics plan only.

A render is never perfect at every second. Instead of re-planning the whole Short, the owner writes
what is wrong at a TIMELINE second of the last render ("at 30 s the slam is bad, put a stamp"), and
the next run changes only those graphics: every other graphic keeps its cache key, so only the new
part is drawn, and the stages before the graphics (analysis, edit) are reused as they are.

``patch.json`` (``--patch``), one list under ``graphics``::

    {"graphics": [
        {"at": 30.0, "drop": true},                          # every graphic that starts near 30 s
        {"at": 30.0, "window": 1.5, "drop": "keyword_slam"}, # only that part, within 1.5 s
        {"at": 31.2, "add": {"component": "stamp_slam", "spec": {"text": "AB 18"}, "duration": 2.4}}
    ]}

A drop and an add at the same second is a replacement. Wipes belong to full-screen scenes and are
planned again from the result, so they follow a changed scene by themselves.
"""

import json
from collections.abc import Mapping, Sequence
from fractions import Fraction
from typing import Any

from media_house.modules.media_pipeline.application.edit_view import fr, rat
from media_house.modules.motion_graphics_engine.application.contracts import (
    SCENE_PARTS,
    GraphicKind,
    GraphicOrder,
)

_WINDOW = Fraction(3, 5)


def _matches(order: GraphicOrder, at: Fraction, window: Fraction, what: Any) -> bool:
    if abs(fr(order.at) - at) > window:
        return False
    component = str(order.slots.get("component") or order.kind.value)
    if component == "wipe_slab":
        return False  # planned again from the scenes that remain
    return what is True or str(what) in (component, order.kind.value)


def apply_patch(
    orders: Sequence[GraphicOrder], entries: Sequence[Mapping[str, Any]]
) -> tuple[GraphicOrder, ...]:
    """``orders`` with the owner's drops and additions applied (unknown parts are ignored)."""
    kept = list(orders)
    for n, e in enumerate(entries):
        at = Fraction(str(e.get("at", 0)))
        if (what := e.get("drop")) not in (None, False):
            window = Fraction(str(e.get("window", _WINDOW)))
            kept = [o for o in kept if not _matches(o, at, window, what)]
        add = e.get("add")
        if not isinstance(add, Mapping):
            continue
        name = str(add.get("component", ""))
        part = SCENE_PARTS.get(name)
        if part is None:
            continue
        spec = json.dumps(dict(add.get("spec", {})), ensure_ascii=False, sort_keys=True)
        kept.append(
            GraphicOrder(
                kind=GraphicKind.SCENE,
                at=rat(at),
                slots={"component": name, "spec": spec},
                variant=str(add.get("variant") or part.stage.value),
                duration=rat(Fraction(str(add.get("duration", 2.6)))),
                request_id=f"patch:{n}:{name}:{float(at):.1f}",
                priority=0.99,
                reason="the owner's patch",
            )
        )
    return tuple(kept)
