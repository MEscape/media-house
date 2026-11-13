"""Opportunity recall against a gold plan, and the planning-stage loss funnel.

For every gold item the question is: was it mined, was it chosen, and if not, where was it lost?
Stages follow the prompt's funnel: F1 understanding (no signal), F2 opportunity (no candidate),
F3 feasibility (no component, asset or capability), F4 selection (budget, conflict, repeat),
F7 gates (compliance, brief fit, number integrity).
"""

from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field

from media_house.modules.opportunity_engine.domain.model import (
    Catalog,
    Layer,
    OpportunityPlan,
    RejectReason,
    Signal,
    SpeechScene,
)

_STAGE = {
    RejectReason.INFEASIBLE: "F3 feasibility",
    RejectReason.BUDGET: "F4 selection",
    RejectReason.CONFLICT: "F4 selection",
    RejectReason.LOWER_VALUE: "F4 selection",
    RejectReason.REPEAT: "F4 selection",
    RejectReason.STYLE: "F4 selection",
    RejectReason.COMPLIANCE: "F7 gates",
    RejectReason.FIT: "F7 gates",
    RejectReason.NUMBER: "F7 gates",
}
_TYPE_LAYERS = {
    "graphic": {Layer.EVENT, Layer.ACCENT, Layer.PERSISTENT},
    "combined": {Layer.EVENT, Layer.ACCENT, Layer.PERSISTENT, Layer.FOOTAGE},
    "b-roll": {Layer.FOOTAGE},
    "edit-move": {Layer.EDIT, Layer.FOOTAGE},
}


@dataclass(frozen=True, slots=True)
class GoldItem:
    id: str
    scene: str
    type: str
    function: str
    component: str
    catalog_ids: tuple[str, ...]
    source: str
    conditional: bool
    repeats_in: tuple[str, ...] = ()
    rules: str = ""


@dataclass(frozen=True, slots=True)
class ItemResult:
    gold_id: str
    scene: str
    type: str
    source: str
    outcome: str  # chosen | mined | soft | lost | not_scored
    stage: str = ""
    detail: str = ""


@dataclass(frozen=True, slots=True)
class EvalReport:
    results: tuple[ItemResult, ...]
    strict_recall: float
    mined_recall: float
    soft_recall: float
    by_scene: dict[str, tuple[int, int]] = field(default_factory=dict)
    by_type: dict[str, tuple[int, int]] = field(default_factory=dict)
    funnel: dict[str, int] = field(default_factory=dict)
    scored: int = 0


def _scene_at(scenes: Sequence[SpeechScene], t: float) -> str | None:
    for s in scenes:
        if s.start <= t <= s.end:
            return s.scene_id
    return None


def _in_scene(scene: str | None, gold: GoldItem) -> bool:
    return gold.scene == "ALL" or scene == gold.scene or scene in gold.repeats_in


def _tally(results: Sequence[ItemResult], key: str) -> dict[str, tuple[int, int]]:
    tot: Counter[str] = Counter()
    hit: Counter[str] = Counter()
    for r in results:
        k = r.scene if key == "scene" else r.type
        tot[k] += 1
        if r.outcome in ("chosen", "soft"):
            hit[k] += 1
    return {k: (hit[k], tot[k]) for k in tot}


def evaluate(
    plan: OpportunityPlan,
    catalog: Catalog,
    gold: Sequence[GoldItem],
    scenes: Sequence[SpeechScene],
    *,
    include_conditional: bool = False,
) -> EvalReport:
    chosen_scene = [(c, c.scene_id or _scene_at(scenes, c.start)) for c in plan.chosen]
    opp_scene = [(o, o.scene_id or _scene_at(scenes, o.anchor.time)) for o in plan.opportunities]
    sigs_by_scene: dict[str | None, set[str]] = defaultdict(set)
    for sg in plan.signals:
        sigs_by_scene[sg.scene_id].add(sg.id)
    opp_by_id = {o.id: o for o in plan.opportunities}
    rejects: list[tuple[str | None, str, RejectReason, str]] = []
    for r in plan.rejected:
        o = opp_by_id.get(r.opportunity_id)
        sc = (o.scene_id or _scene_at(scenes, o.anchor.time)) if o else r.scene_id
        rejects.append((sc, r.component, r.reason, r.detail))
    results: list[ItemResult] = []
    for g in gold:
        if g.type in ("sound", "compliance") or (g.conditional and not include_conditional):
            results.append(ItemResult(g.id, g.scene, g.type, g.source, "not_scored"))
            continue
        ids = set(g.catalog_ids)
        if ids and all(
            (ce := catalog.entry(i)) is not None and ce.tier in ("RULE", "SFX") for i in ids
        ):
            results.append(ItemResult(g.id, g.scene, g.type, g.source, "not_scored"))
            continue
        if ids:
            if any(
                _in_scene(sc, g)
                and (c.realisation.component in ids or c.realisation.with_component in ids)
                for c, sc in chosen_scene
            ):
                results.append(ItemResult(g.id, g.scene, g.type, g.source, "chosen"))
                continue
            if any(_in_scene(sc, g) and o.catalog_id in ids for o, sc in opp_scene):
                rej = [
                    (reason, detail)
                    for sc, comp, reason, detail in rejects
                    if _in_scene(sc, g) and comp in ids
                ]
                stage = _STAGE[rej[0][0]] if rej else "F4 selection"
                detail = rej[0][1] if rej else "mined, not chosen"
                results.append(ItemResult(g.id, g.scene, g.type, g.source, "mined", stage, detail))
                continue
            wanted: set[str] = set()
            for cid in g.catalog_ids:
                e = catalog.entry(cid)
                if e is not None:
                    wanted.update(e.triggers[:2])
            have: set[str] = set()
            for sc_id, sig_ids in sigs_by_scene.items():
                if g.scene == "ALL" or _in_scene(sc_id, g):
                    have |= sig_ids
            if wanted and not (wanted & have):
                detail = f"no signal: {', '.join(sorted(wanted))}"
                results.append(
                    ItemResult(g.id, g.scene, g.type, g.source, "lost", "F1 understanding", detail)
                )
            else:
                results.append(
                    ItemResult(
                        g.id,
                        g.scene,
                        g.type,
                        g.source,
                        "lost",
                        "F2 opportunity",
                        "signal present, no candidate",
                    )
                )
            continue
        layers = _TYPE_LAYERS.get(g.type, set())
        soft = any(_in_scene(sc, g) and c.realisation.layer in layers for c, sc in chosen_scene)
        results.append(
            ItemResult(
                g.id,
                g.scene,
                g.type,
                g.source,
                "soft" if soft else "lost",
                "" if soft else "F2 opportunity",
                "" if soft else "no component family named; nothing of that type in the scene",
            )
        )
    scored = [r for r in results if r.outcome != "not_scored"]
    n = max(len(scored), 1)
    strict = sum(1 for r in scored if r.outcome == "chosen")
    mined = sum(1 for r in scored if r.outcome in ("chosen", "mined"))
    soft_n = sum(1 for r in scored if r.outcome in ("chosen", "soft"))
    funnel = Counter(r.stage for r in scored if r.outcome in ("lost", "mined"))
    return EvalReport(
        results=tuple(results),
        strict_recall=round(strict / n, 3),
        mined_recall=round(mined / n, 3),
        soft_recall=round(soft_n / n, 3),
        by_scene=_tally(scored, "scene"),
        by_type=_tally(scored, "type"),
        funnel=dict(funnel),
        scored=len(scored),
    )


def signal_index(signals: Sequence[Signal]) -> dict[str, int]:
    return dict(Counter(s.id for s in signals))
