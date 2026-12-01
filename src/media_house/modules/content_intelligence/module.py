"""Module registration: how Content Intelligence plugs into the application.

It owns no storage: analyses and cached model replies are JSON documents derived from their source
asset in the Media Library. The transcript, acoustic cues and visual observations come from the
public contracts of Audio and Video Intelligence (never probed or recomputed here). No UI yet;
pipelines and the GUI call the ``ContentAnalyzer`` contract from a job.

Both model engines are lazy singletons. Models are looked up in the application's cache directory
(``content_intelligence/models``, filled by ``scripts/fetch_models.py``) and the Hugging
Face cache; a run never downloads. The language model runs in this process unless a command names
an HTTP endpoint, which must be on this machine unless the command says otherwise. A hosted
provider's API key is read from the application's secrets (``MEDIA_HOUSE_SECRET_<NAME>``) when a
request names it. ``generation`` replaces the model behind ``TextGenerator`` (e.g. a hosted
provider for the story wording); default: the local model.
"""

from media_house.core.application.ports import Clock
from media_house.core.modules import Container
from media_house.modules.audio_intelligence.application.contracts import AudioAnalyzer, AudioEngine
from media_house.modules.content_intelligence.application.analyze_content import AnalyzeContent
from media_house.modules.content_intelligence.application.contracts import (
    AiStatusProvider,
    ContentAnalyzer,
    ContentCatalog,
    DecisionService,
    GpuPressureBridge,
    PaidSpend,
    TaskTextGenerator,
    TextEncoder,
    TextGenerator,
)
from media_house.modules.content_intelligence.application.encoding import SemanticTextEncoder
from media_house.modules.content_intelligence.application.generation import (
    DEFAULT_GENERATION_MODEL,
    ConfiguredTextGenerator,
    RouterTextGenerator,
)
from media_house.modules.content_intelligence.application.ports import (
    DeviceCapabilitiesProvider,
    LanguageModel,
    LoopbackDiscovery,
    SemanticEngine,
)
from media_house.modules.content_intelligence.application.results import (
    ContentResults,
    MediaLibraryAiCache,
)
from media_house.modules.content_intelligence.application.router import AiRouter, AiRouterConfig
from media_house.modules.content_intelligence.domain.config import LlmSettings, build_llm_chain
from media_house.modules.content_intelligence.infrastructure.loopback_llm import (
    LoopbackChatModel,
    LoopbackServerDiscovery,
)
from media_house.modules.content_intelligence.infrastructure.openrouter_decisions import (
    OpenRouterDecisionService,
)
from media_house.modules.content_intelligence.infrastructure.routed_llm import RoutedLanguageModel
from media_house.modules.content_intelligence.infrastructure.spend_store import (
    SqliteSpendRepository,
)
from media_house.modules.content_intelligence.infrastructure.transformers_embedder import (
    TransformersSemanticEngine,
)
from media_house.modules.content_intelligence.infrastructure.transformers_llm import (
    SystemDeviceProfiler,
    TransformersLanguageModel,
)
from media_house.modules.media_library.application.contracts import MediaLibrary
from media_house.modules.video_intelligence.application.contracts import VideoAnalyzer
from media_house.shared.configuration import AppSettings
from media_house.shared.filesystem import AppPaths
from media_house.shared.types.ai import AiPolicyMode


