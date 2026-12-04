"""Creator-family catalog parts: skins exist, fields cover required keys, samples validate and
every catalog id is a real ``catalog/motion_catalog.json`` entry."""

import json
from pathlib import Path

from media_house.modules.motion_graphics_engine.domain.scene_part_model import Stage
from media_house.modules.motion_graphics_engine.domain.scene_parts import (
    SCENE_PARTS,
    scene_problems,
    skin_of,
)
from media_house.modules.motion_graphics_engine.domain.scene_parts_catalog.creator import PARTS
from media_house.modules.motion_graphics_engine.infrastructure.skin_composer import SKIN_DIR

ROOT = Path(__file__).resolve().parents[3]

#: A valid sample spec and picture count per part.
SAMPLES: dict[str, tuple[dict[str, object], int]] = {
    "logo_sting": ({"tagline": "Feuerwerk im Discounter-Test"}, 1),
    "corner_badge": ({"text": "In Kooperation mit Weco", "corner": "tr"}, 1),
    "disclosure": ({"text": "Werbung", "sub": "Selbst gekauft"}, 0),
    "end_screen": ({"cards": ["Nächstes Video", "Beliebt"], "subscribe": "Abonnieren"}, 0),
    "accent_embers": ({"amount": 0.6, "beats": [1.5]}, 0),
    "accent_leak": ({"from": "left"}, 0),
    "cinema_bars": ({"ratio": 2.39, "label": "Das komplette Sortiment"}, 0),
    "part_rewind": ({"from": "TEIL 1", "to": "TEIL 2"}, 0),
    "part_recap": ({"title": "500 € - Reicht das?", "sub": "Das große Unboxing"}, 1),
    "window_card": ({"title": "Der Shop", "url": "pyroteam-store.de"}, 1),
    "trans_burn": ({}, 0),
    "trans_push": ({"direction": "left"}, 0),
    "trans_pixels": ({"size": 120}, 0),
    "trans_tunnel": ({}, 0),
    "trans_swipe": ({"direction": "right"}, 0),
    "trans_shape": ({"shape": "circle", "origin": [0.5, 0.5]}, 0),
    "trans_liquid": ({"cut": 0.3}, 0),
    "trans_radial": ({}, 0),
    "trans_ink": ({}, 0),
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

    walk(json.loads((ROOT / "catalog/motion_catalog.json").read_text(encoding="utf-8")))
    return ids


def test_every_creator_part_is_registered_with_a_skin_and_a_sample() -> None:
    assert {p.name for p in PARTS} == set(SAMPLES)
    for p in PARTS:
        assert SCENE_PARTS[p.name] is p
        assert (SKIN_DIR / f"{skin_of(p.name)}.js").is_file(), p.name
        assert p.use and p.catalog, p.name


def test_required_keys_are_documented_fields() -> None:
    for p in PARTS:
        names = {k for k, _ in p.fields}
        assert set(p.required) <= names, p.name


def test_sample_specs_pass_and_a_missing_picture_is_reported() -> None:
    for p in PARTS:
        spec, images = SAMPLES[p.name]
        assert scene_problems(p.name, json.dumps(spec), images) == [], p.name
    assert scene_problems("logo_sting", "{}", 0) == ["scene logo_sting: needs 1-1 pictures, got 0"]


def test_catalog_ids_exist() -> None:
    ids = _catalog_ids()
    for p in PARTS:
        assert set(p.catalog) <= ids, (p.name, set(p.catalog) - ids)


def test_transitions_document_the_cut_and_the_forbidden_list() -> None:
    for p in PARTS:
        if p.name.startswith("trans_"):
            assert "transparent" in p.use and "forbidden" in p.use, p.name
            assert "cut" in {k for k, _ in p.fields}, p.name


def test_transparent_parts_are_overlays_and_grounded_parts_full() -> None:
    grounded = {"logo_sting", "end_screen"}
    for p in PARTS:
        assert p.stage == (Stage.FULL if p.name in grounded else Stage.OVERLAY), p.name
