"""The configurable knobs of the caption engine (format profiles are data).

Three independent decision areas, each its own group of knobs:

* selection   (``selection``, ``transcript``): which mode and which spoken words are shown;
* presentation (``segmentation``, ``layout``): how shown words are grouped, timed and placed;
* expression  (``emphasis``, ``emoji``, ``animation``): what is highlighted, decorated, moved.

``subtitles`` configures the closed-caption export (always the full transcript, independent of
the burned-in mode). Every user-facing knob carries ``dataclasses.field`` metadata for a future
settings UI (``label``, ``help``, ``unit``, ``min``, ``max``, ``step``, ``choices``, ``kind``,
``advanced``); ``problems()`` is derived from that metadata, so UI ranges and engine checks
cannot drift. Colours, fonts, zones and motion durations are NOT here: they come from the
resolved visual style. Precedence: profile defaults -> channel identity (style look fills the
``0 = style`` knobs) -> format profile -> project ``overrides`` -> ``section_overrides`` ->
per-item person decisions.
"""

from collections.abc import Mapping
from dataclasses import MISSING, Field, asdict, dataclass, field, fields, is_dataclass, replace
from typing import Any, Final

from media_house.modules.caption_engine.domain.errors import InvalidCaptionConfig
from media_house.modules.caption_engine.domain.values import CaptionMode, Cue

type JsonValue = str | int | float | bool | list[JsonValue] | dict[str, JsonValue] | None

MODES: Final = tuple(m.value for m in CaptionMode)
LEVELS: Final = ("medium", "high", "critical")


def _k[T](default: T, label: str, **meta: object) -> T:
    found: T = field(default=default, metadata={"label": label, **meta})
    return found


def _num[T: (int, float)](
    default: T,
    label: str,
    lo: T,
    hi: T,
    step: T,
    unit: str = "",
    help: str = "",  # noqa: A002
    advanced: bool = False,
) -> T:
    return _k(default, label, min=lo, max=hi, step=step, unit=unit, help=help, advanced=advanced)


# --- selection -------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True, kw_only=True)
class Selection:
    mode: str = _k(
        CaptionMode.KEY_INFORMATION.value,
        "Caption mode",
        choices=MODES,
        help="full = all speech; selective = important sentences; emphasis_only = strong"
        " phrases; key_information = prices, ranks, specs, names; disabled = none burned in.",
    )
    selective_share: float = _num(
        0.35, "Selective share", 0.05, 0.9, 0.05, "fraction", "Most speech time captioned."
    )
    selective_min_score: float = _num(
        0.45, "Selective threshold", 0.0, 1.0, 0.05, "score", "Weaker sentences stay uncaptioned."
    )
    key_context_words: int = _num(
        1, "Key info context", 0, 3, 1, "words", "Words kept around a fact ('nur 19,99 €')."
    )
    already_captioned_share: float = _num(
        0.3, "Already captioned from", 0.1, 1.0, 0.05, "fraction",
        "Share of the heard words the picture already shows as burned-in captions (video"
        " analysis) from which no captions are added on top.", advanced=True,
    )  # fmt: skip
    already_captioned_window: float = _num(
        1.0, "On-screen text window", 0.0, 3.0, 0.1, "s",
        "How far a spoken word may be from a sampled frame showing the same word.", advanced=True,
    )  # fmt: skip
    #: Story beat functions whose sentences are always candidates in selective mode.
    beat_functions: tuple[str, ...] = ("hook", "payoff", "turning_point", "call_to_action")


@dataclass(frozen=True, slots=True, kw_only=True)
class Transcript:
    language: str = _k(
        "de",
        "Caption language",
        help="Transcripts in another language are not burned in (re-transcription is asked).",
    )
    min_confidence: float = _num(
        0.3, "Confidence floor", 0.0, 0.9, 0.05, "probability", "Less certain words are dropped."
    )
    cut_word_min_share: float = _num(
        0.6, "Cut word kept from", 0.3, 1.0, 0.05, "fraction",
        "A word a cut splits is shown only when this share of it is heard.", advanced=True,
    )  # fmt: skip
    unreliable_share: float = _num(
        0.3, "Re-transcribe above", 0.05, 1.0, 0.05, "fraction",
        "Share of unusable words that asks audio_intelligence to re-transcribe.", advanced=True,
    )  # fmt: skip


