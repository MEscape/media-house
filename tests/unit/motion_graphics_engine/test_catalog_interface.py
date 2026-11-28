"""Interface family of catalog scene parts: skins exist, fields cover the required keys, a sample
spec validates and every catalog id is a real ``motion_catalog.json`` entry."""

import json
from pathlib import Path

import pytest

from media_house.modules.motion_graphics_engine.domain.scene_part_model import ScenePart
from media_house.modules.motion_graphics_engine.domain.scene_parts import (
    SCENE_PARTS,
    scene_problems,
    skin_of,
)
from media_house.modules.motion_graphics_engine.domain.scene_parts_catalog import interface
from media_house.modules.motion_graphics_engine.infrastructure.skin_composer import SKIN_DIR

CATALOG = Path(__file__).resolve().parents[3] / "catalog" / "motion_catalog.json"

SAMPLES: dict[str, tuple[dict[str, object], int]] = {
    "social_post": (
        {"name": "Feuerwerk Fan", "text": "Ist die ALDI-Batterie besser?", "likes": 1183},
        0,
    ),
    "chat_thread": (
        {"messages": [{"text": "Schon gekauft?"}, {"text": "Ja, 19,99 €", "me": True}]},
        0,
    ),
    "order_confirmation": (
        {
            "title": "Bestellung bestätigt",
            "items": [{"name": "Golden Phoenix 21 Schuss", "price": "19,99 €"}],
        },
        0,
    ),
    "os_windows": ({"windows": [{"title": "Download", "progress": 72}]}, 0),
    "loading_bar": ({"label": "Rabatt wird berechnet", "values": [38, 99]}, 0),
    "autocomplete": ({"query": "golden phoe", "suggestions": ["golden phoenix aldi"]}, 0),
    "checkout_scan": ({"items": [{"name": "Weco Hornito", "price": "9,99 €"}]}, 0),
    "frosted_panel": ({"title": "Verkauf ab 29. Dezember", "lines": ["Ab 18 Jahren"]}, 0),
    "pinned_comment": ({"name": "Lena K.", "text": "Bitte gegen Weco testen!"}, 0),
    "video_call": ({"people": [{"name": "Max"}, {"name": "Lena", "muted": True}]}, 1),
    "device_frame": ({"device": "laptop", "caption": "Prospekt KW 52"}, 1),
    "quantity_stepper": ({"to": 5, "max": 5, "price": "19,99 €"}, 0),
    "toggle_switch": ({"off": "Ohne Rabatt", "on": "Mit Rabatt"}, 0),
    "subscribe_cta": ({"label": "Abonnieren", "channel": "Feuerwerk Check"}, 0),
}


def test_every_part_has_a_sample_and_is_registered() -> None:
    names = [p.name for p in interface.PARTS]
    assert sorted(names) == sorted(SAMPLES)
    assert all(SCENE_PARTS[n] is p for n, p in zip(names, interface.PARTS, strict=True))


@pytest.mark.parametrize("p", interface.PARTS, ids=lambda p: p.name)
def test_part_has_skin_fields_use_and_a_valid_sample(p: ScenePart) -> None:
    assert (SKIN_DIR / f"{skin_of(p.name)}.js").is_file()
    keys = {k for k, _ in p.fields}
    assert set(p.required) <= keys and p.use and p.catalog
    spec, images = SAMPLES[p.name]
    assert set(spec) <= keys
    assert scene_problems(p.name, json.dumps(spec), images) == []


def test_catalog_ids_exist() -> None:
    ids = {e["id"] for e in json.loads(CATALOG.read_text(encoding="utf-8"))["entries"]}
    missing = [c for p in interface.PARTS for c in p.catalog if c not in ids]
    assert missing == []
