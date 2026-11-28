"""Overlay VFX for an edit: the spoken sentences go to ``vfx_engine``'s effect decisions, each
decision comes back as a ``scene`` order of the motion-graphics fx family (stage ``overlay``).

Who decides what: ``vfx_engine`` chooses WHICH element WHERE and WHY (context, semantic query,
scores, budget); motion graphics only draws it; the sound planner hears its arrival through
the part's sound (``layer4_inputs._SCENE_SOUNDS``). Every decision and every serious rejection
is logged with its reason, so a person can see why a money rain fell (or did not).
"""

import json
import re
from collections.abc import Mapping, Sequence
from fractions import Fraction

from media_house.core.domain import Rational
from media_house.modules.media_pipeline.application.edit_view import EditView
from media_house.modules.media_pipeline.application.layer4_inputs import (
    Transcripts,
    _busy_of,
    _timeline_words,
    section_words,
)
from media_house.modules.motion_graphics_engine.application.contracts import (
    SCENE_PARTS,
    GraphicKind,
    GraphicOrder,
)
from media_house.modules.vfx_engine.application.contracts import (
    FxContext,
    FxPlan,
    FxSentence,
    PlanFx,
    PlanFxCommand,
)
from media_house.shared.concurrency import CancellationToken
from media_house.shared.logging import get_logger

_log = get_logger(__name__)

#: A pause this long ends a sentence even without punctuation.
_SENTENCE_GAP = 0.8
#: A sentence longer than this is cut into pieces at its pauses (recognisers drop full stops).
_MAX_SENTENCE = 14.0
_FIGURE = re.compile(r"\d")


def _rat(x: float) -> Rational:
    f = Fraction(str(round(x, 3)))
    return Rational(f.numerator, f.denominator)


def sentences(words: Sequence[tuple[str, Fraction]]) -> tuple[FxSentence, ...]:
    """Spoken sentences from timed words: punctuation or a pause ends one. The key moment is
    the first figure said in it (a price lands on its number), else none (40 % in)."""
    out: list[FxSentence] = []
    cur: list[tuple[str, float]] = []

    def close(end: float) -> None:
        if not cur:
            return
        text = " ".join(w for w, _ in cur).strip()
        key = next((t for w, t in cur if _FIGURE.search(w)), None)
        out.append(FxSentence(text, cur[0][1], max(end, cur[-1][1] + 0.3), key))
        cur.clear()

    for i, (w, t) in enumerate(words):
        at = float(t)
        if cur and (at - cur[-1][1] > _SENTENCE_GAP or at - cur[0][1] > _MAX_SENTENCE):
            close(cur[-1][1] + 0.3)
        cur.append((w, at))
        if w.rstrip().endswith((".", "!", "?")):
            nxt = float(words[i + 1][1]) if i + 1 < len(words) else at + 0.4
            close(min(nxt, at + 0.6))
    close(cur[-1][1] + 0.4 if cur else 0.0)
    return tuple(out)


def _rate(s: FxSentence) -> float:
    return len(s.text.split()) / max(0.5, s.end - s.start)


def fx_orders(
    view: EditView,
    transcript: Transcripts,
    planner: PlanFx | None,
    style: str,
    planned: Sequence[GraphicOrder],
    *,
    blocked: tuple[tuple[float, float], ...] = (),
    targets: tuple[tuple[float, float, Mapping[str, object]], ...] = (),
    topic: tuple[str, ...] = (),
) -> tuple[tuple[GraphicOrder, ...], FxPlan | None]:
    """The overlay orders for this edit (empty when off, without a planner or without speech)."""
    if planner is None or style in ("", "off"):
        return (), None
    said = sentences(_timeline_words(section_words(view, transcript)))
    if not said:
        return (), None
    busy = []
    for o in planned:
        b = _busy_of(o)
        if b.full_frame:
            busy.append((float(b.start), float(b.end)))
    parts = frozenset(k for k in SCENE_PARTS if k.startswith("fx_"))
    plan = planner.execute(
        PlanFxCommand(
            sentences=said,
            style=style,
            context=FxContext(
                busy=tuple(busy),
                blocked=blocked,
                targets=targets,
                speech_rate=tuple(_rate(s) for s in said),
                topic=frozenset(topic),
            ),
            available_parts=parts,
            total_seconds=float(Fraction(view.duration.numerator, view.duration.denominator)),
        ),
        CancellationToken(),
    )
    _log.info("Overlay effects", analysis=plan.analysis, chosen=len(plan.decisions))
    out: list[GraphicOrder] = []
    for n, d in enumerate(plan.decisions):
        _log.info(
            "Overlay effect chosen",
            at=round(d.at, 2),
            element=d.element.element_id,
            score=d.total,
            reason=d.reason,
        )
        spec = dict(d.spec)
        out.append(
            GraphicOrder(
                kind=GraphicKind.SCENE,
                # the order's ``at`` is when the part is fully in: the effect lands on the word
                at=_rat(d.at),
                slots={
                    "component": d.element.part,
                    "spec": json.dumps(spec, ensure_ascii=False, sort_keys=True),
                },
                variant="overlay",
                duration=_rat(d.duration),
                request_id=f"fx:{n}:{d.element.element_id}",
                priority=round(min(0.9, 0.4 + 0.4 * d.total), 3),
                reason=f"vfx overlay ({d.element.element_id}, score {d.total:.2f}): {d.reason}",
            )
        )
    for r in plan.rejected[:40]:
        _log.info(
            "Overlay effect not used",
            at=round(r.at, 2),
            element=r.element_id,
            score=r.total,
            why=r.why,
        )
    return tuple(out), plan
