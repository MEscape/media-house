"""Composition-root AI bridges wiring optional advisors, VLM gateway, and GPU pressure."""

import json
from collections.abc import Sequence
from pathlib import Path

from media_house.core.modules import Container, DependencyError
from media_house.modules.caption_engine.application.contracts import CaptionAdvisorSlot
from media_house.modules.content_intelligence.application.contracts import (
    GpuPressureBridge,
    ImageFramePart,
    TaskProfile,
    TaskTextGenerator,
    json_object_validator,
)
from media_house.modules.media_pipeline.application.contracts import GpuPressureTracker
from media_house.modules.opportunity_engine.application.contracts import OpportunityAdvisorSlot
from media_house.modules.revision_engine.application.contracts import RevisionAdvisorSlot
from media_house.modules.screen_recording_intelligence.application.contracts import (
    ScreenSemanticSlot,
)
from media_house.modules.thumbnail_design.application.contracts import ThumbnailAdvisorSlot
from media_house.modules.video_intelligence.application.contracts import (
    RemoteVisionRegistry,
    VisionImageInput,
    VisionLanguageAnalyzer,
    VisionReply,
)
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import ExternalSystemError, MediaHouseError
from media_house.shared.logging import get_logger

_log = get_logger(__name__)


def _try_resolve[T](container: Container, key: type[T]) -> T | None:
    try:
        return container.resolve(key)
    except DependencyError:
        return None


class _RouterVisionBackend:
    """Routes VLM keyframe analysis through Content Intelligence's budgeted AI router."""

    def __init__(self, container: Container) -> None:
        self._container = container

    def _generator(self) -> TaskTextGenerator | None:
        return _try_resolve(self._container, TaskTextGenerator)

    def identity(self) -> str:
        gen = self._generator()
        return (
            "vision-router/unavailable"
            if gen is None
            else gen.identity(TaskProfile.VISION_MULTIMODAL)
        )

    def unavailable(self) -> str | None:
        gen = self._generator()
        if gen is None:
            return "task text generator is not registered"
        if not gen.is_enabled(TaskProfile.VISION_MULTIMODAL):
            return "vision multimodal tier disabled by policy"
        return gen.unavailable(TaskProfile.VISION_MULTIMODAL)

    def describe(
        self,
        prompt: str,
        images: Sequence[VisionImageInput],
        cancellation: CancellationToken,
        *,
        source_asset_id: str | None = None,
    ) -> VisionReply:
        gen = self._generator()
        if gen is None or not gen.is_enabled(TaskProfile.VISION_MULTIMODAL):
            raise ExternalSystemError(
                "Remote vision backend disabled",
                user_message="Remote multimodal vision tier is disabled by policy.",
            )
        parts = tuple(
            ImageFramePart(mime_type=img.mime_type, data_base64=img.data_base64) for img in images
        )
        try:
            outcome = gen.generate_for_task(
                TaskProfile.VISION_MULTIMODAL,
                "Describe concisely what is visible in these video frames.",
                prompt,
                cancellation,
                images=parts,
                source_asset_id=source_asset_id,
                prompt_version="1",
                schema_version="1",
            )
        except MediaHouseError as exc:
            raise ExternalSystemError(str(exc), user_message=exc.user_message) from exc
        return VisionReply(
            text=outcome.text,
            provider=outcome.provenance.provider,
            model=outcome.provenance.model,
            tier=outcome.provenance.route_tier.value,
            cost_usd=outcome.provenance.cost_usd,
        )


def _run_short_list_advice(
    container: Container,
    *,
    profile: TaskProfile,
    system: str,
    payload: dict[str, object],
    key: str,
) -> tuple[str, ...]:
    gen = _try_resolve(container, TaskTextGenerator)
    if gen is None or not gen.is_enabled(profile) or gen.unavailable(profile) is not None:
        return ()
    try:
        outcome = gen.generate_for_task(
            profile,
            system,
            json.dumps(payload, sort_keys=True),
            CancellationToken(),
            validator=json_object_validator(required_keys=(key,)),
            prompt_version="1",
            schema_version="1",
        )
        parsed = json.loads(outcome.text)
    except (MediaHouseError, ValueError, TypeError) as exc:
        _log.debug("Optional AI advisory skipped", key=key, error=str(exc))
        return ()
    raw = parsed.get(key) if isinstance(parsed, dict) else None
    if not isinstance(raw, list):
        return ()
    return tuple(f"AI advice: {str(item).strip()}" for item in raw[:4] if str(item).strip())


