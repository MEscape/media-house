"""Context-aware Emoji Intelligence: semantic classification, ranking & creative direction.

Pure Python domain engine (no I/O, no network, no third-party imports). Operates deterministically
on caption groups, surrounding sentences (previous, current, next), spoken commerce facts, vocal
delivery cues, local emoji asset metadata, and optional batched AI suggestions (e.g. OpenRouter).

Responsibilities:
1. Understand current + surrounding sentence context (topic, tone, emphasis, caveats).
2. Disambiguate literal vs figurative / idiomatic German expressions
   ("Der Preis ist komplett explodiert" -> 📈/💸/🤯, never literal 💥).
3. Detect humor, self-deprecation, sarcasm, surprise, warnings, fireworks, prices & objects.
4. Generate scored candidates with explicit reasons and confidence scores.
5. Enforce editorial restraint: repetition avoidance, clause-level negation filtering, visual
   density spacing, minimum confidence thresholds, and deliberate multi-emoji selection.
6. Choose word-synced timing strategies and context-matched physics animation styles.
"""

import math
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from typing import Final

from media_house.modules.caption_engine.domain.cues import WordCues
from media_house.modules.caption_engine.domain.hearing import HeardWord
from media_house.modules.caption_engine.domain.profile import CaptionProfile, EmojiRule
from media_house.modules.caption_engine.domain.text import NEGATIONS, bare
from media_house.modules.caption_engine.domain.values import FactKind

#: A sticker emoji needs this long from its word to the caption end (plus its 0.1 s lead):
#: fly in, a short hold, fly out.
STICKER_ROOM: Final = Fraction(2, 5)
#: A stem this long also matches the tail of a German compound (Jugend-feuerwerk, Pyro-kiste).
_COMPOUND_STEM: Final = 7

#: Extensible taxonomy of semantic emoji categories.
CATEGORIES: Final[tuple[str, ...]] = (
    "OBJECT",
    "ACTION",
    "EMOTION",
    "REACTION",
    "HUMOR",
    "SURPRISE",
    "MONEY",
    "FOOD",
    "TECHNOLOGY",
    "TRANSPORT",
    "FIREWORKS",
    "CELEBRATION",
    "WARNING",
    "SUCCESS",
    "FAILURE",
    "SPORTS",
    "NATURE",
    "WEATHER",
    "ANIMALS",
    "GAMING",
    "LIFESTYLE",
    "SARCASM",
    "EMPHASIS",
)

#: Valid physics entrance styles (matching motion_graphics_engine).
ENTRANCE_STYLES: Final[tuple[str, ...]] = (
    "throw_in",
    "pop_bounce",
    "spin_in",
    "impact",
    "drop_in",
    "burst_up",
    "fast_fly",
    "gentle_drop",
    "pop_in",
    "fade_in",
)

#: Valid physics exit styles (matching motion_graphics_engine).
EXIT_STYLES: Final[tuple[str, ...]] = (
    "arc_out",
    "throw_out",
    "spin_out",
    "pop_out",
    "drop_out",
    "fade_out",
)

#: Variation selectors stripped during canonical emoji comparison.
_VS: Final = frozenset({0xFE0E, 0xFE0F})

#: Expanded German clause-level negation markers (catches verb-final and emphatic negations).
_CLAUSE_NEGATIONS: Final = frozenset(
    set(NEGATIONS)
    | {
        "gar",
        "überhaupt",
        "keinerlei",
        "nirgends",
        "null",
        "unmöglich",
    }
)
_STRONG_NEGATIONS: Final = frozenset(
    {"nicht", "kein", "keine", "keinen", "keinem", "keiner", "keines", "nie", "niemals", "ohne"}
)

#: Creative default (entrance, exit) animation mapping per semantic category.
CATEGORY_ANIMATIONS: Final[dict[str, tuple[str, str]]] = {
    "MONEY": ("pop_bounce", "arc_out"),
    "FIREWORKS": ("burst_up", "arc_out"),
    "SURPRISE": ("pop_bounce", "throw_out"),
    "WARNING": ("impact", "throw_out"),
    "HUMOR": ("spin_in", "spin_out"),
    "SARCASM": ("spin_in", "spin_out"),
    "CELEBRATION": ("burst_up", "arc_out"),
    "TRANSPORT": ("fast_fly", "throw_out"),
    "SPORTS": ("fast_fly", "throw_out"),
    "SUCCESS": ("pop_bounce", "arc_out"),
    "FAILURE": ("gentle_drop", "drop_out"),
    "EMPHASIS": ("impact", "throw_out"),
    "ACTION": ("throw_in", "throw_out"),
    "EMOTION": ("pop_bounce", "arc_out"),
    "REACTION": ("throw_in", "arc_out"),
    "TECHNOLOGY": ("throw_in", "arc_out"),
    "GAMING": ("spin_in", "spin_out"),
    "FOOD": ("drop_in", "drop_out"),
    "WEATHER": ("drop_in", "drop_out"),
    "NATURE": ("drop_in", "drop_out"),
    "ANIMALS": ("pop_bounce", "arc_out"),
    "LIFESTYLE": ("throw_in", "arc_out"),
    "OBJECT": ("throw_in", "arc_out"),
}

