"""The seven specialists' MEASURED reviews of a rendered thumbnail.

Each specialist reads the measurements of the finished pixels (``StudioRenderer`` measures:
shares of the frame, a 4x3 density grid, luminance and colour, downscaled readability) and the
drawn layer boxes - never the generation settings alone - and judges only its own field, with
its own criteria. Sizes are judged against the benchmark (the owner's reference) and the
design's intent (a face-led concept wants a bigger face than an object-led one), not against
one fixed rule for every format.

These are the objective half of the review; the vision half (one model call per specialist,
``application.review``) adds taste on top and is merged by the orchestrator.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Final

from media_house.modules.thumbnail_design.domain.benchmark import (
    GRID_LOOK_DARK_ALLOWANCE,
    Benchmark,
)
from media_house.modules.thumbnail_design.domain.composer import (
    HEIGHT,
    WIDTH,
    Composition,
    LayerKind,
)
from media_house.modules.thumbnail_design.domain.concepts import unsupported_words
from media_house.modules.thumbnail_design.domain.design import (
    Concealment,
    ElementKind,
    Emphasis,
    Side,
    TextPosition,
    ThumbnailDesign,
)
from media_house.modules.thumbnail_design.domain.formats import ThumbnailFormat
from media_house.modules.thumbnail_design.domain.reaction_library import (
    INTENSITY,
    Expression,
    Gaze,
    ReactionInfo,
    ReactionKind,
    facing,
)
from media_house.modules.thumbnail_design.domain.review import (
    GRID_COLS,
    GRID_ROWS,
    AgentReview,
    ComparisonRow,
    Dimension,
    Evidence,
    Fix,
    Issue,
    Reviewer,
    Severity,
    region_name,
)

Box = tuple[int, int, int, int]

FEED_WIDTH: Final = 320
TINY_WIDTH: Final = 160
#: Cap height (px) the words need in the 320 px feed / in a 160 px tile (sidebar, watch-next).
MIN_FEED_CAP: Final = 20
MIN_TINY_CAP: Final = 9
#: Head height (px) that still reads as a face in a 160 px tile.
MIN_TINY_HEAD: Final = 22
#: Expected head height and hero share against the benchmark, by the design's emphasis.
_HEAD_WANT: Final = {Emphasis.FACE: 0.95, Emphasis.BALANCED: 0.8, Emphasis.OBJECT: 0.5}
_HERO_WANT: Final = {Emphasis.FACE: 0.6, Emphasis.BALANCED: 0.85, Emphasis.OBJECT: 1.1}
#: A cell is "empty" when nothing is drawn there and it carries neither colour nor light.
_EMPTY_SUBJECT: Final = 0.08
_EMPTY_COLOUR: Final = 0.16
_EMPTY_LUMA: Final = 0.32
_TANGENT_PX: Final = 12


@dataclass(frozen=True, slots=True, kw_only=True)
class Inspection:
    """Everything the specialists may look at: the finished picture's facts and the design."""

    design: ThumbnailDesign
    composition: Composition
    measures: Mapping[str, float]
    #: Drawn boxes, as shown (``reaction:head`` = the head of the reaction).
    boxes: Mapping[str, Box]
    text_px: int
    reaction: ReactionInfo | None
    benchmark: Benchmark
    title: str = ""
    description: str = ""
    #: Layers and elements the owner asked for: fixes never remove them.
    protected: frozenset[str] = field(default_factory=frozenset)
    #: The words are the owner's own (not suggested): they are not checked against the title.
    own_words: bool = False

    def m(self, key: str, default: float = 0.0) -> float:
        return self.measures.get(key, default)

    @property
    def hero(self) -> str:
        return next(
            (
                layer.name
                for layer in reversed(self.composition.layers)
                if layer.kind in (LayerKind.PRODUCT, LayerKind.MYSTERY_BOX)
            ),
            "",
        )

    @property
    def head(self) -> Box | None:
        return self.boxes.get("reaction:head")

    @property
    def head_height(self) -> float:
        h = self.head
        return 0.0 if h is None else (min(h[3], HEIGHT) - max(h[1], 0)) / HEIGHT

    @property
    def head_area(self) -> float:
        h = self.head
        if h is None:
            return 0.0
        w = min(h[2], WIDTH) - max(h[0], 0)
        return max(0, w) * self.head_height * HEIGHT / (WIDTH * HEIGHT)

    @property
    def logo_share(self) -> float:
        b = self.boxes.get("logo")
        return 0.0 if b is None else _area(_clip(b)) / (WIDTH * HEIGHT)

    @property
    def minimal(self) -> bool:
        """An intentionally minimal concept (big object, few words, object-led)."""
        return self.design.emphasis is Emphasis.OBJECT and len(self.design.elements) == 0

    def cell(self, r: int, c: int, kind: str) -> float:
        return self.m(f"cell:{r}{c}:{kind}")

    def empty_cells(self) -> list[tuple[int, int]]:
        out = []
        for r in range(GRID_ROWS):
            for c in range(GRID_COLS):
                if (
                    self.cell(r, c, "subject") < _EMPTY_SUBJECT
                    and self.cell(r, c, "colour") < _EMPTY_COLOUR
                    and self.cell(r, c, "luma") < _EMPTY_LUMA
                ):
                    out.append((r, c))
        return out

    def supporting(self) -> int:
        d = self.design
        n = (1 if d.logo_id else 0) + len(d.elements) + len(d.stickers)
        return n + max(0, len(d.products) - 1)

    def interaction(self) -> bool:
        """Face and object interact: a pointing hand or gaze into the picture, or an arrow."""
        if self.design.element(ElementKind.ARROW) is not None:
            return True
        r = self.reaction
        if r is None:
            return False
        pointing = r.expression is Expression.POINTING or "point" in r.gesture
        return pointing and _looks_in(self.design, r)


