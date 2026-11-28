"""Script craft: the rule-based evaluation, directions in the transcript, the revision pass."""

import json
from pathlib import Path

from media_house.modules.production_project.application.views import spoken_script
from media_house.modules.production_project.domain.craft import (
    delivery_kind,
    evaluate_script,
    feedback_for_model,
)
from media_house.modules.production_project.domain.project import ProjectSettings
from media_house.modules.production_project.domain.script import parse_script
from media_house.modules.production_project.domain.script_tools import render_script
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import Ok
from tests.unit.production_project.fakes import FakeEvidence, ScriptedGenerator, blueprint_json
from tests.unit.production_project.world import build_world

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "brief_to_cut" / "lidl_brief.txt"

ROBOTIC = """## S01 · ca. 0:00-0:05 · Einstieg
Funktion: hook
SPRECHTEXT:
Hallo und herzlich willkommen, heute geht es um die neuen Produkte des Händlers in diesem Jahr.

## S02 · ca. 0:05-0:20 · Alpha
Funktion: product
SPRECHTEXT:
Schauen wir auf Alpha.
Laut Briefing sind es 100 Schuss.
Die angegebene Brenndauer: 80 s.
Zur Einordnung laut Briefing: Neu.

## S03 · ca. 0:20-0:35 · Beta
Funktion: product
SPRECHTEXT:
Schauen wir auf Beta.
Laut Briefing sind es 89 Schuss.
Die angegebene Brenndauer: 40 s.
Zur Einordnung laut Briefing: Alt.

## S04 · ca. 0:35-0:50 · Gamma
Funktion: product
SPRECHTEXT:
Schauen wir auf Gamma.
Laut Briefing sind es 80 Schuss.
Die angegebene Brenndauer: 40 s.
Zur Einordnung laut Briefing: Ähnlich.
"""

SPOKEN = """## S01 · ca. 0:00-0:12 · Cold Open
Funktion: hook
SPRECHTEXT:
80 Meter Brenndauer. Das steht so auf diesem Karton. Meter!
Das ist, als würde ein Film 80 Kilometer dauern.
Ich hab nachgeprüft: Wie viele der fünf Neuheiten sind wirklich neu?

## S02 · ca. 0:12-0:40 · Regeln
Funktion: context
SPRECHTEXT:
Dafür hab ich einen Zähler gebaut: null bis fünf.
Einen Punkt gibt's nur, wenn ich keinen älteren Zwilling finde.
Bei einer davon hab ich zweimal hingeschaut. Welche? Siehst du gleich.
[2 s Pause]

## S03 · ca. 0:40-1:10 · Plasma Pulse
Funktion: product
SPRECHTEXT:
Neuheit eins: Plasma Pulse. 100 Schuss, 15 Millimeter, so breit wie ein Cent.
Moment: Auf dem Karton stehen 80 METER.
Zähler: eins. Mit Fragezeichen.

## S04 · ca. 1:10-1:40 · Colour Beast
Funktion: product
SPRECHTEXT:
Und das ist die vom Anfang: Colour Beast. Rund 80 Sekunden, rund 4 Meter hoch, so hoch wie ein Lkw.
Gleiche Daten wie die Prisma von 2015. Ein Zwilling.
[ruhiger, sachlicher Ton]
Zwischenstand: höchstens zwei von fünf sind neu.

## S05 · ca. 1:40-2:00 · Schluss
Funktion: callback
SPRECHTEXT:
Neu auf dem Karton heißt also nicht neu am Himmel. Und das war die vom Anfang.
"""


def test_robotic_script_scores_low_and_names_the_passages() -> None:
    report = evaluate_script(parse_script(ROBOTIC))
    assert report.verdict == "rewrite"
    assert report.criterion("hook") and report.criterion("hook").score < 60  # type: ignore[union-attr]
    spoken = report.criterion("spoken")
    assert spoken is not None and spoken.score < 40
    assert any("Briefing" in p.text for p in spoken.passages)
    variety = report.criterion("variety")
    assert variety is not None and variety.score < 70
    assert report.criterion("momentum").score < 70  # type: ignore[union-attr]
    feedback = feedback_for_model(report)
    assert "Gesprochene Sprache" in feedback and "Schauen wir" in feedback