#: Category fallback for legacy vocabulary meanings.
_MEANING_CATEGORY: Final[dict[str, str]] = {
    "price": "MONEY",
    "money": "MONEY",
    "small money": "MONEY",
    "expensive": "MONEY",
    "cheap": "MONEY",
    "deal": "MONEY",
    "fire": "EMPHASIS",
    "intensity": "EMPHASIS",
    "fireworks": "FIREWORKS",
    "firecracker": "FIREWORKS",
    "shots": "FIREWORKS",
    "rocket": "FIREWORKS",
    "explosion": "FIREWORKS",
    "time": "OBJECT",
    "duration": "OBJECT",
    "night": "NATURE",
    "midnight": "CELEBRATION",
    "best": "SUCCESS",
    "winner": "SUCCESS",
    "recommendation": "SUCCESS",
    "perfect": "SUCCESS",
    "shopping": "LIFESTYLE",
    "unboxing": "LIFESTYLE",
    "delivery": "TRANSPORT",
    "gift": "CELEBRATION",
    "look": "REACTION",
    "surprise": "SURPRISE",
    "amazement": "SURPRISE",
    "crazy": "HUMOR",
    "laugh": "HUMOR",
    "love": "EMOTION",
    "warning": "WARNING",
    "check": "SUCCESS",
    "mistake": "FAILURE",
    "question": "REACTION",
    "light": "TECHNOLOGY",
    "sparkle": "CELEBRATION",
    "colourful": "CELEBRATION",
    "loudness": "EMPHASIS",
    "speed": "TRANSPORT",
    "big": "EMPHASIS",
    "small": "OBJECT",
    "compare / weight": "OBJECT",
    "versus": "ACTION",
    "height": "OBJECT",
    "sky": "NATURE",
    "party": "CELEBRATION",
    "new year": "CELEBRATION",
    "strong": "SPORTS",
}


def canonical_emoji(glyph: str) -> str:
    """Strip presentation selectors so ``'🏎️'`` and ``'🏎'`` compare equal."""
    return "".join(ch for ch in glyph.strip() if ord(ch) not in _VS)