# --- presentation ----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True, kw_only=True)
class Segmentation:
    max_words: int = _num(7, "Words per caption", 1, 20, 1, "words")
    max_chars_per_line: int = _num(
        0, "Characters per line", 0, 60, 1, "chars", "0 = the style's caption look."
    )
    max_lines: int = _num(0, "Lines", 0, 3, 1, "lines", "0 = the style's caption look.")
    min_duration: float = _num(1.0, "Shortest caption", 0.2, 3.0, 0.1, "seconds")
    max_duration: float = _num(5.0, "Longest caption", 1.0, 10.0, 0.5, "seconds")
    reading_cps: float = _num(
        17.0, "Reading speed", 8.0, 30.0, 1.0, "chars/s", "German adult reading speed is ~17."
    )
    pause_split: float = _num(
        0.45, "Pause split", 0.1, 2.0, 0.05, "seconds", "A pause this long starts a new caption."
    )
    sentence_boundaries: bool = _k(True, "Break at sentence ends")
    phrase_boundaries: bool = _k(True, "Prefer phrase breaks", help="Commas, conjunctions.")
    lead_in: float = _num(0.0, "Lead-in", 0.0, 0.5, 0.02, "seconds", advanced=True)
    linger: float = _num(
        0.3, "Linger", 0.0, 1.5, 0.05, "seconds", "Stays after the last word.", advanced=True
    )
    min_gap: float = _num(0.08, "Gap between captions", 0.0, 0.5, 0.02, "seconds", advanced=True)
    tolerance: float = _num(
        0.04, "Timing tolerance", 0.0, 0.5, 0.01, "seconds",
        "Allowed drift between a caption and its words.", advanced=True,
    )  # fmt: skip
    overlap: str = _k(
        "trim",
        "Overlapping speech",
        choices=("trim", "drop_later"),
        help="trim = the earlier caption ends early; drop_later = the later one is not shown.",
    )
    break_on_speaker: bool = _k(True, "New caption per speaker")


@dataclass(frozen=True, slots=True, kw_only=True)
class Layout:
    look: str = _k(
        "style", "Caption look", choices=("style", "word_group", "line"),
        help="style = the format profile's default look.",
    )  # fmt: skip
    avoid_subjects: bool = _k(True, "Avoid faces and subjects")
    subject_margin: float = _num(0.02, "Subject margin", 0.0, 0.1, 0.01, "fraction", advanced=True)
    char_width_em: float = _num(
        0.52, "Average glyph width", 0.3, 0.8, 0.02, "em",
        "Width estimate for layout intent (motion measures the real font).", advanced=True,
    )  # fmt: skip


# --- expression ------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True, kw_only=True)
class LexiconEntry:
    """A lower-case word stem that signals a cue (German channel vocabulary)."""

    stem: str
    cue: Cue


_LEXICON: Final = tuple(
    LexiconEntry(stem=s, cue=c)
    for c, stems in (
        (Cue.WARNING, ("achtung", "vorsicht", "gefährlich", "gefahr", "verboten", "illegal",
                       "niemals", "warnung", "aufpassen")),
        (Cue.CONTRAST, ("aber", "dagegen", "stattdessen", "besser", "schlechter", "billiger",
                        "teurer", "günstiger", "mehr", "weniger", "doppelt", "halb")),
        (Cue.STRONG_CLAIM, ("krass", "brutal", "unglaublich", "wahnsinn", "mega", "absolut",
                            "bester", "beste", "besten", "lautest", "stärkst", "größt", "geil",
                            "hammer", "irre", "heftig", "sensation", "neu", "exklusiv")),
    )
    for s in stems
)  # fmt: skip


@dataclass(frozen=True, slots=True, kw_only=True)
class Emphasis:
    enabled: bool = _k(True, "Emphasis")
    max_per_caption: int = _num(1, "Per caption", 0, 3, 1, "words")
    max_share: float = _num(
        0.15, "Emphasis density", 0.0, 0.5, 0.01, "fraction", "Most shown words emphasised."
    )
    min_word_gap: int = _num(
        3, "Words between", 0, 10, 1, "words", "Emphasised words never sit closer.", advanced=True
    )
    shown_from: str = _k("medium", "Highlight from", choices=LEVELS)
    vocal_weight: float = _num(
        0.3, "Vocal weight", 0.0, 1.0, 0.05, "fraction",
        "Share of the score from delivery (the loudest word is not always the key word).",
        advanced=True,
    )  # fmt: skip
    #: Words that signal a warning, a contrast or a strong claim.
    lexicon: tuple[LexiconEntry, ...] = _LEXICON


