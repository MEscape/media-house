"""Read the catalog, the brief fit, the compliance rules and the profile from JSON files."""

import json
from pathlib import Path
from typing import Any

from media_house.modules.opportunity_engine.domain.catalog import catalog_from_dicts
from media_house.modules.opportunity_engine.domain.compliance import ComplianceRules
from media_house.modules.opportunity_engine.domain.evaluate import GoldItem
from media_house.modules.opportunity_engine.domain.model import Catalog, Profile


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
