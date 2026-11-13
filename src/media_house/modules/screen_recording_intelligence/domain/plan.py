"""One recording, planned: crop, events, alignment, retiming, camera, blur."""

from collections.abc import Mapping, Sequence

from media_house.modules.screen_recording_intelligence.domain.align import align
from media_house.modules.screen_recording_intelligence.domain.camera import plan_camera, plan_cursor
from media_house.modules.screen_recording_intelligence.domain.crop import plan_crop
from media_house.modules.screen_recording_intelligence.domain.events import (
    EventConfig,
    derive_events,
)
from media_house.modules.screen_recording_intelligence.domain.model import (
    Measurements,
    NarrationStep,
    RecordingPlan,
    Rect,
)
from media_house.modules.screen_recording_intelligence.domain.pii import plan_blur
from media_house.modules.screen_recording_intelligence.domain.retime import plan_playback


def plan_recording(
    m: Measurements,
    steps: Sequence[NarrationStep],
    *,
    out_width: int = 1920,
    zoom: float = 1.0,
    targets: Mapping[str, Rect] | None = None,
    pre_roll: float = 0.5,
    lead_s: float = 0.1,
    config: EventConfig | None = None,
) -> RecordingPlan:
    events = derive_events(m, config)
    crop, start = plan_crop(m, out_width=out_width, zoom=zoom)
    sync, unmatched = align(steps, events, lead_s=lead_s)
    playback, warns = plan_playback(sync, events, start, pre_roll=pre_roll)
    camera = plan_camera(sync, events, crop, targets or {})
    cursor = plan_cursor(m.samples, events, playback)
    blur, fails = plan_blur(m.texts, events)
    warnings = list(crop.warnings) + list(warns)
    if unmatched:
        warnings.append(f"narration steps without a UI event: {', '.join(unmatched)}")
    return RecordingPlan(
        events=events,
        start_rec_t=start,
        crop=crop,
        sync=sync,
        playback=playback,
        camera=camera,
        cursor=cursor,
        blur=blur,
        hard_fails=fails,
        unmatched_steps=unmatched,
        warnings=tuple(warnings),
    )
