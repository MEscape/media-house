"""The whole planning pass: signals, ledger, mining, curation, idle filling, coverage."""

from collections.abc import Sequence
from itertools import pairwise

from media_house.modules.opportunity_engine.domain.compliance import ComplianceRules
from media_house.modules.opportunity_engine.domain.curation import curate
from media_house.modules.opportunity_engine.domain.ledger import build_ledger
from media_house.modules.opportunity_engine.domain.mining import (
    _Ids,
    combine,
    cross_scene,
    make_realisation,
    sweep,
)
from media_house.modules.opportunity_engine.domain.model import (
    Anchor,
    AssetInventory,
    Catalog,
    Chosen,
    CoverageStats,
    FactIn,
    Layer,
    Opportunity,
    OpportunityPlan,
    Profile,
    Signal,
    Speech,
    Value,
)
from media_house.modules.opportunity_engine.domain.signals import Ctx, detect_signals
from media_house.modules.opportunity_engine.domain.text import sentences

_IDLE_ROUNDS = 4
_VISUAL = (Layer.EVENT, Layer.ACCENT, Layer.FOOTAGE, Layer.EDIT)
#: What fills an idle stretch, in rotation (the first one that is possible and not just used).
_IDLE_CYCLE = (
    "cam_digital_punch_in",
    "cre_reaction_insert",
    "cre_strategic_broll_insertion",
    "cre_pattern_interrupt",
    "cre_zoom_on_key_word",
)


_SILENCE_S = 1.5


def _silences(speech: Speech) -> list[tuple[float, float]]:
    """Stretches without speech (a cut take has none long ones; the edit removes them)."""
    out: list[tuple[float, float]] = []
    for w0, w1 in zip(speech.words, speech.words[1:], strict=False):
        if w1.start - w0.end >= _SILENCE_S:
            out.append((w0.end, w1.start))
    return out


def _voiced_len(a: float, b: float, silences: Sequence[tuple[float, float]]) -> float:
    cut = sum(max(0.0, min(b, e) - max(a, s)) for s, e in silences)
    return (b - a) - cut


def coverage(speech: Speech, chosen: Sequence[Chosen], profile: Profile) -> CoverageStats:
    if not speech.words:
        return CoverageStats(0.0, 0.0, 0.0, (), 0.0)
    t0, t1 = speech.words[0].start, speech.words[-1].end
    silences = _silences(speech)
    pts = {round(t0, 3), round(t1, 3)}
    spans: list[tuple[float, float]] = []
    for c in chosen:
        if c.realisation.layer in _VISUAL:
            pts.add(max(t0, min(t1, c.start)))
            if c.realisation.layer != Layer.EDIT:
                pts.add(max(t0, min(t1, c.end)))
                spans.append((c.start, c.end))
    # silent stretches are cut from the edit: their ends are changes too
    for s, e in silences:
        pts.add(round(s, 3))
        pts.add(round(e, 3))
    ordered = sorted(pts)
    lens = [(a, b, _voiced_len(a, b, silences)) for a, b in pairwise(ordered)]
    gaps = [(a, b) for a, b, v in lens if v > profile.max_idle_s]
    longest = max((v for _a, _b, v in lens), default=0.0)
    merged: list[list[float]] = []
    for a, b in sorted(spans):
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    voiced_total = _voiced_len(t0, t1, silences)
    covered = sum(
        _voiced_len(max(a, t0), min(b, t1), silences) for a, b in merged if b > t0 and a < t1
    )
    events = sum(1 for c in chosen if c.realisation.layer in _VISUAL)
    return CoverageStats(
        voiced_seconds=round(voiced_total, 2),
        covered_seconds=round(covered, 2),
        longest_idle_s=round(longest, 2),
        idle_stretches=tuple((round(a, 2), round(b, 2)) for a, b in gaps),
        changes_per_10s=round(events * 10.0 / max(voiced_total, 1e-6), 2),
    )


