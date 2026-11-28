"""The fact gate: sentence-by-sentence checks against the brief, kept while the sentence stays."""

import json
from dataclasses import dataclass, field, replace
from pathlib import Path

from media_house.modules.content_intelligence.application.contracts import TaskProfile
from media_house.modules.production_project.application.fact_step import CheckScriptFacts
from media_house.modules.production_project.domain.claims import ClaimKind
from media_house.modules.production_project.domain.fact_gate import (
    FactCheck,
    check_items,
    fact_risks,
    keep_current,
    parse_verdict,
)
from media_house.modules.production_project.domain.project import Generated, ProjectSettings
from media_house.modules.production_project.domain.script import parse_script
from media_house.modules.production_project.domain.values import Artifact
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import Ok
from tests.unit.production_project.fakes import FakeEvidence
from tests.unit.production_project.world import build_world

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "brief_to_cut" / "lidl_brief.txt"
SCRIPT = """# Transcript: Test

## S01 · ca. 0:00-0:08 · Einstieg

SPRECHTEXT:
Der Toaster Blitz kostet 39,99 Euro im Angebot.
Die Heizleistung liegt bei {{fact:leistung}} Watt.
Na?
Der Blitz ist ganz sicher der beste Toaster der Welt.
"""


def test_only_spoken_claims_without_slots_are_checked() -> None:
    items = check_items(parse_script(SCRIPT))
    assert [i.text for i in items] == [
        "Der Toaster Blitz kostet 39,99 Euro im Angebot.",
        "Der Blitz ist ganz sicher der beste Toaster der Welt.",
    ]
    assert items[1].previous == "Na?"


def test_a_verdict_is_read_even_after_prose() -> None:
    assert parse_verdict('Let me think. {"supported": false, "why": "not in brief"}') == (
        False,
        "not in brief",
    )
    assert parse_verdict('{"supported": true}') == (True, "")
    assert parse_verdict("yes") is None


def test_checks_of_changed_sentences_drop_out_and_flags_become_risks() -> None:
    script = parse_script(SCRIPT)
    checks = (
        FactCheck("S01", "Der Blitz ist ganz sicher der beste Toaster der Welt.", False, "x", "m"),
        FactCheck("S01", "Ein Satz, der nicht mehr im Skript steht.", False, "y", "m"),
        FactCheck("S01", "Der Toaster Blitz kostet 39,99 Euro im Angebot.", True, "", "m"),
    )
    assert len(keep_current(checks, script)) == 2
    risks = fact_risks(checks, script)
    assert [r.kind for r in risks] == [ClaimKind.UNSUPPORTED_FACT]
    assert risks[0].quote.startswith("Der Blitz ist ganz sicher")


@dataclass
class _Outcome:
    text: str
    provenance: object


@dataclass
class _Prov:
    provider: str = "openrouter"
    model: str = "~deepseek/deepseek-flash-latest"


@dataclass
class _Checker:
    calls: list[dict[str, object]] = field(default_factory=list)

    def identity(self) -> str:
        return "router"

    def unavailable(self) -> str | None:
        return None

    def generate(self, system: str, user: str, cancellation: CancellationToken) -> str:
        raise AssertionError("the task path must be used")

    def generate_for_task(
        self,
        profile: TaskProfile,
        system: str,
        user: str,
        cancellation: CancellationToken,
        **kw: object,
    ) -> _Outcome:
        self.calls.append({"profile": profile, "user": user, **kw})
        supported = "beste Toaster" not in user.split("<sentence>")[1]
        return _Outcome(json.dumps({"supported": supported, "why": "Superlativ"}), _Prov())


