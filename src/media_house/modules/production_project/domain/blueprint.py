"""The story blueprint: what the viewer wants to know, when, and what they feel, first.

Attention is not a property of sentences. It comes from a question the viewer wants answered
(information gap, Loewenstein 1994), a promise and something to win or lose (stakes), tension that
rises toward a payoff, and a reason at every turn to stay for the next part. A script written
straight from a fact list has none of this planned, so it has it only by accident. The blueprint
is a small plan, written first and checked in code, that the script then follows:

* one promise, one stake, one central question, one mechanic that repeats;
* per scene: the question it answers, the new thing it reveals, the feeling, the intensity, the
  loops it opens or closes, and the bridge to the next scene;
* hard checks: the hook opens a loop, every loop is closed later, every product is covered, the
  feelings vary, the intensity climbs to the end, every scene hands over to the next.

Sources and their limits are in docs/script-craft/research.md (section 11). Pure: no I/O.
"""

import json
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, replace
from itertools import pairwise
from typing import Final

from media_house.core.domain import json_codec

EMOTIONS: Final = (
    "neugier",
    "überraschung",
    "spannung",
    "humor",
    "ernst",
    "erleichterung",
    "stolz",
    "skepsis",
)


@dataclass(frozen=True, slots=True)
class LlmBeat:
    scene_id: str
    #: ``hook``, ``context``, ``product``, ``comparison``, ``pick``, ``callback``, ``cta``,
    #: ``outro``.
    function: str
    #: Products or topics this scene is about (product names exactly as in the fact list).
    covers: tuple[str, ...]
    #: The question this scene answers for the viewer.
    question: str
    #: The new thing the viewer learns here (from the brief, never invented).
    reveal: str
    #: One of ``EMOTIONS``.
    emotion: str
    #: 1 (calm) to 5 (peak).
    intensity: int
    #: Loops opened here, each as ``L1: the open question``.
    opens: tuple[str, ...]
    #: Ids of loops answered here (``L1``).
    closes: tuple[str, ...]
    #: What makes the viewer stay for the next scene (empty only in the last scene).
    bridge: str


@dataclass(frozen=True, slots=True)
class LlmBlueprint:
    promise: str
    #: What the viewer gains by watching and loses by skipping.
    stakes: str
    central_question: str
    #: The repeating device (a counter, a stamp, a ladder) and its rules in one sentence.
    mechanic: str
    #: The closing sentence idea: the result, quotable, tied to the opening.
    payoff: str
    beats: tuple[LlmBeat, ...]


#: Feelings a model names that are plainly one of ours.
_EMOTION_ALIASES: Final = {
    "staunen": "überraschung",
    "erstaunen": "überraschung",
    "schock": "überraschung",
    "triumph": "stolz",
    "freude": "stolz",
    "begeisterung": "stolz",
    "spaß": "humor",
    "witz": "humor",
    "ironie": "humor",
    "komik": "humor",
    "angst": "spannung",
    "nervosität": "spannung",
    "anspannung": "spannung",
    "zweifel": "skepsis",
    "ernüchterung": "skepsis",
    "erleichtert": "erleichterung",
    "ruhe": "ernst",
    "sachlich": "ernst",
    "interesse": "neugier",
    "gier": "neugier",
}
_LOOP_PREFIX = re.compile(r"^\s*(L\d+)\s*[:.)-]\s*(.*)$", re.IGNORECASE | re.DOTALL)


def normalize_blueprint(plan: LlmBlueprint, product_names: Sequence[str] = ()) -> LlmBlueprint:
    """Repair what is only format: scene ids by order, the hook as first scene, loop ids, the
    intensity range, a feeling named differently, and articles the plan forgot (they join the
    last product scene, whose script line they must get anyway). A model's creative content is
    never touched; what stays wrong is reported by ``blueprint_problems``."""
    loops: dict[str, str] = {}
    texts: dict[str, str] = {}
    beats: list[LlmBeat] = []
    for index, beat in enumerate(plan.beats, start=1):
        opens: list[str] = []
        for raw in beat.opens:
            match = _LOOP_PREFIX.match(raw)
            body = (match.group(2) if match else raw).strip()
            loop = match.group(1).upper() if match else f"L{len(loops) + 1}"
            if loop in loops:
                loop = f"L{len(loops) + 1}"
            loops[loop] = body
            texts[body.casefold()] = loop
            opens.append(f"{loop}: {body}")
        closes: list[str] = []
        for raw in beat.closes:
            key = raw.strip()
            if re.fullmatch(r"L\d+", key, re.IGNORECASE):
                closes.append(key.upper())
                continue
            body = (_LOOP_PREFIX.match(key).group(2) if _LOOP_PREFIX.match(key) else key).casefold()  # type: ignore[union-attr]
            found = texts.get(body) or next(
                (loop for text, loop in texts.items() if text in body or body in text), None
            )
            closes.append(found or key)
        beats.append(
            replace(
                beat,
                scene_id=f"S{index:02d}",
                function="hook" if index == 1 else beat.function,
                intensity=max(1, min(5, beat.intensity)),
                emotion=_EMOTION_ALIASES.get(
                    beat.emotion.strip().casefold(), beat.emotion.strip().casefold()
                ),
                opens=tuple(opens),
                closes=tuple(closes),
            )
        )
    named = " ".join(f"{', '.join(b.covers)} {b.reveal}" for b in beats).casefold()
    missing = tuple(n for n in product_names if n.casefold() not in named)
    if missing:
        target = next(
            (i for i in range(len(beats) - 1, -1, -1) if beats[i].function == "product"),
            max(0, len(beats) - 2),
        )
        beats[target] = replace(beats[target], covers=(*beats[target].covers, *missing))
    return replace(plan, beats=tuple(beats))