def _area(b: Box) -> float:
    return max(0, b[2] - b[0]) * max(0, b[3] - b[1])


def _clip(b: Box) -> Box:
    return max(0, b[0]), max(0, b[1]), min(WIDTH, b[2]), min(HEIGHT, b[3])


def _cell_box(r: int, c: int) -> Box:
    w, h = WIDTH // GRID_COLS, HEIGHT // GRID_ROWS
    return c * w, r * h, (c + 1) * w, (r + 1) * h


def _where(b: Box) -> str:
    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    r = min(GRID_ROWS - 1, max(0, int(cy / HEIGHT * GRID_ROWS)))
    c = min(GRID_COLS - 1, max(0, int(cx / WIDTH * GRID_COLS)))
    return region_name(r, c)


def _looks_in(design: ThumbnailDesign, r: ReactionInfo) -> bool:
    looking = facing(r)
    if design.mirror_reaction and looking in (Gaze.LEFT, Gaze.RIGHT):
        looking = Gaze.LEFT if looking is Gaze.RIGHT else Gaze.RIGHT
    want = Gaze.RIGHT if design.face_side is Side.LEFT else Gaze.LEFT
    return looking is want


def _ratio(value: float, want: float) -> float:
    return 1.0 if want <= 0 else max(0.0, min(1.0, value / want))


def _label(layer: str) -> str:
    if layer.startswith("product:"):
        return "product"
    return layer.replace("_", " ")


class _Notes:
    def __init__(self, reviewer: Reviewer) -> None:
        self.reviewer = reviewer
        self.issues: list[Issue] = []

    def add(
        self,
        severity: Severity,
        dimension: Dimension,
        category: str,
        observation: str,
        problem: str,
        recommendation: str,
        *,
        expected: str = "",
        fix: Fix | None = None,
        layer: str = "",
        box: Box | None = None,
        location: str = "",
        amount: float = 0.0,
    ) -> None:
        self.issues.append(
            Issue(
                reviewer=self.reviewer,
                category=category,
                severity=severity,
                dimension=dimension,
                observation=observation,
                problem=problem,
                recommendation=recommendation,
                expected=expected,
                location=location or (_where(box) if box else ""),
                layer=layer,
                box=box,
                fix=fix,
                evidence=Evidence.MEASURED,
                amount=amount,
            )
        )

    def review(self, scores: Mapping[Dimension, float], summary: str) -> AgentReview:
        clean = {d: round(max(0.0, min(1.0, v)), 3) for d, v in scores.items()}
        return AgentReview(
            reviewer=self.reviewer, scores=clean, issues=tuple(self.issues), summary=summary
        )


# --- 1 · creative director --------------------------------------------------------------------


def creative_director(x: Inspection) -> AgentReview:
    """The whole picture: one idea, a story between face and object, finished, not generic."""
    n = _Notes(Reviewer.CREATIVE_DIRECTOR)
    d = x.design
    has_face = d.reaction_id is not None
    has_object = bool(d.products) or d.element(ElementKind.MYSTERY_BOX) is not None
    pattern = sum((has_face, has_object, d.caption is not None))
    if not has_face and not has_object:
        n.add(
            Severity.CRITICAL,
            Dimension.CONCEPT,
            "no_subject",
            "Neither a face nor an object is in the picture.",
            "Without a subject the thumbnail has no visual hook at all.",
            "Add your reaction and the product the video is about.",
        )
    elif pattern < 3 and not x.minimal:
        missing = [
            w
            for w, ok in (
                ("your reaction", has_face),
                ("the object", has_object),
                ("words", d.caption is not None),
            )
            if not ok
        ]
        n.add(
            Severity.MEDIUM,
            Dimension.CONCEPT,
            "pattern_incomplete",
            f"The picture lacks {' and '.join(missing)}.",
            "Face + one clear object + 1-3 words is the channel's strongest pattern and the "
            "reference's.",
            f"Add {' and '.join(missing)}.",
        )
    judge = d.element(ElementKind.VERSUS) is not None  # in a VS the face judges, not points
    if has_face and has_object and not judge and not x.interaction():
        n.add(
            Severity.MEDIUM,
            Dimension.CONCEPT,
            "no_interaction",
            "Face and object sit side by side without touching each other's story.",
            "In the reference the hand points at the product: the eye travels face -> object. "
            "Without that link the picture reads as two stickers.",
            "Point at the object (arrow, or a pointing pose).",
            expected="The viewer's eye goes from your face straight to the object.",
            fix=Fix.ADD_ARROW,
            layer="arrow",
            box=x.boxes.get(x.hero),
        )
    hero_lum, bg_lum = x.m("hero_luma"), x.m("background_luma")
    if has_object and hero_lum and hero_lum < bg_lum + 0.12:
        n.add(
            Severity.MEDIUM,
            Dimension.CONCEPT,
            "hero_not_lit",
            f"The object ({hero_lum:.0%} light) is barely brighter than the set ({bg_lum:.0%}).",
            "The promise of the video should be the brightest thing in the picture.",
            "Put more light behind the object.",
            fix=Fix.MORE_PUNCH,
            layer=x.hero,
            box=x.boxes.get(x.hero),
        )
    supporting = x.supporting() + (1 if d.element(ElementKind.SPARKS) else 0)
    if has_object and supporting == 0 and not x.minimal:
        n.add(
            Severity.MEDIUM,
            Dimension.RICHNESS,
            "generic",
            "Only face, object and words: no shop logo, no bursts, no format element.",
            "The reference supports its hero with a logo and colourful bursts; without them "
            "it looks like a generic AI collage.",
            "Add the bursts around the object (fireworks channel) or the shop logo.",
            fix=Fix.ADD_BURSTS,
            layer="sparks",
        )
    concept = 1.0 - 0.18 * sum(1 for i in n.issues if i.dimension is Dimension.CONCEPT)
    richness = min(1.0, 0.55 + 0.12 * supporting) - 0.15 * len(x.empty_cells()) / 4
    return n.review(
        {Dimension.CONCEPT: concept, Dimension.RICHNESS: richness},
        "One idea, face and object interacting, the hero lit."
        if not n.issues
        else f"{len(n.issues)} concept problem(s).",
    )


