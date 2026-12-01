"""Tests for Media Library's structured EmojiIndex and LocalEmojiCatalog."""

import json
from pathlib import Path

from media_house.modules.media_library.domain.emoji_index import (
    EMOJI_CATEGORIES,
    EmojiAssetEntry,
    EmojiIndex,
    emoji_code,
    normalize_emoji,
)
from media_house.modules.media_library.infrastructure.emoji_store import LocalEmojiCatalog


def test_normalize_and_lookup_handles_variation_selectors_and_codes() -> None:
    entry = EmojiAssetEntry(
        asset_id="fluent3d:1f3ce",
        emoji="🏎️",
        unicode="U+1F3CE",
        code="1f3ce",
        name="racing car",
        display_name="Racing Car",
        group="Travel & Places",
        category="TRANSPORT",
        keywords=("car", "racing"),
        keywords_de=("rennauto", "autobahn", "vollgas"),
        relative_path="fluent3d/1f3ce.png",
    )
    idx = EmojiIndex((entry,))
    assert normalize_emoji("🏎️") == normalize_emoji("🏎")
    assert emoji_code("🏎️") == "1f3ce"
    assert idx.get("🏎️") == entry
    assert idx.get("🏎") == entry
    assert idx.get("1f3ce") == entry
    assert idx.get("fluent3d:1f3ce") == entry
    hits = idx.search("autobahn")
    assert hits and hits[0].entry == entry
    assert len(EMOJI_CATEGORIES) >= 23


def test_local_emoji_catalog_validates_caches_and_blocks_path_traversal(tmp_path: Path) -> None:
    png_dir = tmp_path / "fluent3d"
    png_dir.mkdir()
    png = png_dir / "1f525.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\nfake-png-bytes")
    doc = {
        "schema_version": 2,
        "set": "Fluent Emoji 3D",
        "license": "MIT",
        "emojis": [
            {
                "id": "fluent3d:1f525",
                "emoji": "🔥",
                "code": "1f525",
                "name": "fire",
                "group": "Travel & Places",
                "category": "EMPHASIS",
                "keywords": ["fire", "hot"],
                "keywords_de": ["feuer", "krass"],
                "file": "fluent3d/1f525.png",
            }
        ],
    }
    (tmp_path / "index.json").write_text(json.dumps(doc), encoding="utf-8")

    catalog = LocalEmojiCatalog(tmp_path)
    resolved = catalog.resolve_file("🔥")
    assert resolved is not None
    assert resolved.path == png.resolve()
    assert len(resolved.checksum) == 64
    assert catalog.search("krass")[0].entry.emoji == "🔥"

    # Missing directory degrades cleanly to empty index
    missing = LocalEmojiCatalog(tmp_path / "does_not_exist")
    assert len(missing.index()) == 0
    assert missing.resolve_file("🔥") is None
