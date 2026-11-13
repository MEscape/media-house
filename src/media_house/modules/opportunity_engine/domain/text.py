# ruff: noqa: RUF001
"""German text helpers for the signal detectors (folding, sentences, stems)."""

import re
from collections.abc import Iterable, Sequence

from media_house.modules.opportunity_engine.domain.model import SpeechWord

_STRIP = " \t.,;:!?\"'“”„()[]«»–—…"
_MONTHS = frozenset(
    {
        "januar",
        "februar",
        "maerz",
        "april",
        "mai",
        "juni",
        "juli",
        "august",
        "september",
        "oktober",
        "november",
        "dezember",
    }
)
_DATE_LEADS = frozenset({"bis", "vom", "zum", "am", "den", "ab", "und", "seit", "dem", "vor"})
_SENTENCE_END = re.compile(r"[A-Za-zÄÖÜäöüß€)»\"“][.!?]+[\"”“»)]*$|[?!]+[\"”“»)]*$")


def fold(word: str) -> str:
    w = word.casefold().strip(_STRIP)
    return w.replace("ß", "ss").replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")


def tokens(words: Sequence[SpeechWord]) -> list[str]:
    return [fold(w.text) for w in words]


def sentences(words: Sequence[SpeechWord]) -> list[tuple[int, int]]:
    """Half-open word index ranges. A digit and a dot ("22.") is a date, not a sentence end."""
    out: list[tuple[int, int]] = []
    start = 0
    n = len(words)
    for i, w in enumerate(words):
        ends = bool(_SENTENCE_END.search(w.text))
        if not ends and re.fullmatch(r".*\d\.", w.text) and i + 1 < n:
            nxt = fold(words[i + 1].text)
            prev = fold(words[i - 1].text) if i > 0 else ""
            nxt_raw = words[i + 1].text
            if nxt not in _MONTHS and prev not in _DATE_LEADS and nxt_raw[:1].isupper():
                ends = True
        if ends:
            out.append((start, i + 1))
            start = i + 1
    if start < n:
        out.append((start, n))
    return out


def has_stem(toks: Iterable[str], stems: Iterable[str]) -> bool:
    stem_t = tuple(stems)
    return any(t.startswith(stem_t) for t in toks)


def find_stem(toks: Sequence[str], stems: Iterable[str]) -> int | None:
    stem_t = tuple(stems)
    for i, t in enumerate(toks):
        if t.startswith(stem_t):
            return i
    return None


def find_phrase(toks: Sequence[str], phrase: Sequence[str]) -> int | None:
    n = len(phrase)
    for i in range(len(toks) - n + 1):
        if all(toks[i + k].startswith(phrase[k]) for k in range(n)):
            return i
    return None