# --- 2 · composition & spatial design ---------------------------------------------------------


def composition(x: Inspection) -> AgentReview:
    n = _Notes(Reviewer.COMPOSITION)
    d, b = x.design, x.benchmark
    face_score = obj_score = 1.0
    if d.reaction_id is not None and x.head is not None:
        want = b.head_height * _HEAD_WANT[d.emphasis]
        have = x.head_height
        face_score = _ratio(have, want)
        if have < want * 0.75:
            sev = Severity.CRITICAL if have < want * 0.4 else Severity.HIGH
            n.add(
                sev,
                Dimension.FACE,
                "face_small",
                f"The head is {have:.0%} of the frame height (about {x.head_area:.0%} of the "
                f"area); for this concept about {want:.0%} is right (reference "
                f"{b.head_height:.0%}).",
                "The face is the emotional anchor; small, it stops reading on a phone.",
                "Make the face significantly bigger.",
                expected="The expression reads at a glance in the feed.",
                fix=Fix.ENLARGE_FACE,
                layer="reaction",
                box=x.head,
                amount=want / max(have, 1e-3),
            )
    hero = x.hero
    if hero:
        want = b.hero_share * _HERO_WANT[d.emphasis] * (0.7 if len(d.products) >= 2 else 1.0)
        have = x.m("hero_share")
        obj_score = _ratio(have, want)
        if have < want * 0.7:
            sev = Severity.CRITICAL if have < want * 0.3 else Severity.HIGH
            n.add(
                sev,
                Dimension.OBJECT,
                "object_small",
                f"The main object covers {have:.0%} of the frame; this concept wants about "
                f"{want:.0%} (reference {b.hero_share:.0%}).",
                "It is not dominant enough to carry the video's promise.",
                "Enlarge the main object and give it the centre of the content side.",
                expected="The object is recognisable at phone size.",
                fix=Fix.ENLARGE_HERO,
                layer=hero,
                box=x.boxes.get(hero),
                amount=(want / max(have, 1e-4)) ** 0.5,
            )
    # competing focal points: logo as big as the hero, or three equal weights
    logo, hero_share = x.logo_share, x.m("hero_share")
    if logo and hero_share and logo >= hero_share * 0.75:
        n.add(
            Severity.MEDIUM,
            Dimension.COMPOSITION,
            "logo_competes",
            f"The logo ({logo:.0%}) is nearly as big as the main object ({hero_share:.0%}).",
            "Two equal weights split the eye; the reference's logo is less than half its hero.",
            "Make the logo smaller so the object leads.",
            fix=Fix.SHRINK_LOGO,
            layer="logo",
            box=x.boxes.get("logo"),
        )
    # cut off by the frame, glued to the edge, or covered
    for layer in x.composition.layers:
        name = layer.name
        box = x.boxes.get(name)
        visible = x.measures.get(f"visible:{name}")
        if box is None or visible is None:
            continue
        cut = box[0] < 0 or box[1] < 0 or box[2] > WIDTH or box[3] > HEIGHT
        floor = 0.5 if (name.startswith("product:") and name != hero) else 0.95
        if not cut and name == hero:
            floor = 0.75  # words over the hero's foot are the reference's layering
        if name == "logo" and not cut:
            floor = 0.7  # the hero may overlap the logo's foot (TOP 10 look), not more
        if visible < floor:
            sev = Severity.HIGH if name == hero or visible < 0.6 else Severity.MEDIUM
            what = "cut by the frame edge" if cut else "covered by another layer"
            n.add(
                sev,
                Dimension.COMPOSITION,
                "cut_off" if cut else "covered",
                f"The {_label(name)} is {what}: only {visible:.0%} of it shows.",
                "Cropped or hidden elements look accidental and unfinished.",
                "Bring it fully inside the frame."
                if cut
                else "Move it out from under the layer that hides it.",
                fix=Fix.BRING_INSIDE if cut else Fix.UNCOVER,
                layer=name,
                box=_clip(box),
            )
        elif (
            not cut and layer.kind is not LayerKind.REACTION and layer.kind is not LayerKind.SPARKS
        ):
            gaps = (box[0], box[1], WIDTH - box[2], HEIGHT - box[3])
            if any(0 <= g < _TANGENT_PX for g in gaps):
                n.add(
                    Severity.LOW,
                    Dimension.COMPOSITION,
                    "tangent",
                    f"The {_label(name)} just touches the frame edge.",
                    "An edge that kisses the frame is an unintentional tangency: it looks cramped.",
                    "Either let it bleed clearly or give it air.",
                    fix=Fix.BRING_INSIDE,
                    layer=name,
                    box=box,
                )
    for name in [k.removeprefix("bar:") for k in x.measures if k.startswith("bar:")]:
        share = x.m(f"bar:{name}")
        if share > 0.02:
            n.add(
                Severity.MEDIUM if share > 0.06 else Severity.LOW,
                Dimension.COMPOSITION,
                "bar_collision",
                f"The silver corner bar runs across {share:.0%} of the {_label(name)}.",
                "Two graphic elements fighting for the same corner look accidental and cramped.",
                "Move it clear of the bar.",
                fix=Fix.CLEAR_BAR,
                layer=name,
                box=x.boxes.get(name),
            )
    over = x.m("text_over_face")
    if over > 0.3:
        n.add(
            Severity.HIGH,
            Dimension.COMPOSITION,
            "words_on_face",
            f"{over:.0%} of the words lie on the head.",
            "Words over the face kill the expression and the word.",
            "Move the words to the other edge.",
            fix=Fix.MOVE_WORDS,
            layer="text",
            box=x.boxes.get("text"),
        )
    head = x.head
    if head is not None:
        for layer in x.composition.layers:
            if layer.kind in (
                LayerKind.QUESTION,
                LayerKind.ARROW,
                LayerKind.PRICE_TAG,
                LayerKind.RANK_BADGE,
                LayerKind.WARNING,
                LayerKind.STICKER,
            ):
                box = x.boxes.get(layer.name)
                if box is None:
                    continue
                inter = _area(
                    (
                        max(box[0], head[0]),
                        max(box[1], head[1]),
                        min(box[2], head[2]),
                        min(box[3], head[3]),
                    )
                )
                if inter > 0.12 * _area(head):
                    n.add(
                        Severity.MEDIUM,
                        Dimension.COMPOSITION,
                        "element_on_face",
                        f"The {_label(layer.name)} overlaps the face.",
                        "An element on the face reads as a mistake, not as layering.",
                        "Move it off the face.",
                        fix=Fix.UNCOVER,
                        layer=layer.name,
                        box=box,
                    )
    comp_score = 1.0 - sum(
        {Severity.CRITICAL: 0.4, Severity.HIGH: 0.22, Severity.MEDIUM: 0.12, Severity.LOW: 0.04}[
            i.severity
        ]
        for i in n.issues
        if i.dimension is Dimension.COMPOSITION
    )
    return n.review(
        {
            Dimension.COMPOSITION: comp_score,
            Dimension.FACE: face_score,
            Dimension.OBJECT: obj_score,
        },
        "Clear hierarchy, nothing cut or glued to the edges."
        if not n.issues
        else f"{len(n.issues)} spatial problem(s).",
    )


