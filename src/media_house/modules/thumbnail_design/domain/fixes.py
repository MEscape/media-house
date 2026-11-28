"""Targeted corrections: a planned fix -> a changed design (re-composited, nothing regenerated).

Every fix changes as little as possible and keeps everything else of the design (the approved
parts stay pixel-identical because the same layers are composited again). Sizes and positions
change through the same hand-placement edits the owner makes on the canvas, so the owner can
undo or refine every automatic correction by hand.

What the owner asked for is never removed (``protected``): when a protected element is the
problem, it is made smaller or moved instead.
"""

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Final

from media_house.modules.thumbnail_design.domain.composer import (
    HEIGHT,
    MARGIN,
    WIDTH,
    clear_of_top_bar,
)
from media_house.modules.thumbnail_design.domain.concepts import Refinement, refine
from media_house.modules.thumbnail_design.domain.design import (
    MAX_ELEMENTS,
    Concealment,
    Element,
    ElementKind,
    Emphasis,
    TextPosition,
    ThumbnailDesign,
)
from media_house.modules.thumbnail_design.domain.formats import ThumbnailFormat
from media_house.modules.thumbnail_design.domain.reaction_library import ReactionInfo
from media_house.modules.thumbnail_design.domain.review import (
    FIX_LABELS,
    Fix,
    PlannedFix,
    region_cell,
)

Box = tuple[int, int, int, int]

_FACE_STEP: Final = 1.12
_HERO_STEP: Final = 1.15
_WORDS_STEP: Final = 1.2
_MAX_GROWTH: Final = 3.0
#: Elements the review may add and later take away again (never the owner's own).
_DECOR: Final = (ElementKind.SPARKS, ElementKind.ARROW)


def _scale_of(design: ThumbnailDesign, layer: str) -> float:
    return design.edit_of(layer).scale


def _inside_shift(box: Box, scale: float = 1.0) -> tuple[float, float]:
    """The shift that puts a box (scaled about its centre) inside the frame margin."""
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    hw, hh = (box[2] - box[0]) * scale / 2, (box[3] - box[1]) * scale / 2
    x0, x1, y0, y1 = cx - hw, cx + hw, cy - hh, cy + hh
    dx = dy = 0.0
    if x1 - x0 <= WIDTH - 2 * MARGIN:
        if x0 < MARGIN:
            dx = MARGIN - x0
        elif x1 > WIDTH - MARGIN:
            dx = WIDTH - MARGIN - x1
    if y1 - y0 <= HEIGHT - 2 * MARGIN:
        if y0 < MARGIN:
            dy = MARGIN - y0
        elif y1 > HEIGHT - MARGIN:
            dy = HEIGHT - MARGIN - y1
    return dx, dy


def _grow(
    design: ThumbnailDesign,
    layer: str,
    step: float,
    boxes: Mapping[str, Box],
    keep_inside: bool,
    amount: float = 0.0,
) -> ThumbnailDesign:
    """Scale a layer by one step, or by the measured ``amount`` (at most 1.6 at once)."""
    step = max(step, min(amount, 1.6))
    if _scale_of(design, layer) * step > _MAX_GROWTH:
        step = _MAX_GROWTH / _scale_of(design, layer)
    if step <= 1.001:
        return design
    dx = dy = 0.0
    box = boxes.get(layer)
    if keep_inside and box is not None:
        dx, dy = _inside_shift(box, step)
    return design.placed(layer, dx=dx, dy=dy, scale=step)


def _hero(design: ThumbnailDesign, boxes: Mapping[str, Box]) -> str:
    if design.hero is not None:
        return f"product:{design.hero}"
    return "mystery_box" if "mystery_box" in boxes else ""


def _add(design: ThumbnailDesign, element: Element) -> tuple[ThumbnailDesign, str]:
    if design.element(element.kind) is not None:
        return design, ""
    if len(design.elements) >= MAX_ELEMENTS:
        removable = [e for e in design.elements if e.kind in _DECOR]
        if not removable:
            return design, f"no room for {element.kind.value} (the owner's elements stay)"
        design = design.without_element(removable[0].kind)
    return design.with_element(element), ""


