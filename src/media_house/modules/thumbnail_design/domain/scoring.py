"""A 100-point design assessment of a rendered thumbnail (NOT a click-through prediction).

Every point comes from something measured on the finished picture (shares of the frame,
luminance contrasts, the words' size in the 320 px feed) or from the design itself (how many
elements, which reaction). Nothing is guessed; what cannot be measured is said, not scored.

Weights (owner brief, 2026-11-15): attention & focal hierarchy 20, concept clarity 15, face &
identity 15, composition & balance 15, object integration 10, typography 10, colour & light 10,
channel brand 5.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

from media_house.modules.thumbnail_design.domain.brief import JsonValue
from media_house.modules.thumbnail_design.domain.composer import (
    TIMESTAMP_ZONE,
    WIDTH,
    Composition,
    LayerKind,
)
from media_house.modules.thumbnail_design.domain.design import (
    Accent,
    Concealment,
    ElementKind,
    Side,
    ThumbnailDesign,
)
from media_house.modules.thumbnail_design.domain.formats import ThumbnailFormat
from media_house.modules.thumbnail_design.domain.reaction_library import (
    INTENSITY,
    Gaze,
    ReactionInfo,
    ReactionKind,
    facing,
)

FEED_WIDTH: Final = 320
MIN_FEED_CAP_PX: Final = 20
DISCLAIMER: Final = (
    "A design assessment from measurements, not a click-through prediction: "
    "only YouTube's Test & Compare tells which thumbnail gets clicked."
)


@dataclass(frozen=True, slots=True)
class Category:
    key: str
    label: str
    points: int
    maximum: int
    good: tuple[str, ...]
    weak: tuple[str, ...]

    def to_json(self) -> dict[str, JsonValue]:
        return {
            "key": self.key,
            "label": self.label,
            "points": self.points,
            "maximum": self.maximum,
            "good": list(self.good),
            "weak": list(self.weak),
        }


@dataclass(frozen=True, slots=True)
class ScoreCard:
    total: int
    categories: tuple[Category, ...]
    readable_small: bool
    strong_hook: bool

    @property
    def good(self) -> tuple[str, ...]:
        return tuple(g for c in self.categories for g in c.good)

    @property
    def weak(self) -> tuple[str, ...]:
        return tuple(w for c in self.categories for w in c.weak)

    def to_json(self) -> dict[str, JsonValue]:
        return {
            "total": self.total,
            "categories": [c.to_json() for c in self.categories],
            "readable_small": self.readable_small,
            "strong_hook": self.strong_hook,
        }

    @classmethod
    def from_json(cls, data: Mapping[str, JsonValue]) -> "ScoreCard | None":
        raw = data.get("categories")
        if not isinstance(raw, list):
            return None
        cats = []
        for c in raw:
            if not isinstance(c, dict):
                continue
            good, weak = c.get("good"), c.get("weak")
            cats.append(
                Category(
                    str(c.get("key", "")),
                    str(c.get("label", "")),
                    int(c.get("points", 0) or 0),  # type: ignore[arg-type]
                    int(c.get("maximum", 0) or 0),  # type: ignore[arg-type]
                    tuple(str(x) for x in good) if isinstance(good, list) else (),
                    tuple(str(x) for x in weak) if isinstance(weak, list) else (),
                )
            )
        return cls(
            int(data.get("total", 0) or 0),  # type: ignore[arg-type]
            tuple(cats),
            bool(data.get("readable_small", False)),
            bool(data.get("strong_hook", False)),
        )


class _Tally:
    def __init__(self, key: str, label: str, maximum: int) -> None:
        self.key, self.label, self.maximum = key, label, maximum
        self.points = 0.0
        self.good: list[str] = []
        self.weak: list[str] = []

    def add(self, ok: bool, points: float, good: str, weak: str, partial: float = 0.0) -> None:
        if ok:
            self.points += points
            if good:
                self.good.append(good)
        else:
            self.points += partial
            if weak:
                self.weak.append(weak)

    def done(self) -> Category:
        pts = max(0, min(self.maximum, round(self.points)))
        return Category(self.key, self.label, pts, self.maximum, tuple(self.good), tuple(self.weak))


def _min_visible(layer: str, hero: str) -> float:
    """How much of a layer must show: the hero and the elements whole; products behind the hero
    and the logo behind the hero's top (the channel's TOP 10 look) at least half."""
    if layer == hero:
        return 0.85
    if layer == "logo" or layer.startswith("product:"):
        return 0.5
    return 0.85


def _words(design: ThumbnailDesign) -> int:
    return 0 if design.caption is None else sum(len(line.split()) for line in design.caption.lines)


def score(
    design: ThumbnailDesign,
    composition: Composition,
    *,
    measures: Mapping[str, float],
    boxes: Mapping[str, tuple[int, int, int, int]],
    text_px: int,
    reaction: ReactionInfo | None = None,
) -> ScoreCard:
    m = measures
    face = m.get("face_share", 0.0)
    hero = m.get("hero_share", 0.0)
    layers = m.get("layer_count", 0.0)
    words = _words(design)
    feed_px = text_px * FEED_WIDTH / WIDTH

    # -- attention & focal hierarchy (20)
    a = _Tally("attention", "Attention & focal point", 20)
    dominant = max(face, hero)
    a.add(
        dominant >= 0.12,
        8,
        "One element clearly dominates the frame.",
        "Nothing is big enough to grab the eye; make the hero or the face bigger.",
        partial=dominant / 0.12 * 8,
    )
    a.add(
        layers <= 5,
        6,
        "Few elements: one idea.",
        f"{layers:.0f} elements compete for attention; remove some.",
        partial=max(0.0, 6 - (layers - 5) * 2),
    )
    a.add(
        abs(face - hero) >= 0.04 or hero == 0 or face == 0,
        6,
        "Clear hierarchy between face and object.",
        "Face and object are the same size: decide which one leads.",
        partial=3,
    )

    # -- concept clarity (15)
    c = _Tally("clarity", "Instant concept", 15)
    c.add(
        1 <= words <= 3,
        7,
        "1-3 words: read in a glance.",
        "Use 1-3 words." if words else "No words: the picture alone must explain the video.",
        partial=3 if words in (4, 5) else 1,
    )
    fmt = design.format
    signal = {
        ThumbnailFormat.RANKING: design.element(ElementKind.MYSTERY_BOX) is not None
        or design.element(ElementKind.RANK_BADGE) is not None
        or (
            design.caption is not None and any(ch.isdigit() for ch in "".join(design.caption.lines))
        ),
        ThumbnailFormat.MYSTERY: design.concealment is not Concealment.NONE
        or design.element(ElementKind.QUESTION) is not None
        or design.element(ElementKind.MYSTERY_BOX) is not None,
        ThumbnailFormat.COMPARISON: design.element(ElementKind.VERSUS) is not None,
        ThumbnailFormat.HAUL: design.element(ElementKind.PRICE_TAG) is not None
        or len(design.products) >= 2,
        ThumbnailFormat.TEST: design.element(ElementKind.WARNING) is not None
        or design.element(ElementKind.SPARKS) is not None,
    }.get(fmt, bool(design.products) or design.element(ElementKind.MYSTERY_BOX) is not None)
    c.add(
        signal,
        8,
        f"The {fmt.value} format is visible at once.",
        f"Nothing shows this is a {fmt.value} video (add its signature element).",
        partial=2,
    )

    # -- face & identity (15)
    f = _Tally("face", "Face & identity", 15)
    if reaction is None or design.reaction_id is None:
        f.add(
            False,
            0,
            "",
            "No face: the channel's thumbnails work best with your reaction.",
            partial=5,
        )
    else:
        f.add(
            0.12 <= face <= 0.34,
            5,
            "Face size reads on a phone.",
            "The face is too small." if face < 0.12 else "The face crowds out the content.",
            partial=2,
        )
        f.add(
            INTENSITY[reaction.expression] >= 2,
            4,
            f"Expressive reaction ({reaction.expression.value}).",
            "The expression is mild: a stronger reaction reads better small.",
            partial=1,
        )
        looking = facing(reaction)
        if design.mirror_reaction and looking in (Gaze.LEFT, Gaze.RIGHT):
            looking = Gaze.LEFT if looking is Gaze.RIGHT else Gaze.RIGHT
        want = Gaze.RIGHT if design.face_side is Side.LEFT else Gaze.LEFT
        f.add(
            looking is want or looking in (Gaze.CAMERA, Gaze.UP, Gaze.DOWN),
            3,
            "The reaction directs attention into the picture.",
            "The face looks out of the picture.",
            partial=0,
        )
        f.add(
            reaction.kind is ReactionKind.ORIGINAL or reaction.usable,
            3,
            "Identity: your own or approved picture."
            if reaction.kind is ReactionKind.ORIGINAL
            else "Identity: an approved generated picture.",
            "The generated reaction is not approved yet: check that it really looks like you.",
        )

    # -- composition & balance (15)
    p = _Tally("composition", "Composition & balance", 15)
    over = m.get("text_over_face", 0.0)
    p.add(
        over <= 0.45,
        4,
        "Words and face do not fight.",
        "The words cover too much of the face.",
        partial=2,
    )
    clear = True
    for name, box in boxes.items():
        important = name == "text" or name.startswith(("price", "rank", "warning"))
        if important and box[2] > TIMESTAMP_ZONE[0] and box[3] > TIMESTAMP_ZONE[1]:
            clear = False
    p.add(
        clear,
        3,
        "Nothing important under the duration chip.",
        "Something sits under YouTube's duration chip (bottom right).",
    )
    share = m.get("subject_share", 0.0)
    empty = m.get("empty_share", 0.0)
    p.add(
        share >= 0.30 and empty <= 0.40 and share <= 0.75,
        4,
        "Full frame: no empty black areas, not crowded.",
        f"{empty:.0%} of the frame is empty dark space: bigger subjects or a plate."
        if (share < 0.30 or empty > 0.40)
        else "The frame is crowded.",
        partial=1,
    )
    hero_name = next(
        (
            layer.name
            for layer in reversed(composition.layers)
            if layer.kind in (LayerKind.PRODUCT, LayerKind.MYSTERY_BOX)
        ),
        "",
    )
    hidden = sorted(
        k.split(":", 1)[1].split(":")[0]
        for k, v in m.items()
        if k.startswith("visible:") and v < _min_visible(k.split(":", 1)[1], hero_name)
    )
    p.add(
        not hidden,
        4,
        "Every element is fully in the frame and visible.",
        "Cut off or covered: " + ", ".join(hidden) + ".",
    )

    # -- object quality & integration (10)
    o = _Tally("object", "Object & integration", 10)
    has_object = bool(design.products) or any(
        layer.kind is LayerKind.MYSTERY_BOX for layer in composition.layers
    )
    if not has_object:
        o.add(False, 0, "", "No object: the face carries the picture alone.", partial=5)
    else:
        sep = m.get("hero_separation", 0.0)
        o.add(
            sep >= 0.3,
            6,
            "The hero separates from the background.",
            "The hero blends into the background (more glow or contrast).",
            partial=sep / 0.3 * 6,
        )
        o.add(
            hero >= 0.07,
            4,
            "The hero is big enough to recognise.",
            "The hero is small: recognisable at phone size?",
            partial=hero / 0.07 * 4,
        )

    # -- typography (10)
    t = _Tally("typography", "Typography", 10)
    if design.caption is None:
        t.add(False, 0, "", "No words.", partial=5)
    else:
        t.add(
            feed_px >= MIN_FEED_CAP_PX,
            6,
            f"Words {feed_px:.0f} px tall in the feed.",
            f"Words only {feed_px:.0f} px tall in the feed (want {MIN_FEED_CAP_PX}+): "
            "fewer letters.",
            partial=feed_px / MIN_FEED_CAP_PX * 6,
        )
        t.add(
            m.get("text_contrast", 0.0) >= 0.5,
            4,
            "Words stand out from what is behind them.",
            "Words lack contrast against the picture.",
            partial=2,
        )

    # -- colour & light (10)
    k = _Tally("colour", "Colour & light", 10)
    bg = m.get("background_luma", 0.0)
    k.add(
        0.03 <= bg <= 0.22,
        5,
        "Dark set: subjects pop.",
        "The background is too bright for the subjects to pop."
        if bg > 0.22
        else "The background is crushed black.",
        partial=2,
    )
    k.add(
        design.glow <= 0.75,
        3,
        "Blue glow kept subtle.",
        "The blue glow is strong; the brief asks for subtle.",
        partial=1,
    )
    k.add(
        design.intensity <= 0.9,
        2,
        "Natural punch.",
        "Subjects are pushed hard: watch skin tones.",
        partial=1,
    )

    # -- brand (5)
    b = _Tally("brand", "Channel brand", 5)
    b.add(True, 3, "Corner bars + grid background (always on).", "")
    b.add(
        design.accent in (Accent.YELLOW, Accent.RED),
        2,
        "Channel accent colour.",
        "Accent colour is not the channel's yellow/red.",
        partial=1,
    )

    cats = tuple(x.done() for x in (a, c, f, p, o, t, k, b))
    total = sum(x.points for x in cats)
    return ScoreCard(
        total=total,
        categories=cats,
        readable_small=design.caption is None or feed_px >= MIN_FEED_CAP_PX,
        strong_hook=signal and dominant >= 0.12,
    )