def test_the_gate_checks_new_sentences_once_with_another_family_than_the_writer() -> None:
    checker = _Checker()
    world = build_world(FakeEvidence({}, {}))
    created = world.workflow.create_project(ProjectSettings("t", "T", "Lidl", "ranking", 2026))
    assert isinstance(created, Ok)
    pid = created.value.project_id
    assert isinstance(world.workflow.extract_brief(pid, FIXTURE.read_text(encoding="utf-8")), Ok)
    assert isinstance(world.workflow.edit_script(pid, SCRIPT), Ok)
    record = Generated(
        Artifact.SCRIPT,
        "openrouter:anthropic/claude-haiku-5.5",
        "1",
        "",
        world.clock.now(),
    )
    world.projects.update(pid, lambda p: replace(p, generated=(*p.generated, record)))
    gate = CheckScriptFacts(world.projects, checker, world.clock)

    first = gate.execute(pid, CancellationToken())

    assert isinstance(first, Ok)
    _, report = first.value
    assert (report.checked, report.asked, report.unsupported) == (2, 2, 1)
    assert all(c["avoid_families"] == ("anthropic",) for c in checker.calls)
    assert all(c["profile"] is TaskProfile.FAST_STRUCTURED for c in checker.calls)
    assert "<brief>" in str(checker.calls[0]["user"])
    again = gate.execute(pid, CancellationToken())
    assert isinstance(again, Ok) and again.value[1].asked == 0
    assert len(checker.calls) == 2

    panel = world.workflow.risk_panel(pid)
    assert isinstance(panel, Ok)
    assert any(r.kind is ClaimKind.UNSUPPORTED_FACT for r in panel.value.risks)


def test_fact_flags_show_up_in_the_script_check_list() -> None:
    from media_house.modules.production_project.application.views import fact_findings

    world = build_world(FakeEvidence({}, {}))
    created = world.workflow.create_project(ProjectSettings("t", "T", "Lidl", "ranking", 2026))
    assert isinstance(created, Ok)
    pid = created.value.project_id
    assert isinstance(world.workflow.edit_script(pid, SCRIPT), Ok)
    flag = FactCheck(
        "S01", "Der Blitz ist ganz sicher der beste Toaster der Welt.", False, "x", "m"
    )
    updated = world.projects.update(pid, lambda p: replace(p, fact_checks=(flag,)))
    assert isinstance(updated, Ok)

    found = fact_findings(updated.value)

    assert [f.rule_id for f in found] == ["fact.unsupported"]
    assert found[0].where == "S01"


def test_acceptance_counts_kept_edited_dropped_and_added_sentences() -> None:
    from media_house.modules.production_project.domain.acceptance import compare

    model = parse_script(SCRIPT)
    edited = parse_script(
        SCRIPT.replace("im Angebot.", "im Angebot!")
        .replace("Der Blitz ist ganz sicher der beste Toaster der Welt.\n", "")
        .replace("Na?", "Na? Ganz neuer Satz hier.")
    )

    result = compare("openrouter:openai/gpt-6-luna", 1, model, edited)

    assert (result.kept, result.edited, result.dropped, result.added) == (2, 1, 1, 1)
    assert result.model_sentences == 4


def test_acceptance_of_a_project_compares_the_last_model_version() -> None:
    from media_house.modules.production_project.domain.acceptance import acceptance_of
    from media_house.modules.production_project.domain.project import with_script

    world = build_world(FakeEvidence({}, {}))
    created = world.workflow.create_project(ProjectSettings("t", "T", "Lidl", "ranking", 2026))
    assert isinstance(created, Ok)
    pid = created.value.project_id
    now = world.clock.now()
    world.projects.update(
        pid, lambda p: with_script(p, SCRIPT, "Erzeugt (openrouter:openai/gpt-6-luna)", now=now)
    )
    assert isinstance(world.workflow.edit_script(pid, SCRIPT + "Ein neuer Satz am Ende.\n"), Ok)

    found = world.workflow.acceptance(pid)

    assert isinstance(found, Ok) and found.value is not None
    assert found.value.generator == "openrouter:openai/gpt-6-luna"
    assert (found.value.kept, found.value.dropped, found.value.added) == (4, 0, 1)
    assert acceptance_of(created.value) is None
