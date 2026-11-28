"""The fact gate: every spoken sentence of a model-written script, checked against the brief.

The number and superlative gates (``claims``) miss moved details, invented verdicts and dropped
hedges. Measured 2026-11-17 (docs/model-selection, BM-1/BM-2): an independent model asked
sentence by sentence finds them (Claude Haiku 5.5: 0.975 on 40 hard ALDI sentences); 11-38 of
100 sentences of a model-written ALDI script were flagged, most of them real errors. A flag is a
risk for the owner to replace or keep; the gate never rewrites a sentence itself.
"""

import json
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from media_house.modules.production_project.domain.claims import ClaimKind, ClaimRisk
from media_house.modules.production_project.domain.script import Script
from media_house.modules.production_project.domain.values import Severity

#: Prompt ``fc-2`` exactly as benchmarked (benchmarks/model_selection/score_scripts.py).
FACT_GATE_VERSION = "fc-2"
FACT_GATE_SYSTEM = (
    "You check one spoken sentence of a German video script against the video brief. "
    "Unsupported means: it contradicts the brief, moves a detail from one product to another, "
    "states a value the brief leaves open, drops a hedge the brief keeps (e.g. 'sehr "
    "wahrscheinlich'), or adds a factual claim the brief does not contain. Sentences without a "
    "factual claim (greetings, opinions, transitions, questions, calls to action, jokes) count "
    'as supported. Reply with JSON only: {"supported": true} or {"supported": false, "why": '
    '"<max 12 words>"}.'
)
_MIN_WORDS = 3


@dataclass(frozen=True, slots=True)
class CheckItem:
    """One sentence to check, with the little context the checker needs."""

    scene_id: str
    scene_title: str
    previous: str
    text: str


@dataclass(frozen=True, slots=True)
class FactCheck:
    """The checker's verdict on one sentence (kept while the sentence is in the script)."""

    scene_id: str
    sentence: str
    supported: bool
    why: str
    #: The model that checked (``provider:model``).
    checker: str
    version: str = FACT_GATE_VERSION


def check_items(script: Script) -> tuple[CheckItem, ...]:
    """Spoken, usable sentences with a chance of a factual claim. Sentences with a fact slot
    (``{{fact:...}}``, filled from the fact table) and very short ones are skipped."""
    items: list[CheckItem] = []
    for scene in script.scenes:
        previous = ""
        for sentence in scene.sentences:
            text = sentence.text.strip()
            if not sentence.usable or not text:
                continue
            if "{" not in text and len(text.split()) >= _MIN_WORDS:
                items.append(CheckItem(scene.scene_id, scene.heading, previous, text))
            previous = text
    return tuple(items)


def fact_check_user(brief_text: str, item: CheckItem) -> str:
    return (
        f"<brief>\n{brief_text}\n</brief>\n"
        f"Szene: {item.scene_title}\nVorheriger Satz: {item.previous}\n"
        f"<sentence>{item.text}</sentence>"
    )


def parse_verdict(text: str) -> tuple[bool, str] | None:
    """``(supported, why)`` from the checker's answer, ``None`` when it is not a verdict. The
    JSON may follow some prose (some models write reasoning first)."""
    found = re.findall(r"\{[^{}]*\}", text, re.S)
    for raw in reversed(found):
        try:
            data = json.loads(raw)
        except ValueError:
            continue
        if isinstance(data, dict) and isinstance(data.get("supported"), bool):
            why = data.get("why")
            return data["supported"], why.strip()[:160] if isinstance(why, str) else ""
    return None


def verdict_problem(text: str) -> str | None:
    """Validator for the router: why an answer is no verdict, else ``None``."""
    if parse_verdict(text) is None:
        return 'Antwort muss JSON {"supported": true|false} sein.'
    return None


def keep_current(checks: Iterable[FactCheck], script: Script) -> tuple[FactCheck, ...]:
    """The checks whose sentence is still spoken in the script, current prompt version only."""
    spoken = {(i.scene_id, i.text) for i in check_items(script)}
    return tuple(
        c for c in checks if c.version == FACT_GATE_VERSION and (c.scene_id, c.sentence) in spoken
    )


def unchecked(items: Sequence[CheckItem], checks: Iterable[FactCheck]) -> tuple[CheckItem, ...]:
    done = {(c.scene_id, c.sentence) for c in checks}
    return tuple(i for i in items if (i.scene_id, i.text) not in done)


def fact_risks(checks: Iterable[FactCheck], script: Script) -> tuple[ClaimRisk, ...]:
    """One risk per unsupported sentence still in the script."""
    risks: list[ClaimRisk] = []
    for n, check in enumerate(c for c in keep_current(checks, script) if not c.supported):
        risks.append(
            ClaimRisk(
                f"risk-{check.scene_id}-unsupported_fact-{n + 1}",
                ClaimKind.UNSUPPORTED_FACT,
                check.sentence,
                check.scene_id,
                f"Nicht durch das Briefing gedeckt: {check.why}"
                if check.why
                else "Nicht durch das Briefing gedeckt.",
                Severity.WARNING,
                "An das Briefing angleichen (Vorbehalt behalten, Wert offen) oder streichen.",
            )
        )
    return tuple(risks)