def _idle_candidates(
    speech: Speech,
    stretches: Sequence[tuple[float, float]],
    catalog: Catalog,
    profile: Profile,
    assets: AssetInventory,
    ids: _Ids,
    round_no: int,
) -> list[Opportunity]:
    """Pass 3: what is the viewer looking at right now? Fill the stretches that are too quiet."""
    out: list[Opportunity] = []
    words = speech.words
    ends = {words[b - 1].end: b - 1 for _a, b in sentences(words)}
    for a, b in stretches:
        t = a + profile.max_idle_s * 0.8
        k = round_no
        while t < b - 0.5:
            pick = None
            for step in range(len(_IDLE_CYCLE)):
                eid = _IDLE_CYCLE[(k + step) % len(_IDLE_CYCLE)]
                entry = catalog.entry(eid)
                fit = catalog.fit.get(eid)
                if entry is None or (fit is not None and fit.verdict == "Avoid"):
                    continue
                if eid == "cre_reaction_insert" and not assets.reactions:
                    continue
                if eid == "cre_strategic_broll_insertion" and not assets.fireworks_background:
                    continue
                pick = entry
                k += step + 1
                break
            if pick is None:
                break
            # nearest word at or after t, preferring a sentence end (a natural cut)
            near_end = min(ends, key=lambda e: abs(e - t), default=None)
            w_idx = (
                ends[near_end]
                if near_end is not None and abs(near_end - t) < 1.0
                else next((i for i, w in enumerate(words) if w.start >= t), len(words) - 1)
            )
            w = words[w_idx]
            real = make_realisation(pick, profile, assets)
            sig = "idle_stretch"
            out.append(
                Opportunity(
                    id=ids.next(),
                    scene_id=None,
                    units=(w.id,),
                    function="rhythm",
                    realisations=(real,),
                    anchor=Anchor(
                        w.id,
                        w.start,
                        profile.lead_frames,
                        profile.hold_s.get(real.layer.value, 1.0),
                    ),
                    value=Value(0.4, 0.4, 0.9),
                    signals=(sig,),
                    catalog_id=pick.id,
                    stage="idle",
                )
            )
            t += profile.max_idle_s
    return out


def plan_opportunities(
    speech: Speech,
    facts: Sequence[FactIn],
    catalog: Catalog,
    profile: Profile,
    rules: ComplianceRules,
    assets: AssetInventory,
    *,
    sponsored: bool = True,
) -> OpportunityPlan:
    ledger = build_ledger(speech.numbers, facts)
    by_words = {e.word_ids: e for e in ledger if e.word_ids}
    status = {
        n.id: by_words[n.word_ids].status if n.word_ids in by_words else n.status
        for n in speech.numbers
    }
    ctx = Ctx(speech=speech, facts=facts, ledger=ledger, assets=assets, sponsored=sponsored)
    signals: list[Signal] = detect_signals(ctx)
    ids = _Ids()
    prices = [(n.id, n.value) for n in speech.numbers if n.unit == "EUR"]
    opps = sweep(speech, signals, catalog, profile, assets, status, ids)
    opps += cross_scene(speech, signals, catalog, profile, assets, prices, ids)
    opps += combine(opps, catalog, profile, assets, ids)
    res = curate(opps, catalog, profile, rules, assets, fps=speech.fps)
    chosen, rejected, gaps = list(res.chosen), list(res.rejected), list(res.gaps)
    for rnd in range(_IDLE_ROUNDS):
        cov = coverage(speech, chosen, profile)
        if not cov.idle_stretches:
            break
        new = _idle_candidates(speech, cov.idle_stretches, catalog, profile, assets, ids, rnd)
        if not new:
            break
        opps += new
        r2 = curate(new, catalog, profile, rules, assets, fps=speech.fps, existing=chosen)
        chosen = list(r2.chosen)
        rejected += list(r2.rejected)
        gaps += [g for g in r2.gaps if g not in gaps]
    return OpportunityPlan(
        signals=tuple(signals),
        opportunities=tuple(opps),
        chosen=tuple(chosen),
        rejected=tuple(rejected),
        gaps=tuple(gaps),
        ledger=tuple(ledger),
        coverage=coverage(speech, chosen, profile),
        profile=profile.name,
    )
