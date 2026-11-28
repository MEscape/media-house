"""Spoken self-corrections: "für 375 Märkte, falsch, 378 Märkte" keeps only "für 378 Märkte".

A marker word ("falsch", "Korrektur", "sorry") is only a correction when the words AFTER it say
again what the words BEFORE it said, with something changed (a figure, a name). The same word
elsewhere is content: "ich kann da auch falsch liegen", "das ist nicht falsch", "falsch herum".
So the decision reads the neighbourhood, never the marker alone: it needs a restatement, a
marker that opens a clause, and none of the guard words that make "falsch" a plain adjective.

Pure functions over (text, start, end) words: the assembler turns a found repair into a cut.
"""

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Repair:
    """Words ``first`` up to (not including) ``resume`` go (the replaced words, the marker and
    the denied wording after it); the restatement starting at ``resume`` stays."""

    first: int
    marker: int
    resume: int


#: Words that announce "that was wrong, here is the right one".
MARKERS: frozenset[str] = frozenset(
    {"falsch", "korrektur", "quatsch", "sorry", "entschuldigung", "pardon", "nein", "nee"}
)
#: Markers that are everyday words: they need a pause or a clause end in front of them.
_WEAK: frozenset[str] = frozenset({"nein", "nee", "quatsch"})
#: Before the marker these make it a plain statement ("ist falsch", "nicht falsch", "total falsch").
_GUARD_BEFORE: frozenset[str] = frozenset(
    {
        "ist", "war", "sind", "waren", "wäre", "wird", "nicht", "gar", "ganz", "total",
        "komplett", "völlig", "auch", "nur", "sonst", "schon", "so", "sehr", "ziemlich",
        "wirklich", "dann", "nichts", "alles", "was", "doch", "kann", "könnte", "muss",
    }
)  # fmt: skip
#: After the marker these make it a plain statement ("falsch liegen", "falsch herum").
_GUARD_AFTER: frozenset[str] = frozenset(
    {
        "liegen", "lag", "liege", "liegt", "ist", "sein", "war", "sind", "herum", "gemacht",
        "verstanden", "gelaufen", "gedacht", "verstehen", "machen", "rum", "geschrieben",
        "ausgesprochen", "eingestellt", "angegeben", "gelesen", "abgebogen",
    }
)  # fmt: skip
_NEGATION_LEAD: frozenset[str] = frozenset(
    {"nicht", "nein", "nee", "sondern", "also", "ich", "meine"}
)
_STOP: frozenset[str] = frozenset(
    {
        "der", "die", "das", "und", "für", "ist", "ein", "eine", "von", "mit", "auf", "bei",
        "im", "in", "den", "dem", "zu", "es", "sie", "er", "ich", "wir", "du", "am", "an",
        "auch", "noch", "nur", "so", "aber", "oder", "als", "wie", "zum", "zur", "hier",
    }
)  # fmt: skip
#: How far back the replaced words reach, how far ahead the restatement is looked for.
_BACK = 8
_AHEAD = 6
_MAX_SECONDS = 7.0
_CLAUSE_END = ".,;:!?"


def bare(text: str) -> str:
    return "".join(ch for ch in text.casefold() if ch.isalnum() or ch in "äöüß")


def _ends_clause(text: str) -> bool:
    return text.rstrip()[-1:] in _CLAUSE_END


def _same(a: str, b: str) -> bool:
    """One token said again: equal, or a name that grew or shrank ("Sachsen" / "Sachsen-Anhalt")."""
    x, y = bare(a), bare(b)
    if not x or not y or x in _STOP or y in _STOP:
        return False
    if x == y:
        return len(x) >= 3 or x.isdigit()
    short, long_ = sorted((x, y), key=len)
    return len(short) >= 5 and long_.startswith(short)


def find_repair(
    words: Sequence[tuple[str, float, float]], i: int, *, pause_before: float = 0.0
) -> Repair | None:
    """The repair announced by ``words[i]`` or ``None`` when it is not one.

    ``pause_before`` is the silence in front of the marker (s); a weak marker needs a pause or a
    punctuation mark there.
    """
    word = bare(words[i][0])
    if word not in MARKERS or i < 1:
        return None
    previous = bare(words[i - 1][0])
    opens_clause = _ends_clause(words[i - 1][0]) or pause_before >= 0.25
    if previous in _GUARD_BEFORE and not _ends_clause(words[i - 1][0]):
        return None
    if word in _WEAK and not opens_clause:
        return None
    ahead = list(range(i + 1, min(len(words), i + 1 + _AHEAD)))
    if not ahead:
        return None
    if bare(words[ahead[0]][0]) in _GUARD_AFTER:
        return None
    # "falsch, nicht Sachsen, Sachsen": the denied wording up to its comma is part of the slip
    start = ahead[0]
    if bare(words[start][0]) in _NEGATION_LEAD:
        k = start
        while k < min(len(words), start + 3) and not _ends_clause(words[k][0]):
            k += 1
        start = k + 1 if k < len(words) else start
        if start >= len(words):
            return None
        if bare(words[start][0]) == "sondern":
            start += 1
            if start >= len(words):
                return None
    restated = [words[k][0] for k in range(start, min(len(words), start + 4))]
    back = list(range(max(0, i - _BACK), i))
    # the replaced tail starts where the restatement's shared word sits in the earlier words
    best: int | None = None
    for j in reversed(back):
        for offset, text in enumerate(restated):
            if _same(words[j][0], text):
                best = j - offset
                break
        if best is not None:
            break
    if best is None:
        if bare(words[i - 1][0]).isdigit() and bare(restated[0]).isdigit():
            best = i - 1
        else:
            return None
    best = max(best, back[0] if back else i - 1)
    # the slip never reaches back over a clause that is complete in itself
    for k in range(i - 2, best - 1, -1):
        if _ends_clause(words[k][0]):
            best = k + 1
            break
    if words[i][2] - words[best][1] > _MAX_SECONDS or best >= i:
        return None
    return Repair(first=best, marker=i, resume=start)