# --- 3 · visual density & richness ------------------------------------------------------------


def density(x: Inspection) -> AgentReview:
    n = _Notes(Reviewer.DENSITY)
    d, b = x.design, x.benchmark
    empty = x.empty_cells()
    allowed = 1 if x.minimal else 0  # a minimal concept may keep one calm region
    if len(empty) > allowed:
        sev = Severity.MEDIUM if len(empty) >= 2 else Severity.LOW
        for r, c in empty:
            name = region_name(r, c)
            chip = r == GRID_ROWS - 1 and c == GRID_COLS - 1  # YouTube's duration chip sits here
            n.add(
                Severity.LOW if chip else sev,
                Dimension.RICHNESS,
                "empty_region",
                f"The {name} region holds no subject, almost no colour "
                f"({x.cell(r, c, 'colour'):.2f}) and little light ({x.cell(r, c, 'luma'):.0%}).",
                "It reads as unfinished dark space, not as intended negative space - the "
                "reference has no such region.",
                "Extend the object or the bursts into it, or bring the set's light there.",
                expected="Every region carries something that belongs to the idea.",
                fix=Fix.FILL_EMPTY,
                location=name,
                box=_cell_box(r, c),
            )
        if len(empty) >= 4:
            n.add(
                Severity.HIGH,
                Dimension.RICHNESS,
                "underdeveloped",
                f"{len(empty)} of {GRID_ROWS * GRID_COLS} regions are empty.",
                "The thumbnail feels empty and cheap next to the reference.",
                "Bigger subjects and colourful bursts around the object.",
                fix=Fix.ADD_BURSTS,
                layer="sparks",
            )
    dark = x.m("dark_share")
    limit = b.dark_share + GRID_LOOK_DARK_ALLOWANCE
    has_bursts = d.element(ElementKind.SPARKS) is not None
    if dark > limit:
        n.add(
            Severity.HIGH if dark > 2 * limit else Severity.MEDIUM,
            Dimension.RICHNESS,
            "too_dark",
            f"{dark:.0%} of the frame is near-black (reference {b.dark_share:.0%}; the grid look "
            f"allows about {limit:.0%}).",
            "Large black areas carry no information and flatten the depth.",
            "Bring colourful light into the set (bursts, glow behind the object)."
            if not has_bursts
            else "More light behind the object.",
            fix=Fix.ADD_BURSTS if not has_bursts else Fix.MORE_PUNCH,
            layer="sparks" if not has_bursts else x.hero,
        )
    colour = x.m("colourfulness")
    if colour < b.colourfulness * 0.8:
        n.add(
            Severity.HIGH if colour < b.colourfulness * 0.5 else Severity.MEDIUM,
            Dimension.RICHNESS,
            "flat_colour",
            f"Colourfulness {colour:.2f} against the reference's {b.colourfulness:.2f}.",
            "The picture looks grey-blue and flat; the reference lives from gold and magenta "
            "light against blue.",
            "Colourful firework bursts around the object." if not has_bursts else "More punch.",
            fix=Fix.ADD_BURSTS if not has_bursts else Fix.MORE_PUNCH,
            layer="sparks" if not has_bursts else x.hero,
        )
    layers = int(x.m("layer_count"))
    if layers >= 8:
        n.add(
            Severity.HIGH if layers >= 9 else Severity.MEDIUM,
            Dimension.RICHNESS,
            "overloaded",
            f"{layers} separate elements compete.",
            "Rich is not the same as crowded: the idea gets lost.",
            "Remove what does not serve the idea.",
            fix=Fix.SIMPLIFY,
        )
    richness, clarity, cohesion = quality(x)
    return n.review(
        {Dimension.RICHNESS: richness},
        f"Richness {richness:.0%}, clarity {clarity:.0%}, cohesion {cohesion:.0%}; "
        f"{len(empty)} empty region(s).",
    )


