"""Ground on-screen figure text in the owner's script.

A speech recogniser hears "22. Januar" where the script says "22. November"; a graphic that copies
the recogniser's words shows a wrong date. When a script exists, its words are the truth: a concept
(the verbatim text a graphic will show) is kept when the script contains it, repaired to the
script's own words when a close passage exists, and withheld (``None``) when it carries a figure
the script does not contain at all. Without a script nothing changes. Pure, deterministic.
"""

import re
from collections import Counter
from difflib import SequenceMatcher

#: A passage this similar (characters, case-folded) is the same phrase misheard.
_CLOSE = 0.78
_WORD = re.compile(r"\S+")
#: A letter, euro sign or bracket then . ! ? ends a sentence; a digit then "." is an ordinal.
_LETTER = "A-Za-z\u00c4\u00d6\u00dc\u00e4\u00f6\u00fc\u00df\u20ac)"
_ENDS_SENTENCE = re.compile(rf"[{_LETTER}][.!?]$")
_FIGURE = re.compile(r"\d")
#: Words that qualify a figure ("über 50", "bis zum 22."): kept next to it, noise before them goes.
_QUALIFIERS = frozenset(
    {"über", "unter", "bis", "ab", "nur", "circa", "ca", "mehr", "rund", "etwa", "genau", "von"}
)
_ANCHORED = 0.75
#: Words without a figure survive (an ad-lib close to the script) only above this similarity.
_KEEP = 0.6


def _norm(text: str) -> str:
    """Case-folded words; a number's separators are dropped ("2.474,75" = "2474,75" = "247475")."""
    folded = re.sub(r"(?<=\d)[.,](?=\d)", "", text.casefold())
    return re.sub(r"[^\w]+", " ", folded).strip()


def _tokens(script: str) -> list[str]:
    return _WORD.findall(script)


def _sentence_ends(tokens: list[str]) -> list[int]:
    """Token indexes that end a sentence ("Zeit." yes, "22." no: an ordinal number)."""
    return [i for i, t in enumerate(tokens) if _ENDS_SENTENCE.search(t)]


def _clean(window: list[str]) -> str:
    text = " ".join(window).strip()
    text = re.sub(r"[,;:!?\u2013\u2014\"\u201c\u201d\u201e]+$", "", text).rstrip()
    return re.sub(rf"(?<=[{_LETTER}])\.$", "", text)  # "Zeit." -> "Zeit", "22." stays


def _anchored(concept: str, tokens: list[str], norm: list[str]) -> str | None:
    """A script window that holds every figure of the concept and most of its words: the same
    figure phrase, with the words the script really says ("22. Januar" -> "22. November")."""
    want = [w for w in _norm(concept).split() if w]
    digits = {w for w in want if _FIGURE.search(w)}
    if not digits:
        return None
    best: tuple[float, bool, int, str] | None = None
    stops = set(_sentence_ends(tokens))
    for size in range(max(1, len(want) - 2), len(want) + 3):
        for i in range(0, len(tokens) - size + 1):
            if any(j in stops for j in range(i, i + size - 1)):  # never across a sentence
                continue
            window = [w for n in norm[i : i + size] for w in n.split()]
            if not digits <= set(window):
                continue
            overlap = sum((Counter(want) & Counter(window)).values()) / len(want)
            starts = window[0] in want  # the passage starts on one of the concept's own words
            key = (overlap, starts, -abs(size - len(want)), _clean(tokens[i : i + size]))
            if best is None or key[:3] > best[:3]:
                best = key
    return best[3] if best is not None and best[0] >= _ANCHORED else None


def _trim(part: str) -> str:
    """ "Jahr über 50" -> "über 50": a noun hanging in front of a qualified figure is noise."""
    words = part.split()
    for i in range(1, len(words)):
        if words[i].casefold().strip(".,") in _QUALIFIERS and any(
            _FIGURE.search(w) for w in words[i:]
        ):
            return " ".join(words[i:])
    return part


def _best(concept: str, tokens: list[str], norm: list[str]) -> tuple[float, str]:
    want = _norm(concept)
    if not want:
        return 0.0, ""
    n = len(concept.split())
    best = (0.0, "")
    for size in range(max(1, n - 2), n + 3):
        for i in range(0, len(tokens) - size + 1):
            window_norm = " ".join(norm[i : i + size])
            if not window_norm:
                continue
            score = SequenceMatcher(None, want, window_norm).ratio()
            if score > best[0]:
                best = (score, _clean(tokens[i : i + size]))
    return best


def ground_concept(concept: str, script: str) -> str | None:
    """The concept as the script says it, or ``None`` when it must not be shown.

    * no script (empty text): unchanged;
    * the script contains the concept (ignoring case and punctuation): unchanged;
    * a close passage exists: that passage, in the script's own spelling;
    * else, a concept with a figure the script lacks: ``None`` (never show an unverified number);
    * else (words only): kept when somewhat similar to the script, else ``None``.
    """
    if not script.strip() or not concept.strip():
        return concept
    tokens = _tokens(script)
    norm = [_norm(t) for t in tokens]
    haystack = " ".join(n for n in norm if n)
    if _norm(concept) in haystack:
        return concept
    anchored = _anchored(concept, tokens, norm)
    if anchored:
        return anchored
    parts = [p.strip() for p in re.split(r",\s+", concept) if p.strip()]  # not "494,95"
    if len(parts) > 1:  # "29. Dezember, Jahr über 50": ground every part on its own
        grounded = [ground_concept(p, script) for p in parts]
        kept = [_trim(g) for g in grounded if g]
        return ", ".join(dict.fromkeys(kept)) if kept else None
    if _FIGURE.search(concept):  # a figure is never "repaired" by similar looking characters
        digits = set(re.findall(r"\d+", _norm(concept)))
        return concept if digits <= set(re.findall(r"\d+", haystack)) else None
    score, passage = _best(concept, tokens, norm)
    if score >= _CLOSE and passage:
        return passage
    return concept if score >= _KEEP else None  # words the script does not say: not shown
