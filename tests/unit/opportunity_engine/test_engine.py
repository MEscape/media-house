# ruff: noqa: RUF001, E501
"""The planner on a small hand-made script: ledger, signals, mining, curation, evaluation."""

from decimal import Decimal
from pathlib import Path

import pytest

from media_house.modules.opportunity_engine.application.contracts import (
    Inventory,
    OpportunityPlan,
    PlanOpportunitiesCommand,
    PlanOpportunitiesUseCase,
    evaluate,
    speech_from_truth,
)
from media_house.modules.opportunity_engine.domain.compliance import ComplianceRules, check_entry
from media_house.modules.opportunity_engine.domain.ledger import build_ledger, display_of
from media_house.modules.opportunity_engine.domain.model import (
    AssetInventory,
    FactIn,
    Reaction,
    SpeechNumber,
)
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
)

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = """## S01 · ca. 0:00-0:20 · Batterie 1/3: Alpha

SPRECHTEXT:
Batterie eins: Alpha. 79,99 Euro, die günstigste der zwei. 187 Schuss in 110 Sekunden.

## S02 · ca. 0:20-0:40 · Batterie 2/3: Beta

SPRECHTEXT:
Batterie zwei: Beta. 89,99 Euro. Zusammen sind das 169,98 Euro – dazu gleich mehr. Willst du Dichte oder Wucht?

## S03 · ca. 0:40-1:00 · Batterie 3/3: Gamma

SPRECHTEXT:
Batterie drei: Gamma. 99,99 Euro.

## S04 · ca. 1:00-1:10 · Ende

SPRECHTEXT:
Bestellen kannst du bis zum 22. November unter lidl.de/feuerwerk. Das ist Werbung.

## Fakten

| Batterie | Preis | Schuss |
| --- | --- | --- |
| Alpha | 79,99 € | 187 |
| Beta | 89,99 € | 180 |
| Gamma | 99,99 € | 120 |
"""


def _words() -> tuple[WordIn, ...]:
    from media_house.modules.spoken_truth.application.contracts import parse_script

    scenes, tokens = parse_script(SCRIPT)
    out: list[WordIn] = []
    for sc in scenes:
        ws = [t.text for t in tokens if t.scene_id == sc.scene_id]
        step = 0.35
        for i, w in enumerate(ws):
            t = (sc.prior_start or 0.0) + i * step
            out.append(WordIn(w, t, t + 0.3, 0.9))
    return tuple(out)


@pytest.fixture(scope="module")
def plan() -> OpportunityPlan:
    truth = BuildSpokenTruth().build(BuildSpokenTruthCommand("t", _words(), script_text=SCRIPT))
    return PlanOpportunitiesUseCase().plan(
        PlanOpportunitiesCommand(
            truth=truth,
            script_text=SCRIPT,
            catalog=load_catalog(
                ROOT / "catalog/motion_catalog.json", ROOT / "catalog/fit/lidl_kw46.json"
            ),
            profile=load_profile(ROOT / "catalog/profiles/ranking_sponsored_dense.json"),
            rules=load_rules(ROOT / "compliance/lidl_kw46.json"),
            inventory=Inventory(
                AssetInventory(
                    reactions=(Reaction("nod"),), packshots=("a", "b"), fireworks_background=True
                )
            ),
        )
    )


def test_display_uses_german_formatting() -> None:
    assert display_of(Decimal("2474.75"), "EUR") == "2.474,75 €"
    assert display_of(Decimal("6.3"), "g") == "6,3 g"


def test_ledger_reproduces_a_total_from_facts() -> None:
    facts = [
        FactIn("Alpha Preis", Decimal("79.99"), "EUR", "Alpha", "Preis"),
        FactIn("Beta Preis", Decimal("89.99"), "EUR", "Beta", "Preis"),
        FactIn("Gamma Preis", Decimal("99.99"), "EUR", "Gamma", "Preis"),
    ]
    said = SpeechNumber("n1", "269,97 Euro", Decimal("269.97"), "EUR", ("w1",), 0.0, 1.0)
    entries = {e.id: e for e in build_ledger([said], facts)}
    spoken = next(e for e in entries.values() if e.source == "derived")
    assert spoken.status == "verified" and "sum of all Preis" in spoken.formula


def test_a_conflicting_number_stays_a_conflict() -> None:
    said = SpeechNumber("n1", "79,98 Euro", Decimal("79.98"), "EUR", ("w1",), 0, 1, "conflict")
    (e,) = [x for x in build_ledger([said], []) if x.source == "speech"]
    assert e.status == "conflict"


def test_signals_come_from_the_words(plan: OpportunityPlan) -> None:
    ids = {s.id for s in plan.signals}
    assert {
        "price_stated",
        "forward_reference",
        "two_state_contrast",
        "date_deadline",
        "url_spoken",
    } <= ids
    assert "repeated_block_item_intro" in ids


def test_the_basket_scoreboard_accumulates_the_prices(plan: OpportunityPlan) -> None:
    totals = [
        dict(c.realisation.params).get("running_total")
        for c in plan.chosen
        if c.realisation.component == "tx_cart_checkout"
    ]
    assert totals[:2] == ["79,99 €", "169,98 €"]


