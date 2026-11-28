"""Module registration: the planner uses FFmpeg (process port) and RapidOCR."""

from dataclasses import replace

from media_house.core.application.ports import ProcessRunner
from media_house.core.modules import Container
from media_house.modules.screen_recording_intelligence.application.advisor import (
    ScreenSemanticSlot,
)
from media_house.modules.screen_recording_intelligence.application.contracts import (
    PlanRecordingCommand,
    ReadShopCapture,
    RecordingPlan,
    ScreenRecordingPlanner,
)
from media_house.modules.screen_recording_intelligence.application.plan_recording import (
    PlanScreenRecording,
)
from media_house.modules.screen_recording_intelligence.infrastructure.ffmpeg_probe import (
    FfmpegRecordingProbe,
)
from media_house.modules.screen_recording_intelligence.infrastructure.rapidocr_reader import (
    RapidOcrTextReader,
)
from media_house.shared.filesystem import AppPaths


class _AdvisedScreenPlanner:
    def __init__(self, inner: PlanScreenRecording, slot: ScreenSemanticSlot) -> None:
        self._inner = inner
        self._slot = slot

    def plan(self, cmd: PlanRecordingCommand) -> RecordingPlan:
        plan = self._inner.plan(cmd)
        if self._slot.advisor is None:
            return plan
        step_summary = "; ".join(s.text for s in cmd.steps[:4])
        note = self._slot.advisor.describe_ui_frames(
            f"Summarize visible UI state for steps: {step_summary}".strip(), ()
        )
        if not note:
            return plan
        return replace(plan, warnings=(*plan.warnings, note))


class ScreenRecordingIntelligenceModule:
    name: str = "screen_recording_intelligence"

    def register(self, container: Container) -> None:
        container.register_factory(ScreenSemanticSlot, lambda _c: ScreenSemanticSlot())

        def make(c: Container) -> PlanScreenRecording:
            scratch = c.resolve(AppPaths).cache_dir / "screen_recordings"
            runner = c.resolve(ProcessRunner)
            return PlanScreenRecording(
                FfmpegRecordingProbe(runner, scratch), RapidOcrTextReader(runner, scratch)
            )

        container.register_factory(PlanScreenRecording, make)
        container.register_factory(
            ReadShopCapture,
            lambda c: ReadShopCapture(
                RapidOcrTextReader(
                    c.resolve(ProcessRunner), c.resolve(AppPaths).cache_dir / "screen_recordings"
                )
            ),
        )
        container.register_factory(
            ScreenRecordingPlanner,
            lambda c: _AdvisedScreenPlanner(
                c.resolve(PlanScreenRecording), c.resolve(ScreenSemanticSlot)
            ),
        )
