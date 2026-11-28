"""Live check of the fact gate (R4) on a copy of the BM-3 Sonnet-written ALDI project."""

import os
import sys
from pathlib import Path

from media_house.core.infrastructure.system_clock import SystemClock
from media_house.modules.content_intelligence.application.generation import RouterTextGenerator
from media_house.modules.content_intelligence.application.router import AiRouter, AiRouterConfig
from media_house.modules.content_intelligence.domain.config import LLM_PROVIDERS
from media_house.modules.content_intelligence.infrastructure.loopback_llm import LoopbackChatModel
from media_house.modules.content_intelligence.infrastructure.transformers_llm import (
    TransformersLanguageModel,
)
from media_house.modules.production_project.application.fact_step import CheckScriptFacts
from media_house.modules.production_project.application.projects import ProjectCatalog
from media_house.modules.production_project.infrastructure.sqlite_store import SqliteProjectStore
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import Ok
from media_house.shared.types.ai import AiPreset

sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
here = Path(__file__).parent
secrets = {
    p.api_key_secret
    for p in LLM_PROVIDERS.values()
    if p.api_key_secret and os.environ.get(f"MEDIA_HOUSE_SECRET_{p.api_key_secret.upper()}")
}
router = AiRouter(
    TransformersLanguageModel(here / "models"),
    LoopbackChatModel(lambda n: os.environ.get(f"MEDIA_HOUSE_SECRET_{n.upper()}")),
    config=AiRouterConfig(preset=AiPreset.BALANCED, fallback_to_local=False),
    available_secrets=secrets,
)
clock = SystemClock()
projects = ProjectCatalog(SqliteProjectStore(here / "production_project.db"), clock)
pid = projects.list()[0].project_id
gate = CheckScriptFacts(projects, RouterTextGenerator(router), clock)
for attempt in (1, 2):
    res = gate.execute(pid, CancellationToken())
    assert isinstance(res, Ok), res
    project, report = res.value
    print(f"run {attempt}: {report}")
    print(f"  router: {router.status().total_calls} calls, ${router.status().daily_spend_usd:.4f}")
checkers = {}
for c in project.fact_checks:
    checkers[c.checker] = checkers.get(c.checker, 0) + 1
print("checkers:", checkers)
print("writer:", project.generated[-1].generator)
for c in project.fact_checks:
    if not c.supported:
        print(f"  FLAG {c.scene_id}: {c.sentence[:110]} -- {c.why}")
