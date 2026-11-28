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
from media_house.modules.screen_recording_intelligence.application.read_shop import (
    ReadShopCapture,
    ReadShopCommand,
    ShopCapture,
    ShopProductPage,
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
from media_house.modules.screen_recording_intelligence.domain.shop import CartLine, PageVisit


class ScreenRecordingPlanner(Protocol):
    def plan(self, cmd: PlanRecordingCommand) -> RecordingPlan: ...


__all__ = [
    "BlurMask",
    "CameraKey",
    "CartLine",
    "CropPlan",
    "CursorKey",
    "EventKind",
    "HardFail",
    "NarrationStep",
    "PageVisit",
    "PlanRecordingCommand",
    "PlanScreenRecording",
    "PlaySegment",
    "ReadShopCapture",
    "ReadShopCommand",
    "RecordingPlan",
    "Rect",
    "ScreenFrameSemanticPort",
    "ScreenRecordingPlanner",
    "ScreenSemanticSlot",
    "ShopCapture",
    "ShopProductPage",
    "SyncPoint",
    "UiEvent",
]
