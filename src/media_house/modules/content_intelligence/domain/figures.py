"""Figures stated aloud, copied verbatim with what makes them readable.

A number alone says nothing on screen ("22.", "5, 25"). What a viewer can read is the figure with
its unit ("140 Sekunden"), its qualifier ("über 1600 Gramm", "bis zum 22. Januar") and, when the
sentence names it, the thing it measures ("Brenndauer von 140 Sekunden"). Every phrase returned
is a substring of the text: nothing is inferred, reworded or completed.

Units and qualifiers are generic (measures, money, time, counts); no topic word is named here.
Spelled-out numbers are not read.
"""

import re
from typing import Final

_UNITS: Final = (
    r"%|prozent|percent|millionen|million|milliarden|mio\.?|mrd\.?|[€$£]|euro|eur|usd|dollar|"
    r"kilogramm|kilo|kg|gramm|mg|g|kilometer|km|meter|zentimeter|cm|millimeter|mm|m|liter|l|"
    r"sekunden|sekunde|sek\.?|minuten|minute|min\.?|stunden|stunde|std\.?|uhr|tage|tagen|tag|"
    r"wochen|woche|monate|monaten|monat|jahre|jahren|jahr|grad|°c|°|watt|volt|mah|ghz|mhz|gb|mb|"
    r"ms|seconds?|minutes?|hours?|days?|weeks?|months?|years?|percent|dollars?|euros?|pounds?|"
    r"stück|stk\.?|mal|fach|pieces?|times|schuss|schüsse|schüssen|effekte|effekten|punkte|punkten"
)
_QUALIFIERS: Final = (
    r"über|unter|fast|knapp|nur|rund|etwa|circa|ca\.|bis zu|bis zum|ab dem|ab|mehr als|weniger als|"
    r"maximal|mindestens|genau|schon|gerade|over|under|about|nearly|only|around|up to|more than|"
    r"less than|at least|exactly"
)
_MONTHS: Final = (
    r"januar|februar|märz|april|mai|juni|juli|august|september|oktober|november|dezember|"
    r"january|february|march|june|july|october|december"
)
_NUMBER: Final = r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?"
_QUAL: Final = rf"(?:(?:{_QUALIFIERS})\s+)?"
_DATE: Final = re.compile(
    rf"\b{_QUAL}\d{{1,2}}\.\s?(?:(?:{_MONTHS})\b(?:\s(?:19|20)\d\d)?|\d{{1,2}}\.(?:\s?(?:19|20)?\d\d)?)",
    re.IGNORECASE,
)
_TIME: Final = re.compile(rf"\b{_QUAL}\d{{1,2}}[:.]\d{{2}}(?:\s?uhr)?(?![\d,])", re.IGNORECASE)
_FIGURE: Final = re.compile(
    rf"\b{_QUAL}(?:{_NUMBER})\s?(?:(?:{_UNITS})(?![\wäöüß])"
    r"(?:\s+(?:pro|je|per)\s+[^\W\d_]+)?)?",
    re.IGNORECASE,
)
_PER: Final = re.compile(r"\s+(?:pro|je|per)\s+[^\W\d_]+$", re.IGNORECASE)
#: A noun a figure is named by: a capitalised word in mid-sentence ("die längste Brenndauer von").
_LABEL: Final = re.compile(
    r"([A-ZÄÖÜ][\wäöüß-]{3,})(?:\s+(?:von|bei|ab|für|mit|ca\.?|circa|rund))?\s+$"
)
#: A number that follows these is a place or an index, never a measure.
_INDEX_WORDS: Final = frozenset(
    {"platz", "nummer", "number", "rang", "rank", "teil", "part", "kapitel", "folge", "episode",
     "batterie", "nr", "no", "nr."}
)  # fmt: skip
_YEAR: Final = re.compile(r"(?:19|20)\d\d")


def figure_phrases(text: str, limit: int = 3) -> list[str]:
    """The figures of ``text`` in reading order, each as a verbatim phrase: qualifier + number +
    unit (+ "pro X"), with the noun that names it in front when the sentence has one."""
    spans: list[tuple[int, int]] = []
    for pattern in (_DATE, _TIME, _FIGURE):
        for m in pattern.finditer(text):
            if any(a < m.end() and m.start() < b for a, b in spans):
                continue
            if pattern is not _FIGURE or _worth(text, m):
                spans.append(m.span())
    out: list[str] = []
    for start, end in sorted(spans):
        label = _LABEL.search(text[:start])
        # a noun opening the sentence is capitalised anyway: it names nothing
        if (
            label is not None
            and label.start() > 0
            and text[: label.start()].strip(" \"„“'")
            and label.group(1).casefold() not in _INDEX_WORDS
        ):
            start = label.start()
        phrase = text[start:end].strip(" ,;:")
        out.append(phrase if re.search(r"\d\.$", phrase) else phrase.rstrip("."))
        if len(out) == limit:
            break
    return out


def _worth(text: str, m: re.Match[str]) -> bool:
    """A number with a unit, a date, or a number named by a noun before it; never a bare year or a
    place in a list."""
    phrase = m.group(0)
    number = re.search(_NUMBER, phrase)
    if number is None:
        return False
    digits = number.group().strip(".,")
    if _YEAR.fullmatch(digits) and not re.search(r"[^\W\d_]{2,}", phrase[number.end() :]):
        return False
    before = text[: m.start()].split()
    if before and before[-1].casefold().strip(".,:") in _INDEX_WORDS:
        return False
    rest = phrase[number.end() :].strip()
    if re.sub(r"\W", "", rest):  # has a unit (or a month)
        return True
    return len(digits) >= 2 and _LABEL.search(text[: m.start()]) is not None
