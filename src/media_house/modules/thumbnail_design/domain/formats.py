"""The channel's thumbnail formats and how each one wins the click.

Derived from the channel research (docs/layer4/channel-discovery.md sec. 4-6.8: 218 long videos
classified, the newest 20 thumbnails re-checked 2026-11-15) and the two reference channels the
owner named (@pyrostop, @PyroPhoenix: one hero product, dark set, 1-3 huge words, yellow price
pill, retailer logo, red/white arrow, "?" mystery box). A strategy is a starting point for the
creative director, never a fixed template.

Detection is keyword rules over the title (and description), German first. It is a guess with
reasons; the owner can always override it.
"""

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Final


class ThumbnailFormat(StrEnum):
    RANKING = "ranking"
    MYSTERY = "mystery"
    PRODUCT = "product"
    HAUL = "haul"
    COMPARISON = "comparison"
    BROCHURE = "brochure"
    TEST = "test"
    NEWS = "news"
    CUSTOM = "custom"


class HeroKind(StrEnum):
    """What carries the picture besides the face."""

    ONE_PRODUCT = "one_product"
    ROW = "row"  # several products side by side (ranking, haul)
    PAIR = "pair"  # two products against each other
    PAGE = "page"  # a brochure page / leak
    NONE = "none"


@dataclass(frozen=True, slots=True)
class FormatStrategy:
    format: ThumbnailFormat
    label: str
    #: What a viewer must get in a fraction of a second.
    objective: str
    hero: HeroKind
    #: Expressions that fit, best first (``domain.reaction_library.Expression`` values).
    expressions: tuple[str, ...]
    #: Elements that strengthen this format (``domain.design.ElementKind`` values).
    elements: tuple[str, ...]
    #: Headline examples in the channel's voice.
    text_examples: tuple[str, ...]
    #: How many products the picture can carry before it gets cluttered.
    max_products: int


STRATEGIES: Final[dict[ThumbnailFormat, FormatStrategy]] = {
    s.format: s
    for s in (
        FormatStrategy(
            ThumbnailFormat.RANKING,
            "Ranking / Top N",
            "A list exists, it is big, and the winner is still secret.",
            HeroKind.ROW,
            ("excited", "shocked", "pointing"),
            ("rank_badge", "mystery_box"),
            ("TOP 10", "BESTE BATTERIEN", "MUSS MAN HABEN"),
            3,
        ),
        FormatStrategy(
            ThumbnailFormat.MYSTERY,
            "Mystery / unknown object",
            "Something is hidden and the viewer wants to know what it is.",
            HeroKind.ONE_PRODUCT,
            ("suspicious", "confused", "shocked"),
            ("question", "arrow"),
            ("WAS IST DAS?", "GEHEIM", "NEU"),
            1,
        ),
        FormatStrategy(
            ThumbnailFormat.PRODUCT,
            "Product / single battery",
            "This one product, where to get it, and that it is worth it.",
            HeroKind.ONE_PRODUCT,
            ("excited", "pointing", "shocked"),
            ("price_tag", "sparks"),
            ("FEUERWERK", "NUR 9,99 €", "ENDLICH DA"),
            2,
        ),
        FormatStrategy(
            ThumbnailFormat.HAUL,
            "Haul / shopping tour",
            "So much fireworks for this much money.",
            HeroKind.ROW,
            ("shocked", "excited", "laughing"),
            ("price_tag",),
            ("800 €", "EINKAUFSTOUR", "ALLES GEKAUFT"),
            3,
        ),
        FormatStrategy(
            ThumbnailFormat.COMPARISON,
            "Comparison / versus",
            "Two things, one winner, decide in a second.",
            HeroKind.PAIR,
            ("confused", "thinking", "shocked"),
            ("versus",),
            ("BILLIG VS TEUER", "WELCHE IST BESSER?"),
            2,
        ),
        FormatStrategy(
            ThumbnailFormat.BROCHURE,
            "Brochure / range / leak",
            "The new range of this retailer is out and here is what is in it.",
            HeroKind.PAGE,
            ("excited", "pointing", "shocked"),
            ("arrow", "price_tag"),
            ("PROSPEKT 2026/27", "ÜBERSICHT", "LEAKS"),
            2,
        ),
        FormatStrategy(
            ThumbnailFormat.TEST,
            "Test / experiment / challenge",
            "Something is about to happen and the outcome is open.",
            HeroKind.ONE_PRODUCT,
            ("shocked", "scared", "excited"),
            ("warning", "sparks"),
            ("EXTREM LAUT", "DAS GING SCHIEF", "BRUTAL"),
            1,
        ),
        FormatStrategy(
            ThumbnailFormat.NEWS,
            "News / ban / politics",
            "Something changed that affects every buyer.",
            HeroKind.NONE,
            ("serious", "shocked", "disappointed"),
            ("warning",),
            ("VERBOT?", "WICHTIG", "ES IST OFFIZIELL"),
            1,
        ),
        FormatStrategy(
            ThumbnailFormat.CUSTOM,
            "Custom idea",
            "One strong idea, readable at phone size.",
            HeroKind.ONE_PRODUCT,
            ("excited", "shocked"),
            (),
            (),
            2,
        ),
    )
}

