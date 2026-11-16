"""Confirmed-silent regions of an analysed recording and their noise floor.

A region is CONFIRMED silent when the activity measure found no speech there for at least the
analysis' minimum silence (a ``silence`` event), no transcript word reaches into it, and no
non-verbal sound (laughter, breath, a bang ...) or recording defect was detected in it. Its edges
are pulled in by a guard, so the hangover of the activity measure is not counted. The level is
the median frame RMS (dBFS of the analysed audio) inside: the room's noise floor there.

Times are on the analysis' clock, the ORIGINAL media timeline (``AcousticTrack``), the same clock
as word times and therefore as every source range an edit derives from them.
"""

import statistics
from dataclasses import dataclass

from media_house.modules.audio_intelligence.domain.analysis.acoustic import (
    DEFECT_KINDS,
    NONVERBAL_KINDS,
    SILENCE,
)
from media_house.modules.audio_intelligence.domain.analysis.timeline import (
    AudioIntelligenceTimeline,
)

_NOT_ROOM = NONVERBAL_KINDS | DEFECT_KINDS


@dataclass(frozen=True, slots=True)
class SilentRegion:
    start: float
    end: float
    #: Median frame RMS (dBFS of the analysed audio): the noise floor of the region.
    floor_db: float


def confirmed_silences(
    timeline: AudioIntelligenceTimeline, guard_seconds: float = 0.05
) -> tuple[SilentRegion, ...]:
    """Every confirmed-silent region of the timeline, in time order. Deterministic."""
    words = [(w.start, w.end) for w in timeline.words]
    found: list[SilentRegion] = []
    for event in sorted(timeline.events, key=lambda e: (e.start, e.end)):
        if event.kind != SILENCE:
            continue
        start, end = event.start + guard_seconds, event.end - guard_seconds
        if end <= start or any(a < end and start < b for a, b in words):
            continue
        if timeline.events_between(start, end, _NOT_ROOM):
            continue
        levels = [f.rms_db for f in timeline.frames_between(start, end)]
        if levels:
            found.append(SilentRegion(start, end, statistics.median(levels)))
    return tuple(found)
