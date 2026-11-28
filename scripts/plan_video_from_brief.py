"""Plan a video from a brief: read it, pick a story profile, plan, write, check, and store it.

Example (keys as ``MEDIA_HOUSE_SECRET_<PROVIDER>_API_KEY`` in the environment):
    uv run --no-sync --extra documents python scripts/plan_video_from_brief.py \
        --brief "<brief.pdf or .md>" --title "Pyroteam Bestell-Video" --client Pyroteam-Store \
        --preset free_only --allow-remote-ai --report scratch/plan-pyroteam

What it does, with the app's own services:
  1. creates the project in the app's database (``--db``, default: the app's data folder; the
     database is copied to ``*.bak-<time>`` first) or reuses a project with the same title;
  2. reads the brief (deterministic reader plus a model that reads the article list, accepted only
     where the brief's own words prove it);
  3. proposes a story profile (type, voice, form) with reasons: it is NOT confirmed, the creator
     confirms it in the panel (``--profile type/voice/form`` confirms one here);
  4. concepts, story plan (blueprint), script, then the checks: craft score, fact grounding per
     product, comparisons, meme cues;
  5. stores everything on the project and writes the transcript, the plan and a measurement
     summary (``measurement.json``) to ``--report``.
The brief text IS SENT to the hosted providers the router picks (``--allow-remote-ai``).
"""

import argparse
import json
import os
import shutil
import sys
from collections import Counter
from dataclasses import replace
from datetime import UTC, datetime
from fractions import Fraction
from pathlib import Path
from typing import Any

from media_house.core.domain import json_codec
from media_house.core.infrastructure.system_clock import SystemClock
from media_house.modules.content_intelligence.application.contracts import TaskProfile
from media_house.modules.content_intelligence.application.generation import RouterTextGenerator
from media_house.modules.content_intelligence.application.router import (
    AiRouter,
    AiRouterConfig,
    TextGenerationOutcome,
)
from media_house.modules.content_intelligence.domain.config import LLM_PROVIDERS
from media_house.modules.content_intelligence.infrastructure.loopback_llm import LoopbackChatModel
from media_house.modules.content_intelligence.infrastructure.transformers_llm import (
    TransformersLanguageModel,
)
from media_house.modules.production_project.application.brief_step import ExtractBrief
from media_house.modules.production_project.application.profile_step import StoryProfiles
from media_house.modules.production_project.application.projects import ProjectCatalog
from media_house.modules.production_project.application.story_step import (
    Brainstorm,
    ChooseConcept,
    EditFacts,
    GenerateScript,
    LintScript,
)
from media_house.modules.production_project.domain.brief import Fact, Source
from media_house.modules.production_project.domain.facts import products
from media_house.modules.production_project.domain.numbers import fold, format_number
from media_house.modules.production_project.domain.project import ProjectSettings
from media_house.modules.production_project.domain.slots import slot_key
from media_house.modules.production_project.infrastructure.brief_reader import DocumentBriefReader
from media_house.modules.production_project.infrastructure.sqlite_store import SqliteProjectStore
from media_house.modules.style_memory.application.guide import GuideStyle
from media_house.modules.style_memory.application.library import SeedStyleMemory
from media_house.modules.style_memory.application.memory import RecordPreference
from media_house.modules.style_memory.infrastructure.sqlite_store import SqliteStyleStore
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import Err, Ok
from media_house.shared.filesystem.paths import AppPaths
from media_house.shared.types.ai import AiPreset


def value(result: Any) -> Any:
    if isinstance(result, Err):
        raise RuntimeError(result.error.user_message)
    if not isinstance(result, Ok):
        raise TypeError("Expected a Result")
    return result.value


