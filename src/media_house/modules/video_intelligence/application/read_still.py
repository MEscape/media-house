"""The printed text of a still picture (a shelf photo, a brochure page, a label close-up), with
where it stands: what lets a planner zoom onto "the Golden Phoenix in the shop window".

The reading is a derived JSON document of the picture in the Media Library (read once, reused by
every run and project). Boxes are normalised to 0-1 of the picture.
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from media_house.modules.media_library.application.contracts import (
    DerivedDocuments,
    DocumentSpec,
    MediaLibrary,
)
from media_house.shared.errors import Err, Ok, Result, ValidationError
from media_house.shared.filesystem import AppPaths
from media_house.shared.logging import get_logger

_log = get_logger(__name__)
OPERATION = "still_text"
VERSION = 1


@dataclass(frozen=True, slots=True)
class StillText:
    """One line of printed text: its words, the reader's confidence, its box (0-1)."""

    text: str
    score: float
    x: float
    y: float
    w: float
    h: float


class StillTextEngine(Protocol):
    """Reads the text lines of an image file (box in pixels: x0, y0, x1, y1)."""

    def read(
        self, path: Path
    ) -> tuple[tuple[int, int], list[tuple[str, float, tuple[float, float, float, float]]]]: ...

    def identity(self) -> str: ...


def _dumps(texts: tuple[StillText, ...]) -> str:
    return json.dumps(
        {"texts": [[t.text, t.score, t.x, t.y, t.w, t.h] for t in texts]}, ensure_ascii=False
    )


def _loads(text: str) -> tuple[StillText, ...]:
    data = json.loads(text)
    rows = data.get("texts") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        raise ValueError("no texts")
    return tuple(StillText(str(r[0]), float(r[1]), *(float(v) for v in r[2:6])) for r in rows)


class ReadStillText:
    def __init__(self, library: MediaLibrary, paths: AppPaths, engine: StillTextEngine) -> None:
        self._library = library
        self._documents = DerivedDocuments(library, paths)
        self._engine = engine

    def execute(self, asset_id: str) -> Result[tuple[StillText, ...], ValidationError]:
        asset = self._library.get(asset_id)
        if isinstance(asset, Err):
            return Err(ValidationError(asset.error.user_message, user_message="Bild fehlt."))
        spec = DocumentSpec(OPERATION, VERSION, {"engine": self._engine.identity()})
        fp = self._documents.fingerprint(asset_id, spec)
        if isinstance(fp, Ok) and (found := self._documents.load(asset_id, fp.value, _loads)):
            return Ok(found[0])
        path = self._library.local_path(asset_id)
        if isinstance(path, Err):
            return Err(ValidationError(path.error.user_message, user_message="Bild fehlt."))
        try:
            (width, height), lines = self._engine.read(path.value)
        except Exception as exc:  # noqa: BLE001 - an unreadable picture has no text, nothing more
            _log.warning("Still text not read", asset_id=asset_id, error=str(exc)[:200])
            return Ok(())
        texts = tuple(
            StillText(
                text=t, score=round(s, 3),
                x=round(x0 / width, 4), y=round(y0 / height, 4),
                w=round((x1 - x0) / width, 4), h=round((y1 - y0) / height, 4),
            )
            for t, s, (x0, y0, x1, y1) in lines
            if t.strip() and width and height
        )  # fmt: skip
        self._documents.store(
            asset.value, _dumps(texts), filename="still_text.json", spec=spec,
            display_name=f"{asset.value.display_name} (text)", metadata={},
        )  # fmt: skip
        return Ok(texts)
