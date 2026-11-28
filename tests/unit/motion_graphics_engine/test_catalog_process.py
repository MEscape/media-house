"""Catalog scene parts, process family: skins exist, specs validate, catalog ids are real."""

import json
from pathlib import Path

import pytest

from media_house.modules.motion_graphics_engine.domain.scene_part_model import ScenePart
from media_house.modules.motion_graphics_engine.domain.scene_parts import (
    SCENE_PARTS,
    scene_problems,
    skin_of,
)
from media_house.modules.motion_graphics_engine.domain.scene_parts_catalog.process import PARTS
from media_house.modules.motion_graphics_engine.infrastructure.skin_composer import SKIN_DIR

CATALOG = Path(__file__).resolve().parents[3] / "catalog" / "motion_catalog.json"

SAMPLES: dict[str, dict[str, object]] = {
    "checklist": {"title": "Vor dem Kauf", "items": ["CE-Zeichen", {"text": "F2", "done": False}]},
    "pictograms": {"items": [{"icon": "rocket", "label": "Raketen"}, "battery"]},
    "days_left": {"days": 3, "label": "bis zum Verkaufsstart", "date": "28.12.2026"},
    "calendar_tear": {"pages": ["28. Dez", "29. Dez", {"day": "30", "month": "Dez"}]},
    "step_tracker": {"steps": ["Vitrine", "Prospekt", "Verkauf"], "current": 2},
    "route": {"stops": ["Hersteller", {"label": "Zentrallager", "sub": "Mülheim"}, "Filiale"]},
    "iso_blocks": {"unit": "Schuss", "items": [{"label": "Phoenix", "value": 21}]},
    "blueprint": {"width": 22, "height": 18, "depth": 22, "unit": "cm"},
    "blob_morph": {"before": "24,99 €", "after": "19,99 €"},
    "bubble": {"text": "Reicht das für Silvester?", "kind": "thought"},
}


def _catalog_ids() -> set[str]:
    ids: set[str] = set()

    def walk(o: object) -> None:
        if isinstance(o, dict):
            if isinstance(o.get("id"), str):
                ids.add(o["id"])
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(json.loads(CATALOG.read_text(encoding="utf-8")))
    return ids


def test_every_part_has_a_sample_and_is_registered() -> None:
    assert {p.name for p in PARTS} == set(SAMPLES)
    assert all(SCENE_PARTS[p.name] is p for p in PARTS)


@pytest.mark.parametrize("p", PARTS, ids=lambda p: p.name)
def test_part_is_complete(p: ScenePart) -> None:
    assert (SKIN_DIR / f"{skin_of(p.name)}.js").is_file()
    keys = {k for k, _ in p.fields}
    assert set(p.required) <= keys
    assert p.use and p.catalog
    assert scene_problems(p.name, json.dumps(SAMPLES[p.name]), p.images[0]) == []
    assert set(p.catalog) <= _catalog_ids()
