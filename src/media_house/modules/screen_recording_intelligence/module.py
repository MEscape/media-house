"""Module registration: the planner uses FFmpeg (process port) and RapidOCR."""

from media_house.core.application.ports import ProcessRunner
from media_house.core.modules import Container
from media_house.modules.screen_recording_intelligence.application.contracts import (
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


class ScreenRecordingIntelligenceModule:
    name: str = "screen_recording_intelligence"

    def register(self, container: Container) -> None:
        def make(c: Container) -> PlanScreenRecording:
            scratch = c.resolve(AppPaths).cache_dir / "screen_recordings"
            runner = c.resolve(ProcessRunner)
            return PlanScreenRecording(
                FfmpegRecordingProbe(runner, scratch), RapidOcrTextReader(runner, scratch)
            )

        container.register_factory(ScreenRecordingPlanner, make)
