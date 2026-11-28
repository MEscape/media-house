"""Facts checked per product: numbers, number words, other products' details, sources."""

from media_house.modules.production_project.domain.brief import Fact
from media_house.modules.production_project.domain.grounding import (
    BLOCKER,
    check_grounding,
    parse_number_word,
)
from media_house.modules.production_project.domain.script import parse_script


def _fact(key: str, value: str, subject: str = "", kind: str = "spec") -> Fact:
    return Fact(key, key, value, "", None, kind=kind, subject=subject)


FACTS = (
    _fact("product_ivanhoe", "Ivanhoe", "ivanhoe", "product"),
    _fact("effekt_ivanhoe", "Raketenset", "ivanhoe"),
    _fact("assessment_ivanhoe", "Früher das Tanga-Set; laut Forum schwächer geworden.", "ivanhoe"),
    _fact("product_camelot", "Camelot", "camelot", "product"),
    _fact("effekt_camelot", "Raketenset mit 10 normalen Raketen", "camelot"),
    _fact(
        "assessment_camelot", "Früher das Goliath-Set mit Doppel- und Dreischlagraketen.", "camelot"
    ),
    _fact("shots_camelot", "10 Schuss", "camelot"),
    _fact("product_plasma", "Plasma Pulse", "plasma", "product"),
    _fact("shots_plasma", "100 Schuss", "plasma"),
    _fact("duration_plasma", "80 s", "plasma"),
    _fact("sale_start", "29.12.2026", "", "date"),
)
BRIEF = "Das Forum schreibt über Ivanhoe, Camelot und Plasma Pulse. Raketensets, Batterien."


def _scene(title: str, *lines: str) -> str:
    return f"## S01 · ca. 0:00-0:10 · {title}\nFunktion: product\nSPRECHTEXT:\n" + "\n".join(lines)


def _issues(title: str, *lines: str):  # type: ignore[no-untyped-def]
    return check_grounding(parse_script(_scene(title, *lines)), FACTS, BRIEF)


def test_number_word_parser() -> None:
    assert [
        parse_number_word(w) for w in ("vierzig", "einundzwanzig", "zweihundert", "tausend")
    ] == [
        40,
        21,
        200,
        1000,
    ]
    assert parse_number_word("Haus") is None and parse_number_word("einheit") is None


def test_a_number_of_another_product_is_a_blocker_even_as_a_word() -> None:
    found = _issues("Ivanhoe", "Das Set bringt zehn Raketen mit.")
    assert [(i.kind, i.severity) for i in found if i.kind == "number"] == [("number", BLOCKER)]
    assert "Ivanhoe" in found[0].message


def test_a_number_of_the_right_product_passes_with_rounding_and_ranks_are_ignored() -> None:
    assert not [
        i
        for i in _issues("Plasma Pulse", "Platz sieben: 100 Schuss, rund 80 Sekunden.")
        if i.kind == "number"
    ]
    assert not [i for i in _issues("Plasma Pulse", "Zähler: vier von fünf.") if i.kind == "number"]
    assert not [
        i for i in _issues("Camelot", "Der Verkauf startet am 29. Dezember.") if i.kind == "number"
    ]


def test_dates_years_and_small_numbers_are_not_measurements() -> None:
    assert not [
        i
        for i in _issues("Camelot", "2026 ist das Jahr, es gibt zwei Sets, am 29.12. geht es los.")
        if i.kind == "number"
    ]


def test_a_detail_of_another_product_is_flagged_with_its_owner() -> None:
    found = [
        i
        for i in _issues("Ivanhoe", "Kein Doppelknall mehr, kein Dreischlag.")
        if i.kind == "foreign_term"
    ]
    assert found and "Camelot" in found[0].message


def test_a_fact_reference_of_another_product_needs_that_product_named() -> None:
    wrong = [
        i
        for i in _issues("Ivanhoe", "Das sind {{fact:shots_camelot}}.")
        if i.kind == "other_product"
    ]
    assert wrong and wrong[0].severity == BLOCKER
    fine = [
        i
        for i in _issues("Ivanhoe", "Gegen Camelot: {{fact:shots_camelot}}.")
        if i.kind == "other_product"
    ]
    assert not fine


