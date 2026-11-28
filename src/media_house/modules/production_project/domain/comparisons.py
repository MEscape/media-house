"""Comparisons that match: everyday references with real sizes, computed against the facts.

A comparison makes a number visible ("so breit wie ein Cent"), but a wrong one is a false claim
with a joke on top. The code therefore owns the arithmetic: it knows what common things measure,
works out which of them a product's figure really matches, and hands the writer only those
(the VERGLEICHSANGEBOT). A written comparison that names a counted reference ("23 Stockwerke")
is checked back against the product's own figure. Comparisons stay rare on purpose (see the
profile rules); this module only makes sure that the ones used are true. German only. Pure.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from typing import Final

from media_house.modules.production_project.domain.brief import Fact
from media_house.modules.production_project.domain.facts import products
from media_house.modules.production_project.domain.grounding import (
    WARNING,
    Issue,
    parse_number_word,
)
from media_house.modules.production_project.domain.numbers import parse_number
from media_house.modules.production_project.domain.script import Script
from media_house.modules.production_project.domain.script_tools import heading_title


@dataclass(frozen=True, slots=True)
class Reference:
    #: How it is said after a number or "so ... wie": "Stockwerke" (plural) / "ein Stockwerk".
    singular: str
    plural: str
    #: Real size in the dimension's base unit.
    size: Fraction
    #: ``fit`` = "so breit/hoch wie ...", ``count`` = "N ..." (a unit one can count).
    mode: str
    #: Regex that finds the reference in a sentence.
    pattern: str


def _r(s: str, p: str, size: str, mode: str, pattern: str) -> Reference:
    return Reference(s, p, Fraction(size), mode, pattern)


#: Base units: millimetre, metre, second, gram, per second.
REFERENCES: Final[dict[str, tuple[Reference, ...]]] = {
    "mm": (
        _r("eine 1-Cent-Münze", "1-Cent-Münzen", "16.25", "fit", r"1-cent|ein cent|cent-münze"),
        _r("eine 10-Cent-Münze", "10-Cent-Münzen", "19.75", "fit", r"10-cent"),
        _r("eine 1-Euro-Münze", "1-Euro-Münzen", "23.25", "fit", r"1-euro-münze|ein-euro-münze"),
        _r("eine 2-Euro-Münze", "2-Euro-Münzen", "25.75", "fit", r"2-euro-münze|zwei-euro-münze"),
        _r("ein Tischtennisball", "Tischtennisbälle", "40", "fit", r"tischtennisball"),
    ),
    "m": (
        _r("ein Stockwerk", "Stockwerke", "3", "count", r"stockwerk\w*|stöckig\w*|etagen?"),
        _r("ein Lkw", "Lkw", "4", "fit", r"\blkw\b"),
        _r("eine Giraffe", "Giraffen", "5.5", "fit", r"giraffe\w*"),
        _r("ein Fußballfeld", "Fußballfelder", "105", "count", r"fußballfeld\w*"),
        _r("die Freiheitsstatue", "Freiheitsstatuen", "93", "fit", r"freiheitsstatue"),
        _r("der Kölner Dom", "Kölner Dome", "157", "fit", r"kölner dom"),
    ),
    "s": (
        _r("ein Herzschlag", "Herzschläge", "1", "count", r"herzschl\w+|herzschlag"),
        _r("ein Werbespot", "Werbespots", "30", "count", r"werbespot\w*"),
        _r("ein Popsong", "Popsongs", "210", "count", r"popsong\w*"),
    ),
    "g": (
        _r("ein Zuckerwürfel", "Zuckerwürfel", "3", "count", r"zuckerwürfel"),
        _r("eine 1-Euro-Münze", "1-Euro-Münzen", "7.5", "count", r"euro-münze"),
        _r("ein Brötchen", "Brötchen", "50", "count", r"brötchen"),
        _r("ein Ei", "Eier", "60", "count", r"\beier?\b"),
        _r("eine Tafel Schokolade", "Tafeln Schokolade", "100", "count", r"tafel schokolade"),
        _r("ein Smartphone", "Smartphones", "190", "count", r"smartphone\w*|handy|handys"),
    ),
}
#: Which fact keys carry which dimension (and the factor to the base unit).
_DIMENSIONS: Final[dict[str, tuple[str, Fraction]]] = {
    "kaliber": ("mm", Fraction(1)),
    "height": ("m", Fraction(1)),
    "duration": ("s", Fraction(1)),
    "effektmasse": ("g", Fraction(1)),
    "mass_per_shot": ("g", Fraction(1)),
}


@dataclass(frozen=True, slots=True)
class Offer:
    product: str
    fact_key: str
    text: str


def _number(fact: Fact) -> Fraction | None:
    return parse_number(fact.value)


def offers_for(facts: Sequence[Fact]) -> tuple[Offer, ...]:
    """Per product figure with a true everyday match: the phrase the writer may use."""
    names = {r.subject: r.name for r in products(tuple(facts))}
    out: list[Offer] = []
    for fact in facts:
        stem = next((k for k in _DIMENSIONS if fact.key.startswith(f"{k}_")), None)
        if stem is None or fact.subject not in names:
            continue
        value = _number(fact)
        dim, factor = _DIMENSIONS[stem]
        if value is None or value <= 0:
            continue
        text = _match(value * factor, dim, fact.value + (f" {fact.unit}" if fact.unit else ""))
        if text:
            out.append(Offer(names[fact.subject], fact.key, text))
    return tuple(out)


def _match(value: Fraction, dim: str, shown: str) -> str:
    best: list[tuple[Fraction, str]] = []
    for ref in REFERENCES.get(dim, ()):
        ratio = value / ref.size
        if ref.mode == "fit" and Fraction(4, 5) <= ratio <= Fraction(5, 4):
            best.append((abs(ratio - 1), f"{shown} sind etwa so groß wie {ref.singular}"))
        elif ref.mode == "count" and Fraction(3, 2) <= ratio <= 40:
            count = round(ratio * 2) / 2
            best.append(
                (
                    Fraction(1, 2) + abs(ratio - Fraction(count)),
                    f"{shown} sind rund {_fmt(count)} {ref.plural}",
                )
            )
        elif ref.mode == "fit" and 1 < ratio < 3 and ref.size >= 20:
            best.append(
                (Fraction(3, 2), f"{shown} sind größer als {ref.singular} ({ref.size} {dim})")
            )
    if not best:
        return ""
    best.sort(key=lambda b: b[0])
    return best[0][1]


def _fmt(count: float) -> str:
    return f"{count:g}".replace(".", ",")


def render_offers(facts: Sequence[Fact]) -> str:
    """The comparisons the code vouches for, as a prompt block ("" when there are none)."""
    offers = offers_for(facts)
    if not offers:
        return ""
    lines = [f"- {o.product}: {o.text}" for o in offers[:24]]
    return (
        "VERGLEICHSANGEBOT (vom Code nachgerechnet, passt nachweislich; nutze davon nur wenige, "
        "wo ein Bild wirklich hilft):\n" + "\n".join(lines) + "\n"
    )


_COUNTED = re.compile(
    r"(?P<n>\d+(?:[.,]\d+)?|[a-zäöüß]+)[ -](?P<ref>stockwerke?|stöckig\w*|etagen?|herzschl\w+|"
    r"zuckerwürfel\w*)",
    re.IGNORECASE,
)


def check_comparisons(script: Script, facts: Sequence[Fact]) -> tuple[Issue, ...]:
    """A counted comparison ("23 Stockwerke") must match the product's own figure within 20 %."""
    rows = products(tuple(facts))
    names = {r.subject: r.name for r in rows}
    issues: list[Issue] = []
    for scene in script.scenes:
        title = heading_title(scene.heading).casefold()
        current = next((s for s in names if names[s].casefold() in title), "")
        for sentence in scene.sentences:
            for s in names:
                if names[s].casefold() in sentence.text.casefold():
                    current = s
            for m in _COUNTED.finditer(sentence.text):
                n = m.group("n").replace(",", ".")
                count = parse_number(n) if re.fullmatch(r"[\d.,]+", n) else parse_number_word(n)
                if count is None or not current:
                    continue
                ref = _reference_of(m.group("ref"))
                if ref is None:
                    continue
                dim, size = ref
                implied = Fraction(count) * size
                targets = [
                    v
                    for f in facts
                    if f.subject == current and _dim_of(f.key) == dim and (v := _number(f))
                ]
                if targets and not any(abs(implied - t) <= Fraction(1, 5) * t for t in targets):
                    issues.append(
                        Issue(
                            scene.scene_id,
                            sentence.text[:90],
                            "comparison",
                            WARNING,
                            f"„{m.group(0)}“ passt nicht zu {names[current]}: es sind "
                            f"{', '.join(str(t) for t in targets)} {dim}.",
                            "Vergleich aus dem VERGLEICHSANGEBOT nehmen oder streichen.",
                        )
                    )
    return tuple(issues)


def _dim_of(key: str) -> str:
    for stem, (dim, _factor) in _DIMENSIONS.items():
        if key.startswith(f"{stem}_"):
            return dim
    return ""


def _reference_of(word: str) -> tuple[str, Fraction] | None:
    w = word.casefold()
    for dim, refs in REFERENCES.items():
        for ref in refs:
            if ref.mode == "count" and re.fullmatch(ref.pattern, w):
                return dim, ref.size
    return None
