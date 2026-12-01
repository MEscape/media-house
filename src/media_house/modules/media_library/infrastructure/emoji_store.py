"""Filesystem-backed EmojiCatalog reading ``MediaHouseAssets/emoji/index.json``.

External JSON data is strictly validated with pydantic. The index and per-file SHA-256
checksums are cached in memory for fast preloading and deterministic rendering fingerprints.
When the asset directory does not exist (e.g. isolated unit tests), the store degrades
cleanly to an empty index instead of raising.
"""

import hashlib
from pathlib import Path, PurePosixPath

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from media_house.modules.media_library.application.emoji_catalog import EmojiAssetFile
from media_house.modules.media_library.domain.emoji_index import (
    EmojiAssetEntry,
    EmojiIndex,
    EmojiSearchHit,
)
from media_house.shared.logging import get_logger

_log = get_logger(__name__)

INDEX_FILE = "index.json"
DEFAULT_EMOJI_DIR = Path("~") / "Documents" / "MediaHouseAssets" / "emoji"


class _EmojiRow(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    id: str = ""
    emoji: str = Field(min_length=1)
    unicode: str = ""
    code: str = Field(min_length=1)
    name: str = ""
    display_name: str = ""
    group: str = "Objects"
    category: str = "OBJECT"
    keywords: list[str] = Field(default_factory=list)
    keywords_de: list[str] = Field(default_factory=list)
    semantic_description: str = ""
    file: str = Field(min_length=1)
    source: str = "microsoft/fluentui-emoji"
    license: str = "MIT"
    resolution: tuple[int, int] = (256, 256)
    formats: list[str] = Field(default_factory=lambda: ["png"])
    style: str = "fluent3d"
    default_animation: str = "throw_in"

    @field_validator("file")
    @classmethod
    def _safe_relative(cls, value: str) -> str:
        p = PurePosixPath(value.replace("\\", "/"))
        if p.is_absolute() or ".." in p.parts:
            raise ValueError("emoji asset path must stay inside the emoji directory")
        return str(p)


class _EmojiIndexDoc(BaseModel):
    model_config = ConfigDict(extra="ignore")

    set: str = "Fluent Emoji 3D"
    style: str = "fluent3d"
    source: str = "microsoft/fluentui-emoji"
    license: str = "MIT"
    licence: str = ""
    emojis: list[_EmojiRow] = Field(default_factory=list)


def emoji_root(configured_emoji_dir: str = "", configured_vault_dir: str = "") -> Path:
    """Resolve local emoji folder: explicit setting, else sibling of vault, else default."""
    if configured_emoji_dir.strip():
        return Path(configured_emoji_dir).expanduser()
    if configured_vault_dir.strip():
        candidate = Path(configured_vault_dir).expanduser().parent / "emoji"
        if candidate.is_dir():
            return candidate
    return DEFAULT_EMOJI_DIR.expanduser()


class LocalEmojiCatalog:
    """Cached ``EmojiCatalog`` reading ``<root>/index.json`` and ``<root>/<file>``."""

    def __init__(self, root: Path) -> None:
        self._root = root
        self._cached_mtime: float | None = None
        self._cached_index: EmojiIndex | None = None
        self._checksums: dict[Path, str] = {}

    @property
    def root(self) -> Path:
        return self._root

    def index(self) -> EmojiIndex:
        index_path = self._root / INDEX_FILE
        if not index_path.is_file():
            return EmojiIndex(())
        try:
            mtime = index_path.stat().st_mtime
        except OSError:
            return EmojiIndex(())
        if self._cached_index is not None and self._cached_mtime == mtime:
            return self._cached_index
        try:
            doc = _EmojiIndexDoc.model_validate_json(index_path.read_bytes())
        except (OSError, ValidationError) as exc:
            _log.warning("Failed to load emoji index", path=str(index_path), error=str(exc))
            return EmojiIndex(())
        doc_license = doc.license or doc.licence or "MIT"
        entries: list[EmojiAssetEntry] = []
        for row in doc.emojis:
            code = row.code.strip().lower()
            entries.append(
                EmojiAssetEntry(
                    asset_id=row.id or f"{row.style or doc.style}:{code}",
                    emoji=row.emoji,
                    unicode=row.unicode
                    or " ".join(f"U+{part.upper()}" for part in code.split("-")),
                    code=code,
                    name=row.name,
                    display_name=row.display_name or row.name.title() or code.upper(),
                    group=row.group,
                    category=row.category or "OBJECT",
                    keywords=tuple(row.keywords),
                    keywords_de=tuple(row.keywords_de),
                    semantic_description=row.semantic_description,
                    relative_path=row.file,
                    source=row.source or doc.source,
                    license=row.license or doc_license,
                    resolution=row.resolution,
                    formats=tuple(row.formats) or ("png",),
                    style=row.style or doc.style,
                    default_animation=row.default_animation or "throw_in",
                )
            )
        self._cached_index = EmojiIndex(entries)
        self._cached_mtime = mtime
        return self._cached_index

    def get(self, glyph_or_code: str) -> EmojiAssetEntry | None:
        return self.index().get(glyph_or_code)

    def resolve_file(self, glyph_or_code: str) -> EmojiAssetFile | None:
        entry = self.get(glyph_or_code)
        if entry is None or not entry.relative_path:
            return None
        path = (self._root / entry.relative_path).resolve()
        try:
            path.relative_to(self._root.resolve())
        except ValueError:
            return None
        if not path.is_file():
            return None
        checksum = self._checksums.get(path)
        if checksum is None:
            try:
                checksum = hashlib.sha256(path.read_bytes()).hexdigest()
            except OSError:
                return None
            self._checksums[path] = checksum
        return EmojiAssetFile(entry=entry, path=path, checksum=checksum)

    def search(
        self,
        query: str,
        *,
        category: str | None = None,
        limit: int = 12,
    ) -> tuple[EmojiSearchHit, ...]:
        return self.index().search(query, category=category, limit=limit)