@dataclass(frozen=True, slots=True, kw_only=True)
class EmojiRule:
    """A case-folded stem (or ``fact:<kind>``) -> one emoji with its meaning. A stem matches
    every spoken word starting with it (the longest matching stem wins); an ``exact`` rule
    matches the whole word only (short words: "top" must not light up "topf")."""

    trigger: str
    emoji: str
    meaning: str
    exact: bool = False


#: (stems, emoji, meaning): stems are case-folded ("groß" is spelled "gross"); a stem ending
#: in "=" matches the whole word only. Common German video topics, no filler particles
#: ("ja", "genau" and "halt" are heard in almost every sentence and would mean nothing).
_VOCABULARY: Final = (
    ("fact:price", "💶", "price"),
    ("fact:rank1", "🏆", "first place"),
    ("euro= preis kost", "💶", "price"),
    ("geld bezahl", "💰", "money"),
    ("cent=", "🪙", "small money"),
    ("teuer", "💸", "expensive"),
    ("günstig billig spar schnäppchen", "🤑", "cheap"),
    ("deal sale= rabatt angebot aktion reduziert prozent", "🏷️", "deal"),
    ("feuer brenn heiss flamm", "🔥", "fire"),
    ("heftig mega", "🔥", "intensity"),
    ("feuerwerk batterie silvester jahreswechsel", "🎆", "fireworks"),
    ("böller knaller", "🧨", "firecracker"),
    ("schuss", "🎇", "shots"),
    ("rakete flieg", "🚀", "rocket"),
    ("explod explos knall bumm boom", "💥", "explosion"),
    ("uhr= uhrzeit wecker countdown", "⏰", "time"),
    ("zeit= sekunde minute stunde dauer", "⏱️", "duration"),
    ("nacht= nachts= abend dunkel", "🌙", "night"),
    ("mitternacht", "🕛", "midnight"),
    ("stern star= beste= bester= besten= bestes=", "⭐", "best"),
    ("gewinn sieg champion platz=", "🏆", "winner"),
    ("top= gut= gute= guter= gutes= super= empfehl lohn", "👍", "recommendation"),
    ("perfekt", "👌", "perfect"),
    ("einkauf kauf shop warenkorb bestell", "🛒", "shopping"),
    ("paket karton box unbox auspack", "📦", "unboxing"),
    ("liefer", "🚚", "delivery"),
    ("geschenk gratis kostenlos", "🎁", "gift"),
    ("schau guck sieh seht= look ausseh", "👀", "look"),
    ("wow omg=", "😮", "surprise"),
    ("krass unglaublich wahnsinn irre= hammer=", "🤯", "amazement"),
    ("verrückt", "🤪", "crazy"),
    ("lach lustig witzig haha", "😂", "laugh"),
    ("liebe= lieben= liebt= verliebt lieblings herz love=", "❤️", "love"),
    ("achtung vorsicht warn gefahr gefähr", "⚠️", "warning"),
    ("richtig stimmt= geschafft funktionier klappt=", "✅", "check"),
    ("nein= falsch fehler kaputt", "❌", "mistake"),
    ("frag warum= wieso= weshalb=", "❓", "question"),
    ("licht hell", "💡", "light"),
    ("leucht glitzer funkel strahl", "✨", "sparkle"),
    ("bunt farb", "🌈", "colourful"),
    ("laut sound krach lärm", "🔊", "loudness"),
    ("schnell rasant blitz tempo speed", "⚡", "speed"),
    ("gross riesig gigant maximal max=", "💯", "big"),
    ("klein mini winzig", "🤏", "small"),
    ("vergleich gewicht gramm kilo", "⚖️", "compare / weight"),
    ("versus= vs=", "🆚", "versus"),
    ("meter zentimeter höhe", "📏", "height"),
    ("himmel", "🌌", "sky"),
    ("party feier", "🎉", "party"),
    ("neujahr prost", "🥂", "new year"),
    ("stark", "💪", "strong"),
    ("datum termin dezember januar november oktober verkaufsstart", "📅", "date"),
    ("highlight favorit", "⭐", "highlight"),
    ("artikel produkt", "🛍️", "article"),
    ("dran= holen", "👉", "your turn"),
    ("abgeliefert", "✅", "delivered a result"),
    ("ansehen anschau", "👀", "look"),
)
_EMOJIS: Final = tuple(
    EmojiRule(trigger=s.removesuffix("="), emoji=e, meaning=m, exact=s.endswith("="))
    for stems, e, m in _VOCABULARY
    for s in stems.split()
)


