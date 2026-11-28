"""Paper family catalog parts: skins exist, specs validate, catalog ids are real."""

import json
from pathlib import Path

import pytest

from media_house.modules.motion_graphics_engine.domain.scene_part_model import ScenePart
from media_house.modules.motion_graphics_engine.domain.scene_parts import (
    SCENE_PARTS,
    scene_problems,
)
from media_house.modules.motion_graphics_engine.domain.scene_parts_catalog import paper

ROOT = Path(__file__).resolve().parents[3]
SKINS = ROOT / "src/media_house/modules/motion_graphics_engine/infrastructure/skins"
CATALOG = {
    e["id"]
    for e in json.loads((ROOT / "catalog/motion_catalog.json").read_text("utf-8"))["entries"]
}

SAMPLES: dict[str, dict[str, object]] = {
    "photo_focus": {
        "regions": [{"x": 0.09, "y": 0.11, "w": 0.22, "h": 0.25, "label": "Golden Phoenix"}],
        "credit": "Foto: Forum",
    },
    "polaroid": {"caption": "ALDI Süd, Dezember 2025"},
    "sticky_notes": {"notes": ["ab 18", "nur 29.-31.12."]},
    "torn_reveal": {"label": "Neu im Prospekt"},
    "news_clipping": {
        "headline": "Ausgebrannt: In der Welthauptstadt des Feuerwerks herrscht Totenstille",
        "source": "NZZ",
    },
    "evidence_board": {
        "items": [{"label": "Golden Phoenix"}, {"label": "Weco"}],
        "links": [[0, 1]],
    },
    "headline_cutout": {"box": {"x": 0.27, "y": 0.235, "w": 0.45, "h": 0.055}, "source": "NZZ"},
    "case_file": {"title": "Die Fakten", "lines": ["21 Schuss", "19,99 €"]},
    "pen_reveal": {"text": "Lieber früh kaufen", "emphasis": "früh"},
    "split_compare": {"left": {"label": "ALDI 2026"}, "right": {"label": "Weco 2019"}},
    "card_carousel": {"items": [{"label": "Golden Phoenix"}, {"label": "Power Circus"}]},
    "product_turn": {"name": "Golden Phoenix 21 Schuss", "price": "19,99 €"},
    "grid_sheet": {"items": [{"label": "Golden Phoenix", "value": "0,95 €/Schuss"}]},
}


def test_every_part_has_a_sample() -> None:
    assert {p.name for p in paper.PARTS} == set(SAMPLES)


@pytest.mark.parametrize("p", paper.PARTS, ids=lambda p: p.name)
def test_part_is_complete(p: ScenePart) -> None:
    assert (SKINS / f"sc_{p.name}.js").is_file()
    assert SCENE_PARTS[p.name] is p
    keys = {k for k, _ in p.fields}
    assert set(p.required) <= keys
    assert p.use and p.catalog
    assert set(p.catalog) <= CATALOG
    images = max(p.images[0], min(p.images[1], 2))
    assert scene_problems(p.name, json.dumps(SAMPLES[p.name]), images) == []