def quality(x: Inspection) -> tuple[float, float, float]:
    """(richness, clarity, cohesion), each 0..1 (owner brief sec. 8: all three must be high)."""
    b = x.benchmark
    empty = len(x.empty_cells())
    support = x.supporting() + (1 if x.design.element(ElementKind.SPARKS) else 0)
    richness = (
        0.35 * _ratio(x.m("colourfulness"), b.colourfulness)
        + 0.30 * (1 - empty / (GRID_ROWS * GRID_COLS))
        + 0.20 * _ratio(support, b.supporting)
        + 0.15 * _ratio(b.dark_share + GRID_LOOK_DARK_ALLOWANCE, max(x.m("dark_share"), 1e-3))
    )
    layers = x.m("layer_count")
    dominant = max(x.m("hero_share"), x.head_area * 1.6)
    feed = x.text_px * FEED_WIDTH / WIDTH
    clarity = (
        0.40 * max(0.0, 1 - max(0.0, layers - 6) * 0.15)
        + 0.30 * _ratio(dominant, 0.12)
        + 0.30 * (1.0 if x.design.caption is None else _ratio(feed, MIN_FEED_CAP))
    )
    hidden = sum(1 for k, v in x.measures.items() if k.startswith("visible:") and v < 0.5)
    cohesion = (
        0.40 * _ratio(x.m("hero_separation", 0.3), 0.45)
        + 0.30 * (1.0 if x.design.caption is None else _ratio(x.m("text_contrast"), 0.55))
        + 0.30 * max(0.0, 1 - 0.3 * hidden)
    )
    return min(1.0, richness), min(1.0, clarity), min(1.0, cohesion)


# --- 4 · typography & graphic design ----------------------------------------------------------


def typography(x: Inspection) -> AgentReview:
    n = _Notes(Reviewer.TYPOGRAPHY)
    d, b = x.design, x.benchmark
    text_box = x.boxes.get("text")
    if d.caption is None:
        if not x.minimal:
            n.add(
                Severity.MEDIUM,
                Dimension.TYPOGRAPHY,
                "no_words",
                "There are no words in the picture.",
                "The reference adds one word the title does not say; it frames the picture.",
                "Add 1-2 words that add to the title instead of repeating it.",
            )
        return n.review({Dimension.TYPOGRAPHY: 0.7}, "No words.")
    feed = x.text_px * FEED_WIDTH / WIDTH
    cap_share = x.text_px / HEIGHT
    size_score = min(_ratio(feed, MIN_FEED_CAP), _ratio(cap_share, b.text_cap * 0.85))
    if feed < MIN_FEED_CAP:
        n.add(
            Severity.CRITICAL if feed < 14 else Severity.HIGH,
            Dimension.TYPOGRAPHY,
            "words_unreadable",
            f"The capitals are {feed:.0f} px tall in the 320 px feed (need {MIN_FEED_CAP}+).",
            "Words that cannot be read on a phone are noise.",
            "Bigger words (fewer letters per line if they are yours to change).",
            fix=Fix.ENLARGE_WORDS,
            layer="text",
            box=text_box,
        )
    elif cap_share < b.text_cap * 0.85:
        n.add(
            Severity.HIGH if cap_share < b.text_cap * 0.6 else Severity.MEDIUM,
            Dimension.TYPOGRAPHY,
            "words_small",
            f"Cap height {cap_share:.0%} of the frame; the reference's word is {b.text_cap:.0%}.",
            "Small words look like a caption, not like a designed headline.",
            "Make the words bigger; let them overlap the object's foot like the reference.",
            fix=Fix.ENLARGE_WORDS,
            layer="text",
            box=text_box,
        )
    if text_box is not None and (
        text_box[0] <= 2 or text_box[2] >= WIDTH - 2 or text_box[3] >= HEIGHT - 2
    ):
        n.add(
            Severity.HIGH,
            Dimension.TYPOGRAPHY,
            "words_cut",
            "The words run into the frame edge (letters or the band are cut off).",
            "Cut-off type looks like a mistake and loses letters on every screen.",
            "Make the words smaller or shorter so they sit inside the frame.",
            fix=Fix.SHRINK_WORDS,
            layer="text",
            box=text_box,
        )
    contrast = x.m("text_contrast")
    if contrast < 0.5:
        band = d.text_position is TextPosition.BOTTOM and not d.text_band
        n.add(
            Severity.HIGH,
            Dimension.TYPOGRAPHY,
            "words_low_contrast",
            f"The words separate weakly from what is behind them ({contrast:.0%}).",
            "Low-contrast type looks cheap and fails at small size.",
            "Put the brush band behind them." if band else "Move them onto a calmer area.",
            fix=Fix.TEXT_BAND if band else Fix.MOVE_WORDS,
            layer="text",
            box=text_box,
        )
    words = sum(len(line.split()) for line in d.caption.lines)
    if words > 3:
        n.add(
            Severity.MEDIUM,
            Dimension.TYPOGRAPHY,
            "too_many_words",
            f"{words} words.",
            "More than three words are not read in a glance.",
            "Cut to 1-3 words (the reference uses one).",
        )
    if not d.caption.accent:
        n.add(
            Severity.LOW,
            Dimension.TYPOGRAPHY,
            "no_accent",
            "All words are one colour.",
            "One accent part (reference: FEUER white, WERK yellow) gives the line a hierarchy "
            "and looks designed.",
            "Mark the strongest word or syllable as the accent.",
        )
    width = 0.0 if text_box is None else (text_box[2] - text_box[0]) / WIDTH
    score = 0.55 * size_score + 0.35 * _ratio(contrast, 0.55) + 0.10 * (1.0 if words <= 3 else 0.5)
    return n.review(
        {Dimension.TYPOGRAPHY: score},
        f"Caps {feed:.0f} px in the feed, {width:.0%} of the width, contrast {contrast:.0%}.",
    )


