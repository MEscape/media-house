"""Module registration: how the Caption Engine plugs into the application.

No storage of its own: plans are ``caption_plan`` documents of the edit's anchor in the Media
Library; rendered caption groups are motion graphics' derived assets.
"""

from dataclasses import replace

from media_house.core.application.ports import Clock
from media_house.core.modules import Container
from media_house.modules.audio_intelligence.application.contracts import AudioCatalog
from media_house.modules.caption_engine.application.advisor import CaptionAdvisorSlot
from media_house.modules.caption_engine.application.contracts import (
    CaptionCatalog,
    CaptionPlanner,
    PlanCaptionsCommand,
    PlanCaptionsError,
    PlanCaptionsResult,
    StageReport,
    StageState,
)
from media_house.modules.caption_engine.application.plan_captions import PlanCaptions
from media_house.modules.caption_engine.application.results import CaptionResults
from media_house.modules.content_intelligence.application.contracts import ContentCatalog
from media_house.modules.media_inspection.application.contracts import InspectionCatalog
from media_house.modules.media_library.application.contracts import EmojiCatalog, MediaLibrary
from media_house.modules.motion_graphics_engine.application.contracts import (
    GraphicsCatalog,
    GraphicsRenderer,
)
from media_house.modules.reframing_intelligence.application.contracts import ReframingCatalog
from media_house.modules.video_intelligence.application.contracts import VideoCatalog
from media_house.modules.visual_style_engine.application.contracts import (
    StyleValidator,
    VisualStyleCatalog,
)
from media_house.shared.concurrency import JobContext
from media_house.shared.errors import Ok, Result
from media_house.shared.filesystem import AppPaths


class _AdvisedCaptionPlanner:
    def __init__(self, inner: PlanCaptions, slot: CaptionAdvisorSlot) -> None:
        self._inner = inner
        self._slot = slot

    def execute(
        self, command: PlanCaptionsCommand, ctx: JobContext
    ) -> Result[PlanCaptionsResult, PlanCaptionsError]:
        result = self._inner.execute(command, ctx)
        if not isinstance(result, Ok) or self._slot.advisor is None:
            return result
        texts = tuple(seg.text for seg in result.value.plan.segments[:12])
        if not texts:
            return result
        notes = self._slot.advisor.advise_styling(texts)
        if not notes:
            return result
        updated_plan = replace(
            result.value.plan,
            stages=(
                *result.value.plan.stages,
                StageReport(
                    stage="caption_ai_advisor", state=StageState.OK, detail="; ".join(notes)
                ),
            ),
        )
        return Ok(replace(result.value, plan=updated_plan))


class CaptionEngineModule:
    name: str = "caption_engine"

    def register(self, container: Container) -> None:
        container.register_factory(CaptionAdvisorSlot, lambda _c: CaptionAdvisorSlot())
        container.register_factory(
            PlanCaptions,
            lambda c: PlanCaptions(
                c.resolve(MediaLibrary),
                c.resolve(AudioCatalog),
                c.resolve(ContentCatalog),
                c.resolve(VideoCatalog),
                c.resolve(ReframingCatalog),
                c.resolve(InspectionCatalog),
                c.resolve(GraphicsCatalog),
                c.resolve(VisualStyleCatalog),
                c.resolve(StyleValidator),
                c.resolve(GraphicsRenderer),
                c.resolve(AppPaths),
                c.resolve(Clock),
                c.resolve(EmojiCatalog),
                c.resolve(CaptionAdvisorSlot),
            ),
        )
        container.register_factory(
            CaptionPlanner,
            lambda c: _AdvisedCaptionPlanner(
                c.resolve(PlanCaptions), c.resolve(CaptionAdvisorSlot)
            ),
        )
        container.register_factory(
            CaptionResults, lambda c: CaptionResults(c.resolve(MediaLibrary))
        )
        container.register_factory(CaptionCatalog, lambda c: c.resolve(CaptionResults))
