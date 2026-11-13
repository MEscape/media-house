"""Catalog and fit as domain objects, built from the JSON documents' dicts (no file access here)."""

from collections.abc import Mapping
from typing import Any

from media_house.modules.opportunity_engine.domain.model import Catalog, CatalogEntry, Fit


def catalog_from_dicts(catalog: Mapping[str, Any], fit: Mapping[str, Any] | None = None) -> Catalog:
    entries = tuple(
        CatalogEntry(
            id=e["id"],
            group=e["group"],
            name=e["name"],
            triggers=tuple(e["triggers"]),
            capabilities=tuple(e["required_capabilities"]),
            tier=e["implementation_tier"],
            style_risk=e["style_risk"],
            compliance_flags=tuple(e["compliance_flags"]),
            implemented=e.get("implemented"),
            origin=e.get("origin", "catalog"),
        )
        for e in catalog["entries"]
    )
    fits = {
        k: Fit(verdict=v["verdict"], scenes=tuple(v["scenes"]), reason=v["reason"])
        for k, v in (fit or {}).get("fit", {}).items()
    }
    return Catalog(entries=entries, fit=fits, signals=frozenset(catalog["signals"]))
