# ruff: noqa: E501
"""Plan opportunities on a script-derived timeline and score them against the gold plan.

    uv run python scripts/opportunity/eval_gold.py --script transcript.md --out OUT

The timeline is synthetic: every scene's spoken words spread evenly over the scene's window in
the script (a prior, not the real take). It measures the planner (signals, mining, curation),
not the speech recognition. Use ``--words spoken_truth.json`` to plan on a real take instead.
"""

import argparse
import json
import sys
from dataclasses import asdict, replace
from pathlib import Path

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
from media_house.modules.spoken_truth.application.contracts import (
    BuildSpokenTruthCommand,
    WordIn,
    parse_script,
)

ROOT = Path(__file__).resolve().parents[2]


def synthetic_words(script: str) -> tuple[WordIn, ...]:
    scenes, tokens = parse_script(script)
    scene_optional = {s.scene_id: s.optional for s in scenes}
    by_scene: dict[str, list[str]] = {}
    for t in tokens:
        if not t.optional or scene_optional.get(t.scene_id, False):
            by_scene.setdefault(t.scene_id, []).append(t.text)
    out: list[WordIn] = []
    for sc in scenes:
        words = by_scene.get(sc.scene_id, [])
        if not words or sc.prior_start is None or sc.prior_end is None:
            continue
        span = max(sc.prior_end - sc.prior_start, 1.0)
        rate = 2.9
        dur = min(len(words) / rate, span - 0.5)
        step = dur / len(words)
        for i, w in enumerate(words):
            t = sc.prior_start + i * step
            out.append(WordIn(w, round(t, 3), round(t + step * 0.8, 3), 0.9))
    return tuple(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--script", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--catalog", type=Path, default=ROOT / "catalog/motion_catalog.json")
    ap.add_argument("--fit", type=Path, default=ROOT / "catalog/fit/lidl_kw46.json")
    ap.add_argument("--rules", type=Path, default=ROOT / "compliance/lidl_kw46.json")
    ap.add_argument(
        "--profile", type=Path, default=ROOT / "catalog/profiles/ranking_sponsored_dense.json"
    )
    ap.add_argument("--gold", type=Path, default=ROOT / "benchmarks/lidl_kw46/gold_plan.json")
    ap.add_argument("--no-fit", action="store_true", help="plan without a brief fit (a new brief)")
    ap.add_argument("--min-value", type=float, default=None)
    ap.add_argument("--event-cap", type=int, default=None)
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    script = args.script.read_text(encoding="utf-8")
    truth = BuildSpokenTruth().build(
        BuildSpokenTruthCommand("synthetic", synthetic_words(script), script_text=script)
    )
    inventory = AssetInventory(
        talking_head=True,
        screen_recording=True,
        reactions=(Reaction("surprise"), Reaction("nod"), Reaction("shrug")),
        packshots=("pure_impact", "dragon_fury", "golden_empire", "armageddon", "seven_kings"),
        fireworks_background=True,
        logos=("lidl", "nico"),
        archive=True,
        flyer=True,
        alarm_gag=True,
    )
    cat = load_catalog(args.catalog, None if args.no_fit else args.fit)
    profile = load_profile(args.profile)
    if args.min_value is not None:
        profile = replace(profile, min_value=args.min_value)
    if args.event_cap is not None:
        profile = replace(profile, max_event_graphics_at_once=args.event_cap)
    rules = load_rules(args.rules)
    uc = PlanOpportunitiesUseCase()
    cmd = PlanOpportunitiesCommand(
        truth=truth,
        script_text=script,
        catalog=cat,
        profile=profile,
        rules=rules,
        inventory=Inventory(inventory),
    )
    plan = uc.plan(cmd)
    speech = speech_from_truth(truth)
    report = evaluate(plan, cat, load_gold(args.gold), speech.scenes)
    args.out.mkdir(parents=True, exist_ok=True)
    print(
        f"words {len(speech.words)}  signals {len(plan.signals)}  opportunities {len(plan.opportunities)}"
        f"  chosen {len(plan.chosen)}  rejected {len(plan.rejected)}  gaps {len(plan.gaps)}"
    )
    print(
        f"coverage: voiced {plan.coverage.voiced_seconds}s  covered {plan.coverage.covered_seconds}s"
        f"  longest idle {plan.coverage.longest_idle_s}s  changes/10s {plan.coverage.changes_per_10s}"
    )
    print(
        f"recall strict {report.strict_recall}  mined {report.mined_recall}  soft {report.soft_recall}  scored {report.scored}"
    )
    print("funnel:", report.funnel)
    from collections import Counter

    print("rejected by reason:", dict(Counter(r.reason.value for r in plan.rejected)))
    vals = sorted(c.value for c in plan.chosen)
    if vals:
        q = [vals[int(len(vals) * p)] for p in (0.1, 0.25, 0.5, 0.75, 0.9)]
        print("chosen value quantiles 10/25/50/75/90:", [round(x, 2) for x in q])
    print(
        "chosen by component:",
        Counter(c.realisation.component for c in plan.chosen).most_common(25),
    )
    print("idle stretches:", plan.coverage.idle_stretches)
    print("gaps by kind:", dict(Counter(g.kind for g in plan.gaps)))
    print("by type:", report.by_type)
    print("by scene:", dict(sorted(report.by_scene.items())))
    (args.out / "eval.json").write_text(
        json.dumps(
            {
                "strict_recall": report.strict_recall,
                "mined_recall": report.mined_recall,
                "soft_recall": report.soft_recall,
                "funnel": report.funnel,
                "by_type": report.by_type,
                "by_scene": report.by_scene,
                "results": [asdict(r) for r in report.results],
            },
            indent=1,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
