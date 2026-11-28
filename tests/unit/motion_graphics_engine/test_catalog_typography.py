"""Typography catalog parts: each has scene code, documented fields, a valid sample spec and
realises real motion-catalog entries."""

import json
from pathlib import Path

import pytest

from media_house.modules.motion_graphics_engine.domain.scene_part_model import ScenePart
from media_house.modules.motion_graphics_engine.domain.scene_parts import (
    SCENE_PARTS,
    scene_problems,
    skin_of,
)
from media_house.modules.motion_graphics_engine.domain.scene_parts_catalog import typography
from media_house.modules.motion_graphics_engine.infrastructure.skin_composer import SKIN_DIR

CATALOG = Path(__file__).resolve().parents[3] / "catalog" / "motion_catalog.json"

SAMPLES: dict[str, dict[str, object]] = {
    "lower_third": {"text": "Jörg Weißmüller", "sub": "Filialleiter, ALDI SÜD", "kind": "name"},
    "quote_card": {"text": "Die Batterie war nach zwei Stunden weg.", "by": "Filialleiter"},
    "typewriter": {"text": "Mülheim, 29. Dezember, 7:58 Uhr"},
    "overlay_text": {"text": "19,99 € für 21 Schuss", "job": "emphasis"},
    "marker_swipe": {"text": "Der günstigste Preis pro Schuss", "mark": "Preis pro Schuss"},
    "location_stamp": {"place": "Düsseldorf-Oberbilk", "time": "29. Dezember 2025"},
    "stack_headline": {"text": "Ausverkauft in zwei Stunden", "accent": "zwei"},
    "glitch_text": {"text": "Und dann war alles weg.", "beats": [1.0]},
    "dynamic_words": {"text": "Mehr Schuss für weniger Geld"},
    "fluid_type": {"from": "teuer", "to": "günstig"},
    "text_path": {"text": "Bis zu 120 Meter hoch"},
    "step_counter": {"index": 2, "total": 5, "label": "Batterie"},
    "extrude_text": {"text": "Golden Phoenix", "sub": "21 Schuss · 19,99 €"},
}


def _catalog_ids() -> set[str]:
    data = json.loads(CATALOG.read_text(encoding="utf-8"))
    return {e["id"] for e in data["entries"]}


def test_every_part_has_a_sample_and_is_registered() -> None:
    names = [p.name for p in typography.PARTS]
    assert sorted(names) == sorted(SAMPLES)
    assert all(SCENE_PARTS[n] is p for n, p in zip(names, typography.PARTS, strict=True))


@pytest.mark.parametrize("p", typography.PARTS, ids=lambda p: p.name)
def test_part_is_complete(p: ScenePart) -> None:
    assert (SKIN_DIR / f"{skin_of(p.name)}.js").is_file()
    keys = {k for k, _ in p.fields}
    assert set(p.required) <= keys and p.use and p.catalog
    assert scene_problems(p.name, json.dumps(SAMPLES[p.name]), p.images[0]) == []
    assert set(p.catalog) <= _catalog_ids()


def test_the_family_covers_its_catalog_entries() -> None:
    covered = {c for p in typography.PARTS for c in p.catalog}
    assert covered >= {
        "tx_lower_third", "ext_lower_third_family", "tx_quote_card", "tx_typewriter_reveal",
        "tx_slide_up_mask_reveal", "tx_marker_highlight_swipe", "ext_location_title_stamp",
        "cam_oversized_stacked_headline", "cam_glitch_rgb_text", "tx_dynamic_layout_text",
        "tx_fluid_typography", "ext_per_letter_variable_font", "ext_text_on_path",
        "tx_progress_step_counter", "cam_extruded_3d_text", "cam_text_overlay_system",
    }  # fmt: skip
