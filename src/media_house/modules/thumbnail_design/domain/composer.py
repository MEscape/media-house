"""Design -> placed layers, in reference pixels of a 1920x1080 master.

Rules, not fixed slots: the face sits on its side looking into the picture, the content (logo,
hero, the rest) fills the other side, the words go where the design says and nothing important
sits under YouTube's duration chip (bottom right). Deterministic: the same design always gives
the same layers. Every layer stays separate (the renderer composites; nothing is flattened here),
so one layer can change without touching the others.
"""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Final

from media_house.modules.thumbnail_design.domain.design import (
    Caption,
    Concealment,
    ElementKind,
    Emphasis,
    Side,
    TextPosition,
    ThumbnailDesign,
)

WIDTH: Final = 1920
HEIGHT: Final = 1080
#: YouTube's duration chip (bottom right): no text, price or face may sit here.
TIMESTAMP_ZONE: Final = (1660, 970, WIDTH, HEIGHT)
#: Face width as a share of the picture, per emphasis.
_FACE_SHARE: Final = {Emphasis.FACE: 0.52, Emphasis.BALANCED: 0.45, Emphasis.OBJECT: 0.36}
#: Text tilt (degrees, counter-clockwise): the reference's words rise slightly to the right.
TEXT_TILT: Final = 3.0


@dataclass(frozen=True, slots=True)
class Rect:
    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def w(self) -> float:
        return self.x1 - self.x0

    @property
    def h(self) -> float:
        return self.y1 - self.y0

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2

    def inset(self, fx: float, fy: float | None = None) -> "Rect":
        fy = fx if fy is None else fy
        dx, dy = self.w * fx, self.h * fy
        return Rect(self.x0 + dx, self.y0 + dy, self.x1 - dx, self.y1 - dy)

    def mirrored(self) -> "Rect":
        return Rect(WIDTH - self.x1, self.y0, WIDTH - self.x0, self.y1)

    def box(self) -> tuple[int, int, int, int]:
        return round(self.x0), round(self.y0), round(self.x1), round(self.y1)


class LayerKind(StrEnum):
    SPARKS = "sparks"
    LOGO = "logo"
    PRODUCT = "product"
    MYSTERY_BOX = "mystery_box"
    REACTION = "reaction"
    ARROW = "arrow"
    PRICE_TAG = "price_tag"
    RANK_BADGE = "rank_badge"
    QUESTION = "question"
    VERSUS = "versus"
    WARNING = "warning"
    TEXT = "text"


class Anchor(StrEnum):
    CENTER = "center"
    BOTTOM = "bottom"


@dataclass(frozen=True, slots=True, kw_only=True)
class Layer:
    name: str
    kind: LayerKind
    #: The box the picture is fitted into (aspect kept), before rotation.
    box: Rect
    rotation: float = 0.0
    anchor: Anchor = Anchor.CENTER
    #: Library picture id (reaction, product, logo); ``None`` for drawn elements.
    ref: str | None = None
    text: str = ""
    conceal: Concealment = Concealment.NONE
    mirror: bool = False
    #: For arrows: points to the right (``True``) or to the left.
    points_right: bool = True


@dataclass(frozen=True, slots=True, kw_only=True)
class Composition:
    #: Back to front (background, bars and the text band are the renderer's own).
    layers: tuple[Layer, ...]
    #: Where the blue glow and the plate sit (the hero's centre).
    focus: tuple[float, float]
    caption: Caption | None
    text_position: TextPosition
    text_band: bool
    text_box: Rect | None
    accent: str
    glow: float
    intensity: float
    plate_ref: str | None = None
    #: Decisions the composer had to make (shown with the picture).
    notes: tuple[str, ...] = field(default_factory=tuple)

    def layer(self, name: str) -> Layer | None:
        return next((layer for layer in self.layers if layer.name == name), None)


