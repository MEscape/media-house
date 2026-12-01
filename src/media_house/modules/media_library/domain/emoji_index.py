"""Structured local emoji asset index: pure domain model, taxonomy and search.

Every indexed emoji asset carries consistent visual style metadata, licensing provenance,
extensible semantic taxonomy categories, and English + German search keywords so downstream
intelligence and rendering modules can select and draw high-resolution local assets without
guessing or re-scanning disk.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

#: Extensible core semantic taxonomy for emoji classification (custom categories are allowed).
EMOJI_CATEGORIES: Final[tuple[str, ...]] = (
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

#: Variation selectors (text/emoji presentation) stripped for canonical lookup.
_VARIATION_SELECTORS: Final = frozenset({0xFE0E, 0xFE0F})


def normalize_emoji(glyph: str) -> str:
    """Strip presentation selectors so ``'🏎️'`` and ``'🏎'`` resolve to the same asset."""
    return "".join(ch for ch in glyph.strip() if ord(ch) not in _VARIATION_SELECTORS)


def emoji_code(glyph: str) -> str:
    """Canonical lowercase hyphenated hex codepoint string without FE0F (e.g. ``'1f525'``)."""
    clean = normalize_emoji(glyph)
    return "-".join(f"{ord(ch):x}" for ch in clean)


def _fold(text: str) -> str:
    return (
        text.casefold()
        .replace("ä", "ae")
        .replace("ö", "oe")
        .replace("ü", "ue")
        .replace("ß", "ss")
        .strip()
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class EmojiAssetEntry:
    """One indexed high-resolution local emoji asset with full provenance and semantics."""

    asset_id: str
    emoji: str
    unicode: str
    code: str
    name: str
    display_name: str
    group: str
    category: str
    keywords: tuple[str, ...] = ()
    keywords_de: tuple[str, ...] = ()
    semantic_description: str = ""
    relative_path: str = ""
    source: str = ""
    license: str = ""
    resolution: tuple[int, int] = (256, 256)
    formats: tuple[str, ...] = ("png",)
    style: str = "fluent3d"
    default_animation: str = "throw_in"

    @property
    def canonical(self) -> str:
        return normalize_emoji(self.emoji)

    def matches_category(self, category: str) -> bool:
        return self.category.upper() == category.upper()


@dataclass(frozen=True, slots=True, kw_only=True)
class EmojiSearchHit:
    """One ranked match from searching the local emoji asset index."""

    entry: EmojiAssetEntry
    score: float
    matched_terms: tuple[str, ...] = ()


class EmojiIndex:
    """Immutable in-memory index of available local emoji assets (O(1) glyph/code lookup)."""

    def __init__(self, entries: Sequence[EmojiAssetEntry]) -> None:
        self._entries: tuple[EmojiAssetEntry, ...] = tuple(entries)
        self._by_canonical: dict[str, EmojiAssetEntry] = {}
        self._by_code: dict[str, EmojiAssetEntry] = {}
        self._by_id: dict[str, EmojiAssetEntry] = {}
        self._by_category: dict[str, list[EmojiAssetEntry]] = {}
        for entry in self._entries:
            self._by_canonical.setdefault(entry.canonical, entry)
            self._by_code.setdefault(entry.code.lower(), entry)
            self._by_id.setdefault(entry.asset_id, entry)
            self._by_category.setdefault(entry.category.upper(), []).append(entry)
            # Also index base codepoint (before ZWJ) as fallback only if not already claimed
            base = entry.code.lower().split("-")[0]
            if base and base not in self._by_code:
                self._by_code[base] = entry

    def __len__(self) -> int:
        return len(self._entries)

    @property
    def entries(self) -> tuple[EmojiAssetEntry, ...]:
        return self._entries

    def categories(self) -> tuple[str, ...]:
        return tuple(sorted(self._by_category))

    def by_category(self, category: str) -> tuple[EmojiAssetEntry, ...]:
        return tuple(self._by_category.get(category.upper(), ()))

    def get(self, glyph_or_code: str) -> EmojiAssetEntry | None:
        """Resolve an emoji by Unicode glyph, codepoint hex (``1f525``), or ``asset_id``."""
        if not glyph_or_code:
            return None
        if glyph_or_code in self._by_id:
            return self._by_id[glyph_or_code]
        norm = normalize_emoji(glyph_or_code)
        if norm in self._by_canonical:
            return self._by_canonical[norm]
        code = emoji_code(glyph_or_code)
        if code in self._by_code:
            return self._by_code[code]
        low = glyph_or_code.strip().lower()
        if low in self._by_code:
            return self._by_code[low]
        # Strip ZWJ gender/skin modifiers to find base emoji (e.g. 🤦‍♂️ -> 🤦)
        if "-" in code:
            base = code.split("-")[0]
            return self._by_code.get(base)
        return None

    def has(self, glyph_or_code: str) -> bool:
        return self.get(glyph_or_code) is not None

    def search(
        self,
        query: str,
        *,
        category: str | None = None,
        limit: int = 12,
    ) -> tuple[EmojiSearchHit, ...]:
        """Deterministic keyword & semantic search across German + English metadata."""
        folded_query = _fold(query)
        terms = tuple(t for t in folded_query.split() if len(t) >= 2)
        if not terms and not category:
            return ()
        pool: Sequence[EmojiAssetEntry] = self.by_category(category) if category else self._entries
        scored: list[EmojiSearchHit] = []
        for entry in pool:
            score = 0.0
            matched: list[str] = []
            name_f = _fold(entry.name)
            de_f = tuple(_fold(k) for k in entry.keywords_de)
            en_f = tuple(_fold(k) for k in entry.keywords)
            desc_f = _fold(entry.semantic_description)
            if not terms:
                score = 0.5
            for term in terms:
                if term == name_f or term in de_f:
                    score += 1.0
                    matched.append(term)
                elif term in en_f:
                    score += 0.85
                    matched.append(term)
                elif any(k.startswith(term) or (len(term) >= 5 and term in k) for k in de_f):
                    score += 0.7
                    matched.append(term)
                elif term in name_f or any(k.startswith(term) for k in en_f):
                    score += 0.55
                    matched.append(term)
                elif term in desc_f:
                    score += 0.35
                    matched.append(term)
            if score > 0.0:
                if entry.keywords_de:
                    score += 0.05  # mild boost for curated German-mapped assets
                scored.append(
                    EmojiSearchHit(
                        entry=entry,
                        score=round(score, 4),
                        matched_terms=tuple(dict.fromkeys(matched)),
                    )
                )
        scored.sort(key=lambda h: (-h.score, h.entry.code))
        return tuple(scored[: max(1, limit)])
