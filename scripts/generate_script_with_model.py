"""Write the concepts and the script of a brief with a real hosted model, then score them.

Example (key in the Windows user variable ``MEDIA_HOUSE_SECRET_GEMINI_API_KEY``):
    uv run --no-sync --extra documents python scripts/generate_script_with_model.py \
        --brief "<brief.pdf>" --client ALDI --year 2026 --provider gemini \
        --model gemini-3.8-flash --output scratch/aldi-gemini

The brief text IS SENT to the provider (``--allow-remote-ai`` is required). Nothing else is.
The script goes through the same steps as the app (Brainstorm, ChooseConcept, GenerateScript with
its revision pass); the result and the craft report are written to ``--output``.
"""

import argparse
import json
import os
import sys
from pathlib import Path

from media_house.core.domain import json_codec
from media_house.core.infrastructure.system_clock import SystemClock
from media_house.modules.content_intelligence.application.generation import ConfiguredTextGenerator
from media_house.modules.content_intelligence.domain.config import provider_llm_settings
from media_house.modules.content_intelligence.infrastructure.loopback_llm import LoopbackChatModel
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
from media_house.shared.errors import Err, ExternalSystemError, Ok


def value(result: object) -> object:
    if isinstance(result, Err):
        raise RuntimeError(result.error.user_message)
    if not isinstance(result, Ok):
        raise TypeError("Expected a Result")
    return result.value


class LoggedGenerator:
    """Passes every call through and keeps each prompt and raw answer in the output folder.

    Several models may be given: a model that is refused (free-tier quota) is skipped and the
    next one answers. The model of each call is written next to its answer."""

    def __init__(self, inners: list[ConfiguredTextGenerator], folder: Path) -> None:
        self._inners = inners
        self._current = 0
        self._folder = folder
        self._count = 0

    def identity(self) -> str:
        return self._inners[self._current].identity()

    def unavailable(self) -> str | None:
        return self._inners[self._current].unavailable()

    def generate(self, system: str, user: str, cancellation: CancellationToken) -> str:
        self._count += 1
        (self._folder / f"call-{self._count:02d}-prompt.txt").write_text(
            f"{system}\n\n=====\n\n{user}", encoding="utf-8"
        )
        while True:
            inner = self._inners[self._current]
            try:
                answer = inner.generate(system, user, cancellation)
            except ExternalSystemError as exc:
                limited = "rate limit" in exc.user_message.casefold()
                if not limited or self._current + 1 >= len(self._inners):
                    raise
                print(f"  call {self._count}: {inner.identity()} refused, switching model")
                self._current += 1
                continue
            (self._folder / f"call-{self._count:02d}-answer.txt").write_text(
                f"<!-- {inner.identity()} -->\n{answer}", encoding="utf-8"
            )
            return answer


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--brief", type=Path, required=True)
    parser.add_argument("--client", default="")
    parser.add_argument("--year", type=int, default=2026)
    parser.add_argument("--format", default="ranking")
    parser.add_argument("--provider", default="gemini")
    parser.add_argument(
        "--model", required=True, help="one model id, or several separated by commas (fallbacks)"
    )
    parser.add_argument("--concept", type=int, default=1)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--allow-remote-ai", action="store_true")
    args = parser.parse_args()
    if not args.allow_remote_ai:
        print("The brief text is sent to the provider: add --allow-remote-ai to confirm.")
        return 2
    out: Path = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)

    model = LoopbackChatModel(
        secret=lambda name: os.environ.get(f"MEDIA_HOUSE_SECRET_{name.upper()}")
    )
    generator = LoggedGenerator(
        [
            ConfiguredTextGenerator(
                model, provider_llm_settings(args.provider, name.strip(), max_attempts=2)
            )
            for name in args.model.split(",")
        ],
        out,
    )
    if (why := generator.unavailable()) is not None:
        print(f"Model not usable: {why}")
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
                "",
                args.brief.stem,
                args.client,
                args.format,
                args.year,
                remote_ai_allowed=True,
            )
        )
    )
    pid = created.project_id  # type: ignore[attr-defined]
    value(ExtractBrief(projects, style, clock, None).execute(pid, text))
    token = CancellationToken()
    project = value(Brainstorm(projects, style, clock, generator).execute(pid, cancellation=token))
    concepts = project.concepts  # type: ignore[attr-defined]
    (out / "concepts.json").write_text(
        json.dumps(json_codec.encode(concepts), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("concept generator:", project.generated[-1].generator)  # type: ignore[attr-defined]
    value(
        ChooseConcept(projects, recorder, clock).execute(pid, concepts[args.concept - 1].concept_id)
    )
    project = value(
        GenerateScript(projects, style, clock, generator).execute(pid, cancellation=token)
    )
    (out / "transcript-modell.md").write_text(project.script, encoding="utf-8")  # type: ignore[attr-defined]
    record = project.generated[-1]  # type: ignore[attr-defined]
    print("script generator:", record.generator)
    report = value(LintScript(projects, style).execute(pid))
    craft = report.craft  # type: ignore[attr-defined]
    print(f"craft {craft.score}/100 -> {craft.verdict}")
    for c in craft.criteria:
        print(f"  {c.key:<13}{c.score:>4}  {c.evidence}")
    audit = [a for a in projects.audit(pid) if a.action == "generate_script"]  # type: ignore[attr-defined]
    print("audit:", audit[-1].detail if audit else "-")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