def test_spoken_script_scores_high_and_ships() -> None:
    report = evaluate_script(parse_script(SPOKEN))
    assert report.verdict == "ship", report.criteria
    assert report.criterion("hook").score >= 85  # type: ignore[union-attr]
    assert report.criterion("spoken").score == 100  # type: ignore[union-attr]
    assert feedback_for_model(report) == "" or all(c.score < 70 for c in report.weakest())


def test_length_far_below_the_target_blocks_ship() -> None:
    report = evaluate_script(parse_script(SPOKEN), target_minutes=(12.0, 20.0))
    length = report.criterion("length")
    assert length is not None and length.score < 40
    assert report.verdict != "ship"


def test_no_text_is_a_rewrite() -> None:
    assert evaluate_script(parse_script("")).verdict == "rewrite"


def test_directions_survive_parse_and_render() -> None:
    script = parse_script(SPOKEN)
    s02 = script.scenes[1]
    assert [d.text for d in s02.directions] == ["2 s Pause"]
    assert s02.directions[0].index == len(s02.sentences)  # after the last spoken sentence
    again = parse_script(render_script(script, title="T"))
    assert [d.text for sc in again.scenes for d in sc.directions] == [
        "2 s Pause",
        "ruhiger, sachlicher Ton",
    ]
    assert [s.text for s in again.sentences] == [s.text for s in script.sentences]


def test_direction_kinds_separate_delivery_from_picture_hints() -> None:
    assert delivery_kind("2 s Pause") == "pause"
    assert delivery_kind("ruhiger, sachlicher Ton") in {"tempo", "ton"}
    assert delivery_kind("Blick in die Kamera") == "mimik"
    assert delivery_kind("VISUAL: Zähler fährt ein") == ""
    assert delivery_kind("Stempel-Schläge über die Packshots") == ""


def test_overloaded_directions_are_flagged() -> None:
    lines = ["## S01 · ca. 0:00-0:10 · A", "Funktion: hook", "SPRECHTEXT:"]
    for k in range(6):
        lines += [f"Satz Nummer {k} hat {k + 3} Wörter genau.", "[Pause]"]
    report = evaluate_script(parse_script("\n".join(lines)))
    delivery = report.criterion("delivery")
    assert delivery is not None and any(
        "nichts ist mehr besonders" in p.fix + p.problem for p in delivery.passages
    )


# --- the revision pass in GenerateScript --------------------------------------------------------


def _model_json(world_script: str, first_scene_spoken: list[str]) -> str:
    """The stored (deterministic) script as the model's JSON, with its own hook lines."""
    scenes = []
    for k, scene in enumerate(parse_script(world_script).scenes):
        spoken = first_scene_spoken if k == 0 else [s.text for s in scene.sentences]
        scenes.append(
            {
                "scene_id": scene.scene_id,
                "title": scene.heading.split("·")[-1].strip() or scene.scene_id,
                "intent": scene.intent or "x",
                "function": scene.function or "facts",
                "graphics": scene.graphics_intent,
                "spoken": spoken,
            }
        )
    return json.dumps({"scenes": scenes}, ensure_ascii=False)


WEAK_HOOK = ["Hallo und herzlich willkommen, heute geht es um die Angebote dieser Woche."]
STRONG_HOOK = [
    "{{fact:product_count}} Batterien. Das steht auf diesem Karton.",
    "Meter! Ich hab nachgeprüft, was davon stimmt. Welche Angabe gleich?",
]


def _project(model: ScriptedGenerator | None) -> tuple[object, str]:
    world = build_world(FakeEvidence({}, {}), model)
    created = world.workflow.create_project(
        ProjectSettings("video", "Video", "Lidl", "ranking", 2026)
    )
    assert isinstance(created, Ok)
    pid = created.value.project_id
    assert isinstance(world.workflow.extract_brief(pid, FIXTURE.read_text(encoding="utf-8")), Ok)
    concepts = world.workflow.brainstorm(pid)
    assert isinstance(concepts, Ok)
    assert isinstance(world.workflow.choose_concept(pid, concepts.value.concepts[0].concept_id), Ok)
    return world, pid


def _names() -> list[str]:
    world, pid = _project(None)
    opened = world.workflow.open_project(pid)  # type: ignore[attr-defined]
    assert isinstance(opened, Ok)
    return [f.value for f in opened.value.facts if f.kind == "product"]


