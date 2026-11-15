"""A thumbnail design: every creative decision, as data (the studio's single source of truth).

A design names library pictures (ids) and choices; the composer turns it into placed layers and
the renderer into pixels. Two equal designs always give the same picture, so a design is also
the cache key and the provenance of every rendered thumbnail.

Channel rules that are not options (owner, 2026-11-15): the silver diagonal corner bars and the
black grid background with a subtle blue glow are on every thumbnail.
"""

from dataclasses import dataclass, field, replace
from enum import StrEnum
from typing import Final

from media_house.modules.thumbnail_design.domain.brief import (
    MAX_CHARS_PER_LINE,
    MAX_WORDS_PER_LINE,
    JsonValue,
    upper,
)
from media_house.modules.thumbnail_design.domain.formats import ThumbnailFormat
from media_house.shared.errors import InvariantViolation

MAX_CAPTION_LINES: Final = 2
MAX_DESIGN_PRODUCTS: Final = 3
#: More than this many extra elements is clutter (one strong idea per thumbnail).
MAX_ELEMENTS: Final = 3
MAX_ELEMENT_TEXT: Final = 10


class Side(StrEnum):
    LEFT = "left"
    RIGHT = "right"

    @property
    def other(self) -> "Side":
        return Side.RIGHT if self is Side.LEFT else Side.LEFT


class TextPosition(StrEnum):
    BOTTOM = "bottom"  # the owner's favourite (big tilted words on a brush band)
    TOP = "top"  # the channel's classic top-left headline


class Concealment(StrEnum):
    NONE = "none"
    PARTIAL = "partial"  # darkened, details still guessable
    SILHOUETTE = "silhouette"  # black shape with a glowing outline


class Emphasis(StrEnum):
    FACE = "face"
    BALANCED = "balanced"
    OBJECT = "object"


class Accent(StrEnum):
    """Colour of the accent words and the brush band."""

    YELLOW = "yellow"
    RED = "red"
    GREEN = "green"
    BLUE = "blue"


class ElementKind(StrEnum):
    RANK_BADGE = "rank_badge"  # a gold number disc on the hero ("1")
    MYSTERY_BOX = "mystery_box"  # a black box with "?" (the next / secret item)
    QUESTION = "question"  # a big "?" over the hero
    PRICE_TAG = "price_tag"  # yellow pill "9,99 €"
    ARROW = "arrow"  # thick white arrow onto the hero
    VERSUS = "versus"  # "VS" between two products
    WARNING = "warning"  # yellow warning triangle
    SPARKS = "sparks"  # firework bursts behind the hero


_NEEDS_TEXT: Final = {ElementKind.RANK_BADGE, ElementKind.PRICE_TAG}


@dataclass(frozen=True, slots=True)
class Caption:
    """1-2 lines of huge words; ``accent`` (a part of the text) is drawn in the accent colour."""

    lines: tuple[str, ...]
    accent: str = ""

    def __post_init__(self) -> None:
        lines = tuple(" ".join(line.split()) for line in self.lines)
        lines = tuple(line for line in lines if line)
        object.__setattr__(self, "lines", lines)
        object.__setattr__(self, "accent", " ".join(self.accent.split()))
        if not 1 <= len(lines) <= MAX_CAPTION_LINES:
            raise InvariantViolation(
                "A caption needs one or two lines",
                user_message="Write the thumbnail text in one or two short lines.",
            )
        for line in lines:
            if len(line.split()) > MAX_WORDS_PER_LINE or len(line) > MAX_CHARS_PER_LINE:
                raise InvariantViolation(
                    f"Caption line too long: {line!r}",
                    user_message=(
                        f"“{line}” is too long to read on a phone: at most {MAX_WORDS_PER_LINE} "
                        f"words and {MAX_CHARS_PER_LINE} characters per line."
                    ),
                )

    @property
    def caps(self) -> tuple[str, ...]:
        return tuple(upper(line) for line in self.lines)

    def runs(self) -> tuple[tuple[tuple[str, bool], ...], ...]:
        """Per line: (text, is_accent) pieces. The accent is matched once, case-insensitively,
        in the last line that contains it."""
        caps = self.caps
        accent = upper(self.accent)
        target = -1
        if accent:
            for i in range(len(caps) - 1, -1, -1):
                if accent in caps[i]:
                    target = i
                    break
        out: list[tuple[tuple[str, bool], ...]] = []
        for i, line in enumerate(caps):
            if i != target:
                out.append(((line, False),))
                continue
            at = line.rfind(accent)
            pieces = [(line[:at], False), (accent, True), (line[at + len(accent) :], False)]
            out.append(tuple((t, a) for t, a in pieces if t))
        return tuple(out)

    def to_config(self) -> dict[str, JsonValue]:
        return {"lines": list(self.lines), "accent": self.accent}


@dataclass(frozen=True, slots=True)
class Element:
    kind: ElementKind
    #: The number of a rank badge, the price of a price tag; empty for the others.
    text: str = ""

    def __post_init__(self) -> None:
        text = self.text.strip()
        object.__setattr__(self, "text", text)
        if self.kind in _NEEDS_TEXT and not text:
            raise InvariantViolation(
                f"{self.kind.value} needs a text",
                user_message=f"The {self.kind.value.replace('_', ' ')} needs a text.",
            )
        if len(text) > MAX_ELEMENT_TEXT:
            raise InvariantViolation(
                "Element text too long",
                user_message=f"Keep element texts to {MAX_ELEMENT_TEXT} characters.",
            )

    def to_config(self) -> dict[str, JsonValue]:
        return {"kind": self.kind.value, "text": self.text}


def _unit(name: str, value: float) -> None:
    if not 0.0 <= value <= 1.0:
        raise InvariantViolation(f"{name} must be 0..1, got {value}")


