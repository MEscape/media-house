"""The creative director: a video idea -> three genuinely different thumbnail concepts.

Deterministic rules first (they always work, offline): each format has a reference-style concept
(face + hero + big words on the brush band), a minimal one (one enormous object, few words) and
a format twist (ranking: TOP N + the secret box; mystery: the silhouette; comparison: VS; ...).
An optional AI advice (headline words, hook) is merged in only where it passes the same rules as
the owner's own words; nothing the advice says can break a design.

Refinements change ONE thing of a design (stronger reaction, bigger object, more mystery, less
clutter, ...); variations are a set of refinements of the chosen design.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from enum import StrEnum
from typing import Final

from media_house.modules.thumbnail_design.domain.brief import upper
from media_house.modules.thumbnail_design.domain.design import (
    Accent,
    Caption,
    Concealment,
    Element,
    ElementKind,
    Emphasis,
    Side,
    TextPosition,
    ThumbnailDesign,
)
from media_house.modules.thumbnail_design.domain.formats import (
    FormatGuess,
    ThumbnailFormat,
    detect_format,
    strategy,
)
from media_house.modules.thumbnail_design.domain.reaction_library import (
    INTENSITY,
    Expression,
    ReactionInfo,
    ReactionNeed,
    pick_reaction,
)
from media_house.shared.errors import InvariantViolation

_STOP: Final = frozenset(
    [
        "der",
        "die",
        "das",
        "und",
        "oder",
        "für",
        "mit",
        "von",
        "im",
        "in",
        "am",
        "an",
        "auf",
        "aus",
        "bei",
        "den",
        "dem",
        "des",
        "ein",
        "eine",
        "einer",
        "ist",
        "sind",
        "du",
        "ich",
        "wir",
        "ihr",
        "es",
        "so",
        "wie",
        "was",
        "wer",
        "man",
        "mal",
        "nur",
        "noch",
        "auch",
        "alle",
        "diese",
        "dieser",
        "dieses",
        "the",
        "and",
        "for",
        "with",
    ]
)
_RETAILERS: Final = (
    "lidl",
    "aldi",
    "netto",
    "penny",
    "kaufland",
    "rewe",
    "edeka",
    "norma",
    "jawoll",
    "action",
    "hornbach",
    "obi",
    "pyroland",
    "weco",
    "comet",
    "nico",
)


#: Words in the whole picture before it stops reading at phone size (channel: 1-3).
MAX_TOTAL_WORDS: Final = 3


@dataclass(frozen=True, slots=True, kw_only=True)
class VideoIdea:
    title: str
    description: str = ""
    #: The owner's choice; ``None`` = detected from the words.
    format: ThumbnailFormat | None = None
    #: The owner's own words for the picture; ``None`` = suggested.
    caption: Caption | None = None
    #: Product pictures, most important first.
    products: tuple[str, ...] = ()
    logo_id: str | None = None
    plate_id: str | None = None
    #: A price to show ("9,99 €"), or empty.
    price: str = ""
    #: Use the face at all (the owner can switch it off).
    use_face: bool = True


@dataclass(frozen=True, slots=True)
class CaptionAdvice:
    """Headline words for one concept, from an AI or the owner; validated before use."""

    lines: tuple[str, ...]
    accent: str = ""
    hook: str = ""


@dataclass(frozen=True, slots=True, kw_only=True)
class Concept:
    concept_id: str
    name: str
    direction: str
    hook: str
    emotion: str
    why: str
    design: ThumbnailDesign
    reaction_note: str = ""
    notes: tuple[str, ...] = field(default_factory=tuple)


def suggest_caption(idea: VideoIdea, fmt: ThumbnailFormat) -> Caption | None:
    """Words from the title itself (never invented): the number, the retailer, a loud word."""
    title = idea.title
    m = re.search(r"\btop\s*(\d{1,2})\b", title, re.IGNORECASE)
    if fmt is ThumbnailFormat.RANKING and m:
        return Caption((f"Top {m.group(1)}",), m.group(1))
    m = re.search(r"(\d{2,4})\s*(€|euro)", title, re.IGNORECASE)
    if fmt is ThumbnailFormat.HAUL and m:
        return Caption((f"{m.group(1)} €",), f"{m.group(1)} €")
    words = re.findall(r"[A-Za-zÄÖÜäöüß0-9/]+", title)
    shouty = [w for w in words if w.isupper() and len(w) >= 3 and w.lower() not in _STOP]
    pool = shouty or [w for w in words if len(w) >= 4 and w.lower() not in _STOP]
    retailer = next((w for w in words if w.lower() in _RETAILERS), None)
    picked: list[str] = []
    for w in pool:
        if w.lower() in _RETAILERS or w in picked:
            continue
        if sum(len(x) + 1 for x in picked) + len(w) > 14:
            break
        picked.append(w)
        if len(picked) == 2:
            break
    if not picked and retailer is None:
        return None
    lines = [" ".join(picked)] if picked else []
    if retailer is not None and len(lines) < 2:
        lines.append(retailer)
    try:
        return Caption(tuple(lines), lines[-1].split()[-1])
    except InvariantViolation:
        return None


#: Words that carry emotion or structure but no claim: fine even when the title lacks them.
_NO_CLAIM: Final = frozenset(
    {
        "TOP", "VS", "WOW", "OMG", "KRASS", "KRANK", "HEFTIG", "ACHTUNG", "WARNUNG", "NEU",
        "NEW", "NEIN", "YES", "ECHT", "WAS", "WIE", "DAS", "DER", "DIE", "IST", "UND", "ODER",
        "MIT", "FÜR", "ICH", "NUR", "ALLE", "ALLES",
    }
)  # fmt: skip


def unsupported_words(caption: Caption, source: str) -> tuple[str, ...]:
    """Caption words the title and description never say: a model may have invented a claim
    ("GRATIS", "SCAM", "50 %"). Matched without spaces, so compounds and splits still count."""
    known = re.sub(r"[^0-9A-ZÄÖÜ]", "", upper(source))
    out: list[str] = []
    for line in caption.caps:
        for word in re.findall(r"[0-9A-ZÄÖÜ]+", line):
            if (len(word) < 3 and not word.isdigit()) or word in _NO_CLAIM or word in known:
                continue
            out.append(word)
    return tuple(dict.fromkeys(out))


def _caption(advice: CaptionAdvice | None, fallback: Caption | None) -> tuple[Caption | None, str]:
    if advice is None:
        return fallback, ""
    try:
        caption = Caption(advice.lines, advice.accent)
    except InvariantViolation:
        return fallback, ""
    # phone readability beats completeness: at most MAX_TOTAL_WORDS words in the picture
    while len(caption.lines) > 1 and sum(len(x.split()) for x in caption.lines) > MAX_TOTAL_WORDS:
        keep = next(
            (ln for ln in caption.lines if advice.accent.lower() in ln.lower()), caption.lines[0]
        )
        caption = Caption((keep,), advice.accent)
    return caption, advice.hook


def _need(fmt: ThumbnailFormat, face_on_left: bool, prefer: Sequence[str] = ()) -> ReactionNeed:
    wanted = [*prefer, *strategy(fmt).expressions]
    exprs = tuple(
        dict.fromkeys(Expression(e) for e in wanted if e in Expression._value2member_map_)
    )
    return ReactionNeed(exprs, face_on_left=face_on_left)


def _face(
    reactions: Sequence[ReactionInfo],
    fmt: ThumbnailFormat,
    *,
    side: Side,
    prefer: Sequence[str] = (),
    exclude: Sequence[str] = (),
) -> tuple[str | None, bool, str]:
    pick = pick_reaction(reactions, _need(fmt, side is Side.LEFT, prefer), exclude=exclude)
    if pick is None:
        pick = pick_reaction(reactions, _need(fmt, side is Side.LEFT, prefer))
    if pick is None:
        return None, False, "no usable reaction in the library"
    return pick.reaction.asset_id, pick.mirror, pick.why


def propose_concepts(
    idea: VideoIdea,
    reactions: Sequence[ReactionInfo],
    advice: Sequence[CaptionAdvice] = (),
) -> tuple[FormatGuess, tuple[Concept, ...]]:
    """Three distinct concepts for the idea (the advice, when given, is per concept, in order)."""
    guess = detect_format(idea.title, idea.description)
    fmt = idea.format or guess.format
    if idea.format is not None:
        guess = FormatGuess(idea.format, 1.0, ("chosen by you",))
    strat = strategy(fmt)
    base_caption = idea.caption or suggest_caption(idea, fmt)
    usable = reactions if idea.use_face else ()
    products = idea.products
    hero_only = products[:1]

    def advice_at(i: int) -> CaptionAdvice | None:
        return advice[i] if i < len(advice) else None

    concepts: list[Concept] = []

    # A · the owner's reference look: face + hero + big words on the brush band
    cap, hook = _caption(advice_at(0), base_caption)
    face, mirror, why_face = _face(usable, fmt, side=Side.LEFT, prefer=("pointing", "excited"))
    elements_a: list[Element] = []
    if products:  # the reference: colourful bursts frame the hero (a fireworks channel)
        elements_a.append(Element(ElementKind.SPARKS))
    if idea.price and fmt in (ThumbnailFormat.PRODUCT, ThumbnailFormat.HAUL):
        elements_a.append(Element(ElementKind.PRICE_TAG, idea.price))
    concepts.append(
        Concept(
            concept_id="a",
            name="Reaction + hero",
            direction=(
                "Your reaction on the left points the eye at the product; big words on the "
                "brush band."
            ),
            hook=hook or strat.objective,
            emotion="excitement",
            why=(
                "Face + one clear object + 1-2 words is the channel's strongest pattern "
                "(and your reference)."
            ),
            design=ThumbnailDesign(
                format=fmt,
                caption=cap,
                reaction_id=face,
                mirror_reaction=mirror,
                products=products[: 2 if fmt is ThumbnailFormat.HAUL else 1],  # one clear hero
                logo_id=idea.logo_id,
                plate_id=idea.plate_id,
                elements=tuple(elements_a),
            ),
            reaction_note=why_face,
        )
    )

    # B · one enormous object, minimal words, the face as a small witness
    cap_b, hook_b = _caption(advice_at(1), _short(base_caption))
    face_b, mirror_b, why_b = _face(
        usable, fmt, side=Side.RIGHT, prefer=("shocked",), exclude=(face or "",)
    )
    concepts.append(
        Concept(
            concept_id="b",
            name="Big object, few words",
            direction=(
                "One huge product carries the picture; one word on top; your face on the right."
            ),
            hook=hook_b or "The object alone has to make people stop scrolling.",
            emotion="awe",
            why="Fewest elements = fastest read on a phone; the object is the promise.",
            design=ThumbnailDesign(
                format=fmt,
                caption=cap_b,
                text_position=TextPosition.TOP,
                text_band=False,
                reaction_id=face_b,
                mirror_reaction=mirror_b,
                face_side=Side.RIGHT,
                emphasis=Emphasis.OBJECT,
                products=hero_only,
                logo_id=None if hero_only else idea.logo_id,
                plate_id=idea.plate_id,
                glow=0.55,
                intensity=0.7,
            ),
            reaction_note=why_b,
        )
    )

    # C · the format twist
    cap_c, hook_c = _caption(advice_at(2), base_caption)
    concepts.append(_twist(idea, fmt, cap_c, hook_c, usable, exclude=(face or "", face_b or "")))
    return guess, tuple(concepts)


def _short(caption: Caption | None) -> Caption | None:
    """The single strongest line of a caption (the accent line, else the first)."""
    if caption is None:
        return None
    runs = caption.runs()
    for line, pieces in zip(caption.lines, runs, strict=True):
        if any(accent for _, accent in pieces):
            return Caption((line,), caption.accent)
    return Caption(caption.lines[:1], caption.accent)


def _twist(
    idea: VideoIdea,
    fmt: ThumbnailFormat,
    caption: Caption | None,
    hook: str,
    reactions: Sequence[ReactionInfo],
    *,
    exclude: Sequence[str],
) -> Concept:
    products = idea.products
    common = {"format": fmt, "logo_id": idea.logo_id, "plate_id": idea.plate_id}

    def face(prefer: Sequence[str], side: Side = Side.LEFT) -> tuple[str | None, bool, str]:
        return _face(reactions, fmt, side=side, prefer=prefer, exclude=exclude)

    if fmt is ThumbnailFormat.RANKING:
        r, m, why = face(("shocked", "excited"))
        # the twist IS the number: "TOP N" from the title beats any other words here
        m_top = re.search(r"\btop\s*(\d{1,2})\b", idea.title, re.IGNORECASE)
        n = m_top.group(1) if m_top else "10"
        cap = Caption((f"Top {n}",), n)
        return Concept(
            concept_id="c",
            name="Top N + the secret winner",
            direction="TOP N on top, the best products in a row, the winner hidden in a black box.",
            hook=hook or "Which one is number 1?",
            emotion="curiosity",
            why="A list plus a hidden winner opens a curiosity gap only the video closes.",
            design=ThumbnailDesign(
                caption=cap,
                text_position=TextPosition.TOP,
                text_band=False,
                reaction_id=r,
                mirror_reaction=m,
                emphasis=Emphasis.OBJECT,
                products=products[:2],
                elements=(Element(ElementKind.MYSTERY_BOX),),
                **common,  # type: ignore[arg-type]
            ),
            reaction_note=why,
        )
    if fmt is ThumbnailFormat.COMPARISON and len(products) >= 2:
        r, m, why = face(("confused", "thinking"))
        return Concept(
            concept_id="c",
            name="Versus",
            direction="Two products side by side with a big VS; you cannot decide.",
            hook=hook or "Which one wins?",
            emotion="tension",
            why="Two opposites are understood in a fraction of a second.",
            design=ThumbnailDesign(
                caption=caption,
                reaction_id=r,
                mirror_reaction=m,
                emphasis=Emphasis.OBJECT,
                products=products[:2],
                elements=(Element(ElementKind.VERSUS),),
                **common,  # type: ignore[arg-type]
            ),
            reaction_note=why,
        )
    if fmt in (ThumbnailFormat.MYSTERY, ThumbnailFormat.RANKING, ThumbnailFormat.BROCHURE) or (
        fmt is ThumbnailFormat.PRODUCT and not idea.price
    ):
        r, m, why = face(("suspicious", "confused", "shocked"))
        hidden = bool(products)
        return Concept(
            concept_id="c",
            name="Hidden object",
            direction="The product as a black silhouette with a question mark: what is it?",
            hook=hook or "The viewer has to click to see it.",
            emotion="curiosity",
            why="Hiding the one thing people came for is the strongest curiosity gap.",
            design=ThumbnailDesign(
                caption=caption,
                reaction_id=r,
                mirror_reaction=m,
                products=products[:1],
                concealment=Concealment.SILHOUETTE if hidden else Concealment.NONE,
                elements=(Element(ElementKind.QUESTION),)
                if hidden
                else (Element(ElementKind.MYSTERY_BOX), Element(ElementKind.QUESTION)),
                accent=Accent.RED,
                **common,  # type: ignore[arg-type]
            ),
            reaction_note=why,
        )
    if fmt is ThumbnailFormat.TEST or fmt is ThumbnailFormat.NEWS:
        r, m, why = face(("scared", "shocked"))
        return Concept(
            concept_id="c",
            name="Warning",
            direction="A warning sign and your scared face: something big happens here.",
            hook=hook or "Stakes first.",
            emotion="tension",
            why="Visible stakes trigger the click without explaining the outcome.",
            design=ThumbnailDesign(
                caption=caption,
                reaction_id=r,
                mirror_reaction=m,
                emphasis=Emphasis.FACE,
                products=products[:1],
                elements=(Element(ElementKind.WARNING), Element(ElementKind.SPARKS))
                if products
                else (Element(ElementKind.WARNING),),
                accent=Accent.RED,
                intensity=0.8,
                **common,  # type: ignore[arg-type]
            ),
            reaction_note=why,
        )
    # product with a price, haul, custom: the deal
    r, m, why = face(("pointing", "shocked"), side=Side.RIGHT)
    elements = [Element(ElementKind.ARROW)]
    if idea.price:
        elements.insert(0, Element(ElementKind.PRICE_TAG, idea.price))
    return Concept(
        concept_id="c",
        name="The deal",
        direction="Face on the right pointing at the product, price tag on it.",
        hook=hook or "So much for so little.",
        emotion="desire",
        why="A concrete price and a pointing face answer 'is it worth it?' at a glance.",
        design=ThumbnailDesign(
            caption=caption,
            reaction_id=r,
            mirror_reaction=m,
            face_side=Side.RIGHT,
            products=products[:3] if fmt is ThumbnailFormat.HAUL else products[:1],
            elements=tuple(elements),
            **common,  # type: ignore[arg-type]
        ),
        reaction_note=why,
    )


# --- refinement ---------------------------------------------------------------------------------


class Refinement(StrEnum):
    STRONGER_REACTION = "stronger_reaction"
    OTHER_REACTION = "other_reaction"
    BIGGER_OBJECT = "bigger_object"
    MORE_MYSTERY = "more_mystery"
    LESS_CLUTTER = "less_clutter"
    MORE_IMPACT = "more_impact"
    SUBTLER = "subtler"
    SWAP_SIDES = "swap_sides"
    MOVE_TEXT = "move_text"


REFINEMENT_LABELS: Final[dict[Refinement, str]] = {
    Refinement.STRONGER_REACTION: "Stronger reaction",
    Refinement.OTHER_REACTION: "Other reaction",
    Refinement.BIGGER_OBJECT: "Bigger object",
    Refinement.MORE_MYSTERY: "More mystery",
    Refinement.LESS_CLUTTER: "Less clutter",
    Refinement.MORE_IMPACT: "More impact",
    Refinement.SUBTLER: "Calmer",
    Refinement.SWAP_SIDES: "Swap sides",
    Refinement.MOVE_TEXT: "Text top/bottom",
}


def refine(
    design: ThumbnailDesign, action: Refinement, reactions: Sequence[ReactionInfo]
) -> tuple[ThumbnailDesign, str]:
    """One change to a design; returns the new design and what changed (or why nothing did)."""
    left = design.face_side is Side.LEFT
    if action in (Refinement.STRONGER_REACTION, Refinement.OTHER_REACTION):
        if design.reaction_id is None:
            return design, "There is no face in this design."
        current = next((r for r in reactions if r.asset_id == design.reaction_id), None)
        if action is Refinement.STRONGER_REACTION:
            floor = INTENSITY[current.expression] if current else 0
            strong = [r for r in reactions if INTENSITY[r.expression] > floor]
            pick = pick_reaction(
                strong,
                ReactionNeed((Expression.SHOCKED, Expression.EXCITED, Expression.SCARED), left),
            )
            emphasis = Emphasis.FACE if design.emphasis is not Emphasis.FACE else design.emphasis
            if pick is None:
                if design.emphasis is Emphasis.FACE:
                    return (
                        design,
                        "No stronger reaction in your library: generate one in My reactions.",
                    )
                return replace(
                    design, emphasis=emphasis
                ), "Face made bigger (no stronger expression in the library)."
            return replace(
                design,
                reaction_id=pick.reaction.asset_id,
                mirror_reaction=pick.mirror,
                emphasis=emphasis,
            ), f"Reaction: {pick.reaction.name}."
        exprs = tuple(Expression) if current is None else (current.expression, *Expression)
        pick = pick_reaction(
            reactions,
            ReactionNeed(tuple(dict.fromkeys(exprs)), left),
            exclude=(design.reaction_id,),
        )
        if pick is None:
            return design, "Your library has no other usable reaction."
        return replace(
            design, reaction_id=pick.reaction.asset_id, mirror_reaction=pick.mirror
        ), f"Reaction: {pick.reaction.name}."
    if action is Refinement.BIGGER_OBJECT:
        if not design.products and design.element(ElementKind.MYSTERY_BOX) is None:
            return design, "There is no object to make bigger."
        bigger = Emphasis.OBJECT if design.emphasis is not Emphasis.FACE else Emphasis.BALANCED
        return replace(
            design, emphasis=bigger, products=design.products[:1]
        ), "Hero bigger, other products removed."
    if action is Refinement.MORE_MYSTERY:
        steps = (Concealment.NONE, Concealment.PARTIAL, Concealment.SILHOUETTE)
        if not design.products:
            if design.element(ElementKind.MYSTERY_BOX) is None and len(design.elements) < 3:
                return design.with_element(
                    Element(ElementKind.MYSTERY_BOX)
                ), "Added the secret box."
            return design, "Already as mysterious as it gets."
        if design.concealment is Concealment.MOSAIC:
            return design, "Already as mysterious as it gets."
        at = steps.index(design.concealment)
        out = replace(design, concealment=steps[min(at + 1, 2)])
        if out.element(ElementKind.QUESTION) is None and len(out.elements) < 3:
            out = out.with_element(Element(ElementKind.QUESTION))
        if out == design:
            return design, "Already as mysterious as it gets."
        return out, f"Hero now {out.concealment.value}."
    if action is Refinement.LESS_CLUTTER:
        keep = {ElementKind.MYSTERY_BOX, ElementKind.VERSUS, ElementKind.QUESTION}
        out = replace(
            design,
            elements=tuple(e for e in design.elements if e.kind in keep),
            products=design.products[:2]
            if design.element(ElementKind.VERSUS)
            else design.products[:1],
        )
        if out == design and design.logo_id is not None:
            out = replace(design, logo_id=None)
        return (out, "Fewer elements.") if out != design else (design, "Already minimal.")
    if action is Refinement.MORE_IMPACT:
        out = replace(
            design, intensity=min(1.0, design.intensity + 0.2), glow=min(1.0, design.glow + 0.15)
        )
        if out.element(ElementKind.SPARKS) is None and design.products and len(out.elements) < 3:
            out = out.with_element(Element(ElementKind.SPARKS))
        return out, "More contrast and glow."
    if action is Refinement.SUBTLER:
        out = replace(
            design, intensity=max(0.2, design.intensity - 0.2), glow=max(0.15, design.glow - 0.15)
        )
        return out.without_element(ElementKind.SPARKS), "Calmer look."
    if action is Refinement.SWAP_SIDES:
        side = design.face_side.other
        out = replace(design, face_side=side)
        current = next((r for r in reactions if r.asset_id == design.reaction_id), None)
        if current is not None:
            pick = pick_reaction([current], ReactionNeed((current.expression,), side is Side.LEFT))
            if pick is not None:
                out = replace(out, mirror_reaction=pick.mirror)
        return out, f"Face now on the {side.value}."
    position = (
        TextPosition.TOP if design.text_position is TextPosition.BOTTOM else TextPosition.BOTTOM
    )
    return replace(
        design, text_position=position, text_band=position is TextPosition.BOTTOM
    ), f"Words now at the {position.value}."


#: The variation set: each one pushes the chosen design in one direction.
VARIATIONS: Final = (
    ("A · stronger reaction", Refinement.STRONGER_REACTION),
    ("B · object focus", Refinement.BIGGER_OBJECT),
    ("C · more mystery", Refinement.MORE_MYSTERY),
    ("D · minimal", Refinement.LESS_CLUTTER),
    ("E · mirrored layout", Refinement.SWAP_SIDES),
)


def variations(
    design: ThumbnailDesign, reactions: Sequence[ReactionInfo]
) -> tuple[tuple[str, ThumbnailDesign, str], ...]:
    """Distinct variations of a design (refinements that change nothing are left out)."""
    seen = {design}
    out: list[tuple[str, ThumbnailDesign, str]] = []
    for label, action in VARIATIONS:
        changed, note = refine(design, action, reactions)
        if changed in seen:
            continue
        seen.add(changed)
        out.append((label, changed, note))
    return tuple(out)
