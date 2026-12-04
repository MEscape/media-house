"""Read the catalog, the brief fit, the compliance rules and the profile from JSON files."""

import json
from pathlib import Path
from typing import Any

from media_house.modules.opportunity_engine.domain.catalog import catalog_from_dicts
from media_house.modules.opportunity_engine.domain.compliance import ComplianceRules
from media_house.modules.opportunity_engine.domain.evaluate import GoldItem
from media_house.modules.opportunity_engine.domain.model import (
    AssetInventory,
    Catalog,
    Profile,
    Reaction,
)


def _load(path: Path) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def load_catalog(catalog_path: Path, fit_path: Path | None = None) -> Catalog:
    return catalog_from_dicts(_load(catalog_path), _load(fit_path) if fit_path else None)


def load_rules(path: Path) -> ComplianceRules:
    d = _load(path)
    return ComplianceRules(
        brief=d.get("brief", ""),
        forbidden_flags=frozenset(d.get("forbidden_flags", ())),
        flag_constraints=dict(d.get("flag_constraints", {})),
        hold_min_s={k: float(v) for k, v in d.get("hold_min_s", {}).items()},
        transition_allow=frozenset(d.get("transition_allow", ())),
        block_unverified_numbers=bool(d.get("block_unverified_numbers", True)),
    )


def load_profile(path: Path) -> Profile:
    d = _load(path)
    return Profile(
        name=d["name"],
        capabilities=frozenset(d.get("capabilities", ())),
        max_event_graphics_at_once=int(d.get("max_event_graphics_at_once", 1)),
        max_accents_at_once=int(d.get("max_accents_at_once", 2)),
        max_persistent=int(d.get("max_persistent", 3)),
        max_idle_s=float(d.get("max_idle_s", 2.5)),
        hold_s={k: float(v) for k, v in d.get("hold_s", {}).items()},
        lead_frames=int(d.get("lead_frames", 3)),
        closed_card_list=frozenset(d.get("closed_card_list", ())),
        card_like=frozenset(d.get("card_like", ())),
        gated=frozenset(d.get("gated", ())),
        allowed_gates=frozenset(d.get("allowed_gates", ())),
        repeat_gap_s=float(d.get("repeat_gap_s", 8.0)),
        min_value=float(d.get("min_value", 0.0)),
        scene_clear_s=float(d.get("scene_clear_s", 2.5)),
        scene_full_apart_s=float(d.get("scene_full_apart_s", 12.0)),
        dense_beats=bool(d.get("dense_beats", False)),
        still_full_s=float(d.get("still_full_s", 5.5)),
        still_side_s=float(d.get("still_side_s", 4.0)),
        scene_overlap_ok_s=float(d.get("scene_overlap_ok_s", 0.0)),
        hold_scale=float(d.get("hold_scale", 1.0)),
        scene_blocked=frozenset(d.get("scene_blocked", ())),
        scene_allowed=frozenset(d.get("scene_allowed", ())),
    )


def load_gold(path: Path) -> tuple[GoldItem, ...]:
    d = _load(path)
    return tuple(
        GoldItem(
            id=i["id"],
            scene=i["scene"],
            type=i["type"],
            function=i["function"],
            component=i["component"],
            catalog_ids=tuple(i["catalog_ids"]),
            source=i["source"],
            conditional=bool(i["conditional"]),
            repeats_in=tuple(i.get("repeats_in", ())),
            rules=i.get("rules", ""),
        )
        for i in d["items"]
    )


def load_inventory(path: Path) -> AssetInventory:
    d = _load(path)
    return AssetInventory(
        talking_head=bool(d.get("talking_head", True)),
        speaker_matte=bool(d.get("speaker_matte", False)),
        screen_recording=bool(d.get("screen_recording", False)),
        reactions=tuple(Reaction(str(r)) for r in d.get("reactions", ())),
        packshots=tuple(str(p) for p in d.get("packshots", ())),
        fireworks_background=bool(d.get("fireworks_background", False)),
        logos=tuple(str(x) for x in d.get("logos", ())),
        archive=bool(d.get("archive", False)),
        flyer=bool(d.get("flyer", False)),
        alarm_gag=bool(d.get("alarm_gag", False)),
        music=bool(d.get("music", True)),
        sfx=bool(d.get("sfx", True)),
    )


def data_root() -> Path:
    """The folder with ``catalog/`` and ``compliance/``: the source checkout (this file is
    ``<root>/src/media_house/modules/opportunity_engine/infrastructure/data_files.py``)."""
    return Path(__file__).resolve().parents[5]