@dataclass(frozen=True, slots=True, kw_only=True)
class ThumbnailDesign:
    format: ThumbnailFormat = ThumbnailFormat.PRODUCT
    caption: Caption | None = None
    text_position: TextPosition = TextPosition.BOTTOM
    #: The brush band behind the words (the owner's reference look).
    text_band: bool = True
    reaction_id: str | None = None
    mirror_reaction: bool = False
    face_side: Side = Side.LEFT
    emphasis: Emphasis = Emphasis.BALANCED
    #: Product pictures, the hero first.
    products: tuple[str, ...] = ()
    #: How much of the hero is hidden (mystery formats).
    concealment: Concealment = Concealment.NONE
    logo_id: str | None = None
    #: A real fireworks still screened in behind the hero.
    plate_id: str | None = None
    elements: tuple[Element, ...] = ()
    accent: Accent = Accent.YELLOW
    #: Strength of the blue background glow; the owner wants it subtle.
    glow: float = 0.45
    #: Punch of the subjects (contrast, saturation, outline glow).
    intensity: float = 0.6
    #: Free notes of how this design came about (never rendered, kept as provenance).
    notes: tuple[str, ...] = field(default=(), compare=False)

    def __post_init__(self) -> None:
        products = tuple(dict.fromkeys(p for p in self.products if p))
        object.__setattr__(self, "products", products)
        if len(products) > MAX_DESIGN_PRODUCTS:
            raise InvariantViolation(
                "Too many products",
                user_message=f"Use at most {MAX_DESIGN_PRODUCTS} products: fewer reads better.",
            )
        kinds = [e.kind for e in self.elements]
        if len(kinds) != len(set(kinds)):
            raise InvariantViolation("Each element kind at most once")
        if len(self.elements) > MAX_ELEMENTS:
            raise InvariantViolation(
                "Too many elements",
                user_message=f"At most {MAX_ELEMENTS} extra elements: one strong idea wins.",
            )
        _unit("glow", self.glow)
        _unit("intensity", self.intensity)
        if self.caption is None and self.reaction_id is None and not products and not kinds:
            raise InvariantViolation(
                "An empty design",
                user_message="Add at least a text, a reaction or a product.",
            )

    @property
    def hero(self) -> str | None:
        return self.products[0] if self.products else None

    def element(self, kind: ElementKind) -> Element | None:
        return next((e for e in self.elements if e.kind is kind), None)

    def with_element(self, element: Element) -> "ThumbnailDesign":
        rest = tuple(e for e in self.elements if e.kind is not element.kind)
        return replace(self, elements=(*rest, element)[-MAX_ELEMENTS:])

    def without_element(self, kind: ElementKind) -> "ThumbnailDesign":
        return replace(self, elements=tuple(e for e in self.elements if e.kind is not kind))

    def picture_ids(self) -> tuple[str, ...]:
        ids = [self.reaction_id, *self.products, self.logo_id, self.plate_id]
        return tuple(i for i in ids if i)

    def to_config(self) -> dict[str, JsonValue]:
        """Everything that changes the pixels, nothing else (the cache key)."""
        return {
            "format": self.format.value,
            "caption": None if self.caption is None else self.caption.to_config(),
            "text_position": self.text_position.value,
            "text_band": self.text_band,
            "reaction": self.reaction_id,
            "mirror_reaction": self.mirror_reaction,
            "face_side": self.face_side.value,
            "emphasis": self.emphasis.value,
            "products": list(self.products),
            "concealment": self.concealment.value,
            "logo": self.logo_id,
            "plate": self.plate_id,
            "elements": [e.to_config() for e in self.elements],
            "accent": self.accent.value,
            "glow": round(self.glow, 3),
            "intensity": round(self.intensity, 3),
        }

    @classmethod
    def from_config(cls, data: dict[str, JsonValue]) -> "ThumbnailDesign":
        """The inverse of ``to_config`` (stored designs are re-opened for refinement)."""

        def s(key: str) -> str | None:
            v = data.get(key)
            return str(v) if isinstance(v, str) and v else None

        cap = data.get("caption")
        caption = None
        if isinstance(cap, dict):
            raw_lines = cap.get("lines")
            if isinstance(raw_lines, list):
                caption = Caption(tuple(str(x) for x in raw_lines), str(cap.get("accent") or ""))
        raw_elements = data.get("elements")
        elements = tuple(
            Element(ElementKind(str(e["kind"])), str(e.get("text") or ""))
            for e in (raw_elements if isinstance(raw_elements, list) else [])
            if isinstance(e, dict) and "kind" in e
        )
        raw_products = data.get("products")
        glow, intensity = data.get("glow", 0.45), data.get("intensity", 0.6)
        return cls(
            format=ThumbnailFormat(str(data.get("format", ThumbnailFormat.PRODUCT.value))),
            caption=caption,
            text_position=TextPosition(str(data.get("text_position", "bottom"))),
            text_band=bool(data.get("text_band", True)),
            reaction_id=s("reaction"),
            mirror_reaction=bool(data.get("mirror_reaction", False)),
            face_side=Side(str(data.get("face_side", "left"))),
            emphasis=Emphasis(str(data.get("emphasis", "balanced"))),
            products=tuple(str(p) for p in raw_products) if isinstance(raw_products, list) else (),
            concealment=Concealment(str(data.get("concealment", "none"))),
            logo_id=s("logo"),
            plate_id=s("plate"),
            elements=elements,
            accent=Accent(str(data.get("accent", "yellow"))),
            glow=float(glow) if isinstance(glow, (int, float)) else 0.45,
            intensity=float(intensity) if isinstance(intensity, (int, float)) else 0.6,
        )
