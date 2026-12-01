"""Local Emoji Asset Catalog port and DTOs (backed by MediaHouseAssets/emoji)."""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from media_house.modules.media_library.domain.emoji_index import (
    EmojiAssetEntry,
    EmojiIndex,
    EmojiSearchHit,
)


@dataclass(frozen=True, slots=True, kw_only=True)
class EmojiAssetFile:
    """Resolved local image file for an indexed emoji asset, ready for rendering."""

    entry: EmojiAssetEntry
    path: Path
    checksum: str


class EmojiCatalog(Protocol):
    """Read-only indexed access to the high-resolution local emoji asset library."""

    @property
    def root(self) -> Path: ...

    def index(self) -> EmojiIndex: ...

    def get(self, glyph_or_code: str) -> EmojiAssetEntry | None: ...

    def resolve_file(self, glyph_or_code: str) -> EmojiAssetFile | None:
        """Resolve the local transparent PNG path and cached sha256 checksum, or ``None``."""
        ...

    def search(
        self,
        query: str,
        *,
        category: str | None = None,
        limit: int = 12,
    ) -> tuple[EmojiSearchHit, ...]: ...
