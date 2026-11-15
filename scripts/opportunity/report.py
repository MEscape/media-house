# ruff: noqa: E501
"""Write the planning reports: plan.json, rejected.json, gap report, build priority, timeline_state.csv.

uv run python scripts/opportunity/report.py --script transcript.md --out DIR
"""

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path

from media_house.modules.opportunity_engine.application.contracts import (
    SuggestCommand,
    compose_scenes,
    suggest,
)
from media_house.modules.opportunity_engine.application.plan import (
    Inventory,
    PlanOpportunitiesCommand,
    PlanOpportunitiesUseCase,
    speech_from_truth,
)
from media_house.modules.opportunity_engine.domain.evaluate import evaluate
from media_house.modules.opportunity_engine.domain.model import AssetInventory, Reaction
from media_house.modules.opportunity_engine.infrastructure.data_files import (
    load_catalog,
    load_gold,
    load_profile,
    load_rules,
)
from media_house.modules.spoken_truth.application.build_spoken_truth import BuildSpokenTruth
from media_house.modules.spoken_truth.application.contracts import BuildSpokenTruthCommand
from scripts.opportunity.eval_gold import ROOT, synthetic_words


def _jsonable(o: object) -> object:
    if hasattr(o, "__dataclass_fields__"):
        return {k: _jsonable(v) for k, v in asdict(o).items()}  # type: ignore[call-overload]
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (int, float, bool)) or o is None:
        return o
    return getattr(o, "value", None) if hasattr(o, "value") and isinstance(getattr(o, "value"), str) else str(o)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--script", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    script = args.script.read_text(encoding="utf-8")
    truth = BuildSpokenTruth().build(
        BuildSpokenTruthCommand("s", synthetic_words(script), script_text=script)
    )
    cat = load_catalog(ROOT / "catalog/motion_catalog.json", ROOT / "catalog/fit/lidl_kw46.json")
    inv = AssetInventory(
        screen_recording=True,
        reactions=(Reaction("surprise"), Reaction("nod"), Reaction("shrug")),
        packshots=("a", "b", "c", "d", "e"),
        fireworks_background=True,
        logos=("lidl", "nico"),
        archive=True,
        flyer=True,
        alarm_gag=True,
    )
    plan = PlanOpportunitiesUseCase().plan(
        PlanOpportunitiesCommand(
            truth=truth,
            script_text=script,
            catalog=cat,
            profile=load_profile(ROOT / "catalog/profiles/ranking_sponsored_dense.json"),
            rules=load_rules(ROOT / "compliance/lidl_kw46.json"),
            inventory=Inventory(inv),
        )
    )
    speech = speech_from_truth(truth)
    gold = load_gold(ROOT / "benchmarks/lidl_kw46/gold_plan.json")
    rep = evaluate(plan, cat, gold, speech.scenes)
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    (out / "opportunities.json").write_text(
        json.dumps([_jsonable(o) for o in plan.opportunities], ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    (out / "chosen.json").write_text(
        json.dumps([_jsonable(c) for c in plan.chosen], ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    (out / "rejected.json").write_text(
        json.dumps([_jsonable(r) for r in plan.rejected], ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    (out / "ledger.json").write_text(
        json.dumps([_jsonable(e) for e in plan.ledger], ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    sug = suggest(plan, speech)
    from media_house.modules.spoken_truth.application.contracts import parse_facts

    names = tuple(dict.fromkeys(f.entity for f in parse_facts(script) if f.entity))
    cues, _ = compose_scenes(plan, speech, SuggestCommand("s", (), script_text=script, pictures=names))
    (out / "scenes.json").write_text(
        json.dumps([_jsonable(c) for c in cues], ensure_ascii=False, indent=1), encoding="utf-8"
    )
    for c in cues:
        print(f"{c.scene_id} {c.at:7.2f} {c.duration:4.1f} {c.stage:4} {c.component:12} {json.dumps(c.spec, ensure_ascii=False)[:150]}")
    (out / "suggestions.json").write_text(
        json.dumps(
            {
                "graphics": [_jsonable(g) for g in sug.graphics],
                "footage": [_jsonable(f) for f in sug.footage],
                "edits": [_jsonable(e) for e in sug.edits],
            },
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )
    # timeline_state.csv: per second, what is on
    secs = int(speech.words[-1].end) + 1
    with (out / "timeline_state.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["second", "speaking", "visual_items", "components"])
        for s in range(secs):
            on = [
                c
                for c in plan.chosen
                if c.start < s + 1
                and c.end > s
                and c.realisation.layer.value
                in ("event_graphic", "accent", "persistent", "footage")
            ]
            sp = any(x.start < s + 1 and x.end > s for x in speech.words)
            w.writerow(
                [s, int(sp), len(on), ";".join(sorted({c.realisation.component for c in on}))]
            )
    # gap report + build priority
    gold_weight = Counter()
    for g in gold:
        for cid in g.catalog_ids:
            gold_weight[cid] += 1
    by_kind: dict[str, dict[str, int]] = defaultdict(dict)
    for g in plan.gaps:
        by_kind[g.kind][g.description] = by_kind[g.kind].get(g.description, 0) + 1
    lines = [
        "# Gap report (generated)",
        "",
        f"Plan: {len(plan.chosen)} chosen, {len(plan.rejected)} rejected, {len(plan.gaps)} gaps.",
        "",
    ]
    lines += ["## Pickups: what to shoot or supply", ""]
    for d, n in sorted(by_kind.get("pickup", {}).items(), key=lambda kv: -kv[1]):
        lines.append(f"* {d} (x{n})")
    lines += ["", "## Capabilities the pipeline lacks (blocked)", ""]
    for d, n in sorted(by_kind.get("capability", {}).items(), key=lambda kv: -kv[1])[:40]:
        gw = next((gold_weight[e.id] for e in cat.entries if d.startswith(e.name)), 0)
        lines.append(f"* {d}: {n} candidates, {gw} gold items")
    lines += [
        "",
        "## Build priority: components to build (gold frequency x candidates)",
        "",
        "| component | gold items | candidates |",
        "| --- | --- | --- |",
    ]
    cand = Counter(
        o.catalog_id
        for o in plan.opportunities
        if o.realisations[0].feasibility.value == "build_component"
    )
    ranked = sorted(cand, key=lambda c: -(gold_weight[c] * 10 + cand[c]))[:30]
    for c in ranked:
        lines.append(f"| {c} | {gold_weight[c]} | {cand[c]} |")
    (out / "gap_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    rej = Counter((r.reason.value, r.detail[:60]) for r in plan.rejected)
    rl = [
        "# Rejected analysis (generated)",
        "",
        "| reason | detail | count |",
        "| --- | --- | --- |",
    ]
    rl += [f"| {a} | {b} | {n} |" for (a, b), n in rej.most_common(40)]
    (out / "rejected_analysis.md").write_text("\n".join(rl) + "\n", encoding="utf-8")
    print("written", out, "recall strict", rep.strict_recall, "soft", rep.soft_recall)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
