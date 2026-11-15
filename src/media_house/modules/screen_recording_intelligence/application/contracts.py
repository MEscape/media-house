"""The Screen Recording Intelligence PUBLIC API for other modules (import this file only)."""

from typing import Protocol

from media_house.modules.screen_recording_intelligence.application.advisor import (
    ScreenFrameSemanticPort,
    ScreenSemanticSlot,
)
from media_house.modules.screen_recording_intelligence.application.plan_recording import (
    PlanRecordingCommand,
    PlanScreenRecording,
)
from media_house.modules.screen_recording_intelligence.domain.model import (
    BlurMask,
    CameraKey,
    CropPlan,
    CursorKey,
    EventKind,
    HardFail,
    NarrationStep,
    PlaySegment,
    RecordingPlan,
    Rect,
    SyncPoint,
    UiEvent,
)


class ScreenRecordingPlanner(Protocol):
    def plan(self, cmd: PlanRecordingCommand) -> RecordingPlan: ...


__all__ = [
    "BlurMask",
    "CameraKey",
    "CropPlan",
    "CursorKey",
    "EventKind",
    "HardFail",
    "NarrationStep",
    "PlanRecordingCommand",
    "PlanScreenRecording",
    "PlaySegment",
    "RecordingPlan",
    "Rect",
    "ScreenFrameSemanticPort",
    "ScreenRecordingPlanner",
    "ScreenSemanticSlot",
    "SyncPoint",
    "UiEvent",
]