def apply_fix(
    design: ThumbnailDesign,
    planned: PlannedFix,
    *,
    boxes: Mapping[str, Box],
    reactions: Sequence[ReactionInfo],
    protected: frozenset[str],
) -> tuple[ThumbnailDesign, str]:
    """One fix -> (new design, what was done). An unchanged design means it could not apply."""
    f = planned.fix
    label = FIX_LABELS[f]
    if f is Fix.ENLARGE_FACE:
        if design.reaction_id is None:
            return design, "No face to enlarge."
        if design.emphasis is Emphasis.OBJECT:
            return replace(design, emphasis=Emphasis.BALANCED), "Face bigger (balanced layout)."
        if design.emphasis is Emphasis.BALANCED and not design.edit_of("reaction").scale > 1:
            return replace(design, emphasis=Emphasis.FACE), "Face bigger (face-led layout)."
        out = _grow(design, "reaction", _FACE_STEP, boxes, False, planned.amount)
        return out, "Face enlarged." if out != design else "The face is already at its maximum."
    if f is Fix.ENLARGE_HERO:
        hero = _hero(design, boxes)
        if not hero:
            return design, "No object to enlarge."
        out = _grow(design, hero, _HERO_STEP, boxes, True, planned.amount)
        if design.element(ElementKind.VERSUS) is not None:  # both sides of a VS stay equal
            for p in design.products[1:2]:
                out = _grow(out, f"product:{p}", _HERO_STEP, boxes, True, planned.amount)
        return out, "Main object enlarged." if out != design else "The object is at its maximum."
    if f is Fix.ENLARGE_WORDS:
        if design.caption is None:
            return design, "No words."
        box = boxes.get("text")
        if box is not None and (
            box[2] - box[0] >= 0.9 * WIDTH or box[0] <= 2 or box[2] >= WIDTH - 2
        ):
            return design, "The words already span the frame: shorter words would be bigger."
        out = _grow(design, "text", _WORDS_STEP, boxes, keep_inside=False)
        return out, "Words bigger." if out != design else "The words are at their maximum."
    if f is Fix.SHRINK_WORDS:
        if design.caption is None:
            return design, "No words."
        return design.placed("text", scale=0.88), "Words smaller, back inside the frame."
    if f is Fix.SHRINK_LOGO:
        if design.logo_id is None:
            return design, "No logo."
        box = boxes.get("logo")
        dx, dy = _inside_shift(box, 0.82) if box else (0.0, 0.0)
        return design.placed("logo", dx=dx, dy=dy, scale=0.82), "Logo smaller."
    if f is Fix.BRING_INSIDE:
        box = boxes.get(planned.layer)
        if box is None:
            return design, f"{planned.layer}: not drawn."
        dx, dy = _inside_shift(box)
        if planned.layer == "logo" or abs(dx) + abs(dy) < 1:  # glued to the edge: give it air
            dx, dy = _air(box, dx, dy)
        if abs(dx) + abs(dy) < 1:
            return design, f"{planned.layer} already inside."
        return design.placed(planned.layer, dx=dx, dy=dy), f"{label}: {planned.layer}."
    if f is Fix.CLEAR_BAR:
        box = boxes.get(planned.layer)
        if box is None:
            return design, f"{planned.layer}: not drawn."
        dx = min(0.0, clear_of_top_bar(box[1]) - box[2])
        if dx == 0.0:
            return design, f"{planned.layer} is already clear of the bar."
        return design.placed(planned.layer, dx=dx), f"Moved the {planned.layer} off the bar."
    if f is Fix.UNCOVER:
        box = boxes.get(planned.layer)
        if box is None:
            return design, f"{planned.layer}: not drawn."
        name = planned.layer
        if name == "logo":  # under the hero: smaller, top edge kept
            h = box[3] - box[1]
            return design.placed(
                name, dy=-h * 0.075, scale=0.85
            ), "Logo smaller, clear of the hero."
        if name.startswith("product:") or name == "mystery_box":  # words over its foot
            return design.placed(name, dy=-0.06 * HEIGHT), f"Lifted the {name.split(':')[0]}."
        head = boxes.get("reaction:head")
        cx = (box[0] + box[2]) / 2
        if head is not None:
            dx = 0.18 * WIDTH * (1 if cx >= (head[0] + head[2]) / 2 else -1)
        else:
            dx = -0.08 * WIDTH if cx > WIDTH / 2 else 0.08 * WIDTH
        dx += _inside_shift(box)[0]
        return design.placed(name, dx=dx, dy=-0.05 * HEIGHT, scale=0.92), f"Moved the {name}."
    if f is Fix.MOVE_WORDS:
        if design.caption is None:
            return design, "No words."
        return refine(design, Refinement.MOVE_TEXT, reactions)
    if f is Fix.TEXT_BAND:
        if design.text_band or design.text_position is not TextPosition.BOTTOM:
            return design, "The band is already there (or the words are on top)."
        return replace(design, text_band=True), "Brush band behind the words."
    if f is Fix.ADD_BURSTS:
        if not design.products and design.element(ElementKind.MYSTERY_BOX) is None:
            return design, "Bursts need an object to frame."
        if design.element(ElementKind.SPARKS) is not None:  # there: bigger, brighter bursts
            out = design
            for i in range(3):
                out = _grow(out, f"sparks:{i}", 1.2, boxes, keep_inside=False)
            return out, "Bigger bursts." if out != design else "The bursts are at their maximum."
        out, why = _add(design, Element(ElementKind.SPARKS))
        return out, why or "Firework bursts around the object."
    if f is Fix.FILL_EMPTY:
        return _fill(design, planned.location, boxes)
    if f is Fix.MORE_PUNCH:
        if design.intensity >= 0.85:
            return design, "Punch is already high."
        out = replace(
            design, intensity=min(0.85, design.intensity + 0.15), glow=min(0.6, design.glow + 0.08)
        )
        return out, "More separation and light."
    if f is Fix.CALMER:
        out = replace(
            design, intensity=max(0.3, design.intensity - 0.15), glow=max(0.25, design.glow - 0.12)
        )
        return out, "Calmer." if out != design else "Already calm."
    if f is Fix.SIMPLIFY:
        return _simplify(design, protected, boxes)
    if f is Fix.STRONGER_REACTION:
        return refine(design, Refinement.STRONGER_REACTION, reactions)
    if f is Fix.OTHER_REACTION:
        return refine(design, Refinement.OTHER_REACTION, reactions)
    if f is Fix.FACE_INTO_PICTURE:
        if design.reaction_id is None:
            return design, "No face."
        return replace(
            design, mirror_reaction=not design.mirror_reaction
        ), "Reaction turned towards the object."
    if f is Fix.ADD_ARROW:
        if design.reaction_id is None or not design.products:
            return design, "An arrow needs a face and an object."
        out, why = _add(design, Element(ElementKind.ARROW))
        return out, why or "Arrow from you to the object."
    if f is Fix.ADD_SIGNATURE:
        element = _signature_element(design)
        if element is None:
            return design, "No signature element fits this format."
        out, why = _add(design, element)
        return out, why or f"Added the {element.kind.value.replace('_', ' ')}."
    # the hidden object as a glowing silhouette with a big "?" (a half-darkened photo reads
    # as a mistake, not as a secret)
    if design.products and design.concealment not in (Concealment.SILHOUETTE, Concealment.MOSAIC):
        out = replace(design, concealment=Concealment.SILHOUETTE)
        out, _ = _add(out, Element(ElementKind.QUESTION))
        return out, "The object is now a glowing silhouette with a question mark."
    return refine(design, Refinement.MORE_MYSTERY, reactions)