def _fold(text: str) -> str:
    return (
        text.casefold().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class IndexedEmoji:
    """Minimal pure-domain view of an available local emoji asset from the Media Library."""

    emoji: str
    code: str
    category: str
    name: str
    keywords_de: tuple[str, ...] = ()
    keywords_en: tuple[str, ...] = ()
    default_animation: str = "throw_in"


@dataclass(frozen=True, slots=True, kw_only=True)
class EmojiCandidate:
    """One ranked emoji candidate for a caption group with explainable relevance."""

    emoji: str
    category: str
    relevance: float
    reason: str
    word_index: int
    trigger: str = ""
    meaning: str = ""
    animation_style: str = ""
    exit_style: str = ""
    timing_strategy: str = "keyword"
    source: str = "semantic"


@dataclass(frozen=True, slots=True, kw_only=True)
class AiGroupSuggestion:
    """Batched semantic emoji classification produced by an optional LLM advisor."""

    group_id: str
    candidates: tuple[EmojiCandidate, ...] = ()
    confidence: float = 0.0
    tone: str = ""
    figurative: bool = False


@dataclass(frozen=True, slots=True, kw_only=True)
class CaptionContext:
    """Full local + surrounding context for one caption group."""

    group_id: str
    words: tuple[HeardWord, ...]
    profile: CaptionProfile
    start: Fraction
    end: Fraction
    no_emoji: bool
    previous_sentence: str = ""
    current_sentence: str = ""
    next_sentence: str = ""
    beat_function: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class EmojiSelection:
    """Final chosen emoji for a caption group, synced to a specific word and animation style."""

    group_id: str
    word: HeardWord
    emoji: str
    category: str
    meaning: str
    trigger: str
    confidence: float
    reason: str
    animation_style: str
    exit_style: str
    timing_strategy: str
    placement: str
    candidates: tuple[EmojiCandidate, ...] = ()


# --- Contextual & figurative rules (pure domain semantic understanding) ------------------------


@dataclass(frozen=True, slots=True)
class _ContextPattern:
    name: str
    category: str
    primary_terms: tuple[str, ...]
    context_terms: tuple[str, ...]
    candidates: tuple[tuple[str, float, str, str], ...]  # (emoji, relevance, reason, animation)
    suppress_emojis: tuple[str, ...] = ()
    timing: str = "keyword"
    allow_surrounding_context: bool = True
    requires_context: bool = True


_CONTEXT_PATTERNS: Final[tuple[_ContextPattern, ...]] = (
    # Figurative price explosion: "Der Preis ist komplett explodiert" -> 📈 / 💸 / 🤯 (NOT 💥!)
    _ContextPattern(
        name="figurative:price_explosion",
        category="MONEY",
        primary_terms=(
            "explod",
            "durch die decke",
            "hochgeschossen",
            "schiesst hoch",
            "schiessen hoch",
            "eskaliert",
            "verdoppelt",
            "verdreifacht",
            "gestiegen",
            "raketenmaessig",
        ),
        context_terms=(
            "preis",
            "preise",
            "kosten",
            "euro",
            "cent",
            "geld",
            "miete",
            "strom",
            "benzin",
            "sprit",
            "inflation",
            "markt",
            "kurs",
            "aktie",
            "budget",
            "teurer",
        ),
        candidates=(
            ("📈", 0.96, "Figurative dramatic price increase", "burst_up"),
            ("💸", 0.91, "Money flying away due to surging prices", "throw_in"),
            ("🤯", 0.85, "Shock at the dramatic price surge", "pop_bounce"),
        ),
        suppress_emojis=("💥", "🧨", "🎆"),
        timing="keyword",
    ),
    # Price crash / huge drop
    _ContextPattern(
        name="figurative:price_drop",
        category="MONEY",
        primary_terms=(
            "abgestuerzt",
            "eingebrochen",
            "gefallen",
            "halbiert",
            "crash",
            "gesunken",
            "tiefstand",
        ),
        context_terms=("preis", "preise", "kosten", "euro", "kurs", "aktie", "markt", "angebot"),
        candidates=(
            ("📉", 0.94, "Price or value drop", "gentle_drop"),
            ("🤑", 0.86, "Attractive price drop", "pop_bounce"),
        ),
        timing="keyword",
    ),
    # Bargain / surprisingly low price: "Das kostet tatsächlich nur 1,99 Euro"
    _ContextPattern(
        name="context:bargain_price",
        category="MONEY",
        primary_terms=("euro", "cent", "€", "schnaeppchen", "geschenkt", "guenstig", "billig"),
        context_terms=(
            "nur",
            "tatsaechlich",
            "bloss",
            "kostet",
            "kosten",
            "preis",
            "angebot",
            "deal",
            "rabatt",
            "euro",
            "€",
        ),
        candidates=(
            ("💶", 0.97, "Directly represents the monetary price", "pop_bounce"),
            ("🤑", 0.90, "Reinforces positive reaction to the low price", "pop_bounce"),
            ("🔥", 0.80, "Adds emphasis to an attractive bargain", "impact"),
        ),
        timing="keyword",
    ),
    # Literal speed / car / highway: "Das Auto fährt mit 200 km/h über die Autobahn"
    _ContextPattern(
        name="literal:fast_car",
        category="TRANSPORT",
        primary_terms=(
            "km/h",
            "kmh",
            "autobahn",
            "vollgas",
            "rasen",
            "rast",
            "sportwagen",
            "rennauto",
            "tempo",
            "geschwindigkeit",
            "ps",
            "turbo",
        ),
        context_terms=(
            "auto",
            "wagen",
            "faehrt",
            "fahren",
            "strasse",
            "motor",
            "porsche",
            "ferrari",
            "bmw",
            "audi",
            "mercedes",
            "200",
            "250",
            "300",
        ),
        candidates=(
            ("🏎️", 0.96, "High-speed car driving on the highway", "fast_fly"),
            ("🚗", 0.88, "Car reference in motion", "fast_fly"),
            ("💨", 0.85, "Speed and motion rush", "fast_fly"),
        ),
        timing="keyword",
    ),
    # Everyday car / driving without racing speed
    _ContextPattern(
        name="literal:car",
        category="TRANSPORT",
        primary_terms=("auto", "fahrzeug", "wagen", "pkw", "autofahrt", "autobahn"),
        context_terms=("fahren", "faehrt", "strasse", "parken", "tanken", "kofferraum"),
        candidates=(
            ("🚗", 0.88, "Direct car reference", "fast_fly"),
            ("💨", 0.74, "Movement cue", "fast_fly"),
        ),
        timing="keyword",
        requires_context=False,
    ),
    # Humor / self-deprecation ("Das war wahrscheinlich die dümmste Entscheidung meines Lebens")
    _ContextPattern(
        name="humor:bad_decision",
        category="HUMOR",
        primary_terms=(
            "duemmste",
            "bloedeste",
            "schlimmste",
            "peinlichste",
            "verkackt",
            "vermasselt",
            "katastrophe",
            "blamiert",
            "cringe",
            "fail",
            "idiotisch",
        ),
        context_terms=(
            "entscheidung",
            "leben",
            "lebens",
            "idee",
            "fehler",
            "gemacht",
            "passiert",
            "wahrscheinlich",
            "ehrlich",
            "mein",
            "meines",
        ),
        candidates=(
            ("🤦", 0.95, "Humorous self-deprecating facepalm moment", "spin_in"),
            ("💀", 0.89, "Comedic deadpan disbelief", "drop_in"),
            ("😂", 0.84, "Playful humor reaction", "spin_in"),
        ),
        timing="keyword",
        requires_context=False,
    ),
    # Fireworks / pyro going off: "Und dann geht das Ding komplett hoch!"
    _ContextPattern(
        name="context:fireworks_launch",
        category="FIREWORKS",
        primary_terms=(
            "komplett hoch",
            "geht hoch",
            "in die luft",
            "fliegt hoch",
            "zuendet",
            "abgebrannt",
            "zerlegt",
            "eskalation",
        ),
        context_terms=(
            "ding",
            "feuerwerk",
            "batterie",
            "boeller",
            "rakete",
            "silvester",
            "pyro",
            "knaller",
            "schuss",
            "effekt",
            "zuendschnur",
            "lunte",
        ),
        candidates=(
            ("💥", 0.95, "Explosive ignition climax", "impact"),
            ("🎆", 0.92, "Fireworks burst in the sky", "burst_up"),
            ("🔥", 0.84, "High-energy pyro intensity", "pop_bounce"),
        ),
        timing="keyword",
    ),
    # Sarcasm / eye-roll irony
    _ContextPattern(
        name="tone:sarcasm",
        category="SARCASM",
        primary_terms=(
            "wer haette das gedacht",
            "na klar",
            "ganz toll",
            "super gelaufen",
            "genial gelaufen",
            "ueberraschung",
            "natuerlich wieder",
            "mal wieder perfekt",
        ),
        context_terms=(
            "ironie",
            "sarkasmus",
            "klar",
            "natuerlich",
            "toll",
            "super",
            "wieder",
            "natuerlich",
        ),
        candidates=(
            ("🙄", 0.90, "Sarcastic eye-roll reaction", "spin_in"),
            ("🤡", 0.85, "Ironic clown commentary", "spin_in"),
            ("🙃", 0.81, "Dry upside-down sarcasm", "spin_in"),
        ),
        timing="after_punchline",
        requires_context=False,
    ),
    # Technology & AI
    _ContextPattern(
        name="topic:ai_tech",
        category="TECHNOLOGY",
        primary_terms=(
            "kuenstliche intelligenz",
            "ki ",
            "chatgpt",
            "algorithmus",
            "automatisch",
            "roboter",
            "bot",
        ),
        context_terms=("ki", "software", "app", "computer", "modell", "technik", "system", "code"),
        candidates=(
            ("🤖", 0.92, "Artificial intelligence / automation reference", "throw_in"),
            ("💻", 0.84, "Computing technology reference", "throw_in"),
            ("🧠", 0.80, "Smart system metaphor", "pop_bounce"),
        ),
        timing="keyword",
        requires_context=False,
    ),
    _ContextPattern(
        name="topic:smartphone",
        category="TECHNOLOGY",
        primary_terms=("smartphone", "handy", "iphone", "android", "app", "bildschirm", "display"),
        context_terms=("akku", "kamera", "handy", "phone", "screen", "tippen", "laden"),
        candidates=(("📱", 0.90, "Smartphone / mobile app reference", "throw_in"),),
        timing="keyword",
        requires_context=False,
    ),
    _ContextPattern(
        name="topic:laptop_coding",
        category="TECHNOLOGY",
        primary_terms=(
            "laptop",
            "computer",
            "pc",
            "programmieren",
            "software",
            "website",
            "server",
            "tastatur",
        ),
        context_terms=("arbeit", "code", "system", "technik", "projekt"),
        candidates=(("💻", 0.90, "Computer / software reference", "throw_in"),),
        timing="keyword",
        requires_context=False,
    ),
    # Gaming
    _ContextPattern(
        name="topic:gaming",
        category="GAMING",
        primary_terms=(
            "gaming",
            "zocken",
            "controller",
            "konsole",
            "playstation",
            "xbox",
            "nintendo",
            "esport",
            "bosskampf",
        ),
        context_terms=("spiel", "level", "gamer", "fps", "runde"),
        candidates=(("🎮", 0.92, "Gaming reference", "spin_in"),),
        timing="keyword",
        requires_context=False,
    ),
    # Food & drink
    _ContextPattern(
        name="topic:pizza",
        category="FOOD",
        primary_terms=("pizza", "pizzeria"),
        context_terms=("essen", "lecker", "hunger"),
        candidates=(("🍕", 0.91, "Direct pizza reference", "drop_in"),),
        timing="keyword",
        requires_context=False,
    ),
    _ContextPattern(
        name="topic:burger",
        category="FOOD",
        primary_terms=("burger", "cheeseburger", "fastfood"),
        context_terms=("essen", "lecker", "hunger"),
        candidates=(("🍔", 0.91, "Direct burger reference", "drop_in"),),
        timing="keyword",
        requires_context=False,
    ),
    _ContextPattern(
        name="topic:coffee",
        category="FOOD",
        primary_terms=("kaffee", "espresso", "cappuccino", "koffein"),
        context_terms=("morgens", "wach", "trinken", "tasse"),
        candidates=(("☕", 0.90, "Coffee reference", "drop_in"),),
        timing="keyword",
        requires_context=False,
    ),
    # Sports & fitness
    _ContextPattern(
        name="topic:fitness",
        category="SPORTS",
        primary_terms=("fitness", "gym", "workout", "krafttraining", "hantel", "muskeln", "bizeps"),
        context_terms=("training", "sport", "stark", "gewicht"),
        candidates=(
            ("🏋️", 0.91, "Strength training / gym reference", "fast_fly"),
            ("💪", 0.86, "Strength / muscle emphasis", "pop_bounce"),
        ),
        timing="keyword",
        requires_context=False,
    ),
    _ContextPattern(
        name="topic:football",
        category="SPORTS",
        primary_terms=("fussball", "bundesliga", "champions league", "elfmeter", "stadion"),
        context_terms=("tor", "ball", "spiel", "mannschaft"),
        candidates=(("⚽", 0.91, "Football / soccer reference", "fast_fly"),),
        timing="keyword",
        requires_context=False,
    ),
    # Weather & nature
    _ContextPattern(
        name="topic:rain_storm",
        category="WEATHER",
        primary_terms=("regen", "regnet", "gewitter", "unwetter", "sturm", "platschnass"),
        context_terms=("wetter", "draussen", "wolken", "wind"),
        candidates=(
            ("🌧️", 0.90, "Rain / bad weather reference", "drop_in"),
            ("⛈️", 0.85, "Storm weather reference", "impact"),
        ),
        timing="keyword",
        requires_context=False,
    ),
    _ContextPattern(
        name="topic:sun_summer",
        category="WEATHER",
        primary_terms=("sonnenschein", "sommer", "sonnig", "hitzewelle", "strand"),
        context_terms=("wetter", "warm", "sonne", "urlaub"),
        candidates=(("☀️", 0.89, "Sunny / summer weather reference", "pop_bounce"),),
        timing="keyword",
        requires_context=False,
    ),
    # Animals
    _ContextPattern(
        name="topic:dog",
        category="ANIMALS",
        primary_terms=("hund", "welpe", "hunde"),
        context_terms=("tier", "haustier", "suess"),
        candidates=(("🐶", 0.90, "Dog reference", "pop_bounce"),),
        timing="keyword",
        requires_context=False,
    ),
    _ContextPattern(
        name="topic:cat",
        category="ANIMALS",
        primary_terms=("katze", "kater", "kaetzchen"),
        context_terms=("tier", "haustier", "suess"),
        candidates=(("🐱", 0.90, "Cat reference", "pop_bounce"),),
        timing="keyword",
        requires_context=False,
    ),
    # Sadness / disappointment
    _ContextPattern(
        name="emotion:sadness",
        category="FAILURE",
        primary_terms=(
            "traurig",
            "enttaeuscht",
            "enttaeuschung",
            "schade",
            "leider verloren",
            "herzschmerz",
            "verzweifelt",
        ),
        context_terms=("leider", "verloren", "kaputt", "vorbei", "schlimm"),
        candidates=(
            ("😢", 0.88, "Sadness / disappointment emotion", "gentle_drop"),
            ("💔", 0.82, "Heartbreak / letdown reaction", "gentle_drop"),
        ),
        timing="keyword",
        requires_context=False,
    ),
    # Warning / emergency / red flag
    _ContextPattern(
        name="warning:danger",
        category="WARNING",
        primary_terms=(
            "achtung",
            "vorsicht",
            "gefaehrlich",
            "lebensgefahr",
            "verboten",
            "illegal",
            "warnung",
            "red flag",
            "abzocke",
            "betrug",
        ),
        context_terms=("aufpassen", "risiko", "polizei", "nicht", "stopp"),
        candidates=(
            ("⚠️", 0.94, "Explicit warning or hazard cue", "impact"),
            ("🚨", 0.89, "Urgent alert / red flag", "impact"),
        ),
        timing="caption_start",
        requires_context=False,
    ),
    # Mind-blown / amazement
    _ContextPattern(
        name="emotion:mindblown",
        category="SURPRISE",
        primary_terms=("unglaublich", "wahnsinn", "mindblown", "krass", "unfassbar"),
        context_terms=("echt", "wirklich", "komplett", "total", "absolut"),
        candidates=(("🤯", 0.90, "Amazement / mind-blown emphasis", "pop_bounce"),),
        timing="keyword",
        requires_context=False,
    ),
    # Shock / fear / omg
    _ContextPattern(
        name="emotion:shock",
        category="SURPRISE",
        primary_terms=("schock", "schockierend", "erschrocken", "panik", "oh mein gott", "omg"),
        context_terms=("angst", "hilfe", "plötzlich", "ploetzlich", "echt"),
        candidates=(("😱", 0.91, "Shock / startled reaction", "impact"),),
        timing="keyword",
        requires_context=False,
    ),
    # Smart idea / tip
    _ContextPattern(
        name="concept:idea_tip",
        category="EMPHASIS",
        primary_terms=(
            "geheimtipp",
            "profi tipp",
            "lebensretter",
            "geniale idee",
            "erleuchtung",
            "trick",
        ),
        context_terms=("tipp", "idee", "loesung", "schlau"),
        candidates=(
            ("💡", 0.91, "Clever tip or insight", "pop_bounce"),
            ("🧠", 0.84, "Smart strategy cue", "pop_bounce"),
        ),
        timing="keyword",
        requires_context=False,
    ),
    # Celebration / victory
    _ContextPattern(
        name="celebration:victory",
        category="CELEBRATION",
        primary_terms=(
            "testsieger",
            "gewonnen",
            "geschafft",
            "weltrekord",
            "glueckwunsch",
            "jubilaeum",
            "party",
            "feiern",
        ),
        context_terms=("sieg", "erfolg", "bester", "champion", "endlich"),
        candidates=(
            ("🎉", 0.91, "Celebration / achievement cue", "burst_up"),
            ("🏆", 0.89, "Victory / top winner cue", "pop_bounce"),
        ),
        timing="keyword",
        requires_context=False,
    ),
)

_WORD_BOUNDARY_RE = re.compile(r"[^\w]+", re.UNICODE)


def _matches_stem(stem: str, trigger: str) -> bool:
    return stem.startswith(trigger) or (len(trigger) >= _COMPOUND_STEM and trigger in stem[1:])


def _contains_phrase(folded_text: str, phrase: str) -> bool:
    if " " in phrase:
        return phrase in folded_text
    tokens = [t for t in _WORD_BOUNDARY_RE.split(folded_text) if t]
    if len(phrase) <= 3:
        return phrase in tokens
    return any(
        t == phrase or t.startswith(phrase) or (len(phrase) >= 6 and phrase in t) for t in tokens
    )


def _is_negated(words: Sequence[HeardWord], target_idx: int, full_sentence: str) -> bool:
    """Detect both immediate pre/post-word negations and German clause-final negations."""
    # Immediate window inside group: up to 3 words before or after the target word
    before = [bare(x.text) for x in words[max(0, target_idx - 3) : target_idx]]
    if set(before) & _STRONG_NEGATIONS:
        return True
    after = [bare(x.text) for x in words[target_idx + 1 : min(len(words), target_idx + 4)]]
    if set(after) & _STRONG_NEGATIONS:
        return True
    # Check phrase-level German emphatic negation across group and full sentence
    haystack = _fold(full_sentence or " ".join(w.text for w in words))
    if any(
        neg in haystack
        for neg in ("gar nicht", "ueberhaupt nicht", "auf keinen fall", "niemals", "keinesfalls")
    ):
        return True
    # Check full sentence around the target word (handles split caption groups like
    # "Das lohnt sich überhaupt" | "nicht.")
    target_bare = bare(words[target_idx].text)
    if target_bare and full_sentence:
        sent_tokens = [bare(t) for t in full_sentence.split()]
        for pos, tok in enumerate(sent_tokens):
            if tok == target_bare:
                win_before = set(sent_tokens[max(0, pos - 3) : pos])
                win_after = set(sent_tokens[pos + 1 : min(len(sent_tokens), pos + 5)])
                if (win_before | win_after) & _STRONG_NEGATIONS:
                    return True
    return False


def _find_anchor_word(words: Sequence[HeardWord], terms: Sequence[str]) -> int:
    """Locate the word index in ``words`` best matching ``terms`` (for exact word-level sync)."""
    folded_words = [_fold(bare(w.text)) for w in words]
    for term in terms:
        parts = [p for p in _WORD_BOUNDARY_RE.split(term) if p]
        for idx, fw in enumerate(folded_words):
            if not fw:
                continue
            for part in parts:
                if fw == part or (len(part) >= 4 and (fw.startswith(part) or part in fw)):
                    return idx
    return max(0, len(words) - 1)


_PRICE_IN_SENTENCE_RE = re.compile(r"\d+(?:[.,]\d+)?\s*(?:€|euro|eur|cent)\b", re.IGNORECASE)


def _vocabulary_candidates(
    ctx: CaptionContext,
    cues: Mapping[int, WordCues],
    vocabulary: Sequence[EmojiRule],
) -> list[EmojiCandidate]:
    """Structured vocabulary matching (longest stem wins, exact-word safety, commerce facts)."""
    found: list[EmojiCandidate] = []
    group_has_price = any(
        cues[w.key].fact is not None and cues[w.key].fact.kind is FactKind.PRICE  # type: ignore[union-attr]
        for w in ctx.words
    )
    sentence_has_price = bool(_PRICE_IN_SENTENCE_RE.search(ctx.current_sentence or ""))
    for i, w in enumerate(ctx.words):
        cue = cues[w.key]
        triggers: list[str] = []
        if cue.fact is not None and cue.fact.kind is FactKind.PRICE:
            triggers.append("fact:price")
        if cue.fact is not None and cue.fact.kind is FactKind.RANK and cue.fact.rank == 1:
            triggers.append("fact:rank1")
        rule: EmojiRule | None = None
        for r in vocabulary:
            if r.trigger in triggers:
                rule = r
                break
        if rule is None:
            stem = bare(w.text)
            matches = [
                r
                for r in vocabulary
                if not r.trigger.startswith("fact:")
                and (
                    stem == r.trigger.casefold()
                    if r.exact
                    else _matches_stem(stem, r.trigger.casefold())
                )
            ]
            rule = max(matches, key=lambda r: len(r.trigger), default=None)
        if rule is None:
            continue
        # Wait for the actual spoken price ("1,99 Euro") when the same sentence states a price
        # in an upcoming caption group, instead of firing early on the verb "kostet".
        if rule.trigger == "kost" and sentence_has_price and not group_has_price:
            continue
        category = _MEANING_CATEGORY.get(rule.meaning, "OBJECT")
        base_rel = 0.96 if rule.trigger.startswith("fact:") else 0.80
        # Boost if word is emphasised vocally or structurally
        if cue.score >= 0.6:
            base_rel = min(0.97, base_rel + 0.06)
        found.append(
            EmojiCandidate(
                emoji=rule.emoji,
                category=category,
                relevance=round(base_rel, 3),
                reason=f"Matched spoken {rule.meaning} ({w.text})",
                word_index=i,
                trigger=rule.trigger,
                meaning=rule.meaning,
                timing_strategy="keyword",
                source="vocabulary",
            )
        )
    return found


def _indexed_catalog_candidates(
    ctx: CaptionContext,
    cues: Mapping[int, WordCues],
    catalog: Mapping[str, IndexedEmoji],
) -> list[EmojiCandidate]:
    """Search the enriched 1,595-emoji local catalog's German keywords for rich coverage."""
    if not catalog:
        return []
    group_has_price = any(
        cues[w.key].fact is not None and cues[w.key].fact.kind is FactKind.PRICE  # type: ignore[union-attr]
        for w in ctx.words
    )
    sentence_has_price = bool(_PRICE_IN_SENTENCE_RE.search(ctx.current_sentence or ""))
    found: list[EmojiCandidate] = []
    seen_canonical: set[str] = set()
    for i, w in enumerate(ctx.words):
        stem = _fold(bare(w.text))
        if len(stem) < 4:
            continue
        # Defer bare price verbs when the explicit price amount is spoken later in the sentence
        if sentence_has_price and not group_has_price and stem in ("kostet", "kosten", "preis"):
            continue
        best: tuple[float, IndexedEmoji, str] | None = None
        for item in catalog.values():
            for kw in item.keywords_de:
                kw_f = _fold(kw)
                if " " in kw_f or len(kw_f) < 4:
                    continue
                if stem == kw_f:
                    score = 0.84
                elif len(kw_f) >= 6 and (stem.startswith(kw_f) or kw_f in stem[1:]):
                    score = 0.76
                else:
                    continue
                if best is None or score > best[0]:
                    best = (score, item, kw)
        if best is not None:
            score, item, matched_kw = best
            canon = canonical_emoji(item.emoji)
            if canon not in seen_canonical:
                seen_canonical.add(canon)
                found.append(
                    EmojiCandidate(
                        emoji=item.emoji,
                        category=item.category,
                        relevance=score,
                        reason=f"Matched indexed 3D emoji '{item.name}' via '{matched_kw}'",
                        word_index=i,
                        trigger=f"catalog:{item.code}",
                        meaning=item.name,
                        animation_style=item.default_animation,
                        timing_strategy="keyword",
                        source="catalog",
                    )
                )
    return found


def _contextual_candidates(
    ctx: CaptionContext,
    cues: Mapping[int, WordCues],
) -> tuple[list[EmojiCandidate], set[str]]:
    """Evaluate semantic + figurative patterns using current & surrounding sentence context."""
    group_text = _fold(" ".join(w.text for w in ctx.words))
    cur_sent = _fold(ctx.current_sentence or group_text)
    surrounding = _fold(f"{ctx.previous_sentence} {ctx.current_sentence} {ctx.next_sentence}")
    candidates: list[EmojiCandidate] = []
    suppressed: set[str] = set()

    has_price_fact = any(
        cues[w.key].fact is not None and cues[w.key].fact.kind is FactKind.PRICE  # type: ignore[union-attr]
        for w in ctx.words
    )

    for pattern in _CONTEXT_PATTERNS:
        hit_primary = any(_contains_phrase(group_text, t) for t in pattern.primary_terms)
        hit_context_here = any(_contains_phrase(group_text, t) for t in pattern.context_terms)
        is_figurative = pattern.name.startswith("figurative:")
        # For figurative idioms split across short 9:16 caption groups (e.g. "Der Preis ist" |
        # "komplett explodiert"), recognize the idiom across the whole current sentence!
        if not hit_primary and is_figurative and hit_context_here:
            hit_primary = any(_contains_phrase(cur_sent, t) for t in pattern.primary_terms)
        if not hit_primary:
            continue
        haystack = surrounding if pattern.allow_surrounding_context else cur_sent
        hit_context = any(_contains_phrase(haystack, t) for t in pattern.context_terms) or (
            pattern.name == "context:bargain_price" and has_price_fact
        )
        if pattern.requires_context and not hit_context:
            continue
        # Find the best spoken word inside this group to synchronize to
        anchor = _find_anchor_word(ctx.words, pattern.primary_terms)
        if is_figurative and not any(
            _contains_phrase(group_text, t) for t in pattern.primary_terms
        ):
            anchor = _find_anchor_word(ctx.words, pattern.context_terms)
            # Suppress generic literal "preis" -> 💶 on the subject group of a price explosion
            suppressed.add(canonical_emoji("💶"))
        if pattern.name == "context:bargain_price" and has_price_fact:
            price_idx = next(
                (
                    idx
                    for idx, w in enumerate(ctx.words)
                    if cues[w.key].fact is not None and cues[w.key].fact.kind is FactKind.PRICE  # type: ignore[union-attr]
                ),
                anchor,
            )
            anchor = price_idx
        for sup in pattern.suppress_emojis:
            suppressed.add(canonical_emoji(sup))
        context_bonus = 0.02 if hit_context and not pattern.requires_context else 0.0
        for emoji, rel, reason, anim in pattern.candidates:
            candidates.append(
                EmojiCandidate(
                    emoji=emoji,
                    category=pattern.category,
                    relevance=min(0.99, round(rel + context_bonus, 3)),
                    reason=reason,
                    word_index=anchor,
                    trigger=pattern.name,
                    meaning=pattern.category.lower(),
                    animation_style=anim,
                    timing_strategy=pattern.timing,
                    source="contextual",
                )
            )
    return candidates, suppressed


def resolve_animation_pair(
    category: str,
    candidate_style: str,
    profile_entry: str,
    profile_exit: str,
    *,
    calm: bool,
) -> tuple[str, str]:
    """Choose physically coherent (entrance, exit) styles matched to meaning & preset."""
    if calm:
        return "fade_in", "fade_out"
    cat_entry, cat_exit = CATEGORY_ANIMATIONS.get(category.upper(), ("throw_in", "arc_out"))
    if profile_entry and profile_entry != "auto":
        entry = profile_entry
    elif candidate_style in ENTRANCE_STYLES:
        entry = candidate_style
    else:
        entry = cat_entry
    exit_ = profile_exit if profile_exit and profile_exit != "auto" else cat_exit
    return entry, exit_


def resolve_placement(profile_display: str, profile_placement: str) -> str:
    """Resolve placement mode for motion_graphics_engine (``''`` inline, ``above``, ``left``,
    ``right``, ``keyword``)."""
    if profile_display == "inline":
        return ""
    if profile_placement in ("above", "left", "right", "keyword"):
        return profile_placement
    # "auto" sticker placement defaults to "above" (motion_graphics adapts to band height/safe area)
    return "above"


def select_emojis(
    contexts: Sequence[CaptionContext],
    cues: Mapping[int, WordCues],
    caveat: Callable[[HeardWord], bool],
    duration: Fraction,
    *,
    calm: bool = False,
    catalog: Mapping[str, IndexedEmoji] = {},
    ai_suggestions: Mapping[str, AiGroupSuggestion] = {},
) -> list[EmojiSelection]:
    """Rank and choose context-aware emojis across all caption groups of an edit.

    Guarantees:
    - Never chooses emojis when disabled or ``no_emoji`` is set.
    - Respects clause-level negations and caveat sentences (warnings only in caveats).
    - Prefers figurative/contextual meanings over naive literal keyword matches.
    - Enforces minimum confidence, spacing (``min_spacing``), per-minute budget
      (``max_per_minute``), repetition avoidance (never twice in a row, ``repeat_spacing``),
      and sticker room before caption end.
    - Supports 1 strong emoji by default, or up to ``max_per_caption`` only when a second
      high-confidence complementary emoji genuinely adds visual value.
    """
    selections: list[EmojiSelection] = []
    last_at: Fraction | None = None
    last_seen: dict[str, Fraction] = {}
    last_emoji_canon: str | None = None
    minutes = max(float(duration) / 60.0, 1e-6)

    for ctx in contexts:
        rules = ctx.profile.emoji
        if not rules.enabled or ctx.no_emoji or rules.max_per_minute <= 0 or not ctx.words:
            continue
        allowed_total = max(1, math.floor(rules.max_per_minute * minutes))
        if len(selections) >= allowed_total:
            continue

        # 1. Gather candidates from all available intelligence layers
        ctx_cands, suppressed = _contextual_candidates(ctx, cues)
        vocab_cands = _vocabulary_candidates(ctx, cues, rules.vocabulary)
        cat_cands = _indexed_catalog_candidates(ctx, cues, catalog)

        ai_group = ai_suggestions.get(ctx.group_id)
        ai_cands: list[EmojiCandidate] = []
        if rules.semantic_ai and ai_group is not None and ai_group.candidates:
            for ac in ai_group.candidates:
                canon = canonical_emoji(ac.emoji)
                # Validate AI emoji against the local asset index when one is loaded
                if catalog and canon not in catalog:
                    continue
                word_idx = min(max(ac.word_index, 0), len(ctx.words) - 1)
                ai_cands.append(
                    EmojiCandidate(
                        emoji=catalog[canon].emoji if canon in catalog else ac.emoji,
                        category=ac.category.upper() if ac.category else "REACTION",
                        relevance=round(min(max(ac.relevance, 0.0), 1.0), 3),
                        reason=ac.reason or "AI contextual match",
                        word_index=word_idx,
                        trigger=ac.trigger or "ai:semantic",
                        meaning=ac.meaning or ac.category.lower(),
                        animation_style=ac.animation_style,
                        exit_style=ac.exit_style,
                        timing_strategy=ac.timing_strategy or "keyword",
                        source="ai",
                    )
                )

        # Merge candidates by canonical emoji, keeping the highest-relevance evidence
        merged: dict[str, EmojiCandidate] = {}
        # Priority order: AI (when high confidence) & contextual patterns > vocabulary > catalog
        for cand in (*ai_cands, *ctx_cands, *vocab_cands, *cat_cands):
            canon = canonical_emoji(cand.emoji)
            if not canon or canon in suppressed:
                continue
            # If figurative AI explicitly flagged non-literal, suppress literal 💥 on price words
            if (
                ai_group is not None
                and ai_group.figurative
                and canon == canonical_emoji("💥")
                and any(
                    k in _fold(ctx.current_sentence or "")
                    for k in ("preis", "kosten", "euro", "geld")
                )
            ):
                continue
            prev = merged.get(canon)
            if prev is None or cand.relevance > prev.relevance:
                merged[canon] = cand

        if not merged:
            continue

        # 2. Filter & score candidates with context, negation, caveat, timing & repetition rules
        min_conf = rules.min_confidence
        scored: list[tuple[float, EmojiCandidate, HeardWord]] = []
        for canon, cand in merged.items():
            idx = min(max(cand.word_index, 0), len(ctx.words) - 1)
            word = ctx.words[idx]
            # Never decorate a negated statement (except explicit warning/failure/sarcasm)
            if cand.category not in ("WARNING", "FAILURE", "SARCASM") and _is_negated(
                ctx.words, idx, ctx.current_sentence
            ):
                continue
            # Caveat sentences only allow warning emojis
            if caveat(word) and cand.category != "WARNING" and cand.meaning != "warning":
                continue
            # Ensure enough time remains for sticker fly-in + hold + parallel fly-out
            if rules.display == "sticker" and ctx.end - word.start < STICKER_ROOM:
                # Step back at most 1 word inside the phrase if needed
                if idx > 0 and ctx.end - ctx.words[idx - 1].start >= STICKER_ROOM:
                    word = ctx.words[idx - 1]
                else:
                    continue
            # Repetition avoidance
            if rules.avoid_repetition:
                if last_emoji_canon is not None and canon == last_emoji_canon:
                    continue
                seen = last_seen.get(canon)
                if seen is not None and word.start - seen < Fraction(rules.repeat_spacing):
                    continue
            # Spacing from previous caption's emoji
            if last_at is not None and word.start - last_at < Fraction(rules.min_spacing):
                continue
            # Emotional / beat emphasis bonus
            score = cand.relevance
            if cues[word.key].score >= 0.65:
                score = min(0.99, score + 0.03)
            if ctx.beat_function in ("hook", "payoff", "turning_point"):
                score = min(0.99, score + 0.02)
            # Small bonus when local 3D asset catalog confirms asset exists
            if catalog and canon in catalog:
                score = min(0.99, score + 0.01)
            if score < min_conf:
                continue
            scored.append((round(score, 4), cand, word))

        if not scored:
            continue

        scored.sort(key=lambda item: (-item[0], item[1].word_index, item[1].emoji))
        ranked_candidates = tuple(item[1] for item in scored[:5])

        # 3. Deliberate selection: prefer 1 strong emoji; allow 2+ only when genuinely valuable
        max_here = max(1, rules.max_per_caption)
        chosen_for_group: list[tuple[float, EmojiCandidate, HeardWord]] = []
        used_categories: set[str] = set()
        for score, cand, word in scored:
            if len(chosen_for_group) >= max_here:
                break
            if len(selections) + len(chosen_for_group) >= allowed_total:
                break
            if not chosen_for_group:
                chosen_for_group.append((score, cand, word))
                used_categories.add(cand.category)
            else:
                # Strict quality gate for a second emoji in the same caption:
                # must be very high confidence, distinct visual concept, and expressive context
                second_floor = max(min_conf + 0.14, 0.84)
                if score < second_floor:
                    continue
                if cand.category in used_categories and cand.category not in (
                    "FIREWORKS",
                    "HUMOR",
                    "MONEY",
                    "TRANSPORT",
                    "CELEBRATION",
                ):
                    continue
                chosen_for_group.append((score, cand, word))
                used_categories.add(cand.category)

        for score, cand, word in chosen_for_group:
            canon = canonical_emoji(cand.emoji)
            entry_anim, exit_anim = resolve_animation_pair(
                cand.category,
                cand.animation_style,
                rules.animation_style,
                rules.exit_style,
                calm=calm,
            )
            timing_strat = (
                rules.timing_strategy if rules.timing_strategy != "auto" else cand.timing_strategy
            )
            placement = resolve_placement(rules.display, rules.placement)
            selections.append(
                EmojiSelection(
                    group_id=ctx.group_id,
                    word=word,
                    emoji=cand.emoji,
                    category=cand.category,
                    meaning=cand.meaning or cand.category.lower(),
                    trigger=cand.trigger or "semantic",
                    confidence=round(score, 3),
                    reason=cand.reason,
                    animation_style=entry_anim,
                    exit_style=exit_anim,
                    timing_strategy=timing_strat,
                    placement=placement,
                    candidates=ranked_candidates,
                )
            )
            last_at = word.start
            last_seen[canon] = word.start
            last_emoji_canon = canon

    return selections
