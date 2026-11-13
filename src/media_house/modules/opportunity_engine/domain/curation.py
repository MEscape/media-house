"""Curation: choose under hard rules and soft budgets, and say why everything else was dropped.

Hard (never relaxed): the brief's fit and compliance rules, number integrity, feasibility. Soft
(per format profile): how many things may be on screen at once, repeat spacing, card policy. A soft
budget decides *between* good candidates; it never silently deletes one: every drop carries a
reason code so the loss funnel can show whether budgets are the problem.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from functools import partial

from media_house.modules.opportunity_engine.domain.compliance import ComplianceRules, check_entry
from media_house.modules.opportunity_engine.domain.model import (
    AssetInventory,
    Catalog,
    Chosen,
    Feasibility,
    Gap,
    Layer,
    Opportunity,
    Profile,
    Rejected,
    RejectReason,
)

_PICKUP_SPEC = {
    "reaction": "reaction clip 1-2 s, same lighting and framing as the main take, 4K 50 fps",
    "reaction_direction": "pointing clips with a known direction: left, right, up, down, camera",
    "screen_recording": "screen recording of the page, crop to the content, stop before payment",
    "packshot": "transparent cut-outs, consistent perspective",
    "flyer": "scanned flyer pages, checked for other brands",
    "speaker_matte": "rotoscope matte of the speaker (frame-accurate, hair detail)",
    "fireworks_background": "legal background fireworks, brand free, no handling by people",
}
_STYLE_RISK_FACTOR = {"low": 1.0, "medium": 0.97, "high": 0.9}
_CARD_PENALTY = 0.7
#: Signals that say the content here is paper (a flyer, a note, a sum, a rule, a logic sketch).
_PAPER_SIGNALS = frozenset(
    {
        "flyer_available",
        "note_scribble",
        "rule_statement",
        "procedure_logic",
        "parts_sum_total",
        "equation_derived",
        "multi_attribute_items",
        "joke_punchline",
        "loading_gag",
    }
)
_EDIT_SPACING_S = 0.4


@dataclass(frozen=True, slots=True)
class CurationResult:
    chosen: tuple[Chosen, ...]
    rejected: tuple[Rejected, ...]
    gaps: tuple[Gap, ...]


def _reject(
    out: list[Rejected],
    o: Opportunity,
    component: str,
    value: float,
    reason: RejectReason,
    detail: str,
) -> None:
    out.append(Rejected(o.id, component, reason, detail, o.scene_id, value))


def _interval(o: Opportunity, fps: float, hold_min: float) -> tuple[float, float]:
    start = max(0.0, o.anchor.time - o.anchor.lead_frames / fps)
    return start, start + max(o.anchor.hold_s, hold_min)


def _overlap(a: tuple[float, float], b: tuple[float, float]) -> bool:
    return a[0] < b[1] and b[0] < a[1]


def curate(
    opps: Sequence[Opportunity],
    catalog: Catalog,
    profile: Profile,
    rules: ComplianceRules,
    assets: AssetInventory,
    *,
    fps: float = 25.0,
    existing: Sequence[Chosen] = (),
) -> CurationResult:
    rejected: list[Rejected] = []
    gaps: dict[tuple[str, str, str | None], Gap] = {}
    ranked: list[tuple[float, Opportunity, float]] = []  # adjusted value, opp, hold_min
    for o in opps:
        r = o.realisations[0]
        entry = catalog.entry(o.catalog_id)
        comp = r.component
        if entry is None:
            continue

        drop = partial(_reject, rejected, o, comp, o.value.total)

        if entry.id in profile.gated and entry.id not in profile.allowed_gates:
            drop(RejectReason.FIT, "needs a profile flag that is not on")
            continue
        chk = check_entry(entry, rules, content_is_paper=bool(_PAPER_SIGNALS & set(o.signals)))
        if not chk.allowed:
            drop(RejectReason.COMPLIANCE, chk.reason)
            continue
        if "number:conflict" in o.constraints and rules.block_unverified_numbers:
            drop(RejectReason.NUMBER, "a number it prints differs between speech and script")
            continue
        if r.feasibility in (Feasibility.NEEDS_ASSET, Feasibility.BLOCKED):
            kind = "pickup" if r.feasibility == Feasibility.NEEDS_ASSET else "capability"
            if r.feasibility == Feasibility.NEEDS_ASSET:
                missing = [n for n in r.needs if n in _PICKUP_SPEC]
                spec = "; ".join(_PICKUP_SPEC[n] for n in missing)
                desc = f"{entry.name}: needs {', '.join(r.needs)}"
            else:
                miss = [c for c in entry.capabilities if c not in profile.capabilities]
                spec = ""
                desc = f"{entry.name}: needs capability {', '.join(miss)}"
            gaps.setdefault((kind, entry.id, o.scene_id), Gap(kind, desc, o.scene_id, o.id, spec))
            drop(RejectReason.INFEASIBLE, desc)
            continue
        if r.feasibility == Feasibility.BUILD:
            gaps.setdefault(
                ("build", entry.id, None),
                Gap("build", f"no component yet: {entry.name} ({entry.tier})", None, o.id),
            )
        adj = o.value.total * _STYLE_RISK_FACTOR.get(entry.style_risk, 1.0)
        if entry.id in profile.card_like and entry.id not in profile.closed_card_list:
            adj *= _CARD_PENALTY
        ranked.append((adj, o, chk.hold_min))
    ranked.sort(key=lambda t: (-t[0], t[1].anchor.time, t[1].id))

    chosen: list[Chosen] = list(existing)
    chosen_by_opp = {c.opportunity_id: c for c in chosen}
    spans = {c.opportunity_id: (c.start, c.end) for c in chosen}
    for adj, o, hold_min in ranked:
        r = o.realisations[0]
        iv = _interval(o, fps, hold_min)

        drop = partial(_reject, rejected, o, o.catalog_id, round(adj, 4))

        if adj < profile.min_value and o.stage != "idle":
            drop(RejectReason.LOWER_VALUE, f"below the value floor {profile.min_value:.2f}")
            continue
        if any(c in chosen_by_opp for c in o.conflicts_with):
            drop(
                RejectReason.CONFLICT,
                f"a combined or alternative realisation was chosen: {o.conflicts_with[0]}",
            )
            continue
        same_layer = [
            c for c in chosen if c.realisation.layer == r.layer and _overlap((c.start, c.end), iv)
        ]
        if r.layer == Layer.EDIT:
            near = [
                c
                for c in chosen
                if c.realisation.component == r.component and abs(c.start - iv[0]) < _EDIT_SPACING_S
            ]
            if near:
                drop(RejectReason.CONFLICT, "the same edit move is within 0.4 s")
                continue
        elif r.layer == Layer.PERSISTENT:
            updating = [c for c in same_layer if c.realisation.component == r.component]
            twin = [c for c in updating if abs(c.start - iv[0]) < 1.0]
            if twin:
                drop(
                    RejectReason.CONFLICT,
                    f"{r.component} is already updated there ({twin[0].opportunity_id})",
                )
                continue
            others = [c for c in same_layer if c not in updating]
            if len({c.realisation.component for c in others}) >= profile.max_persistent:
                drop(
                    RejectReason.BUDGET,
                    f"{profile.max_persistent} persistent elements already on screen",
                )
                continue
        elif r.layer in (Layer.EVENT, Layer.ACCENT, Layer.FOOTAGE):
            cap = {
                Layer.EVENT: profile.max_event_graphics_at_once,
                Layer.ACCENT: profile.max_accents_at_once,
                Layer.FOOTAGE: 1,
            }[r.layer]
            if len(same_layer) >= cap:
                top = max(same_layer, key=lambda c: c.value)
                reason = RejectReason.LOWER_VALUE if top.value >= adj else RejectReason.BUDGET
                drop(reason, f"layer {r.layer.value} full: {top.realisation.component} holds it")
                continue
        if r.layer not in (Layer.PERSISTENT, Layer.SOUND) and not o.state_ref.startswith("block:"):
            recent = [
                c
                for c in chosen
                if c.realisation.component == r.component
                and abs(c.start - iv[0]) < profile.repeat_gap_s
            ]
            if recent:
                drop(RejectReason.REPEAT, f"same component {profile.repeat_gap_s:.0f} s ago")
                continue
        rationale = f"{', '.join(o.signals)} ({o.stage}); value {adj:.2f}" + (
            f"; {', '.join(o.constraints)}" if o.constraints else ""
        )
        c = Chosen(
            opportunity_id=o.id,
            realisation=r,
            start=round(iv[0], 3),
            end=round(iv[1], 3),
            anchor_word_id=o.anchor.word_id,
            scene_id=o.scene_id,
            rationale=rationale,
            value=round(adj, 4),
        )
        chosen.append(c)
        chosen_by_opp[o.id] = c
        spans[o.id] = iv
    chosen.sort(key=lambda c: (c.start, c.opportunity_id))
    return CurationResult(tuple(chosen), tuple(rejected), tuple(gaps.values()))