def _air(box: Box, dx: float, dy: float) -> tuple[float, float]:
    """A little more room from the nearest frame edges (no tangency)."""
    gap = 2.5 * MARGIN
    if box[0] + dx < gap:
        dx += gap - (box[0] + dx)
    if box[2] + dx > WIDTH - gap:
        dx -= (box[2] + dx) - (WIDTH - gap)
    if box[1] + dy < gap:
        dy += gap - (box[1] + dy)
    if box[3] + dy > HEIGHT - gap:
        dy -= (box[3] + dy) - (HEIGHT - gap)
    return dx, dy


def _signature_element(design: ThumbnailDesign) -> Element | None:
    fmt = design.format
    if fmt is ThumbnailFormat.RANKING:
        return Element(ElementKind.RANK_BADGE, "1")
    if fmt is ThumbnailFormat.MYSTERY:
        return Element(ElementKind.QUESTION)
    if fmt is ThumbnailFormat.COMPARISON and len(design.products) >= 2:
        return Element(ElementKind.VERSUS)
    if fmt is ThumbnailFormat.TEST:
        return Element(ElementKind.WARNING)
    return None


def _fill(
    design: ThumbnailDesign, location: str, boxes: Mapping[str, Box]
) -> tuple[ThumbnailDesign, str]:
    """An empty region: the nearest content (object, logo) grows into it; failing that the
    bursts fill it with colourful light. Regions behind the face side grow the face."""
    cell = region_cell(location)
    if cell is None:
        return design, "Unknown region."
    r, c = cell
    cx, cy = (c + 0.5) * WIDTH / 4, (r + 0.5) * HEIGHT / 3
    head = boxes.get("reaction:head")
    near_face = head is not None and abs(cx - (head[0] + head[2]) / 2) < WIDTH / 4 and r < 2
    if near_face and _scale_of(design, "reaction") * _FACE_STEP <= _MAX_GROWTH:
        grown = _grow(design, "reaction", _FACE_STEP, boxes, False)
        return grown, f"Face grows into the {location}."
    candidates = [n for n in (_hero(design, boxes), "logo") if n and n in boxes]
    if candidates:

        def dist(name: str) -> float:
            b = boxes[name]
            return abs((b[0] + b[2]) / 2 - cx) + abs((b[1] + b[3]) / 2 - cy)

        name = min(candidates, key=dist)
        b = boxes[name]
        bx, by = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        step = 1.12 if _scale_of(design, name) * 1.12 <= _MAX_GROWTH else 1.0
        dx, dy = (cx - bx) * 0.3, (cy - by) * 0.3
        moved = (round(b[0] + dx), round(b[1] + dy), round(b[2] + dx), round(b[3] + dy))
        ix, iy = _inside_shift(moved, step)
        out = design.placed(name, dx=dx + ix, dy=dy + iy, scale=step)
        if out != design:
            return out, f"{name.split(':')[0].capitalize()} moved and grown into the {location}."
    out, why = _add(design, Element(ElementKind.SPARKS))
    return out, why or f"Bursts fill the {location}."


def _simplify(
    design: ThumbnailDesign, protected: frozenset[str], boxes: Mapping[str, Box]
) -> tuple[ThumbnailDesign, str]:
    """Remove what the review added; never what the owner asked for - shrink that instead."""
    for kind in _DECOR:
        if design.element(kind) is not None and f"element:{kind.value}" not in protected:
            return design.without_element(kind), f"Removed the {kind.value} the review had added."
    extra = [p for p in design.products[1:] if f"product:{p}" not in protected]
    if extra:
        return replace(
            design, products=tuple(p for p in design.products if p != extra[-1])
        ), "Removed a secondary product the review had added."
    # everything left is the owner's: make the secondary layers quieter instead
    for name in ("logo", *(f"sticker:{s}" for s in design.stickers)):
        if name in boxes and _scale_of(design, name) > 0.7:
            return design.placed(name, scale=0.85), (
                f"Kept {name} (your choice) but made it smaller so the idea reads."
            )
    return design, "Everything left is yours: nothing removed."