# --- 5 · light, colour & integration ----------------------------------------------------------


def lighting(x: Inspection) -> AgentReview:
    n = _Notes(Reviewer.LIGHTING)
    d = x.design
    sep = x.m("hero_separation", 1.0)
    hero = x.hero
    if hero and sep < 0.45:
        n.add(
            Severity.HIGH if sep < 0.3 else Severity.MEDIUM,
            Dimension.OBJECT,
            "hero_blends",
            f"The object separates weakly from its surroundings ({sep:.0%}).",
            "Without a light edge or back light it sinks into the background: no depth.",
            "More back light and contrast around the object.",
            fix=Fix.MORE_PUNCH,
            layer=hero,
            box=x.boxes.get(hero),
        )
    face_l = x.m("face_luma")
    if d.reaction_id is not None and 0 < face_l < 0.33:
        n.add(
            Severity.MEDIUM,
            Dimension.LIGHTING,
            "face_dark",
            f"The face is dark ({face_l:.0%} light).",
            "A dim face loses its expression and looks pasted in.",
            "Lift the face (more punch).",
            fix=Fix.MORE_PUNCH,
            layer="reaction",
            box=x.head,
        )
    if d.intensity > 0.9:
        n.add(
            Severity.MEDIUM,
            Dimension.LIGHTING,
            "pushed",
            f"Subjects are pushed to {d.intensity:.0%} punch.",
            "Over-processed skin and product colours look cheap (do not destroy good media).",
            "Calmer.",
            fix=Fix.CALMER,
        )
    elif d.glow > 0.75:
        n.add(
            Severity.LOW,
            Dimension.COLOUR,
            "glow_strong",
            f"The blue glow is at {d.glow:.0%}.",
            "The channel's look asks for a subtle glow.",
            "Calmer glow.",
            fix=Fix.CALMER,
        )
    bg = x.m("background_luma")
    if bg < 0.03:
        n.add(
            Severity.MEDIUM,
            Dimension.LIGHTING,
            "crushed",
            f"The set is crushed black ({bg:.0%}).",
            "No set light = no depth layer behind the subjects.",
            "More light in the set.",
            fix=Fix.MORE_PUNCH,
        )
    warm, cool = x.m("hero_warmth"), x.m("background_cool")
    if hero and warm < 0.02 and cool < 0.02:
        n.add(
            Severity.LOW,
            Dimension.COLOUR,
            "no_temperature_contrast",
            "Object and set have the same colour temperature.",
            "The reference's warm gold against cool blue gives depth and pop.",
            "Warm light (bursts) behind the object.",
            fix=Fix.ADD_BURSTS,
            layer="sparks",
        )
    lighting_score = (
        0.5 * _ratio(sep, 0.45)
        + 0.25 * (1.0 if d.reaction_id is None else _ratio(face_l, 0.4))
        + 0.25 * (1.0 if bg >= 0.03 else 0.5)
    )
    colour_score = 0.6 * _ratio(x.m("colourfulness"), x.benchmark.colourfulness) + 0.4 * (
        1.0 if (warm >= 0.02 or cool >= 0.02) else 0.5
    )
    return n.review(
        {
            Dimension.LIGHTING: lighting_score - (0.15 if d.intensity > 0.9 else 0.0),
            Dimension.COLOUR: colour_score,
            Dimension.OBJECT: _ratio(sep, 0.45),
        },
        f"Object separation {sep:.0%}, face light {face_l:.0%}, set {bg:.0%}.",
    )


# --- 6 · mobile & small-scale readability -----------------------------------------------------


