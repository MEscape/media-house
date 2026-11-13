# ruff: noqa: E501, PTH207, S101
"""Score the CURRENT pipeline's graphics plan against the gold plan (graphic items only).

    uv run python scripts/opportunity/baseline_funnel.py --home HOME --gold gold_plan.json --catalog ...

The pipeline's graphic kinds are mapped to the catalog types they can realise (generous: every
alternative counts). Timeline seconds are scaled to the plan's 475 s so the gold scene windows
apply. Mined = chosen here (the old pipeline has no candidate list).
"""

import argparse
import glob
import json
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

from media_house.modules.opportunity_engine.domain.evaluate import evaluate
from media_house.modules.opportunity_engine.domain.model import (
    Anchor,
    Chosen,
    CoverageStats,
    Feasibility,
    Layer,
    Opportunity,
    OpportunityPlan,
    Realisation,
    SpeechScene,
    Value,
)
from media_house.modules.opportunity_engine.infrastructure.data_files import load_catalog, load_gold

KIND_TO_CATALOG: dict[str, tuple[str, ...]] = {
    "rank_card": ("tx_rank_chapter_card", "tx_progress_step_counter"),
    "spec_card": ("dat_stat_counter",),
    "price_tag": ("dat_stat_counter",),
    "chart": (
        "tx_cart_checkout",
        "dat_stat_counter",
        "dat_animated_bar_chart",
        "dat_proportional_shapes",
    ),
    "timeline": ("map_scrubbing_timeline", "map_two_lane_before_after", "map_animated_infographic"),
    "strike_value": ("map_strike_through_price",),
    "url_card": ("ui_address_bar_url", "cam_url_cta_card"),
    "deadline_chip": ("map_countdown_calendar_flip",),
    "comparison_matrix": ("dat_comparison_matrix_build", "map_animated_infographic"),
    "text_panel": ("tx_source_tag_footnote", "tx_lower_third", "tx_quote_card", "pap_sticky_notes"),
    "callout": ("tx_source_tag_footnote", "tx_callout_leader_line"),
    "lower_third": ("tx_lower_third", "tx_source_tag_footnote"),
    "highlight_panel": ("tx_marker_highlight_swipe",),
    "product_sticker": ("cre_sticker_cutout_outline", "trn_sticker_burst", "pap_polaroid_print"),
    "silhouette_teaser": ("trn_sticker_burst",),
    "sponsor_label": ("cam_disclosure_label",),
    "cta": ("cam_url_cta_card", "cam_subscribe_bell"),
    "end_screen": ("cre_end_screen_layout",),
    "title": ("cam_oversized_stacked_headline",),
    "intro": ("cam_oversized_stacked_headline",),
}
WINDOWS = {
    "S01": (0, 9),
    "S02": (9, 24),
    "S03": (24, 36),
    "S04": (36, 74),
    "S05": (74, 118),
    "S06": (118, 138),
    "S07": (138, 178),
    "S08": (178, 218),
    "S09": (218, 258),
    "S10": (258, 298),
    "S11": (298, 340),
    "S12": (340, 370),
    "S13": (370, 400),
    "S14": (400, 420),
    "S15": (420, 440),
    "S16": (440, 460),
    "S17": (460, 475),
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", type=Path, required=True)
    ap.add_argument("--gold", type=Path, required=True)
    ap.add_argument("--catalog", type=Path, required=True)
    ap.add_argument("--fit", type=Path, required=True)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    plan_doc = None
    for f in glob.glob(str(a.home / "data/media/other/*/*/*.json")):
        try:
            d = json.loads(Path(f).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(d, dict) and d.get("document_type") == "graphics_plan":
            plan_doc = d
    assert plan_doc is not None
    gs = plan_doc["graphics"]

    def sec(x: dict[str, int]) -> float:
        return float(Fraction(x["numerator"], x["denominator"]))

    t_end = max(
        sec(g["request"]["timing"]["timeline_start"])
        + sec(g["request"]["timing"]["local_duration"])
        for g in gs
    )
    scale = 475.0 / t_end
    cat = load_catalog(a.catalog, a.fit)
    chosen: list[Chosen] = []
    opps: list[Opportunity] = []
    kinds = Counter()
    for k, g in enumerate(gs):
        kind = g["request"]["kind"]
        kinds[kind] += 1
        t = sec(g["request"]["timing"]["timeline_start"]) * scale
        for cid in KIND_TO_CATALOG.get(kind, ()):
            r = Realisation("graphic", cid, Layer.EVENT, Feasibility.READY)
            chosen.append(Chosen(f"b{k}_{cid}", r, t, t + 2, "", None, kind, 0.5))
            opps.append(
                Opportunity(
                    f"b{k}_{cid}",
                    None,
                    (),
                    "inform",
                    (r,),
                    Anchor("", t, 0, 2),
                    Value(0.5, 0.5, 0.5),
                    catalog_id=cid,
                )
            )
    plan = OpportunityPlan(
        (), tuple(opps), tuple(chosen), (), (), (), CoverageStats(0, 0, 0, (), 0), "baseline"
    )
    scenes = [SpeechScene(s, "", a0, b0) for s, (a0, b0) in WINDOWS.items()]
    gold = [g for g in load_gold(a.gold) if g.type in ("graphic", "combined")]
    rep = evaluate(plan, cat, gold, scenes)
    print("pipeline graphics:", len(gs), dict(kinds))
    print(
        f"graphic gold items scored {rep.scored}: strict {rep.strict_recall}, soft {rep.soft_recall}"
    )
    print("funnel:", rep.funnel)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