def _content_zone(design: ThumbnailDesign) -> tuple[Rect | None, Rect]:
    """(face box, content zone) with the face on the LEFT; mirrored by the caller."""
    if design.reaction_id is None:
        return None, Rect(60, 30, WIDTH - 60, HEIGHT - 40)
    share = _FACE_SHARE[design.emphasis]
    face = Rect(-0.03 * WIDTH, 0.05 * HEIGHT, (share - 0.03) * WIDTH, HEIGHT + 30)
    return face, Rect(face.x1 - 0.05 * WIDTH, 24, WIDTH - 40, HEIGHT - 40)


def compose(design: ThumbnailDesign) -> Composition:
    notes: list[str] = []
    face, zone = _content_zone(design)
    bottom_text = design.caption is not None and design.text_position is TextPosition.BOTTOM
    top_text = design.caption is not None and design.text_position is TextPosition.TOP

    # -- words ----------------------------------------------------------------------------------
    text_box: Rect | None = None
    if bottom_text:
        text_box = Rect(110, 770, 1580, 1035)
        zone = Rect(zone.x0, zone.y0, zone.x1, 840)
    elif top_text:
        text_box = Rect(max(zone.x0, 50), 22, zone.x1 - 10, 300)
        zone = Rect(zone.x0, 290, zone.x1, zone.y1)

    # -- logo -----------------------------------------------------------------------------------
    layers: list[Layer] = []
    logo_box: Rect | None = None
    if design.logo_id is not None:
        if top_text and text_box is not None:  # outer top corner; the words make room
            size = 0.19 * WIDTH
            logo_box = Rect(zone.x1 - size, 26, zone.x1, 26 + size * 0.95)
            text_box = Rect(text_box.x0, text_box.y0, logo_box.x0 - 16, text_box.y1)
        else:
            size = min(zone.w * 0.36, 0.22 * WIDTH)
            cx = zone.cx + zone.w * 0.12
            logo_box = Rect(cx - size / 2, zone.y0, cx + size / 2, zone.y0 + size * 0.95)
            zone = Rect(zone.x0, logo_box.y1 - size * 0.12, zone.x1, zone.y1)

    # -- hero and the rest of the content -------------------------------------------------------
    mystery = design.element(ElementKind.MYSTERY_BOX) is not None
    versus = design.element(ElementKind.VERSUS) is not None
    items: list[tuple[str, str | None]] = [(f"product:{p}", p) for p in design.products]
    if mystery:
        at = 1 if len(items) >= 2 else len(items)
        items.insert(at, ("mystery_box", None))
    boxes = _arrange(zone.inset(0.03, 0.02), len(items), versus=versus)
    hero_box = zone.inset(0.1) if not boxes else boxes[-1][0]
    if design.element(ElementKind.SPARKS) is not None:
        for i, (dx, dy, size) in enumerate(
            ((-0.35, -0.25, 0.55), (0.38, -0.30, 0.6), (0.05, -0.45, 0.45))
        ):
            s = hero_box.h * size * 1.4
            cx, cy = hero_box.cx + hero_box.w * dx, hero_box.cy + hero_box.h * dy
            layers.append(
                Layer(
                    name=f"sparks:{i}",
                    kind=LayerKind.SPARKS,
                    box=Rect(cx - s / 2, cy - s / 2, cx + s / 2, cy + s / 2),
                )
            )
    if logo_box is not None:
        layers.append(
            Layer(name="logo", kind=LayerKind.LOGO, box=logo_box, ref=design.logo_id, rotation=-3.0)
        )
    # draw order: back items first, the hero (last of ``boxes``) on top
    order = _draw_order(len(items))
    hero_name = items[order[-1]][0] if items else ""
    for index in order:
        name, ref = items[index]
        box, rotation = boxes[index]
        if ref is None:
            layers.append(Layer(name=name, kind=LayerKind.MYSTERY_BOX, box=box, rotation=rotation))
        else:
            conceal = design.concealment if ref == design.hero else Concealment.NONE
            layers.append(
                Layer(
                    name=name,
                    kind=LayerKind.PRODUCT,
                    box=box,
                    rotation=rotation,
                    ref=ref,
                    conceal=conceal,
                )
            )
    if items:
        hero_box = boxes[order[-1]][0]

    # -- face -----------------------------------------------------------------------------------
    if face is not None:
        layers.append(
            Layer(
                name="reaction",
                kind=LayerKind.REACTION,
                box=face,
                anchor=Anchor.BOTTOM,
                ref=design.reaction_id,
                mirror=design.mirror_reaction,
            )
        )

    # -- elements -------------------------------------------------------------------------------
    for element in design.elements:
        kind = element.kind
        if kind in (ElementKind.MYSTERY_BOX, ElementKind.SPARKS):
            continue
        if kind is ElementKind.VERSUS:
            if len(boxes) < 2:
                notes.append("VS needs two products: left out")
                continue
            a, b = boxes[0][0], boxes[1][0]
            cx, cy = (a.x1 + b.x0) / 2, (a.cy + b.cy) / 2
            layers.append(
                Layer(
                    name="versus",
                    kind=LayerKind.VERSUS,
                    box=Rect(cx - 150, cy - 120, cx + 150, cy + 120),
                    rotation=6.0,
                )
            )
        elif kind is ElementKind.QUESTION:
            s = min(hero_box.h * 0.75, 420)
            on_dark = design.concealment is Concealment.SILHOUETTE or hero_name == "mystery_box"
            if on_dark:
                cx, cy = hero_box.cx, hero_box.cy
            else:
                cx, cy = hero_box.x1 - s * 0.25, hero_box.y0 + s * 0.3
            layers.append(
                Layer(
                    name="question",
                    kind=LayerKind.QUESTION,
                    box=Rect(cx - s / 2, cy - s / 2, cx + s / 2, cy + s / 2),
                    rotation=-8.0,
                    text="on_dark" if on_dark else "",
                )
            )
        elif kind is ElementKind.RANK_BADGE:
            s = 210.0
            layers.append(
                Layer(
                    name="rank_badge",
                    kind=LayerKind.RANK_BADGE,
                    box=Rect(
                        hero_box.x0 - 30,
                        hero_box.y0 - 40,
                        hero_box.x0 - 30 + s,
                        hero_box.y0 - 40 + s,
                    ),
                    text=element.text,
                    rotation=-10.0,
                )
            )
        elif kind is ElementKind.WARNING:
            s = 230.0
            x = hero_box.x1 - s + 20 if design.element(ElementKind.RANK_BADGE) else hero_box.x0 - 40
            layers.append(
                Layer(
                    name="warning",
                    kind=LayerKind.WARNING,
                    box=Rect(x, hero_box.y0 - 60, x + s, hero_box.y0 - 60 + s),
                    rotation=-6.0,
                )
            )
        elif kind is ElementKind.PRICE_TAG:
            w, h = 500.0, 180.0
            x1 = min(hero_box.x1 + 20, WIDTH - 30)
            y1 = min(
                hero_box.cy + hero_box.h * 0.36 + h / 2,
                (text_box.y0 + 40) if bottom_text and text_box else HEIGHT - 30,
            )
            layers.append(
                Layer(
                    name="price_tag",
                    kind=LayerKind.PRICE_TAG,
                    box=Rect(x1 - w, y1 - h, x1, y1),
                    text=element.text,
                    rotation=-7.0,
                )
            )
        elif kind is ElementKind.ARROW:
            w, h = 330.0, 190.0
            x1 = hero_box.x0 + hero_box.w * 0.1
            y = hero_box.cy + hero_box.h * 0.12
            layers.append(
                Layer(
                    name="arrow",
                    kind=LayerKind.ARROW,
                    box=Rect(x1 - w, y - h / 2, x1, y + h / 2),
                    rotation=-12.0,
                )
            )

    if design.text_position is TextPosition.TOP and face is not None and design.caption is not None:
        notes.append("words on top: they sit on the content side, clear of the face")

    composition = Composition(
        layers=tuple(layers),
        focus=(hero_box.cx, hero_box.cy),
        caption=design.caption,
        text_position=design.text_position,
        text_band=design.text_band and bottom_text,
        text_box=text_box,
        accent=design.accent.value,
        glow=design.glow,
        intensity=design.intensity,
        plate_ref=design.plate_id,
        notes=tuple(notes),
    )
    if design.face_side is Side.RIGHT:
        composition = _mirror(composition)
    return _clear_chip(composition)