@dataclass(frozen=True, slots=True, kw_only=True)
class Emoji:
    enabled: bool = _k(False, "Emojis", help="Off for serious and technical formats.")
    max_per_minute: float = _num(2.0, "Emojis per minute", 0.0, 20.0, 0.5, "per minute")
    max_per_caption: int = _num(
        1,
        "Max emojis per caption",
        1,
        3,
        1,
        "emojis",
        "Prefer one strong emoji; allow 2+ only when genuinely valuable.",
    )
    min_spacing: float = _num(8.0, "Emoji spacing", 2.0, 60.0, 1.0, "seconds")
    repeat_spacing: float = _num(
        45.0, "Same emoji again after", 5.0, 300.0, 5.0, "seconds", advanced=True
    )
    min_confidence: float = _num(
        0.65,
        "Minimum relevance confidence",
        0.1,
        0.95,
        0.05,
        "score",
        "Weak emoji candidates below this score are skipped.",
    )
    avoid_repetition: bool = _k(
        True,
        "Avoid repeated emojis",
        help="Prevent repeating the same emoji consecutively or inside the repeat window.",
    )
    semantic_ai: bool = _k(
        True,
        "Semantic AI detection",
        help="Use batched contextual AI classification when an AI provider is configured.",
    )
    display: str = _k(
        "inline",
        "Emoji display",
        choices=("inline", "sticker"),
        help="inline = a small emoji after its word; sticker = a big emoji above/beside the line"
        " that flies in with physics when the word is spoken and out before the caption leaves.",
    )
    placement: str = _k(
        "auto",
        "Placement",
        choices=("auto", "above", "left", "right", "keyword"),
        help="Where sticker emojis appear relative to captions (auto adapts to band safe area).",
    )
    timing_strategy: str = _k(
        "auto",
        "Timing strategy",
        choices=("auto", "keyword", "caption_start", "emphasis", "after_punchline"),
        help="When an emoji enters relative to the spoken word or caption.",
    )
    animation_style: str = _k(
        "auto",
        "Entrance style",
        choices=(
            "auto",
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
        ),
        help="auto matches the physics animation style to the spoken context and category.",
    )
    exit_style: str = _k(
        "auto",
        "Exit style",
        choices=("auto", "arc_out", "throw_out", "spin_out", "pop_out", "drop_out", "fade_out"),
        help="Physics fly-out movement paired with parallel opacity fade.",
    )
    physics_intensity: float = _num(
        1.0, "Physics intensity", 0.2, 2.0, 0.1, "x", "Overall momentum and throw travel distance."
    )
    rotation_intensity: float = _num(
        1.0, "Rotation intensity", 0.0, 2.0, 0.1, "x", "Angular velocity and spin amplitude."
    )
    bounce_intensity: float = _num(
        1.0, "Bounce intensity", 0.0, 2.0, 0.1, "x", "Spring overshoot and bounce elasticity."
    )
    animation_speed: float = _num(
        1.0, "Animation speed", 0.5, 2.0, 0.1, "x", "Speed multiplier for entrance and exit."
    )
    size_scale: float = _num(
        1.0, "Emoji size", 0.6, 1.8, 0.1, "x", "Relative visual scale of sticker emojis."
    )
    #: The controlled vocabulary (never free emoji: meaning must not drift).
    vocabulary: tuple[EmojiRule, ...] = _EMOJIS


