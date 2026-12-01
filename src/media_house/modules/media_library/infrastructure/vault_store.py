"""Vault adapters: the vault folder with its ``library.json`` index, and the file reader the
recommender uses (picture size, alpha, plain background).

The index is external data (the owner may edit it by hand): it is validated with pydantic, extra
fields are kept out, a file outside the vault folder is refused. Writes are atomic (temp file +
replace), so a crash never leaves a half-written index.
"""

import hashlib
import json
import os
import shutil
import tempfile
from collections.abc import Sequence
from pathlib import Path, PurePosixPath

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from media_house.modules.media_library.domain.vault import (
    Candidate,
    VaultEntry,
    VaultKind,
    entity_of_file,
)
from media_house.shared.errors import InfrastructureError

INDEX_FILE = "library.json"
#: Default vault folder: beside the owner's sound library (``MediaHouseAssets/manifest.json``).
DEFAULT_VAULT = Path("~") / "Documents" / "MediaHouseAssets" / "library"

_IMAGE = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff", ".svg"}
_VIDEO = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v", ".mxf"}
_AUDIO = {".wav", ".mp3", ".flac", ".ogg", ".m4a", ".aac", ".aif", ".aiff"}


class _Entry(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    key: str = Field(min_length=1)
    kind: VaultKind
    entity: str = ""
    file: str = Field(min_length=1)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    aliases: list[str] = Field(default_factory=list)
    brand: str = ""
    era: str = ""
    tags: list[str] = Field(default_factory=list)
    licence: str = ""
    source: str = ""
    credit: str = ""
    commercial_use: bool | None = None
    notes: str = ""
    added: str = ""
    uses: int = Field(default=0, ge=0)
    last_used: str = ""
    prepared: list[str] = Field(default_factory=list)

    @field_validator("file")
    @classmethod
    def _inside(cls, v: str) -> str:
        p = PurePosixPath(v.replace("\\", "/"))
        if p.is_absolute() or ".." in p.parts:
            raise ValueError("file must be inside the vault folder")
        return str(p)


class _Index(BaseModel):
    model_config = ConfigDict(extra="ignore")
    version: int = 1
    entries: list[_Entry] = Field(default_factory=list)


def vault_root(configured: str = "") -> Path:
    """The configured vault folder (``library.vault_dir``), else the default."""
    return Path(configured).expanduser() if configured.strip() else DEFAULT_VAULT.expanduser()


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class JsonVaultStore:
    """``<root>/library.json`` plus ``<root>/<kind>/<file>``."""

    def __init__(self, root: Path) -> None:
        self._root = root

    @property
    def root(self) -> Path:
        return self._root

    def load(self) -> list[VaultEntry]:
        index = self._root / INDEX_FILE
        if not index.is_file():
            return []
        try:
            data = _Index.model_validate_json(index.read_bytes())
        except ValidationError as exc:
            raise InfrastructureError(
                f"invalid vault index {index}: {exc}",
                user_message="Die Asset-Bibliothek (library.json) ist beschädigt.",
                details={"index": str(index)},
            ) from exc
        return [
            VaultEntry(
                key=e.key, kind=e.kind, entity=e.entity, file=e.file, sha256=e.sha256,
                aliases=tuple(e.aliases), brand=e.brand, era=e.era, tags=tuple(e.tags),
                licence=e.licence, source=e.source, credit=e.credit,
                commercial_use=e.commercial_use,
                notes=e.notes, added=e.added, uses=e.uses, last_used=e.last_used,
                prepared=tuple(e.prepared),
            )
            for e in data.entries
        ]  # fmt: skip

    def save(self, entries: Sequence[VaultEntry]) -> None:
        self._root.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": 1,
            "description": "Media House asset vault: assets kept for reuse across projects. "
            "Edit by hand or with scripts/asset_vault.py.",
            "entries": [
                {
                    "key": e.key, "kind": e.kind.value, "entity": e.entity, "file": e.file,
                    "sha256": e.sha256, "aliases": list(e.aliases), "brand": e.brand, "era": e.era,
                    "tags": list(e.tags), "licence": e.licence, "source": e.source,
                    "credit": e.credit,
                    "commercial_use": e.commercial_use, "notes": e.notes, "added": e.added,
                    "uses": e.uses, "last_used": e.last_used, "prepared": list(e.prepared),
                }
                for e in sorted(entries, key=lambda e: e.key)
            ],
        }  # fmt: skip
        fd, tmp = tempfile.mkstemp(dir=self._root, prefix=".library-", suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
            Path(tmp).replace(self._root / INDEX_FILE)
        except OSError as exc:
            Path(tmp).unlink(missing_ok=True)
            raise InfrastructureError(
                f"cannot write vault index: {exc}",
                user_message="Die Asset-Bibliothek konnte nicht gespeichert werden.",
            ) from exc

    def copy_in(self, source: Path, kind: VaultKind, name: str) -> tuple[str, str]:
        sha = sha256_of(source)
        folder = self._root / kind.value
        folder.mkdir(parents=True, exist_ok=True)
        ext = source.suffix.lower()
        target = folder / f"{name}{ext}"
        n = 2
        while target.exists() and sha256_of(target) != sha:
            target = folder / f"{name}-{n}{ext}"
            n += 1
        if not target.exists():
            try:
                shutil.copy2(source, target)
            except OSError as exc:
                raise InfrastructureError(
                    f"cannot copy {source} into the vault: {exc}",
                    user_message="Datei konnte nicht in die Asset-Bibliothek kopiert werden.",
                ) from exc
        return target.relative_to(self._root).as_posix(), sha

    def path(self, file: str) -> Path:
        return self._root / file


class FileCandidateReader:
    """Facts of a project file from its bytes: kind by extension, picture size, alpha, whether
    the border is one plain colour (a packshot on white cuts out cleanly)."""

    def read(self, path: Path, role: str) -> Candidate | None:
        ext = path.suffix.lower()
        media = (
            "image" if ext in _IMAGE else "video" if ext in _VIDEO
            else "audio" if ext in _AUDIO else ""
        )  # fmt: skip
        if not media:
            return None
        width = height = 0
        alpha = plain = False
        if media == "image" and ext != ".svg":
            width, height, alpha, plain = _picture(path)
        return Candidate(
            path=str(path),
            name=entity_of_file(path.stem),
            role=role,
            media=media,
            width=width,
            height=height,
            has_alpha=alpha,
            plain_background=plain,
            sha256=sha256_of(path),
        )


def _picture(path: Path) -> tuple[int, int, bool, bool]:
    from PIL import Image

    try:
        with Image.open(path) as im:
            w, h = im.size
            alpha = False
            if im.mode in {"RGBA", "LA"}:
                low, _ = im.getchannel("A").getextrema()
                alpha = int(low) < 250  # type: ignore[arg-type]
            small = im.convert("RGB").resize((64, 64))
    except OSError:
        return 0, 0, False, False
    raw = small.tobytes()

    def px(x: int, y: int) -> tuple[int, int, int]:
        i = (y * 64 + x) * 3
        return raw[i], raw[i + 1], raw[i + 2]

    border = [px(x, y) for x in range(64) for y in (0, 63)]
    border += [px(x, y) for y in range(64) for x in (0, 63)]
    first = border[0]
    plain = all(max(abs(a - b) for a, b in zip(c, first, strict=True)) < 18 for c in border)
    return w, h, alpha, plain