#: Layers that must never sit under the duration chip.
_KEEP_CLEAR: Final = (
    LayerKind.PRICE_TAG,
    LayerKind.RANK_BADGE,
    LayerKind.WARNING,
    LayerKind.VERSUS,
)


def _clear_chip(c: Composition) -> Composition:
    from dataclasses import replace

    x0, y0, _, _ = TIMESTAMP_ZONE
    layers = []
    for layer in c.layers:
        b = layer.box
        if layer.kind in _KEEP_CLEAR and b.x1 > x0 and b.y1 > y0:
            b = Rect(b.x0, y0 - 20 - b.h, b.x1, y0 - 20)  # lift it above the chip
            layer = replace(layer, box=b)
        layers.append(layer)
    return replace(c, layers=tuple(layers))


def _arrange(area: Rect, n: int, *, versus: bool) -> list[tuple[Rect, float]]:
    """Boxes (and tilt) for ``n`` items, index order = reading order."""
    if n == 0:
        return []
    if n == 1:
        return [(area.inset(0.02), -4.0)]
    if n == 2 and versus:
        gap = area.w * 0.12
        half = (area.w - gap) / 2
        return [
            (Rect(area.x0, area.y0 + area.h * 0.1, area.x0 + half, area.y1), 5.0),
            (Rect(area.x1 - half, area.y0 + area.h * 0.1, area.x1, area.y1), -5.0),
        ]
    if n == 2:
        back = Rect(area.x0 + area.w * 0.48, area.y0, area.x1, area.y0 + area.h * 0.62)
        front = Rect(area.x0, area.y0 + area.h * 0.28, area.x0 + area.w * 0.72, area.y1)
        return [(front, -4.0), (back, 7.0)]
    side_w = area.w * 0.44
    left = Rect(area.x0 - area.w * 0.02, area.y0 + area.h * 0.30, area.x0 + side_w, area.y1)
    right = Rect(area.x1 - side_w, area.y0 + area.h * 0.30, area.x1 + area.w * 0.02, area.y1)
    centre_w = area.w * 0.50
    centre = Rect(area.cx - centre_w / 2, area.y0, area.cx + centre_w / 2, area.y1 - area.h * 0.06)
    return [(left, 6.0), (centre, -3.0), (right, -6.0)]


def _draw_order(n: int) -> list[int]:
    """Back to front; the main item (first, or the middle of three) is drawn last."""
    if n == 3:
        return [0, 2, 1]
    if n == 2:
        return [1, 0]
    return list(range(n))


def _mirror(c: Composition) -> Composition:
    from dataclasses import replace

    layers = tuple(
        replace(
            layer,
            box=layer.box.mirrored(),
            rotation=-layer.rotation,
            points_right=not layer.points_right,
        )
        for layer in c.layers
    )
    text_box = c.text_box
    if text_box is not None and c.text_position is TextPosition.TOP:
        text_box = text_box.mirrored()
    if text_box is not None and c.text_position is TextPosition.BOTTOM:
        text_box = Rect(
            text_box.x0, text_box.y0, min(text_box.x1, TIMESTAMP_ZONE[0] - 60), text_box.y1
        )
    return replace(c, layers=layers, focus=(WIDTH - c.focus[0], c.focus[1]), text_box=text_box)
