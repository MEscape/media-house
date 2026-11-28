"""Asset vault: entity matching, era picks, recommendations and the JSON store."""

from pathlib import Path

from media_house.modules.media_library.domain.vault import (
    Candidate,
    ProjectSignals,
    VaultEntry,
    VaultKind,
    VaultQuery,
    entity_of_file,
    era_of,
    mentions,
    pick,
    recommend,
    search,
    signals_from_text,
    split_brand,
)
from media_house.modules.media_library.infrastructure.vault_store import JsonVaultStore


def _e(key: str, entity: str, era: str = "", kind: VaultKind = VaultKind.PACKSHOT) -> VaultEntry:
    return VaultEntry(key=key, kind=kind, entity=entity, file=f"{key}.png", sha256=key, era=era)


def test_file_names_become_entities_with_brand_and_season() -> None:
    assert entity_of_file("vorjahr_nico-boss-monster") == "Nico Boss Monster"
    assert split_brand("Nico Boss Monster") == ("Boss Monster", "Nico")
    assert split_brand("ALDI Sued") == ("ALDI Sued", "")  # a region is not a product
    assert era_of("ivanhoe_verpackung_2324", "2026/27") == "2023/24"
    assert era_of("vorjahr_rowdy", "2026/27") == "2025/26"


def test_spoken_names_match_with_recogniser_spellings_but_short_names_exactly() -> None:
    entries = [_e("a", "Colour Beast"), _e("n", "Nico", kind=VaultKind.LOGO)]
    found = mentions(["bei", "nico", "und", "colorbeast", "und", "nicht"], entries)
    assert [m.entity for m in found] == ["Nico", "Colour Beast"]
    assert not mentions(["nicht", "nicole"], entries)


def test_last_year_takes_the_older_box() -> None:
    entries = [_e("new", "Golden Phoenix", "2026/27"), _e("old", "Golden Phoenix", "2019")]
    now, then = mentions(
        ["golden", "phoenix", "und", "letztes", "jahr", "die", "golden", "phoenix"], entries
    )
    assert pick(now) is not None and pick(now).key == "new"  # type: ignore[union-attr]
    assert then.past and pick(then).key == "old"  # type: ignore[union-attr]
    hits = search(entries, VaultQuery(entity="golden phoenix", era="previous"))
    assert [h.entry.key for h in hits] == ["old"]


def test_recommendations_keep_recurring_products_and_drop_one_offs() -> None:
    signals = signals_from_text(
        "Golden Phoenix gegen Goldfinger. | Golden Phoenix | News", ["Golden Phoenix"]
    )
    assert signals.mention_counts["golden phoenix"] == 2
    cands = [
        Candidate("p/03_pck/golden-phoenix.jpg", "Golden Phoenix", "pck", "image", 1800, 1800),
        Candidate("p/06_gfx/news_china.png", "News", "arc", "image", 1600, 900),
        Candidate("p/01_cam/GX01.MP4", "GX01", "cam", "video"),
        Candidate("p/12_yt-referenz/ytref_x.mp4", "Ytref X", "arc", "video"),
    ]
    recs = {r.candidate.path: r for r in recommend(cands, [], signals)}
    assert recs["p/03_pck/golden-phoenix.jpg"].score >= 0.55
    assert recs["p/06_gfx/news_china.png"].score < 0.55
    assert "p/01_cam/GX01.MP4" not in recs and "p/12_yt-referenz/ytref_x.mp4" not in recs


def test_a_kept_file_is_a_duplicate_and_a_new_season_is_a_new_version() -> None:
    kept = [_e("k", "Hornito", "2025/26")]
    same = Candidate("x/03_pck/hornito.webp", "Hornito", "pck", "image", 1200, 1200, sha256="k")
    newer = Candidate("y/03_pck/hornito.webp", "Hornito", "pck", "image", 1200, 1200, sha256="z")
    recs = recommend([same, newer], kept, ProjectSignals(season="2026/27"))
    status = {r.candidate.path: r.status for r in recs}
    assert status == {"x/03_pck/hornito.webp": "duplicate", "y/03_pck/hornito.webp": "new_version"}


def test_store_round_trips_and_copies_once(tmp_path: Path) -> None:
    store = JsonVaultStore(tmp_path / "vault")
    src = tmp_path / "logo.png"
    src.write_bytes(b"\x89PNG fake")
    file, sha = store.copy_in(src, VaultKind.LOGO, "aldi")
    assert store.copy_in(src, VaultKind.LOGO, "aldi") == (file, sha)
    entry = VaultEntry(key="logo:aldi", kind=VaultKind.LOGO, entity="ALDI Süd", file=file,
                       sha256=sha, aliases=("ALDI",))  # fmt: skip
    store.save([entry])
    assert store.load() == [entry]