class ContentIntelligenceModule:
    name: str = "content_intelligence"

    def __init__(self, generation: LlmSettings | None = None) -> None:
        self._generation = generation

    def register(self, container: Container) -> None:
        container.register_factory(
            SemanticEngine,
            lambda c: TransformersSemanticEngine(
                c.resolve(AppPaths).install("content_intelligence", "models")
            ),
        )
        container.register_factory(
            TransformersLanguageModel,
            lambda c: TransformersLanguageModel(
                c.resolve(AppPaths).install("content_intelligence", "models")
            ),
        )
        container.register_factory(
            LoopbackChatModel,
            lambda c: LoopbackChatModel(lambda name: _secret(c.resolve(AppSettings), name)),
        )
        container.register_factory(
            LanguageModel,
            lambda c: RoutedLanguageModel(
                c.resolve(TransformersLanguageModel),
                c.resolve(LoopbackChatModel),
            ),
        )
        container.register_factory(
            SystemDeviceProfiler,
            lambda c: SystemDeviceProfiler(
                c.resolve(AppPaths).install("content_intelligence", "models")
            ),
        )
        container.register_factory(
            DeviceCapabilitiesProvider, lambda c: c.resolve(SystemDeviceProfiler)
        )
        container.register_factory(GpuPressureBridge, lambda c: c.resolve(SystemDeviceProfiler))
        container.register_factory(LoopbackDiscovery, lambda _c: LoopbackServerDiscovery())
        container.register_factory(
            SqliteSpendRepository,
            lambda c: SqliteSpendRepository(
                c.resolve(AppPaths).install("content_intelligence", "state") / "spend_ledger.db"
            ),
        )
        container.register_factory(
            AiRouter,
            lambda c: _build_router(c),
        )
        container.register_factory(
            AnalyzeContent,
            lambda c: AnalyzeContent(
                c.resolve(MediaLibrary),
                c.resolve(AppPaths),
                c.resolve(Clock),
                c.resolve(AudioEngine),
                c.resolve(AudioAnalyzer),
                c.resolve(VideoAnalyzer),
                c.resolve(SemanticEngine),
                c.resolve(LanguageModel),
                default_llm=self._resolved_llm(c),
                router=None if self._generation is not None else c.resolve(AiRouter),
            ),
        )
        container.register_factory(ContentAnalyzer, lambda c: c.resolve(AnalyzeContent))
        container.register_factory(
            ContentResults, lambda c: ContentResults(c.resolve(MediaLibrary))
        )
        container.register_factory(ContentCatalog, lambda c: c.resolve(ContentResults))
        container.register_factory(
            TextEncoder, lambda c: SemanticTextEncoder(c.resolve(SemanticEngine))
        )
        container.register_factory(
            RouterTextGenerator, lambda c: RouterTextGenerator(c.resolve(AiRouter))
        )
        container.register_factory(TaskTextGenerator, lambda c: c.resolve(RouterTextGenerator))
        container.register_factory(AiStatusProvider, lambda c: c.resolve(RouterTextGenerator))
        container.register_factory(PaidSpend, lambda c: c.resolve(AiRouter))
        container.register_factory(
            DecisionService,
            lambda c: _build_decision_service(c),
        )
        container.register_factory(
            TextGenerator,
            lambda c: (
                ConfiguredTextGenerator(c.resolve(LanguageModel), self._generation)
                if self._generation is not None
                else c.resolve(RouterTextGenerator)
            ),
        )

    def _resolved_llm(self, c: Container) -> LlmSettings | None:
        if self._generation is not None:
            return self._generation
        return _llm_from_settings(c.resolve(AppSettings))


def _available_secret_names(settings: AppSettings) -> set[str]:
    return {name for name, secret in settings.secrets.items() if secret.get_secret_value().strip()}


def _build_router(c: Container) -> AiRouter:
    settings = c.resolve(AppSettings)
    ai = settings.ai
    spend_repo = c.resolve(SqliteSpendRepository)
    cache = MediaLibraryAiCache(c.resolve(MediaLibrary), c.resolve(AppPaths), secondary=spend_repo)
    return AiRouter(
        c.resolve(TransformersLanguageModel),
        c.resolve(LoopbackChatModel),
        config=AiRouterConfig(
            preset=ai.preset,
            policy_mode=ai.policy_mode,
            preferred_provider=ai.llm_provider,
            preferred_model=ai.llm_model,
            custom_endpoint=ai.llm_endpoint,
            fallback_to_local=ai.llm_fallback_to_local,
            prefer_local_server=ai.prefer_local_server,
            auto_select_local_model=ai.auto_select_local_model,
            local_server_urls=ai.local_server_urls,
            task_overrides=ai.task_overrides,
            daily_budget_usd=ai.daily_budget_usd,
            per_run_budget_usd=ai.per_run_budget_usd,
            soft_warn_ratio=ai.soft_warn_ratio,
            allow_remote_media_upload=ai.allow_remote_media_upload,
        ),
        available_secrets=_available_secret_names(settings),
        device_profiler=c.resolve(DeviceCapabilitiesProvider),
        loopback_discovery=c.resolve(LoopbackDiscovery),
        spend_repo=spend_repo,
        cache=cache,
    )


def _build_decision_service(c: Container) -> OpenRouterDecisionService:
    settings = c.resolve(AppSettings)
    ai = settings.ai
    spend_repo = c.resolve(SqliteSpendRepository)
    cache = MediaLibraryAiCache(c.resolve(MediaLibrary), c.resolve(AppPaths), secondary=spend_repo)
    return OpenRouterDecisionService(
        secret=lambda name: _secret(settings, name),
        policy_mode=ai.policy_mode,
        preset=ai.preset,
        cache=cache,
        spend=c.resolve(PaidSpend),
    )


def _llm_from_settings(settings: AppSettings) -> LlmSettings | None:
    if settings.ai.policy_mode == AiPolicyMode.DETERMINISTIC:
        return None
    available = _available_secret_names(settings)
    local_fallback = DEFAULT_GENERATION_MODEL if settings.ai.llm_fallback_to_local else None
    preferred_provider = (
        "local" if settings.ai.policy_mode == AiPolicyMode.OFFLINE else settings.ai.llm_provider
    )
    return build_llm_chain(
        available,
        preferred_provider=preferred_provider,
        preferred_model=settings.ai.llm_model,
        custom_endpoint=settings.ai.llm_endpoint,
        local_fallback_model=local_fallback,
    )


def _secret(settings: AppSettings, name: str) -> str | None:
    found = settings.secrets.get(name)
    return None if found is None else found.get_secret_value()
