"""Write the concepts and the script of a brief through the app's own AI router, then score them.

Example (keys as ``MEDIA_HOUSE_SECRET_<PROVIDER>_API_KEY`` in the environment):
    uv run --no-sync --extra documents python scripts/generate_script_with_model.py \
        --brief "<brief.pdf>" --client ALDI --year 2026 --preset free_only \
        --output scratch/aldi-router --allow-remote-ai

The brief text IS SENT to the providers the router picks (``--allow-remote-ai`` is required).
Routing, failover, circuit breakers and the spend ledger are the app's (``AiRouter``,
creative-longform profile); the steps are the app's (Brainstorm, ChooseConcept, GenerateScript
with its revision pass). Every prompt and raw answer goes to ``--output``; the craft report is
printed. ``--route provider:model`` forces one route for the creative profile.
"""

import argparse
import io
import json
import os
import sys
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
from media_house.modules.production_project.application.projects import ProjectCatalog
from media_house.modules.production_project.application.story_step import (
    Brainstorm,
    ChooseConcept,
    GenerateScript,
    LintScript,
)
from media_house.modules.production_project.domain.project import ProjectSettings
from media_house.modules.production_project.infrastructure.brief_reader import DocumentBriefReader
from media_house.modules.production_project.infrastructure.sqlite_store import SqliteProjectStore
from media_house.modules.style_memory.application.guide import GuideStyle
from media_house.modules.style_memory.application.library import SeedStyleMemory
from media_house.modules.style_memory.application.memory import RecordPreference
from media_house.modules.style_memory.infrastructure.sqlite_store import SqliteStyleStore
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import Err, Ok
from media_house.shared.types.ai import AiPreset


def value(result: Any) -> Any:
    if isinstance(result, Err):
        raise RuntimeError(result.error.user_message)
    if not isinstance(result, Ok):
        raise TypeError("Expected a Result")
    return result.value


class LoggedRouter(RouterTextGenerator):
    """The app's router bridge, keeping every prompt and raw answer in the output folder."""

    def __init__(self, router: AiRouter, folder: Path) -> None:
        super().__init__(router)
        self._folder = folder
        self._count = 0

    def generate_for_task(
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
                print(f"    answer {len(seen)} refused: {problem[:140]}")
            return problem

        outcome = super().generate_for_task(
            profile, system, user, cancellation, validator=spy, **kw
        )
        prov = outcome.provenance
        print(
            f"  call {n} [{profile.value}]: {prov.model} ({len(seen)} answer(s))"
            f" served={prov.served_model or '-'}@{prov.served_provider or '-'}"
            f" usd={prov.cost_usd:.5f} ({prov.cost_source})"
        )
        return outcome


def main() -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--brief", type=Path, required=True)
    parser.add_argument("--client", default="")
    parser.add_argument("--year", type=int, default=2026)
    parser.add_argument("--format", default="ranking")
    parser.add_argument("--preset", default="free_only", choices=[p.value for p in AiPreset])
    parser.add_argument("--route", default="", help="force provider:model for the creative profile")
    parser.add_argument("--concept", type=int, default=1)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--allow-remote-ai", action="store_true")
    args = parser.parse_args()
    if not args.allow_remote_ai:
        print("The brief text is sent to hosted providers: add --allow-remote-ai to confirm.")
        return 2
    out: Path = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)

    secrets = {
        p.api_key_secret
        for p in LLM_PROVIDERS.values()
        if p.api_key_secret and os.environ.get(f"MEDIA_HOUSE_SECRET_{p.api_key_secret.upper()}")
    }
    print("keys present for:", ", ".join(sorted(s.replace("_api_key", "") for s in secrets)))
    overrides = {TaskProfile.CREATIVE_LONGFORM.value: args.route} if args.route else None
    router = AiRouter(
        TransformersLanguageModel(out / "models"),
        LoopbackChatModel(lambda name: os.environ.get(f"MEDIA_HOUSE_SECRET_{name.upper()}")),
        config=AiRouterConfig(
            preset=AiPreset(args.preset), fallback_to_local=False, task_overrides=overrides
        ),
        available_secrets=secrets,
    )
    generator = LoggedRouter(router, out)
    profile = TaskProfile.CREATIVE_LONGFORM
    routes = " > ".join(f"{c.provider}:{c.model}" for c in router.routes_for(profile))
    print("creative routes:", routes)
    if (why := generator.unavailable(profile)) is not None:
        print(f"No usable route: {why}")
        return 1

    clock = SystemClock()
    projects = ProjectCatalog(SqliteProjectStore(out / "production_project.db"), clock)
    style_store = SqliteStyleStore(out / "style_memory.db")
    SeedStyleMemory(style_store, clock).execute()
    style = GuideStyle(style_store)
    recorder = RecordPreference(style_store, clock)
    text = value(DocumentBriefReader().read(args.brief.resolve()))
    created = value(
        projects.create(
            ProjectSettings(
                "", args.brief.stem, args.client, args.format, args.year, remote_ai_allowed=True
            )
        )
    )
    pid = created.project_id
    value(ExtractBrief(projects, style, clock, None).execute(pid, text))
    token = CancellationToken()
    project = value(Brainstorm(projects, style, clock, generator).execute(pid, cancellation=token))
    concepts = project.concepts
    (out / "concepts.json").write_text(
        json.dumps(json_codec.encode(concepts), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("concepts by:", project.generated[-1].generator)
    value(
        ChooseConcept(projects, recorder, clock).execute(pid, concepts[args.concept - 1].concept_id)
    )
    project = value(
        GenerateScript(projects, style, clock, generator).execute(pid, cancellation=token)
    )
    (out / "transcript-modell.md").write_text(project.script, encoding="utf-8")
    print("script by:", project.generated[-1].generator)
    craft = value(LintScript(projects, style).execute(pid)).craft
    print(f"craft {craft.score}/100 -> {craft.verdict}")
    for c in craft.criteria:
        print(f"  {c.key:<13}{c.score:>4}  {c.evidence}")
    audit = [a for a in projects.audit(pid) if a.action == "generate_script"]
    print("audit:", audit[-1].detail if audit else "-")
    status = router.status()
    print(f"router: {status.total_calls} calls, daily spend ${status.daily_spend_usd:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
