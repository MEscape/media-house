"""Use case: measure a recording, read its text where it matters, plan it against the narration."""

from dataclasses import dataclass, replace
from pathlib import Path

from media_house.modules.screen_recording_intelligence.application.ports import (
    RecordingProbe,
    TextReader,
)
from media_house.modules.screen_recording_intelligence.domain.events import derive_events
from media_house.modules.screen_recording_intelligence.domain.model import (
    EventKind,
    HardFail,
    NarrationStep,
    RecordingPlan,
    Rect,
)
from media_house.modules.screen_recording_intelligence.domain.plan import plan_recording

_OCR_EVERY_S = 4.0
_OCR_MAX = 120


@dataclass(frozen=True, slots=True)
class PlanRecordingCommand:
    path: Path
    steps: tuple[NarrationStep, ...]
    out_width: int = 1920
    zoom: float = 1.0
    #: Named rectangles the camera may push to (``{"url": Rect(...)}``), normalised.
    targets: tuple[tuple[str, Rect], ...] = ()
    pre_roll: float = 0.5
    sample_rate: float = 4.0
    read_text: bool = True


def ocr_times(duration: float, event_times: list[float]) -> list[float]:
    """After every page change, plus a slow regular rhythm; at most ``_OCR_MAX`` reads."""
    times = {round(t + 0.6, 1) for t in event_times}
    t = 0.5
    while t < duration:
        times.add(round(t, 1))
        t += _OCR_EVERY_S
    out = sorted(x for x in times if 0.0 <= x < duration)
    if len(out) > _OCR_MAX:
        stride = len(out) / _OCR_MAX
        out = [out[int(i * stride)] for i in range(_OCR_MAX)]
    return out


class PlanScreenRecording:
    def __init__(self, probe: RecordingProbe, reader: TextReader | None) -> None:
        self._probe = probe
        self._reader = reader

    def plan(self, cmd: PlanRecordingCommand) -> RecordingPlan:
        m = self._probe.measure(cmd.path, sample_rate=cmd.sample_rate)
        ocr_ran = False
        if cmd.read_text and self._reader is not None:
            evs = derive_events(m)
            times = ocr_times(
                m.duration,
                [
                    e.t1
                    for e in evs
                    if e.kind in (EventKind.NAVIGATE, EventKind.CLICK, EventKind.SCROLL)
                ],
            )
            m = replace(m, texts=self._reader.read(cmd.path, times))
            ocr_ran = True
        plan = plan_recording(
            m,
            cmd.steps,
            out_width=cmd.out_width,
            zoom=cmd.zoom,
            targets=dict(cmd.targets),
            pre_roll=cmd.pre_roll,
        )
        if not ocr_ran:
            # without a text read, personal data and payment screens cannot be ruled out
            return replace(
                plan,
                hard_fails=(
                    *plan.hard_fails,
                    HardFail(
                        "pii_unchecked",
                        0.0,
                        m.duration,
                        "no text was read: PII and payment screens are unchecked",
                    ),
                ),
            )
        return plan