class LoggedRouter(RouterTextGenerator):
    """The app's router bridge, keeping every prompt and raw answer in the report folder."""

    def __init__(self, router: AiRouter, folder: Path) -> None:
        super().__init__(router)
        self._folder = folder
        self._count = 0
        self.calls: list[dict[str, Any]] = []

    def generate_for_task(  # type: ignore[override]
        self,
        profile: TaskProfile,
        system: str,
        user: str,
        cancellation: CancellationToken,
        **kw: Any,
    ) -> TextGenerationOutcome:
        self._count += 1
        n = self._count
        (self._folder / f"call-{n:02d}-prompt.txt").write_text(
            f"{profile.value}\n{system}\n\n=====\n\n{user}", encoding="utf-8"
        )
        validator = kw.pop("validator", None)
        seen: list[str] = []

        def spy(text: str) -> str | None:
            (self._folder / f"call-{n:02d}-answer-{len(seen) + 1}.txt").write_text(
                text, encoding="utf-8"
            )
            problem: str | None = validator(text) if callable(validator) else None
            seen.append(problem or "ok")
            if problem:
                print(f"    answer {len(seen)} refused: {problem[:150]}")
            return problem

        outcome = super().generate_for_task(
            profile, system, user, cancellation, validator=spy, **kw
        )
        print(f"  call {n} [{profile.value}]: {outcome.provenance.model} ({len(seen)} answer(s))")
        self.calls.append(
            {
                "call": n,
                "profile": profile.value,
                "model": outcome.provenance.model,
                "answers": seen,
            }
        )
        return outcome


def _tokens(text: str) -> set[str]:
    return set(fold(text).split()) - {"er", "mm", "m"}


def _add(
    out: list[Fact],
    have: set[str],
    who: tuple[str, str],
    stem: str,
    label: str,
    val: str,
    unit: str,
    ref: str,
    quote: str,
    kind: str = "spec",
    *,
    approximate: bool = False,
    verified: bool = True,
) -> None:
    subject, name = who
    if f"{stem}_{subject}" not in have:
        out.append(
            Fact(
                f"{stem}_{subject}",
                f"{label} ({name})",
                val,
                unit,
                Source(ref, quote),
                verified,
                approximate=approximate,
                kind=kind,
                subject=subject,
            )
        )


