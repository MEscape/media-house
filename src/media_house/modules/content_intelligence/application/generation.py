"""Short text generation for other modules.

Content Intelligence already owns the language-model engine and its model folders; this exposes that
one engine through the public contract so no other module loads a second copy or picks another
model. It computes nothing on its own, never downloads, and a missing model is ``unavailable`` and
says what to fetch. Decoding is greedy, so the same prompt gives the same reply.
"""

from collections.abc import Collection, Sequence

from media_house.modules.content_intelligence.application.ports import (
    ImageFramePart,
    LanguageModel,
)
from media_house.modules.content_intelligence.application.router import (
    AiRouter,
    TextGenerationOutcome,
    TextValidationFn,
)
from media_house.modules.content_intelligence.domain.config import LlmSettings
from media_house.modules.content_intelligence.domain.ledger import AiRouterStatus
from media_house.modules.content_intelligence.domain.routing import RemotePolicy, TaskProfile
from media_house.shared.concurrency import CancellationToken

#: Same default as ``scripts/fetch_models.py``: Apache-2.0, ~3 GB.
DEFAULT_GENERATION_MODEL = "Qwen/Qwen2.5-1.5B-Instruct"


class ConfiguredTextGenerator:
    """Structurally implements the ``TextGenerator`` contract."""

    def __init__(self, model: LanguageModel, settings: LlmSettings | None = None) -> None:
        self._model = model
        self._settings = settings or LlmSettings(model=DEFAULT_GENERATION_MODEL)

    def identity(self) -> str:
        found = self._model.identity(self._settings)
        return f"{found.name}/{found.version}/{found.model}"

    def unavailable(self) -> str | None:
        return self._model.unavailable(self._settings)

    def generate(self, system: str, user: str, cancellation: CancellationToken) -> str:
        return self._model.complete(system, user, self._settings, cancellation).text


class RouterTextGenerator:
    """Bridges :class:`AiRouter` to TextGenerator, TaskTextGenerator, and AiStatusProvider."""

    def __init__(
        self,
        router: AiRouter,
        *,
        default_profile: TaskProfile = TaskProfile.FAST_STRUCTURED,
    ) -> None:
        self._router = router
        self._default_profile = default_profile

    def identity(self, profile: TaskProfile | None = None) -> str:
        return self._router.identity(profile or self._default_profile)

    def unavailable(self, profile: TaskProfile | None = None) -> str | None:
        return self._router.unavailable(profile or self._default_profile)

    def generate(self, system: str, user: str, cancellation: CancellationToken) -> str:
        return self._router.generate_for_task(
            self._default_profile, system, user, cancellation
        ).text

    def is_enabled(self, profile: TaskProfile = TaskProfile.FAST_STRUCTURED) -> bool:
        return self._router.is_enabled(profile)

    def generate_for_task(
        self,
        profile: TaskProfile,
        system: str,
        user: str,
        cancellation: CancellationToken,
        *,
        validator: TextValidationFn | None = None,
        cache_key: str | None = None,
        source_asset_id: str | None = None,
        prompt_version: str = "1",
        schema_version: str = "1",
        images: Sequence[ImageFramePart] = (),
        media_consent: bool = False,
        remote_policy: RemotePolicy = RemotePolicy.ALLOWED,
        avoid_families: Collection[str] = (),
    ) -> TextGenerationOutcome:
        return self._router.generate_for_task(
            profile,
            system,
            user,
            cancellation,
            validator=validator,
            cache_key=cache_key,
            source_asset_id=source_asset_id,
            prompt_version=prompt_version,
            schema_version=schema_version,
            images=images,
            media_consent=media_consent,
            remote_policy=remote_policy,
            avoid_families=avoid_families,
        )

    def status(self) -> AiRouterStatus:
        return self._router.status()