def test_unnamed_sources_and_words_the_brief_never_uses_are_warnings() -> None:
    found = _issues(
        "Plasma Pulse",
        "Die Community feiert die Plasma Pulse.",
        "Ein Schatten seiner Standardkaliber.",
    )
    kinds = {i.kind for i in found}
    assert "source" in kinds and "not_in_brief" in kinds
    assert all(i.severity != BLOCKER for i in found if i.kind in {"source", "not_in_brief"})


# --- the story blueprint ----------------------------------------------------------------------


def _plan(**changes: object):  # type: ignore[no-untyped-def]
    import json

    from media_house.core.domain import json_codec
    from media_house.modules.production_project.domain.blueprint import LlmBlueprint
    from tests.unit.production_project.fakes import blueprint_json

    raw = json.loads(blueprint_json(["Alpha", "Beta", "Gamma"]))
    raw.update(changes)
    return json_codec.decode(LlmBlueprint, raw)


def test_a_complete_plan_has_no_problems() -> None:
    from media_house.modules.production_project.domain.blueprint import blueprint_problems

    assert blueprint_problems(_plan(), ["Alpha", "Beta", "Gamma"]) == []


def test_unclosed_loops_missing_products_and_flat_feelings_are_named() -> None:
    from dataclasses import replace

    from media_house.modules.production_project.domain.blueprint import blueprint_problems

    plan = _plan()
    beats = tuple(replace(b, closes=(), emotion="neugier") for b in plan.beats)
    problems = " | ".join(blueprint_problems(replace(plan, beats=beats), ["Alpha", "Delta"]))
    assert "wird nie aufgelöst" in problems
    assert "Delta" in problems
    assert "drei verschiedene Gefühle" in problems
    assert "vier Szenen in Folge" in problems


def test_a_peak_in_the_first_half_and_a_missing_bridge_are_flagged() -> None:
    from dataclasses import replace

    from media_house.modules.production_project.domain.blueprint import blueprint_problems

    plan = _plan()
    beats = [replace(b, intensity=2) for b in plan.beats]
    beats[1] = replace(beats[1], intensity=5, bridge="")
    problems = " | ".join(blueprint_problems(replace(plan, beats=tuple(beats))))
    assert "Höhepunkt liegt im ersten Teil" in problems
    assert "Brücke" in problems and "Intensität 3" in problems


def test_format_slips_are_repaired_but_missing_content_is_not() -> None:
    from dataclasses import replace

    from media_house.modules.production_project.domain.blueprint import (
        blueprint_problems,
        normalize_blueprint,
    )

    plan = _plan()
    beats = list(plan.beats)
    beats[0] = replace(
        beats[0], scene_id="Einstieg", function="intro", opens=("Welche Angabe stimmt nicht?",)
    )
    beats[-2] = replace(
        beats[-2], scene_id="Letztes Produkt", closes=("Welche Angabe stimmt nicht?",)
    )
    beats[1] = replace(beats[1], intensity=9)
    fixed = normalize_blueprint(replace(plan, beats=tuple(beats)))
    assert [b.scene_id for b in fixed.beats][:2] == ["S01", "S02"]
    assert fixed.beats[0].function == "hook" and fixed.beats[0].opens[0].startswith("L1:")
    assert fixed.beats[-2].closes == ("L1",) and fixed.beats[1].intensity == 5
    assert blueprint_problems(fixed, ["Alpha", "Beta", "Gamma"]) == []
    # a loop that was never opened stays a problem
    broken = replace(fixed, beats=(*fixed.beats[:-1], replace(fixed.beats[-1], closes=("L7",))))
    assert any("L7" in p for p in blueprint_problems(broken))


def test_plan_repair_names_feelings_and_files_forgotten_articles() -> None:
    from dataclasses import replace

    from media_house.modules.production_project.domain.blueprint import (
        blueprint_problems,
        normalize_blueprint,
    )

    plan = _plan()
    beats = list(plan.beats)
    beats[1] = replace(beats[1], emotion="Staunen")
    names = ["Alpha", "Beta", "Gamma", "Vergessen"]
    fixed = normalize_blueprint(replace(plan, beats=tuple(beats)), names)
    assert fixed.beats[1].emotion == "überraschung"
    assert any("Vergessen" in b.covers for b in fixed.beats if b.function == "product")
    assert blueprint_problems(fixed, names) == []
