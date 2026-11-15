"""Optional multimodal AI semantic port for Screen Recording Intelligence."""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class ScreenFrameSemanticPort(Protocol):
    """Supplies optional UI frame descriptions on top of OCR/motion probing."""

    def describe_ui_frames(self, prompt: str, frame_paths: tuple[Path, ...]) -> str | None: ...


@dataclass(slots=True)
class ScreenSemanticSlot:
    """Mutable composition-root slot allowing bootstrap to attach VLM frame understanding."""

    advisor: ScreenFrameSemanticPort | None = None