def _loop_id(opened: str) -> str:
    return opened.split(":", 1)[0].strip()


def blueprint_problems(plan: LlmBlueprint, product_names: Sequence[str] = ()) -> list[str]:
    """Everything wrong with a blueprint, in words a model can act on. Empty = usable."""
    problems: list[str] = []
    beats = plan.beats
    if len(beats) < 3:
        return ["Der Plan braucht mindestens drei Szenen."]
    ids = [b.scene_id for b in beats]
    if ids != [f"S{k:02d}" for k in range(1, len(beats) + 1)]:
        problems.append("Szenen müssen S01, S02 ... lückenlos heißen.")
    for label, text in (
        ("promise", plan.promise),
        ("stakes", plan.stakes),
        ("central_question", plan.central_question),
        ("mechanic", plan.mechanic),
        ("payoff", plan.payoff),
    ):
        if len(text.strip()) < 8:
            problems.append(f"„{label}“ fehlt oder ist zu knapp.")
    if beats[0].function != "hook":
        problems.append("S01 muss der Einstieg (function hook) sein.")
    if not beats[0].opens:
        problems.append("Der Einstieg muss eine offene Frage (Schleife) eröffnen.")
    if beats[0].closes:
        problems.append("Der Einstieg kann noch nichts auflösen.")
    opened: dict[str, int] = {}
    for index, beat in enumerate(beats):
        for text in beat.opens:
            loop = _loop_id(text)
            if not loop or loop in opened:
                problems.append(f"{beat.scene_id}: Schleifen-Kennung „{loop}“ fehlt oder doppelt.")
            else:
                opened[loop] = index
        for loop in beat.closes:
            if loop not in opened or opened[loop] >= index:
                problems.append(
                    f"{beat.scene_id}: löst „{loop}“ auf, die vorher nicht eröffnet wurde."
                )
    closed = {loop for beat in beats for loop in beat.closes}
    for loop in opened:
        if loop not in closed:
            problems.append(f"Die Schleife „{loop}“ wird nie aufgelöst.")
    for beat in beats:
        if beat.emotion not in EMOTIONS:
            problems.append(f"{beat.scene_id}: Gefühl „{beat.emotion}“ ist keins von {EMOTIONS}.")
        if not 1 <= beat.intensity <= 5:
            problems.append(f"{beat.scene_id}: Intensität muss 1 bis 5 sein.")
        if not beat.question.strip() or not beat.reveal.strip():
            problems.append(f"{beat.scene_id}: Frage und Enthüllung der Szene fehlen.")
    for beat in beats[:-1]:
        if not beat.bridge.strip():
            problems.append(f"{beat.scene_id}: Die Brücke zur nächsten Szene fehlt.")
    questions = Counter(b.question.strip().casefold() for b in beats)
    if any(count > 1 for q, count in questions.items() if q):
        problems.append("Mehrere Szenen beantworten dieselbe Frage; jede braucht ihre eigene.")
    if len({b.emotion for b in beats}) < 3:
        problems.append("Mindestens drei verschiedene Gefühle über das Video verteilen.")
    run = 1
    for before, now in pairwise(beats):
        run = run + 1 if before.emotion == now.emotion else 1
        if run >= 4:
            problems.append(
                f"Ab {now.scene_id} vier Szenen in Folge mit dem Gefühl „{now.emotion}“."
            )
            break
    cut = max(1, round(len(beats) * 0.6))
    if max(b.intensity for b in beats[cut:]) < max(b.intensity for b in beats[:cut]):
        problems.append("Der Höhepunkt liegt im ersten Teil; die Intensität soll zum Ende steigen.")
    if beats[0].intensity < 3:
        problems.append("Der Einstieg muss mindestens Intensität 3 haben.")
    covered = " ".join(f"{', '.join(b.covers)} {b.reveal}" for b in beats).casefold()
    missing = [n for n in product_names if n.casefold() not in covered]
    if missing:
        problems.append("Diese Artikel kommen im Plan nicht vor: " + ", ".join(missing))
    return problems


def render_blueprint(plan: LlmBlueprint) -> str:
    """The plan as the binding part of the script prompt."""
    lines = [
        "STORY-PLAN (bindend: Reihenfolge, Schleifen, Gefühle und Brücken des Skripts folgen ihm):",
        f"- Versprechen: {plan.promise}",
        f"- Einsatz (was man gewinnt oder verpasst): {plan.stakes}",
        f"- Leitfrage: {plan.central_question}",
        f"- Mechanik: {plan.mechanic}",
        f"- Schlusspointe: {plan.payoff}",
        "Szenen:",
    ]
    for b in plan.beats:
        loops = ""
        if b.opens:
            loops += " ÖFFNET " + "; ".join(b.opens) + "."
        if b.closes:
            loops += " LÖST AUF " + ", ".join(b.closes) + "."
        lines.append(
            f"- {b.scene_id} ({b.function}; {', '.join(b.covers) or '-'}): "
            f"beantwortet „{b.question}“; "
            f"zeigt: {b.reveal}; Gefühl {b.emotion} {b.intensity}/5.{loops}"
            + (f" Brücke: {b.bridge}" if b.bridge else "")
        )
    lines.append(
        "Setze das Gefühl in Ton und Vortragshinweise um (Spannung: kurze Sätze und eine Pause "
        "vor der Auflösung; Ernst: ruhiger Ton; Humor: trocken; Überraschung: Pause davor). "
        "Jede Szene endet mit ihrer Brücke, ohne sie wörtlich anzukündigen.\n"
    )
    return "\n".join(lines)


def blueprint_to_json(plan: LlmBlueprint) -> str:
    return json.dumps(json_codec.encode(plan), ensure_ascii=False)