def mobile(x: Inspection) -> AgentReview:
    n = _Notes(Reviewer.MOBILE)
    d = x.design
    scores: list[float] = []
    if d.caption is not None:
        tiny = x.text_px * TINY_WIDTH / WIDTH
        scores.append(_ratio(tiny, MIN_TINY_CAP))
        if tiny < MIN_TINY_CAP:
            n.add(
                Severity.HIGH,
                Dimension.MOBILE,
                "words_vanish_small",
                f"At 160 px wide the capitals are {tiny:.1f} px tall.",
                "In the sidebar / watch-next tile the words turn into a smear.",
                "Bigger words.",
                fix=Fix.ENLARGE_WORDS,
                layer="text",
                box=x.boxes.get("text"),
            )
    if d.reaction_id is not None and x.head is not None and d.emphasis is not Emphasis.OBJECT:
        head_px = x.head_height * HEIGHT * TINY_WIDTH / WIDTH
        scores.append(_ratio(head_px, MIN_TINY_HEAD))
        if head_px < MIN_TINY_HEAD:
            n.add(
                Severity.HIGH,
                Dimension.MOBILE,
                "face_vanishes_small",
                f"At 160 px wide the head is {head_px:.0f} px tall.",
                "The expression cannot be read in a small tile.",
                "Enlarge the face.",
                fix=Fix.ENLARGE_FACE,
                layer="reaction",
                box=x.head,
            )
    hero = x.hero
    if hero:
        tiny_contrast = x.m("mobile_hero_contrast", 1.0)
        scores.append(_ratio(tiny_contrast, 0.2))
        if x.m("hero_share") < 0.06:
            n.add(
                Severity.HIGH,
                Dimension.MOBILE,
                "object_vanishes_small",
                f"The object is {x.m('hero_share'):.0%} of the frame: a few pixels at 160 px.",
                "The focal point does not survive downscaling.",
                "Enlarge the object.",
                fix=Fix.ENLARGE_HERO,
                layer=hero,
                box=x.boxes.get(hero),
            )
        elif tiny_contrast < 0.2:
            n.add(
                Severity.MEDIUM,
                Dimension.MOBILE,
                "object_mush_small",
                f"At 160 px the object's contrast to its surroundings is {tiny_contrast:.0%}.",
                "Small, it merges with the background.",
                "More separation around the object.",
                fix=Fix.MORE_PUNCH,
                layer=hero,
                box=x.boxes.get(hero),
            )
    layers = x.m("layer_count")
    if layers >= 7:
        scores.append(max(0.0, 1 - (layers - 6) * 0.2))
        n.add(
            Severity.MEDIUM,
            Dimension.MOBILE,
            "noise_small",
            f"{layers:.0f} elements at 160 px.",
            "Secondary elements turn into noise in a small tile.",
            "Fewer, bigger elements.",
            fix=Fix.SIMPLIFY,
        )
    score = min(scores) if scores else 0.8
    return n.review({Dimension.MOBILE: score}, "Checked at 320 and 160 px wide.")


# --- 7 · YouTube packaging --------------------------------------------------------------------


_SIGNATURE: Final = {
    ThumbnailFormat.RANKING: "a rank badge, TOP N or the secret box",
    ThumbnailFormat.MYSTERY: "a hidden object or a question mark",
    ThumbnailFormat.COMPARISON: "VS between the two products",
    ThumbnailFormat.TEST: "a warning sign",
}


def _signature(d: ThumbnailDesign) -> bool:
    has = {
        ThumbnailFormat.RANKING: d.element(ElementKind.MYSTERY_BOX) is not None
        or d.element(ElementKind.RANK_BADGE) is not None
        or (d.caption is not None and any(ch.isdigit() for ch in "".join(d.caption.lines))),
        ThumbnailFormat.MYSTERY: d.concealment is not Concealment.NONE
        or d.element(ElementKind.QUESTION) is not None
        or d.element(ElementKind.MYSTERY_BOX) is not None,
        ThumbnailFormat.COMPARISON: d.element(ElementKind.VERSUS) is not None,
        ThumbnailFormat.TEST: d.element(ElementKind.WARNING) is not None
        or d.element(ElementKind.SPARKS) is not None,
    }
    return has.get(d.format, True)


