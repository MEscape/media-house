"""Where the story is in the facts: hook material, full scenes, fast-forward, open gaps.

A model asked to "write a script from this brief" tends to walk the facts in order. The creator's
best scripts (docs/script-craft/research.md) instead build on the *tension in the material*: the
detail that contradicts its own label opens the video, a second one is resolved in the second
half, articles with data get a scene, articles without data run in fast-forward, and missing
data is said once. This module finds that material from the fact table, in code, so the prompt
can hand the writer a plan instead of a list. It states only what the facts say (verbatim
quotes), invents nothing, and is a proposal: the writer and the creator may deviate.
"""

import re
from dataclasses import dataclass

from media_house.modules.production_project.domain.brief import Fact
from media_house.modules.production_project.domain.facts import products

#: Signals that a product's own description contradicts or qualifies its label.
_TENSION = (
    re.compile(r"umlabel|umbenannt|rebrand", re.IGNORECASE),
    re.compile(r"kein neues produkt|schon da|gab.{0,20}(schon|früher)|früher", re.IGNORECASE),
    re.compile(r"sieht aus wie|erinnert an|sehr wahrscheinlich|identisch|gleiche?", re.IGNORECASE),
    re.compile(r"druckt|statt|weicht ab|widerspr", re.IGNORECASE),
    re.compile(r"\b(19|20)\d{2}\b"),
    re.compile(r"komplett neu|neu laut", re.IGNORECASE),
)
_DATA_KEYS = ("shots", "kaliber", "duration", "effektmasse", "height", "price")


@dataclass(frozen=True, slots=True)
class Tension:
    product: str
    quote: str
    strength: int


@dataclass(frozen=True, slots=True)
class Dramaturgy:
    #: Strongest first; the first one opens the video, the second resolves in the second half.
    tensions: tuple[Tension, ...]
    full_scenes: tuple[str, ...]
    fast_forward: tuple[str, ...]
    #: Products with a data gap the creator must fill (said once, early).
    gaps: tuple[str, ...]


def plan_dramaturgy(facts: tuple[Fact, ...]) -> Dramaturgy:
    rows = products(facts)
    by_subject: dict[str, list[Fact]] = {}
    for fact in facts:
        by_subject.setdefault(fact.subject, []).append(fact)
    tensions: list[Tension] = []
    full: list[str] = []
    fast: list[str] = []
    gaps: list[str] = []
    for row in rows:
        own = by_subject.get(row.subject, [])
        data = sum(1 for f in own if f.key.split("_", 1)[0] in _DATA_KEYS)
        (full if data >= 2 else fast).append(row.name)
        if data == 0:
            gaps.append(row.name)
        note = _assessment(own)
        if note is not None:
            strength = sum(1 for pattern in _TENSION if pattern.search(note))
            if strength:
                tensions.append(Tension(row.name, note, strength))
    tensions.sort(key=lambda t: -t.strength)
    return Dramaturgy(tuple(tensions), tuple(full), tuple(fast), tuple(gaps))


def _assessment(own: list[Fact]) -> str | None:
    for fact in own:
        if fact.key.startswith("assessment_"):
            return " ".join(fact.value.split())
    return None


def render_dramaturgy(plan: Dramaturgy) -> str:
    """The plan as a prompt block (German); empty when the facts give no material for it."""
    lines: list[str] = []
    if plan.tensions:
        first = plan.tensions[0]
        lines.append(
            f"- AUFHÄNGER (stärkste Spannung im Material): {first.product}: „{first.quote}“. "
            "Daraus der Einstieg: das auffälligste Detail zuerst, als Widerspruch oder Frage."
        )
    if len(plan.tensions) > 1:
        second = plan.tensions[1]
        lines.append(
            f"- AUFLÖSUNG (zweitstärkste): {second.product}: „{second.quote}“. Die Frage aus "
            "dem Einstieg wird hier beantwortet, in der zweiten Hälfte, nicht beiläufig."
        )
    if len(plan.tensions) >= 3:
        lines.append(
            f"- {len(plan.tensions)} Artikel tragen eine Herkunftsfrage: eine Prüfmechanik "
            "(Zähler, Stempel, Skala) gibt jedem Abschnitt einen Grund. Regeln früh erklären, "
            "dann in jedem Abschnitt einen Zwischenstand nennen."
        )
    if plan.full_scenes:
        lines.append(f"- EIGENE SZENE (Daten vorhanden): {', '.join(plan.full_scenes)}.")
    if plan.fast_forward:
        lines.append(
            f"- SCHNELLDURCHLAUF (keine eigenen Daten, ein bis zwei Sätze je Artikel, "
            f"schnelleres Tempo): {', '.join(plan.fast_forward)}."
        )
    if plan.gaps:
        lines.append(
            "- LÜCKEN: Für diese Artikel fehlen Daten. Sag das EINMAL und früh, danach nicht "
            "mehr in jedem Abschnitt: " + ", ".join(plan.gaps) + "."
        )
    if not lines:
        return ""
    return (
        "DRAMATURGIE (aus den Fakten berechnet, ein Vorschlag, keine Pflicht; Zitate stammen "
        "wörtlich aus dem Briefing):\n" + "\n".join(lines) + "\n"
    )
