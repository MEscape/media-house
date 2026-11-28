"""Ports of the screen recording engine."""

from pathlib import Path
from typing import Protocol

from media_house.modules.screen_recording_intelligence.domain.model import (
    Measurements,
    Rect,
    TextBox,
)


class RecordingProbe(Protocol):
    """Measure a recording: change, scroll, cursor, content region over time (blocking)."""

    def measure(self, path: Path, *, sample_rate: float = 4.0) -> Measurements: ...


class TextReader(Protocol):
    """Read the text of a recording (OCR) at the given times (blocking)."""

    def read(
        self, path: Path, times: list[float], *, region: Rect | None = None
    ) -> tuple[TextBox, ...]:
        """``region``: read only this part of the frame (boxes stay in frame coordinates)."""
        ...
