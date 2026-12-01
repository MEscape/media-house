"""Deterministic offline evaluation of semantic speech editing (recorded before/after runs)."""

from pathlib import Path

from scripts.speech_quality.bench_speech_edits import oracle, replay, rules, run
from scripts.speech_quality.speech_edit_corpus import labelled_cases

from media_house.modules.editing_intelligence.domain.profile import EditingProfile

RECORDED_DIR = Path(__file__).resolve().parents[2] / "fixtures" / "speech_edit_eval" / "recorded"


def test_oracle_achieves_perfect_recall_and_zero_harm_with_new_gate() -> None:
    cases = labelled_cases()
    report = run("oracle", oracle, cases)
    totals = report.totals()
    assert totals["recall"] == 1.0
    assert totals["precision"] == 1.0
    assert totals["harm_words"] == 0
    assert totals["guards_untouched"] == "12/12"


def test_rules_baseline_has_zero_harm_but_low_recall() -> None:
    cases = labelled_cases()
    report = run("rules", rules, cases)
    totals = report.totals()
    assert totals["harm_words"] == 0
    assert totals["guards_untouched"] == "12/12"
    assert isinstance(totals["recall"], float) and totals["recall"] < 0.25


def test_recorded_jev_plus_haiku_v2_dramatically_beats_legacy_v1_baseline() -> None:
    cases = labelled_cases()
    baseline_path = RECORDED_DIR / "anthropic_claude-haiku-5.5_low.json"
    upgraded_path = RECORDED_DIR / "jev_llm_anthropic_claude-haiku-5.5_low.json"
    assert baseline_path.exists()
    assert upgraded_path.exists()

    baseline = run("baseline-v1@0.92", replay(baseline_path), cases, confidence=0.92).totals()
    upgraded = run(
        "jev+haiku-v2",
        replay(upgraded_path),
        cases,
        confidence=EditingProfile(name="generic").semantic_confidence,
    ).totals()

    assert isinstance(baseline["recall"], float) and baseline["recall"] < 0.15
    assert isinstance(upgraded["recall"], float) and upgraded["recall"] >= 0.98
    assert upgraded["exact_cases"] == "30/31"
    assert upgraded["precision"] == 1.0
    assert upgraded["harm_words"] == 0
    assert upgraded["guards_untouched"] == "12/12"
    assert upgraded["safe_cases"] == f"{len(cases)}/{len(cases)}"