def _baseline_script() -> str:
    world, pid = _project(None)
    generated = world.workflow.generate_script(pid)  # type: ignore[attr-defined]
    assert isinstance(generated, Ok)
    text: str = generated.value.script
    return text


def test_revision_pass_with_findings_replaces_a_weaker_first_draft() -> None:
    base = _baseline_script()
    weak, strong = _model_json(base, WEAK_HOOK), _model_json(base, STRONG_HOOK)
    model = ScriptedGenerator([blueprint_json(_names()), weak, strong])
    world, pid = _project(model)
    result = world.workflow.generate_script(pid, cancellation=CancellationToken())  # type: ignore[attr-defined]
    assert isinstance(result, Ok)
    assert len(model.prompts) == 3, "plan, one draft, one revision"
    assert "PRÜFBERICHT" in model.prompts[2][1] and "Einstieg" in model.prompts[2][1]
    assert "HANDWERK DES SPRECHTEXTS" in model.prompts[1][0]
    assert "STORY-PLAN" in model.prompts[1][1]
    assert "Das steht auf diesem Karton" in result.value.script
    assert result.value.generated[-1].generator == "local-test"


def test_revision_that_is_not_better_is_discarded() -> None:
    base = _baseline_script()
    first, worse = _model_json(base, STRONG_HOOK), _model_json(base, WEAK_HOOK)
    model = ScriptedGenerator([blueprint_json(_names()), first, worse])
    world, pid = _project(model)
    result = world.workflow.generate_script(pid, cancellation=CancellationToken())  # type: ignore[attr-defined]
    assert isinstance(result, Ok)
    assert "Das steht auf diesem Karton" in result.value.script
    assert "herzlich willkommen" not in result.value.script
    assert spoken_script(result.value).scenes


def test_briefing_words_in_spoken_text_make_the_model_try_again() -> None:
    base = _baseline_script()
    leaky = _model_json(base, ["Laut Briefing gibt es 80 Meter Brenndauer."])
    model = ScriptedGenerator([blueprint_json(_names()), leaky])
    world, pid = _project(model)
    result = world.workflow.generate_script(pid, cancellation=CancellationToken())  # type: ignore[attr-defined]
    assert isinstance(result, Ok)
    assert "nie „Briefing“" in model.prompts[2][1]
    assert result.value.generated[-1].generator == "deterministic"


def test_short_script_gets_word_targets_for_its_thinnest_scenes() -> None:
    report = evaluate_script(parse_script(SPOKEN), target_minutes=(10.0, 12.0))
    length = report.criterion("length")
    assert length is not None
    scene_passages = [p for p in length.passages if p.scene_id]
    assert scene_passages and all("Wörter" in p.problem for p in scene_passages)
    # the hook and the closing scene are asked for less than a product scene
    goals = {p.scene_id: int(p.fix.split("etwa ")[1].split()[0]) for p in scene_passages}
    assert goals.get("S03", 0) > goals.get("S05", 10**6)
    assert "S03" in feedback_for_model(report)


def test_a_long_article_list_is_written_scene_by_scene_from_the_plan(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import json

    from media_house.modules.production_project.application import story_step

    monkeypatch.setattr(story_step, "SCENE_MODE_ABOVE", 0)
    names = _names()
    plan = json.loads(blueprint_json(names))
    answers = [json.dumps(plan)]
    for beat in plan["beats"]:
        named = ", ".join(beat["covers"]) or "Der Einstieg"
        answers.append(
            json.dumps(
                {
                    "scene_id": beat["scene_id"],
                    "title": named,
                    "intent": beat["question"],
                    "function": beat["function"],
                    "graphics": "",
                    "spoken": [f"{named} kommt jetzt dran.", "Das ist die Pointe."],
                },
                ensure_ascii=False,
            )
        )
    model = ScriptedGenerator(answers)
    world, pid = _project(model)
    result = world.workflow.generate_script(pid, cancellation=CancellationToken())  # type: ignore[attr-defined]
    assert isinstance(result, Ok)
    assert len(model.prompts) == 1 + len(plan["beats"]), "one plan call, one call per scene"
    assert "DEINE SZENE S02" in model.prompts[2][1]
    assert all(name in result.value.script for name in names)
    assert result.value.generated[-1].generator == "local-test"
    audit = world.workflow.audit(pid)  # type: ignore[attr-defined]
    assert "scene-by-scene" in audit[-1].detail
