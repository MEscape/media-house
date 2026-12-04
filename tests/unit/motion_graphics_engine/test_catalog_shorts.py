# ruff: noqa: RUF001
"""The Shorts family: every part has scene code, a valid sample, and the look swap keeps the spec."""

import json

import pytest

from media_house.modules.motion_graphics_engine.domain.scene_part_model import ScenePart
from media_house.modules.motion_graphics_engine.domain.scene_parts import (
    SCENE_PARTS,
    SHORTS_LOOK,
    scene_problems,
    skin_of,
)
from media_house.modules.motion_graphics_engine.domain.scene_parts_catalog import shorts
from media_house.modules.motion_graphics_engine.infrastructure.skin_composer import (
    SKIN_DIR,
    compose_skin_document,
    known_skins,
)

SAMPLES: dict[str, dict[str, object]] = {
    "calendar_flip": {"date": "3. Dezember", "label": "Verkaufsstart"},
    "stamp_slam": {"text": "AB 18", "tone": "good"},
    "keyword_slam": {"text": "Der lauteste Single Shot", "accent": "lauteste"},
    "facts_board": {"items": [{"big": "4", "small": "Rohre"}, {"big": "30 mm", "small": "Kaliber"}]},
    "cta_vote": {"lines": ["Welchen Artikel", "holst du dir?"], "items": [{"name": "Alpha"}]},
    "doc_cross": {"title": "Erlaubnis für Sprengstoffe", "banner": "Kein Schein nötig"},
    "hero_lines": {"lines": ["Der lauteste", "Single Shot"]},
    "ribbon_minis": {"text": "3 Artikel"},
    "brochure_page": {"hl": [0.1, 0.4, 0.8, 0.3], "chip": "Aldi Süd ab 3.12."},
    "wipe_slab": {"cut": 0.3},
    "logo_pop": {"corner": "right"},
    "credit_tag": {"text": "Video: Röder Feuerwerk Onlineshop"},
    "rules_board": {
        "title": "P1",
        "rows": [{"ok": True, "text": "ab 18 Jahren erhältlich"}, {"ok": False, "text": "als gewöhnliches Silvesterfeuerwerk"}],
    },
    "class_mosaic": {
        "tiles": [{"label": "F1", "title": "Kleinstfeuerwerk", "pic": 0}, {"label": "F2", "title": "Silvesterfeuerwerk", "pic": -1}],
        "focus": 1,
        "chips": ["ab 18 Jahren"],
    },
}


def test_every_part_has_a_sample_and_is_registered() -> None:
    assert sorted(p.name for p in shorts.PARTS) == sorted(SAMPLES)
    assert all(SCENE_PARTS[p.name] is p for p in shorts.PARTS)


@pytest.mark.parametrize("p", shorts.PARTS, ids=lambda p: p.name)
def test_part_is_complete(p: ScenePart) -> None:
    assert (SKIN_DIR / f"{skin_of(p.name)}.js").is_file()
    assert skin_of(p.name) in known_skins()
    assert p.use and p.fields
    assert {k for k, _ in p.fields} >= set(p.required)
    images = p.images[0]
    assert scene_problems(p.name, json.dumps(SAMPLES[p.name]), images) == []


def test_the_look_swap_maps_to_parts_that_take_the_same_required_spec() -> None:
    for quiet, loud in SHORTS_LOOK.items():
        if quiet == "photo_focus":  # its spec is adapted (layer4_inputs._short_spec)
            continue
        assert set(SCENE_PARTS[loud].required) <= set(SCENE_PARTS[quiet].required)


def test_the_shorts_kit_is_part_of_every_scene_document() -> None:
    from media_house.core.domain import Rational
    from media_house.modules.motion_graphics_engine.application.ports import SkinScene

    scene = SkinScene(
        skin="sc_calendar_flip",
        params={"w": 1080, "h": 1920, "duration": 2.6, "colors": {}, "fonts": {}, "content": {}},
        fps=Rational(30, 1),
        frames=78,
        width=1080,
        height=1920,
    )
    assert "const SH = (" in compose_skin_document(scene, ())
