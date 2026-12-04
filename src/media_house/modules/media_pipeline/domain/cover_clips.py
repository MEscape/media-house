"""Footage over the sentence that says a phrase: the spoken words decide where a clip covers.

A cover clip ("Pyrounion Unboxing" over "Schallerzeuger von Pyrounion") is placed over the
sentence in which the phrase is said, from the phrase's own word to the sentence's last word, so
the picture arrives with the words and the voice never stops. Pure: words are (text, start, end).
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher

type Word = tuple[str, float, float]

_END = re.compile(r"[.!?]$")
#: A recogniser stretches a sentence's last word over the pause after it: it only lasts this long.
_LAST_WORD = 0.8


@dataclass(frozen=True, slots=True)
class CoverClip:
    """A clip (by library asset id) to show over the sentence that says ``phrase``."""

    footage_asset_id: str
    phrase: str
    footage_start: float
    seconds: float


@dataclass(frozen=True, slots=True)
class CoverSpan:
    """The covered stretch of the take, in the take's own seconds."""

    start: float
    end: float


def _fold(text: str) -> str:
    return re.sub(r"[^\w]", "", text.casefold())


def _alike(a: str, b: str) -> bool:
    return a == b or SequenceMatcher(None, a, b).ratio() >= 0.8


def find_phrase(words: Sequence[Word], phrase: str) -> int | None:
    """Index of the word where ``phrase`` starts (each word alike, so recogniser spellings pass)."""
    want = [w for w in (_fold(p) for p in phrase.split()) if w]
    said = [_fold(w[0]) for w in words]
    for i in range(len(said) - len(want) + 1):
        if want and all(_alike(a, b) for a, b in zip(said[i : i + len(want)], want, strict=True)):
            return i
    return None


def cover_span(words: Sequence[Word], phrase: str) -> CoverSpan | None:
    """From the phrase's first word to the end of its sentence, or ``None`` when nobody says it."""
    at = find_phrase(words, phrase)
    if at is None:
        return None
    last = next((j for j in range(at, len(words)) if _END.search(words[j][0])), len(words) - 1)
    _, start, end = words[last]
    return CoverSpan(words[at][1], start + min(end - start, _LAST_WORD))