def apply_shop_data(projects: ProjectCatalog, edit: EditFacts, pid: str, path: Path) -> list[str]:
    """Put the shop's own product data (``fetch_shop_data.py``) on the project's articles.

    Per article: the net price (the shop shows gross; a data file with ``price_basis: gross``
    keeps the consumer price as it is, with the UVP) as an UNVERIFIED fact with the page as its
    source, unless the brief already states one; ``brief_price`` entries of the data file stand for
    prices the brief states for a group of articles. Burn time, the product link, caliber, shots
    and effect go in as facts and Technik-Slots. A value the page does not state is not written.
    Returns what could not be placed, for the report.
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    day = data["fetched_at"][:10]
    shown = f"{day[8:10]}.{day[5:7]}.{day[:4]}"
    project = value(projects.get(pid))
    rows = products(project.facts)
    problems: list[str] = []
    new: list[Fact] = []
    slots: list[tuple[str, str]] = []
    have = {f.key for f in project.facts}
    for art in data["articles"]:
        want = _tokens(art["name"])
        best = max(rows, key=lambda r: len(want & _tokens(r.name)) / len(want | _tokens(r.name)))
        if len(want & _tokens(best.name)) / len(want | _tokens(best.name)) < 0.5:
            problems.append(f"{art['name']}: no article in the brief reading")
            continue
        sub, name = best.subject, best.name
        ref = art["url"]

        if art.get("brief_price"):
            _add(
                new,
                have,
                (sub, name),
                "price",
                "Preis netto",
                art["brief_price"],
                "€",
                art["brief_ref"],
                art["brief_quote"],
                "price",
                approximate=True,
            )
        elif data.get("price_basis") == "gross" and art["gross"] is not None:
            gross = format_number(Fraction(str(art["gross"])), 2)
            _add(
                new,
                have,
                (sub, name),
                "price",
                "Preis inkl. MwSt.",
                gross,
                "€",
                ref,
                f"Händlerseite {shown}: {gross} € inkl. MwSt.",
                "price",
                verified=False,
            )
            if art.get("uvp") is not None:
                _add(
                    new,
                    have,
                    (sub, name),
                    "uvp",
                    "UVP inkl. MwSt.",
                    format_number(Fraction(str(art["uvp"])), 2),
                    "€",
                    ref,
                    f"Händlerseite {shown}: UVP {art['uvp']} €",
                    "price",
                    verified=False,
                )
        elif art["net"] is not None:
            gross, net = (format_number(Fraction(str(art[k])), 2) for k in ("gross", "net"))
            _add(
                new,
                have,
                (sub, name),
                "price",
                "Preis netto",
                net,
                "€",
                ref,
                f"Shop {shown}: {gross} € brutto (= {net} € netto)",
                "price",
                verified=False,
            )
        _add(
            new,
            have,
            (sub, name),
            "shopurl",
            "Produktseite",
            ref,
            "",
            ref,
            "Produktseite im Shop",
            "url",
        )
        if art["qty"] > 1:
            _add(
                new,
                have,
                (sub, name),
                "quantity",
                "Menge",
                str(art["qty"]),
                "Packungen",
                "Briefing",
                "Warenkorb laut Briefing",
            )
        if art.get("burn_seconds"):
            _add(
                new,
                have,
                (sub, name),
                "duration",
                "Brenndauer",
                str(art["burn_seconds"]),
                "s",
                ref,
                f"Shop {shown}: {art['attributes'].get('Brenndauer', '')}",
                approximate=True,
            )
        if art.get("shots"):
            slots.append((slot_key("shots", sub), str(art["shots"])))
        if art.get("nem_g"):
            slots.append((slot_key("effektmasse", sub), str(art["nem_g"])))
        if art.get("height_m"):
            slots.append((slot_key("hoehe", sub), str(art["height_m"])))
        if art.get("category"):
            _add(
                new,
                have,
                (sub, name),
                "klasse",
                "Kategorie laut Shop",
                art["category"].replace("Kategorie ", ""),
                "",
                ref,
                f"Shop {shown}: {art['category']}",
                "description",
            )
        if art.get("caliber_mm"):
            slots.append((slot_key("kaliber", sub), str(art["caliber_mm"])))
        if art.get("effects_text"):
            slots.append((slot_key("effekt", sub), art["effects_text"]))
    value(
        projects.update(
            pid,
            lambda p: replace(p, facts=(*p.facts, *new)),
            audit=("shop_data", f"{len(new)} facts from {data['source']} {day}"),
        )
    )
    known = {s.key for s in value(projects.get(pid)).slots}
    for key, val in slots:
        if key in known:
            value(edit.fill_slot(pid, key, val))
        else:
            problems.append(f"slot {key} does not exist")
    return problems


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--brief", type=Path, required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--client", default="")
    parser.add_argument("--year", type=int, default=2026)
    parser.add_argument("--format", default="ranking")
    parser.add_argument("--ideas", default="")
    parser.add_argument("--db", type=Path, default=None, help="folder with the app's databases")
    parser.add_argument("--preset", default="free_only", choices=[p.value for p in AiPreset])
    parser.add_argument("--route", default="", help="force provider:model for the creative profile")
    parser.add_argument(
        "--profile", default="", help="confirm type/voice/form, e.g. order/story_funny/long"
    )
    parser.add_argument("--shop-data", type=Path, default=None, help="fetch_shop_data.py output")
    parser.add_argument("--concept", type=int, default=1)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--allow-remote-ai", action="store_true")
    args = parser.parse_args()
    if not args.allow_remote_ai:
        print("The brief text is sent to hosted providers: add --allow-remote-ai to confirm.")
        return 2
    report: Path = args.report.resolve()
    report.mkdir(parents=True, exist_ok=True)

    home = (args.db or AppPaths.for_user().data_dir).resolve()
    home.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    for name in ("production_project.db", "style_memory.db"):
        if (home / name).exists():
            shutil.copy2(home / name, home / f"{name}.bak-{stamp}")
    print(f"app database folder: {home} (copies saved as *.bak-{stamp})")

    secrets = {
        p.api_key_secret
        for p in LLM_PROVIDERS.values()
        if p.api_key_secret and os.environ.get(f"MEDIA_HOUSE_SECRET_{p.api_key_secret.upper()}")
    }
    print("keys present for:", ", ".join(sorted(s.replace("_api_key", "") for s in secrets)))
    overrides = {TaskProfile.CREATIVE_LONGFORM.value: args.route} if args.route else None
    router = AiRouter(
        TransformersLanguageModel(report / "models"),
        LoopbackChatModel(lambda name: os.environ.get(f"MEDIA_HOUSE_SECRET_{name.upper()}")),
        config=AiRouterConfig(
            preset=AiPreset(args.preset), fallback_to_local=False, task_overrides=overrides
        ),
        available_secrets=secrets,
    )
    generator = LoggedRouter(router, report)
    routes = " > ".join(
        f"{c.provider}:{c.model}" for c in router.routes_for(TaskProfile.CREATIVE_LONGFORM)
    )
    print("creative routes:", routes)

    clock = SystemClock()
    projects = ProjectCatalog(SqliteProjectStore(home / "production_project.db"), clock)
    style_store = SqliteStyleStore(home / "style_memory.db")
    SeedStyleMemory(style_store, clock).execute()
    style = GuideStyle(style_store)
    recorder = RecordPreference(style_store, clock)
    token = CancellationToken()

    existing = [s for s in projects.list() if s.title == args.title]
    if existing:
        pid = existing[0].project_id
        print(f"project reused: {pid}")
    else:
        pid = value(
            projects.create(
                ProjectSettings(
                    "", args.title, args.client, args.format, args.year, remote_ai_allowed=True
                )
            )
        ).project_id
        print(f"project created: {pid}")

    text = value(DocumentBriefReader().read(args.brief.resolve()))
    extracted = value(
        ExtractBrief(projects, style, clock, generator).execute(
            pid, text, ideas=args.ideas, use_model=True, cancellation=token
        )
    )
    project = extracted.project
    rows = products(project.facts)
    note = extracted.model_note.strip()
    print(f"brief read: {len(project.facts)} facts, {len(rows)} articles; {note}")

    if args.shop_data:
        left = apply_shop_data(projects, EditFacts(projects, clock), pid, args.shop_data)
        project = value(projects.get(pid))
        print(f"shop data applied: {len(project.facts)} facts; not placed: {left or 'nothing'}")

    profiles = StoryProfiles(projects)
    if args.profile:
        t, v, f = args.profile.split("/")
        proposal = value(profiles.set(pid, t, v, f))
    else:
        proposal = value(profiles.suggest(pid))
    p = proposal.profile
    state = "confirmed" if proposal.confirmed else "PROPOSED"
    print(f"profile: {p.type}/{p.voice}/{p.form} ({state})")
    for reason in proposal.reasons:
        print("   -", reason)

    project = value(Brainstorm(projects, style, clock, generator).execute(pid, cancellation=token))
    concepts = project.concepts
    (report / "concepts.json").write_text(
        json.dumps(json_codec.encode(concepts), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("concepts by:", project.generated[-1].generator)
    value(
        ChooseConcept(projects, recorder, clock).execute(pid, concepts[args.concept - 1].concept_id)
    )
    project = value(
        GenerateScript(projects, style, clock, generator).execute(pid, cancellation=token)
    )
    (report / "transcript.md").write_text(project.script, encoding="utf-8")
    if project.blueprint:
        (report / "story-plan.json").write_text(
            json.dumps(json.loads(project.blueprint), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    lint = value(LintScript(projects, style).execute(pid))
    craft = lint.craft
    audit = [a for a in projects.audit(pid) if a.action == "generate_script"]
    findings = Counter((f.rule_id, f.severity.value) for f in lint.findings)
    grounding = [f for f in lint.findings if f.rule_id.startswith("grounding.")]
    measurement = {
        "project_id": pid,
        "title": args.title,
        "profile": {
            "type": p.type,
            "voice": p.voice,
            "form": p.form,
            "confirmed": proposal.confirmed,
        },
        "profile_reasons": list(proposal.reasons),
        "facts": len(project.facts),
        "articles": len(rows),
        "script_by": project.generated[-1].generator,
        "script_audit": audit[-1].detail if audit else "",
        "craft": {
            "score": craft.score if craft else None,
            "verdict": craft.verdict if craft else None,
            "criteria": {c.key: c.score for c in craft.criteria} if craft else {},
            "measures": json_codec.encode(craft.measures) if craft else {},
        },
        "findings": {f"{rule} [{sev}]": n for (rule, sev), n in sorted(findings.items())},
        "grounding_blockers": sum(1 for f in grounding if f.severity.value == "blocker"),
        "grounding_warnings": sum(1 for f in grounding if f.severity.value != "blocker"),
        "scenes": len(project.script.split("\n## S")) - 1,
        "ai_calls": generator.calls,
    }
    (report / "measurement.json").write_text(
        json.dumps(measurement, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (report / "findings.txt").write_text(
        "\n".join(
            f"[{f.severity.value}] {f.rule_id} {f.where}: {f.message}" for f in lint.findings
        ),
        encoding="utf-8",
    )
    print(
        json.dumps(
            {k: v for k, v in measurement.items() if k != "ai_calls"}, ensure_ascii=False, indent=2
        )
    )
    if craft:
        for c in craft.criteria:
            print(f"  {c.key:<13}{c.score:>4}  {c.evidence}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
