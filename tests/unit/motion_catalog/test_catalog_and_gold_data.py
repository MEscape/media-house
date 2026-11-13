"""Shape and cross-reference checks for the Motion Catalog, the Lidl fit and the gold plan.

These files are data the Opportunity Engine plans against; a broken reference would silently
shrink what the planner knows about, so the references are checked here.
"""

import json
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCENES = {f"S{n:02d}" for n in range(1, 18)}


def _load(rel: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((ROOT / rel).read_text(encoding="utf-8"))
    return data


@pytest.fixture(scope="module")
def catalog() -> dict[str, Any]:
    return _load("catalog/motion_catalog.json")


@pytest.fixture(scope="module")
def fit() -> dict[str, Any]:
    return _load("catalog/fit/lidl_kw46.json")


@pytest.fixture(scope="module")
def gold() -> dict[str, Any]:
    return _load("benchmarks/lidl_kw46/gold_plan.json")


def test_catalog_entries_are_unique_and_use_known_vocabulary(catalog: dict[str, Any]) -> None:
    ids = [e["id"] for e in catalog["entries"]]
    assert len(ids) == len(set(ids))
    for e in catalog["entries"]:
        assert e["group"] in catalog["groups"], e["id"]
        assert e["implementation_tier"] in catalog["tiers"], e["id"]
        assert set(e["triggers"]) <= set(catalog["signals"]), e["id"]
        assert set(e["required_capabilities"]) <= set(catalog["capabilities"]), e["id"]
        assert e["style_risk"] in {"low", "medium", "high"}, e["id"]
        assert e["triggers"], f"{e['id']} has no trigger signature"


def test_catalog_has_the_pdf_rows_plus_extension_seeds(catalog: dict[str, Any]) -> None:
    origins = [e["origin"] for e in catalog["entries"]]
    assert origins.count("catalog") == 154
    assert origins.count("extension_seed") >= 20


def test_every_catalog_row_has_a_lidl_fit_and_no_orphans(
    catalog: dict[str, Any], fit: dict[str, Any]
) -> None:
    from_pdf = {e["id"] for e in catalog["entries"] if e["origin"] == "catalog"}
    assert set(fit["fit"]) == from_pdf
    for row in fit["fit"].values():
        assert row["verdict"] in {"Use", "Adapt", "Avoid"}
        assert set(row["scenes"]) <= SCENES | {"ALL"}


def test_gold_plan_references_resolve(catalog: dict[str, Any], gold: dict[str, Any]) -> None:
    ids = {e["id"] for e in catalog["entries"]}
    items = gold["items"]
    assert len({i["id"] for i in items}) == len(items)
    for i in items:
        assert set(i["catalog_ids"]) <= ids, i["id"]
        assert i["scene"] in SCENES | {"ALL"}, i["id"]
        if i["source"] == "plan":
            assert 1 <= i["source_page"] <= 13, i["id"]
        else:
            assert 1 <= i["catalog_page"] <= 15, i["id"]


def test_gold_plan_never_asks_for_an_avoid_row(fit: dict[str, Any], gold: dict[str, Any]) -> None:
    avoid = {k for k, v in fit["fit"].items() if v["verdict"] == "Avoid"}
    for i in gold["items"]:
        assert not (set(i["catalog_ids"]) & avoid), i["id"]


def test_adapt_rows_are_conditional_in_the_gold_plan(
    fit: dict[str, Any], gold: dict[str, Any]
) -> None:
    for i in gold["items"]:
        if i["source"] != "plan" and any(
            fit["fit"][c]["verdict"] == "Adapt" for c in i["catalog_ids"]
        ):
            assert i["conditional"], i["id"]


def test_every_scene_and_every_use_row_is_covered(
    fit: dict[str, Any], gold: dict[str, Any]
) -> None:
    assert {i["scene"] for i in gold["items"]} >= SCENES
    covered: dict[str, set[str]] = {}
    for i in gold["items"]:
        for c in i["catalog_ids"]:
            covered.setdefault(c, set()).update({i["scene"], *i.get("repeats_in", [])})
    for cid, row in fit["fit"].items():
        if row["verdict"] != "Use":
            continue
        for s in row["scenes"]:
            assert s in covered.get(cid, set()) or "ALL" in covered.get(cid, set()), (cid, s)


def test_the_seven_new_ideas_are_in_the_gold_plan(gold: dict[str, Any]) -> None:
    ideas = [i for i in gold["items"] if i["source"] == "catalog_new_idea"]
    assert {
        "redaction_bar_spedition",
        "stepped_12fps_bisher",
        "waterfall_bridge_s14",
        "map_2x2_zones",
        "text_behind_speaker",
        "search_field_url_typing",
        "contrast_cut_queue_sofa",
    } <= {i["component"] for i in ideas}
