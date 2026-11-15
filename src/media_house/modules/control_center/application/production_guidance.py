"""Read-only action prerequisites from the production owner's saved project evidence.

This projection guides the desktop. Production use cases and the final export gate remain
authoritative; an available action is never a promise about external engine availability.
"""

from dataclasses import dataclass

from media_house.modules.production_project.application.contracts import (
    GateReport,
    Project,
    evaluated_context_winner,
)


@dataclass(frozen=True, slots=True)
class ActionAvailability:
    key: str
    available: bool
    reason: str = ""


@dataclass(frozen=True, slots=True)
class ProductionGuidance:
    actions: tuple[ActionAvailability, ...]
    stages: tuple[bool, ...]
    stage_reasons: tuple[str, ...]
    instruction: str


def describe_workflow(
    project: Project | None, gate: GateReport | None = None
) -> ProductionGuidance:
    """Reflect actual API prerequisites without introducing a second workflow state machine."""
    exists = project is not None
    brief = project is not None and project.brief is not None
    script = project is not None and bool(project.script.strip())
    requirements = project is not None and bool(project.requirements)
    contexts = project is not None and bool(project.contexts)
    anchor = project is not None and bool(project.timeline_anchor)
    concepts = project is not None and bool(project.concepts)
    risks = project is not None and bool(project.risks)
    versions = project is not None and bool(project.script_versions)
    evaluations = project is not None and any(
        evaluated_context_winner([run for run in project.eval_runs if run.scope == scope])
        is not None
        for scope in ("full", "excerpt")
    )
    stages = (exists, brief, brief, brief and script, brief and script)
    reasons = (
        "Lege ein Projekt an oder öffne ein vorhandenes Projekt.",
        "Speichere zuerst dein Briefing.",
        "Speichere zuerst dein Briefing.",
        "Speichere zuerst ein Script, um das Material zu planen.",
        "Speichere zuerst ein Script. Die Paketprüfung zeigt danach fehlende Anforderungen.",
    )
    checks = (
        ("extract", exists, reasons[0]),
        ("brief_documents", brief, reasons[1]),
        ("risk_run", brief, reasons[1]),
        ("risk_decide", risks, "Prüfe zuerst die Risiken und wähle eine Zeile."),
        ("brainstorm", brief, reasons[1]),
        ("choose_concept", concepts, "Erzeuge Konzepte und wähle eines aus."),
        ("generate_script", brief, reasons[1]),
        ("save_script", brief, reasons[1]),
        ("restore_script", versions, "Es gibt noch keine gespeicherte Script-Version."),
        ("rewrite", brief and script, "Speichere zuerst ein Script mit Szenen."),
        ("plan_material", brief and script, reasons[3]),
        ("ingest", brief and requirements, "Erstelle zuerst den Materialplan."),
        (
            "settle",
            project is not None and project.manifest is not None,
            "Importiere zuerst Material.",
        ),
        ("build_context", brief, reasons[1]),
        ("save_context", contexts, "Erzeuge zuerst die Kontextvarianten."),
        ("run_variant", contexts, "Erzeuge zuerst den Kontext für den Testlauf."),
        ("choose_context", evaluations, "Teste und bewerte alle drei Varianten im selben Umfang."),
        ("metadata", brief and script, reasons[3]),
        ("attach_timeline", anchor, "Führe zuerst einen erfolgreichen Pipeline-Testlauf aus."),
        ("check_gate", exists, reasons[0]),
        (
            "export_package",
            exists and gate is not None and not gate.blocking,
            "Prüfe das Paket und kläre alle blockierenden Punkte vor dem Export.",
        ),
    )
    if not exists:
        instruction = reasons[0]
    elif not brief:
        instruction = "Beginne mit deiner Videoidee. Nur der Briefingtext ist erforderlich."
    elif not script:
        instruction = (
            "Briefing gespeichert. Prüfe die Vorgaben und entwickle dann Story und Script."
        )
    elif not requirements:
        instruction = "Script gespeichert. Plane jetzt die benötigten Aufnahmen und Dateien."
    else:
        instruction = "Prüfe fehlendes Material und offene Hinweise vor dem nächsten Testlauf."
    return ProductionGuidance(
        tuple(
            ActionAvailability(key, bool(ready), "" if ready else reason)
            for key, ready, reason in checks
        ),
        tuple(bool(stage) for stage in stages),
        reasons,
        instruction,
    )
