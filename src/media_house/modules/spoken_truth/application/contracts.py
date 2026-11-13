"""The Spoken Truth PUBLIC API for other modules (import this file only).

``SpokenTruthBuilder.build`` is pure and fast (no media, no model): the caller supplies the
recognised words (from ``audio_intelligence``'s timeline) and, optionally, the script text.
"""

from dataclasses import dataclass
from typing import Protocol

from media_house.modules.spoken_truth.domain.model import (
    DirectionAnchor,
    Divergence,
    DivergenceKind,
    Fact,
    NumberConflict,
    NumberMention,
    NumberStatus,
    Pause,
    SceneSpan,
    SpokenTruth,
    SpokenWord,
)
from media_house.modules.spoken_truth.domain.report import divergence_report
from media_house.modules.spoken_truth.domain.script import parse_facts, parse_script
from media_house.modules.spoken_truth.domain.serialization import from_json, to_json


@dataclass(frozen=True, slots=True)
class WordIn:
    text: str
    start: float
    end: float
    confidence: float | None = None


@dataclass(frozen=True, slots=True)
class BuildSpokenTruthCommand:
    source_id: str
    words: tuple[WordIn, ...]
    #: The script (Brief-to-Cut markdown or plain text); ``None`` = no comparison.
    script_text: str | None = None
    #: Pauses at least this long (seconds) are cut points.
    cut_pause: float = 0.5


class SpokenTruthBuilder(Protocol):
    def build(self, command: BuildSpokenTruthCommand) -> SpokenTruth: ...


__all__ = [
    "BuildSpokenTruthCommand",
    "DirectionAnchor",
    "Divergence",
    "DivergenceKind",
    "Fact",
    "NumberConflict",
    "NumberMention",
    "NumberStatus",
    "Pause",
    "SceneSpan",
    "SpokenTruth",
    "SpokenTruthBuilder",
    "SpokenWord",
    "WordIn",
    "divergence_report",
    "from_json",
    "parse_facts",
    "parse_script",
    "to_json",
]