#: Title rules, most specific first. A rule is a regex over the lower-cased title + description.
_RULES: Final[tuple[tuple[ThumbnailFormat, str, str], ...]] = (
    (
        ThumbnailFormat.RANKING,
        r"\btop\s*\d+|\bplatz\s*\d|\branking|tier\s*list|\bbeste[nr]?\b",
        "list wording",
    ),
    (
        ThumbnailFormat.COMPARISON,
        r"\bvs\.?\b|\bversus\b|\boder\b.*\?|\bvergleich|besser\?",
        "versus wording",
    ),
    (
        ThumbnailFormat.MYSTERY,
        r"\bgeheim|\bmystery|\bwas ist (das|in)|\bunbekannt|\?\?|\bgeleakt|\bverraten",
        "mystery wording",
    ),
    (
        ThumbnailFormat.BROCHURE,
        r"prospekt|katalog|sortiment|\bleaks?\b|neuheiten|übersicht|\bangebote",
        "range wording",
    ),
    (
        ThumbnailFormat.HAUL,
        r"einkaufstour|\bhaul\b|gekauft|\d+\s*(€|euro)|unboxing|paket",
        "haul wording",
    ),
    (
        ThumbnailFormat.TEST,
        r"\btest|experiment|challenge|extrem|\blaut|\bschief|eskalation|\bbrutal",
        "test wording",
    ),
    (
        ThumbnailFormat.NEWS,
        r"verbot|\bnews\b|gesetz|politik|offiziell|\bwichtig",
        "news wording",
    ),
)
_COMPILED: Final = tuple((f, re.compile(p), why) for f, p, why in _RULES)


@dataclass(frozen=True, slots=True)
class FormatGuess:
    format: ThumbnailFormat
    #: 0..1: how sure the rules are (several matching rules for one format = surer).
    confidence: float
    reasons: tuple[str, ...]


def detect_format(title: str, description: str = "") -> FormatGuess:
    """The most likely format of a video from its words; ``PRODUCT`` when nothing matches."""
    text = f"{title}\n{description}".lower()
    title_l = title.lower()
    scores: dict[ThumbnailFormat, float] = {}
    reasons: dict[ThumbnailFormat, list[str]] = {}
    for rank, (fmt, pattern, why) in enumerate(_COMPILED):
        in_title = pattern.search(title_l) is not None
        if in_title or pattern.search(text) is not None:
            # a title match outweighs the description; earlier (more specific) rules win ties
            weight = (1.0 if in_title else 0.4) + (len(_COMPILED) - rank) * 0.01
            scores[fmt] = scores.get(fmt, 0.0) + weight
            reasons.setdefault(fmt, []).append(why + (" in the title" if in_title else ""))
    if not scores:
        return FormatGuess(ThumbnailFormat.PRODUCT, 0.2, ("no format wording found",))
    best = max(scores, key=lambda f: scores[f])
    total = sum(scores.values())
    return FormatGuess(
        best,
        round(min(1.0, scores[best] / total * min(1.0, scores[best])), 2),
        tuple(reasons[best]),
    )


def strategy(fmt: ThumbnailFormat) -> FormatStrategy:
    return STRATEGIES[fmt]