@dataclass(frozen=True, slots=True, kw_only=True)
class Animation:
    reveal: str = _k(
        "group",
        "Reveal",
        choices=("word_by_word", "group", "static"),
        help="word_by_word = each word appears when spoken; static = no motion.",
    )
    active_word: bool = _k(False, "Active-word highlight", help="The spoken word lights up.")
    intensity: int = _num(
        2, "Intensity", 0, 4, 1, "0-4", "Bounded by the style's intensity ceiling."
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class Subtitles:
    """Closed captions (SRT / WebVTT): the full transcript, never shortened by the mode."""

    enabled: bool = _k(True, "Subtitle export")
    speaker_labels: bool = _k(False, "Speaker labels (WebVTT)")
    segmentation: Segmentation = field(
        default_factory=lambda: Segmentation(
            max_words=16,
            max_chars_per_line=42,
            max_lines=2,
            min_duration=1.0,
            max_duration=7.0,
            reading_cps=17.0,
            pause_split=0.7,
            linger=0.5,
        )
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class CaptionProfile:
    name: str
    description: str
    #: Channel evidence the defaults follow (recorded in the plan).
    evidence: str = ""
    version: int = 1
    selection: Selection = field(default_factory=Selection)
    transcript: Transcript = field(default_factory=Transcript)
    segmentation: Segmentation = field(default_factory=Segmentation)
    layout: Layout = field(default_factory=Layout)
    emphasis: Emphasis = field(default_factory=Emphasis)
    emoji: Emoji = field(default_factory=Emoji)
    animation: Animation = field(default_factory=Animation)
    subtitles: Subtitles = field(default_factory=Subtitles)

    @property
    def mode(self) -> CaptionMode:
        return CaptionMode(self.selection.mode)

    def problems(self) -> list[str]:
        found = knob_problems(self)
        s = self.segmentation
        if s.min_duration >= s.max_duration:
            found.append("segmentation: the shortest caption must be shorter than the longest")
        sub = self.subtitles.segmentation
        if sub.max_chars_per_line < 20 or sub.max_lines < 1:
            found.append("subtitles.segmentation: lines need a length (>= 20) and a count")
        if sub.min_duration >= sub.max_duration:
            found.append("subtitles.segmentation: shortest must be shorter than longest")
        return found


def knob_problems(group: object, prefix: str = "") -> list[str]:
    found: list[str] = []
    for f in fields(group):  # type: ignore[arg-type]
        value = getattr(group, f.name)
        path = f"{prefix}{f.name}"
        if is_dataclass(value):
            found += knob_problems(value, f"{path}.")
            continue
        meta = f.metadata
        if isinstance(value, int | float) and not isinstance(value, bool):
            if "min" in meta and value < meta["min"]:
                found.append(f"{path}: {value} is below {meta['min']}")
            if "max" in meta and value > meta["max"]:
                found.append(f"{path}: {value} is above {meta['max']}")
        if "choices" in meta and value not in meta["choices"]:
            found.append(f"{path}: {value!r} is not one of {', '.join(meta['choices'])}")
        if isinstance(value, str) and "label" in meta and not value.strip():
            found.append(f"{path}: must not be empty")
    return found


def knob_fields(group: type[Any], prefix: str = "") -> list[tuple[str, Field[Any]]]:
    """Every leaf knob as (dotted path, field): what a settings UI lists."""
    found: list[tuple[str, Field[Any]]] = []
    for f in fields(group):
        if f.name in ("name", "description", "evidence", "version"):
            continue
        default = f.default_factory() if f.default_factory is not MISSING else f.default
        if is_dataclass(default):
            found += knob_fields(type(default), f"{prefix}{f.name}.")
        else:
            found.append((f"{prefix}{f.name}", f))
    return found


# --- built-in format profiles (channel discovery, docs/layer4/channel-discovery.md) ----------

_NO_BURN_IN = "6 of 6 recent long videos and both owner favourites have no burned-in captions"
_BASE: Final = CaptionProfile(
    name="generic",
    description="Long-form fallback: only spoken key facts are shown.",
    evidence="2023 assortment videos condense captions to key words; recent long videos show"
    " none, so the fallback stays sparse",
)
_DISABLED: Final = replace(_BASE.selection, mode=CaptionMode.DISABLED.value)
_SHORT_SEGMENTS: Final = Segmentation(
    max_words=4,
    min_duration=0.6,
    max_duration=3.0,
    reading_cps=22.0,
    pause_split=0.3,
    linger=0.15,
)
_FULL: Final = replace(_BASE.selection, mode=CaptionMode.FULL_CAPTIONS.value)
_DYNAMIC: Final = Animation(reveal="word_by_word", active_word=True, intensity=3)
#: Shorts (owner 2026-11-11 "max attention", 2026-11-19 "too conservative"): a big matching
#: emoji flies in on its word about every 3 s (never closer than 2 s), still only where a
#: spoken word matches the vocabulary and never the same one twice within 12 s.
_STICKERS: Final = Emoji(
    enabled=True, max_per_minute=20.0, min_spacing=2.0, repeat_spacing=12.0, display="sticker"
)

PROFILES: Final[dict[str, CaptionProfile]] = {
    p.name: p
    for p in (
        _BASE,
        replace(
            _BASE,
            name="ranking",
            description="Top-N: rank and spec cards (motion graphics) carry the facts.",
            evidence=f"{_NO_BURN_IN} (t_BTkcPy5sw, d2ChnPz3FRg, bw7fkdSK1Vk)",
            selection=_DISABLED,
        ),
        replace(
            _BASE,
            name="brochure_review",
            description="Calm brochure review: prices are price tags, no burned-in captions.",
            evidence=f"{_NO_BURN_IN} (9etWVDZnyOs)",
            selection=_DISABLED,
        ),
        replace(
            _BASE,
            name="shopping_tour",
            description="Real-world tour (owner favourite): no burned-in captions.",
            evidence=f"{_NO_BURN_IN} (dru73YpbQ4Y)",
            selection=_DISABLED,
        ),
        replace(
            _BASE,
            name="unboxing",
            description="Unboxing: no burned-in captions (subtitles exported).",
            evidence=f"{_NO_BURN_IN} (OkjnKFjRFt4)",
            selection=_DISABLED,
        ),
        replace(
            _BASE,
            name="compilation",
            description="Assortment / product-video compilation: spoken facts only.",
            evidence="2023 assortment video (ZUSKEXTAuKI) shows condensed caps word captions;"
            " compilations are mostly manufacturer audio",
            segmentation=replace(_BASE.segmentation, max_words=5),
        ),
        replace(
            _BASE,
            name="nye_uncut",
            description="Midnight uncut: nothing burned in.",
            evidence="y_mj09m0XB4: uncut ambience, no speech captions",
            selection=_DISABLED,
        ),
        replace(
            _BASE,
            name="shorts_haul",
            description="Haul Short: dynamic 2-4 word groups, yellow keyword, emoji punchlines.",
            evidence="nsIVE20ixMM (591k): word-group caps captions, VO 220 wpm; emojis as"
            " punchlines are a recurring pattern",
            selection=_FULL,
            segmentation=_SHORT_SEGMENTS,
            emoji=_STICKERS,
            animation=_DYNAMIC,
        ),
        replace(
            _BASE,
            name="shorts_product_test",
            description="Sponsored product test Short: full word groups with matching emoji.",
            evidence="xCoOYkqzgDo, y1q4lpEEFcI: factual sponsored tests (80 ref px captions); "
            "owner 2026-11-11: Shorts need emoji that fly in and maximum motion",
            selection=_FULL,
            segmentation=_SHORT_SEGMENTS,
            emoji=replace(_STICKERS, max_per_minute=14.0),
            animation=replace(_DYNAMIC, intensity=4),
        ),
        replace(
            _BASE,
            name="shorts_versus",
            description="Versus poll Short: full word groups when someone speaks.",
            evidence="r8A57tnbyKA: mostly graphic; NEfxufh6YLw caps captions with yellow keyword",
            selection=_FULL,
            segmentation=_SHORT_SEGMENTS,
            emoji=_STICKERS,
            animation=_DYNAMIC,
        ),
        replace(
            _BASE,
            name="shorts_meme",
            description="Meme Short: one static sentence-case line in the upper third.",
            evidence="zIxejdVAa0E (986k), P_L7KHcB-_Y: one static line from frame 1",
            selection=_FULL,
            segmentation=Segmentation(
                max_words=10, min_duration=1.0, max_duration=6.0, reading_cps=20.0
            ),
            layout=Layout(look="line"),
            emoji=Emoji(enabled=True, max_per_minute=3.0, min_spacing=5.0),
            animation=Animation(reveal="static", active_word=False, intensity=1),
        ),
    )
}
DEFAULT_PROFILE: Final = "generic"
#: Story format -> caption profile (the visual style's mapping, so both modules agree).
STORY_FORMAT_PROFILE: Final[dict[str, str]] = {
    "top_n": "ranking",
    "review": "brochure_review",
    "talking_head": "brochure_review",
    "unboxing": "unboxing",
    "product_introduction": "compilation",
    "montage": "compilation",
    "short": "shorts_haul",
}
#: Without a story format (the no-speech path) a 9:16 output gets the meme profile.
ASPECT_PROFILE: Final[dict[str, str]] = {"9:16": "shorts_meme"}
#: A Short cut from a long video of this style profile: the long video's captions are not Short
#: captions (a ranking long video has none at all).
SHORT_OF: Final[dict[str, str]] = {"ranking": "shorts_product_test", "compilation": "shorts_haul"}


# --- configuration -----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True, kw_only=True)
class SectionOverride:
    section_id: str
    overrides: Mapping[str, JsonValue]


@dataclass(frozen=True, slots=True, kw_only=True)
class CaptionConfig:
    """``profile``: a built-in name, a custom profile, or ``None`` (the style's format profile,
    else by story format, else by aspect, else ``generic``). ``overrides`` are project-level
    dotted paths (``{"selection.mode": "full_captions"}``)."""

    profile: str | CaptionProfile | None = None
    overrides: Mapping[str, JsonValue] = field(default_factory=dict)
    section_overrides: tuple[SectionOverride, ...] = ()

    def resolve(
        self,
        *,
        style_profile: str | None = None,
        story_format: str | None = None,
        aspect: str | None = None,
    ) -> CaptionProfile:
        if isinstance(self.profile, CaptionProfile):
            profile = self.profile
        else:
            name = (
                self.profile
                or (style_profile if style_profile in PROFILES else None)
                or STORY_FORMAT_PROFILE.get(story_format or "")
                or ASPECT_PROFILE.get(aspect or "", DEFAULT_PROFILE)
            )
            if self.profile is None and aspect == "9:16" and not name.startswith("shorts_"):
                name = SHORT_OF.get(name, "shorts_haul")
            if name not in PROFILES:
                raise InvalidCaptionConfig(
                    f"unknown profile {name!r}; choose one of {', '.join(sorted(PROFILES))}"
                )
            profile = PROFILES[name]
        profile = apply_overrides(profile, self.overrides)
        problems = profile.problems()
        for section in self.section_overrides:
            problems += [
                f"section {section.section_id}: {p}"
                for p in apply_overrides(profile, section.overrides).problems()
            ]
        if problems:
            raise InvalidCaptionConfig("; ".join(problems))
        return profile

    def for_section(self, profile: CaptionProfile, section_id: str | None) -> CaptionProfile:
        for section in self.section_overrides:
            if section.section_id == section_id:
                return apply_overrides(profile, section.overrides)
        return profile

    def fingerprint(self, profile: CaptionProfile) -> dict[str, object]:
        return {
            "profile": asdict(profile),
            "sections": [
                {"section_id": s.section_id, "overrides": dict(sorted(s.overrides.items()))}
                for s in sorted(self.section_overrides, key=lambda s: s.section_id)
            ],
        }


def apply_overrides(profile: CaptionProfile, overrides: Mapping[str, JsonValue]) -> CaptionProfile:
    """``profile`` with dotted-path overrides applied (``{"emoji.enabled": True}``)."""
    for path, value in sorted(overrides.items()):
        profile = _override(profile, path.split("."), value, path)
    return profile


def _override(target: Any, parts: list[str], value: JsonValue, path: str) -> Any:
    head, rest = parts[0], parts[1:]
    if not is_dataclass(target) or head not in {f.name for f in fields(target)}:
        raise InvalidCaptionConfig(f"unknown setting {path!r}")
    if head in ("name", "version", "lexicon", "vocabulary", "beat_functions"):
        raise InvalidCaptionConfig(f"{path!r} cannot be overridden by path")
    current = getattr(target, head)
    new = _override(current, rest, value, path) if rest else _coerce(current, value, path)
    instance: Any = target
    return replace(instance, **{head: new})


def _coerce(current: object, value: JsonValue, path: str) -> object:
    if is_dataclass(current):
        raise InvalidCaptionConfig(f"{path!r} is a group of settings, not a single value")
    if isinstance(current, bool):
        ok = isinstance(value, bool)
    elif isinstance(current, float):
        ok = isinstance(value, int | float) and not isinstance(value, bool)
        if ok:
            return float(value)  # type: ignore[arg-type]
    elif isinstance(current, int):
        ok = isinstance(value, int) and not isinstance(value, bool)
    else:
        ok = isinstance(value, type(current))
    if not ok:
        raise InvalidCaptionConfig(f"{path!r} expects {type(current).__name__}, got {value!r}")
    return value