def test_every_rejection_has_a_reason(plan: OpportunityPlan) -> None:
    assert plan.rejected
    assert all(r.detail for r in plan.rejected)


def test_chosen_items_are_anchored_on_real_words(plan: OpportunityPlan) -> None:
    ids = {o.anchor.word_id for o in plan.opportunities}
    assert ids and all(i.startswith("w") for i in ids)
    assert all(c.end > c.start for c in plan.chosen)


def test_no_chosen_item_is_an_avoid_row(plan: OpportunityPlan) -> None:
    cat = load_catalog(ROOT / "catalog/motion_catalog.json", ROOT / "catalog/fit/lidl_kw46.json")
    avoid = {k for k, v in cat.fit.items() if v.verdict == "Avoid"}
    assert not {c.realisation.component for c in plan.chosen} & avoid


def test_gaps_name_what_to_build_or_shoot(plan: OpportunityPlan) -> None:
    kinds = {g.kind for g in plan.gaps}
    assert kinds <= {"pickup", "build", "capability"}
    assert any(g.kind == "capability" for g in plan.gaps)


def test_planning_is_deterministic(plan: OpportunityPlan) -> None:
    again = PlanOpportunitiesUseCase()
    truth = BuildSpokenTruth().build(BuildSpokenTruthCommand("t", _words(), script_text=SCRIPT))
    p2 = again.plan(
        PlanOpportunitiesCommand(
            truth=truth,
            script_text=SCRIPT,
            catalog=load_catalog(
                ROOT / "catalog/motion_catalog.json", ROOT / "catalog/fit/lidl_kw46.json"
            ),
            profile=load_profile(ROOT / "catalog/profiles/ranking_sponsored_dense.json"),
            rules=load_rules(ROOT / "compliance/lidl_kw46.json"),
            inventory=Inventory(
                AssetInventory(
                    reactions=(Reaction("nod"),), packshots=("a", "b"), fireworks_background=True
                )
            ),
        )
    )
    assert [(c.opportunity_id, c.start) for c in p2.chosen] == [
        (c.opportunity_id, c.start) for c in plan.chosen
    ]


def test_compliance_rejects_forbidden_flags_and_off_set_transitions() -> None:
    cat = load_catalog(ROOT / "catalog/motion_catalog.json", ROOT / "catalog/fit/lidl_kw46.json")
    rules = load_rules(ROOT / "compliance/lidl_kw46.json")
    social = cat.entry("ui_social_popup")
    wipe = cat.entry("trn_shape_mask_wipe")
    zoom = cat.entry("trn_zoom_tunnel")
    assert social and wipe and zoom
    assert not check_entry(social, rules).allowed
    assert not check_entry(wipe, rules).allowed
    assert check_entry(zoom, rules).allowed
    assert not check_entry(wipe, ComplianceRules(transition_allow=frozenset({"x"}))).allowed


def test_evaluate_reports_every_gold_item(plan: OpportunityPlan) -> None:
    cat = load_catalog(ROOT / "catalog/motion_catalog.json", ROOT / "catalog/fit/lidl_kw46.json")
    gold = load_gold(ROOT / "benchmarks/lidl_kw46/gold_plan.json")
    truth = BuildSpokenTruth().build(BuildSpokenTruthCommand("t", _words(), script_text=SCRIPT))
    rep = evaluate(plan, cat, gold, speech_from_truth(truth).scenes)
    assert len(rep.results) == len(gold)
    assert 0.0 <= rep.strict_recall <= rep.mined_recall <= 1.0


def test_suggestions_hand_over_what_the_graphics_engine_understands(plan: OpportunityPlan) -> None:
    from media_house.modules.opportunity_engine.application.contracts import suggest

    truth = BuildSpokenTruth().build(BuildSpokenTruthCommand("t", _words(), script_text=SCRIPT))
    s = suggest(plan, speech_from_truth(truth))
    kinds = {g.kind for g in s.graphics}
    assert "chart" in kinds and kinds & {"url_card", "deadline_chip", "rank_card"}
    counters = [g for g in s.graphics if g.kind == "chart"]
    assert counters[0].slots["value"] == "79,99 €"
    assert s.edits and all(e.anchor_word_id.startswith("w") for e in s.edits)


def test_number_integrity_gate_flags_unknown_and_unverified_numbers() -> None:
    from media_house.modules.opportunity_engine.application.contracts import (
        RenderedText,
        check_numbers,
    )
    from media_house.modules.opportunity_engine.domain.model import LedgerEntry

    ledger = [
        LedgerEntry("L1", "Preis", Decimal("79.99"), "EUR", "speech", "verified"),
        LedgerEntry("L2", "Summe", Decimal("494.95"), "EUR", "speech", "unverified"),
    ]
    rendered = [
        RenderedText(1.0, "79,99 €"),
        RenderedText(2.0, "494,95 €"),
        RenderedText(3.0, "1.183 g"),
        RenderedText(4.0, "04:30 Uhr, 22.11."),
    ]
    issues = check_numbers(rendered, ledger)
    assert [(i.t, i.reason) for i in issues] == [
        (2.0, "ledger status is unverified"),
        (3.0, "number is not in the ledger"),
    ]