def packaging(x: Inspection) -> AgentReview:
    n = _Notes(Reviewer.PACKAGING)
    d = x.design
    if not _signature(d):
        possible = d.format is not ThumbnailFormat.COMPARISON or len(d.products) >= 2
        n.add(
            Severity.HIGH,
            Dimension.CONCEPT,
            "format_invisible",
            f"Nothing shows this is a {d.format.value} video.",
            f"A viewer should see the format at once ({_SIGNATURE[d.format]}).",
            f"Add {_SIGNATURE[d.format]}."
            if possible
            else "Show both products with VS (the 'Versus' concept).",
            fix=Fix.ADD_SIGNATURE if possible else None,
        )
    if d.format is ThumbnailFormat.MYSTERY and d.concealment is Concealment.NONE and d.products:
        n.add(
            Severity.HIGH,
            Dimension.CONCEPT,
            "no_gap",
            "The mystery object is shown in full.",
            "The information gap (what is it?) is the click; showing everything closes it.",
            "Hide the object (darken or silhouette).",
            fix=Fix.MORE_MYSTERY,
            layer=x.hero,
        )
    r = x.reaction
    if r is not None and d.reaction_id is not None:
        if INTENSITY[r.expression] < 2:
            n.add(
                Severity.MEDIUM,
                Dimension.FACE,
                "mild_reaction",
                f"The reaction is {r.expression.value}.",
                "A mild face gives no emotional stakes.",
                "A stronger reaction from your library.",
                fix=Fix.STRONGER_REACTION,
                layer="reaction",
                box=x.head,
            )
        looking = facing(r)
        if looking in (Gaze.LEFT, Gaze.RIGHT) and not _looks_in(d, r):
            n.add(
                Severity.HIGH,
                Dimension.FACE,
                "looks_out",
                "Your face looks out of the picture.",
                "The viewer follows your gaze - out of the thumbnail.",
                "Turn the reaction towards the object.",
                fix=Fix.FACE_INTO_PICTURE,
                layer="reaction",
                box=x.head,
            )
        if r.kind is ReactionKind.GENERATED and not r.usable:
            n.add(
                Severity.HIGH,
                Dimension.FACE,
                "unapproved_face",
                "The generated reaction is not approved yet.",
                "It may not look like you.",
                "Approve it in My reactions (or pick another).",
            )
    if d.caption is not None and x.title:
        caption = {w.strip(".,!?").casefold() for line in d.caption.lines for w in line.split()}
        title = {w.strip(".,!?:").casefold() for w in x.title.split()}
        if len(caption) >= 2 and caption <= title:
            n.add(
                Severity.LOW,
                Dimension.RELEVANCE,
                "repeats_title",
                "The words only repeat the title.",
                "Title and thumbnail should add to each other (the reference adds FEUERWERK "
                "to a title about the product).",
                "Words that add an idea the title does not say.",
            )
        claims = unsupported_words(d.caption, f"{x.title} {x.description}")
        if claims and not x.own_words:
            n.add(
                Severity.HIGH,
                Dimension.RELEVANCE,
                "unsupported_claim",
                "Words the title does not support: " + ", ".join(claims) + ".",
                "A promise the video cannot keep is misleading clickbait.",
                "Only keep them if the video really shows it.",
            )
    concept = 1.0 - 0.25 * sum(1 for i in n.issues if i.dimension is Dimension.CONCEPT)
    relevance = 1.0 - 0.2 * sum(1 for i in n.issues if i.dimension is Dimension.RELEVANCE)
    face = 1.0 - 0.25 * sum(1 for i in n.issues if i.dimension is Dimension.FACE)
    scores = {Dimension.CONCEPT: concept, Dimension.RELEVANCE: relevance}
    if d.reaction_id is not None:
        scores[Dimension.FACE] = face
    return n.review(scores, "Format, curiosity gap, stakes and honesty checked.")


SPECIALISTS: Final = (
    creative_director,
    composition,
    density,
    typography,
    lighting,
    mobile,
    packaging,
)


def measured_reviews(x: Inspection) -> tuple[AgentReview, ...]:
    """All seven measured reviews, each computed on its own (no shared conclusions)."""
    return tuple(specialist(x) for specialist in SPECIALISTS)


# --- the reference comparison -----------------------------------------------------------------


def compare(x: Inspection) -> tuple[ComparisonRow, ...]:
    """Where the picture is weaker than the benchmark, aspect by aspect (quality, not likeness)."""
    b = x.benchmark
    support = x.supporting() + (1 if x.design.element(ElementKind.SPARKS) else 0)
    rows: list[tuple[str, float, float, str]] = [
        (
            "Colour richness",
            b.colourfulness,
            x.m("colourfulness"),
            "colourful light (bursts, warm glow) around the object",
        ),
        ("Detail density", b.detail_mean, x.m("detail_mean"), "meaningful detail in more regions"),
        (
            "Lit set (1 - near-black)",
            1 - b.dark_share,
            1 - x.m("dark_share"),
            "less black, more set light",
        ),
        ("Object prominence", b.hero_share, x.m("hero_share"), "a bigger main object"),
        ("Typography size", b.text_cap, x.text_px / HEIGHT, "bigger words"),
        (
            "Supporting elements",
            float(b.supporting),
            float(support),
            "meaningful secondary elements",
        ),
    ]
    if x.design.reaction_id is not None:
        rows.insert(3, ("Face prominence", b.head_height, x.head_height, "a bigger face"))
    if x.hero:
        rows.append(("Object separation", 0.45, x.m("hero_separation"), "light behind the object"))
    out = []
    for aspect, ref, pic, gap in rows:
        ratio = pic / ref if ref > 0 else 1.0
        verdict = "weaker" if ratio < 0.85 else ("stronger" if ratio > 1.15 else "on par")
        out.append(
            ComparisonRow(
                aspect=aspect,
                reference=ref,
                picture=pic,
                ratio=ratio,
                verdict=verdict,
                gap=f"Needs {gap}." if verdict == "weaker" else "",
            )
        )
    return tuple(out)


def protected_of(design: ThumbnailDesign) -> frozenset[str]:
    """What the design had when the review began: the owner's requirements (never removed)."""
    names = {f"element:{e.kind.value}" for e in design.elements}
    names |= {f"product:{p}" for p in design.products}
    names |= {f"sticker:{s}" for s in design.stickers}
    if design.logo_id:
        names.add("logo")
    if design.reaction_id:
        names.add("reaction")
    if design.caption is not None:
        names.add("caption")
    return frozenset(names)


def describe_layers(x: Inspection) -> list[dict[str, object]]:
    """The drawn layers for a vision reviewer (names it can refer to; no scores)."""
    out: list[dict[str, object]] = []
    for name, box in x.boxes.items():
        if name.startswith("sparks"):
            continue
        out.append({"layer": name, "box": list(box), "region": _where(box)})
    return out
