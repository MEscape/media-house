"""Catalog parts, charts family: skins exist, specs are valid, catalog ids are real."""

import json
from pathlib import Path

import pytest

from media_house.modules.motion_graphics_engine.domain.scene_part_model import ScenePart
from media_house.modules.motion_graphics_engine.domain.scene_parts import (
    SCENE_PARTS,
    scene_problems,
    skin_of,
)
from media_house.modules.motion_graphics_engine.domain.scene_parts_catalog.charts import PARTS
from media_house.modules.motion_graphics_engine.infrastructure.skin_composer import SKIN_DIR

ROOT = Path(__file__).resolve().parents[3]
CATALOG = {
    e["id"]
    for e in json.loads((ROOT / "catalog/motion_catalog.json").read_text("utf-8"))["entries"]
}

SAMPLES: dict[str, dict[str, object]] = {
    "columns": {
        "title": "Effekthöhe",
        "unit": "m",
        "columns": [{"label": "Golden Phoenix", "value": 30}],
    },
    "donut": {
        "slices": [{"label": "Batterien", "value": "59,97 €"}, {"label": "Raketen", "value": 25}]
    },
    "line_chart": {
        "points": [{"label": "2023", "value": "22,99 €"}, {"label": "2025", "value": "19,99 €"}]
    },
    "dot_plot": {"title": "Kaliber", "items": [{"label": "Weco", "value": "25 mm"}]},
    "slope_chart": {
        "left_label": "vorher",
        "right_label": "nachher",
        "items": [{"label": "Nico", "from": 15, "to": 10}],
    },
    "treemap": {"items": [{"label": "Batterien", "value": 60}, {"label": "Böller", "value": 10}]},
    "sparklines": {"rows": [{"label": "Golden Phoenix", "series": [24.99, 19.99]}]},
    "receipt": {"items": [{"name": "Golden Phoenix 21 Schuss", "price": "19,99 €", "qty": 2}]},
    "venn": {"sets": [{"label": "ALDI"}, {"label": "Lidl"}], "overlap": "Weco"},
    "flowchart": {
        "steps": ["Kategorie prüfen"],
        "question": "F2?",
        "branches": [{"label": "Ja", "text": "31.12."}],
    },
    "bump_chart": {
        "stages": ["Schuss", "Preis"],
        "items": [{"name": "A", "values": [21, 19.99]}, {"name": "B", "ranks": [1, 2]}],
    },
    "heatmap": {"columns": ["Schuss", "Preis €"], "rows": [["Golden Phoenix", 21, "19,99 €"]]},
    "small_multiples": {"columns": ["Schuss"], "rows": [["Golden Phoenix", 21]], "current": 0},
    "sankey": {"flows": [{"from": "Budget", "to": "Batterien", "value": 60}]},
    "versus": {"left": {"name": "Golden Phoenix"}, "right": {"name": "Weco Inferno"}},
}


def test_every_chart_part_is_registered_and_has_a_sample() -> None:
    assert {p.name for p in PARTS} == set(SAMPLES)
    assert all(SCENE_PARTS[p.name] is p for p in PARTS)


@pytest.mark.parametrize("p", PARTS, ids=lambda p: p.name)
def test_chart_part_is_complete(p: ScenePart) -> None:
    assert (SKIN_DIR / f"{skin_of(p.name)}.js").is_file()
    keys = {k for k, _ in p.fields}
    assert set(p.required) <= keys
    assert p.use and p.catalog
    assert set(p.catalog) <= CATALOG
    low, _ = p.images
    assert scene_problems(p.name, json.dumps(SAMPLES[p.name]), low) == []