class _OpportunityAdvisorBridge:
    def __init__(self, container: Container) -> None:
        self._container = container

    def advise(self, script_text: str, chosen_labels: tuple[str, ...]) -> tuple[str, ...]:
        return _run_short_list_advice(
            self._container,
            profile=TaskProfile.FAST_STRUCTURED,
            system=(
                "Provide up to 3 concise graphic/B-roll opportunity tips for the script. "
                'Return JSON only: {"notes": ["..."]}.'
            ),
            payload={"script_excerpt": script_text[:1500], "chosen": list(chosen_labels)},
            key="notes",
        )


class _CaptionStylingBridge:
    def __init__(self, container: Container) -> None:
        self._container = container

    def advise_styling(self, texts: tuple[str, ...]) -> tuple[str, ...]:
        return _run_short_list_advice(
            self._container,
            profile=TaskProfile.FAST_STRUCTURED,
            system=(
                "Identify key emphasis words or concise phrasing tweaks for captions. "
                'Return JSON only: {"tips": ["..."]}.'
            ),
            payload={"captions": list(texts)},
            key="tips",
        )


class _ThumbnailCopyBridge:
    def __init__(self, container: Container) -> None:
        self._container = container

    def critique_brief(
        self, headlines: tuple[str, ...], product_names: tuple[str, ...]
    ) -> tuple[str, ...]:
        return _run_short_list_advice(
            self._container,
            profile=TaskProfile.FAST_STRUCTURED,
            system=(
                "Give up to 3 concise YouTube thumbnail CTR & headline punchiness critiques. "
                'Return JSON only: {"tips": ["..."]}.'
            ),
            payload={"headlines": list(headlines), "products": list(product_names)},
            key="tips",
        )


class _RevisionAdviceBridge:
    def __init__(self, container: Container) -> None:
        self._container = container

    def suggest_fixes(self, feedback: tuple[str, ...], issues: tuple[str, ...]) -> tuple[str, ...]:
        return _run_short_list_advice(
            self._container,
            profile=TaskProfile.REASONING_EDITORIAL,
            system=(
                "Propose concise actionable revision steps resolving ambiguous feedback/QC issues. "
                'Return JSON only: {"proposals": ["..."]}.'
            ),
            payload={"feedback": list(feedback), "issues": list(issues)},
            key="proposals",
        )


class _ScreenSemanticBridge:
    def __init__(self, container: Container) -> None:
        self._container = container

    def describe_ui_frames(self, prompt: str, frame_paths: tuple[Path, ...]) -> str | None:
        analyzer = _try_resolve(self._container, VisionLanguageAnalyzer)
        if analyzer is None or not frame_paths:
            return None
        images: list[VisionImageInput] = []
        import base64

        for path in frame_paths[:3]:
            if path.is_file():
                encoded = base64.b64encode(path.read_bytes()).decode("ascii")
                images.append(VisionImageInput("image/jpeg", encoded))
        if not images:
            return None
        try:
            reply = analyzer.analyze_frames(prompt, tuple(images), CancellationToken())
        except MediaHouseError:
            return None
        return reply.text.strip() or None


class AiBridgeModule:
    """Composition-root module wiring cross-module AI bridges after all modules register."""

    name: str = "ai_bridges"

    def register(self, container: Container) -> None:
        pressure_bridge = _try_resolve(container, GpuPressureBridge)
        tracker = _try_resolve(container, GpuPressureTracker)
        if pressure_bridge is not None and tracker is not None:
            pressure_bridge.set_pressure_provider(tracker.snapshot)

        vision_registry = _try_resolve(container, RemoteVisionRegistry)
        if vision_registry is not None:
            vision_registry.attach(_RouterVisionBackend(container))

        if (opp := _try_resolve(container, OpportunityAdvisorSlot)) is not None:
            opp.advisor = _OpportunityAdvisorBridge(container)
        if (cap := _try_resolve(container, CaptionAdvisorSlot)) is not None:
            cap.advisor = _CaptionStylingBridge(container)
        if (thumb := _try_resolve(container, ThumbnailAdvisorSlot)) is not None:
            thumb.advisor = _ThumbnailCopyBridge(container)
        if (rev := _try_resolve(container, RevisionAdvisorSlot)) is not None:
            rev.advisor = _RevisionAdviceBridge(container)
        if (scr := _try_resolve(container, ScreenSemanticSlot)) is not None:
            scr.advisor = _ScreenSemanticBridge(container)
