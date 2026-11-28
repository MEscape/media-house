"""The overlay effect catalog from ``catalog/vfx_elements.json`` (repository data)."""

import json
from pathlib import Path

from media_house.modules.vfx_engine.domain.fx_select import FxElement

DEFAULT_CATALOG = Path(__file__).resolve().parents[5] / "catalog" / "vfx_elements.json"


class JsonFxCatalog:
    def __init__(self, path: Path = DEFAULT_CATALOG) -> None:
        self._path = path
        self._cache: tuple[FxElement, ...] | None = None

    def elements(self) -> tuple[FxElement, ...]:
        if self._cache is None:
            if not self._path.is_file():
                self._cache = ()
                return self._cache
            data = json.loads(self._path.read_text(encoding="utf-8"))
            self._cache = tuple(
                FxElement(
                    element_id=str(e["id"]),
                    part=str(e.get("part", "")),
                    category=str(e.get("category", "")),
                    name=str(e.get("name", e["id"])),
                    description=str(e.get("description", "")),
                    intents={str(k): float(v) for k, v in e.get("intents", {}).items()},
                    weight=int(e.get("weight", 2)),
                    style=str(e.get("style", "comic")),
                    duration=(
                        float(e.get("duration", [1.8, 3.2])[0]),
                        float(e.get("duration", [1.8, 3.2])[1]),
                    ),
                    spec=dict(e.get("spec", {})),
                    sfx=str(e.get("sfx", "")),
                    alpha=bool(e.get("alpha", True)),
                    needs_target=bool(e.get("needs_target", False)),
                    licence=str(e.get("licence", "own work (procedural, Media House)")),
                    quality=float(e.get("quality", 0.8)),
                    file=str(e.get("file", "")),
                )
                for e in data.get("elements", [])
            )
        return self._cache
