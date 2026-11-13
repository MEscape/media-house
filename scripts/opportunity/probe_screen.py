# ruff: noqa: E501
"""Measure and plan a screen recording against narration steps (prints a short report).

uv run python scripts/opportunity/probe_screen.py REC.mp4 --scratch DIR
"""

import argparse
import sys
from collections import Counter
from pathlib import Path

from media_house.core.infrastructure.process.subprocess_runner import SubprocessRunner
from media_house.modules.screen_recording_intelligence.application.plan_recording import (
    PlanRecordingCommand,
    PlanScreenRecording,
)
from media_house.modules.screen_recording_intelligence.domain.model import NarrationStep
from media_house.modules.screen_recording_intelligence.infrastructure.ffmpeg_probe import (
    FfmpegRecordingProbe,
)
from media_house.modules.screen_recording_intelligence.infrastructure.rapidocr_reader import (
    RapidOcrTextReader,
)

STEPS = (
    ("s1", "Seite öffnen", 76.0, 78.0),
    ("s2", "alle fünf Neuheiten von Nico", 79.0, 82.0),
    ("s3", "Batterie anklicken", 83.0, 85.0),
    ("s4", "Bilder und Infos checken", 85.0, 89.0),
    ("s5", "in den Warenkorb legen", 89.0, 92.0),
)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("recording", type=Path)
    ap.add_argument("--scratch", type=Path, required=True)
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    runner = SubprocessRunner()
    uc = PlanScreenRecording(
        FfmpegRecordingProbe(runner, args.scratch), RapidOcrTextReader(runner, args.scratch)
    )
    steps = tuple(NarrationStep(i, t, a, b) for i, t, a, b in STEPS)
    plan = uc.plan(PlanRecordingCommand(args.recording, steps))
    m = FfmpegRecordingProbe(runner, args.scratch).measure(args.recording)
    print(
        f"{m.width}x{m.height} {m.duration:.1f}s samples {len(m.samples)} cursor in {sum(1 for s in m.samples if s.cursor)}"
    )
    print("static bands:", [(round(b.y0, 3), round(b.y1, 3)) for b in m.static_bands])
    print(
        "crop segments:",
        [
            (
                round(c.t0, 1),
                round(c.t1, 1),
                tuple(round(v, 3) for v in (c.rect.x0, c.rect.y0, c.rect.x1, c.rect.y1)),
            )
            for c in plan.crop.segments
        ][:6],
    )
    print("start of the page in the recording:", plan.start_rec_t, " softness", plan.crop.softness)
    print("events:", dict(Counter(e.kind.value for e in plan.events)))
    print("first events:", [(e.kind.value, e.t0, e.t1) for e in plan.events[:12]])
    print("sync:", [(s.step_id, s.event_id, s.rec_t, s.timeline_t) for s in plan.sync])
    print(
        "playback:",
        [
            (round(p.rec0, 1), round(p.rec1, 1), round(p.tl0, 1), round(p.tl1, 1), p.speed)
            for p in plan.playback
        ][:8],
    )
    print("blur masks:", len(plan.blur), [(b.kind.value, round(b.t0, 1)) for b in plan.blur][:6])
    print("hard fails:", [(h.code, h.detail[:50]) for h in plan.hard_fails][:5])
    print("warnings:", plan.warnings)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
