"""The asset vault use cases: keep assets for the long term, find them, recommend new ones.

The vault's files and index live in ONE folder outside any application home (by default
``~/Documents/MediaHouseAssets/library``, beside the sound library), so they survive a deleted or
new home and every project sees the same assets. A home's media library holds a tagged copy of
each entry (``sync``): the pipeline, the cut-out cache and the UI work on library asset ids as
usual. Nothing in a project folder is ever moved or changed: ``add`` copies.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from media_house.modules.media_library.application.dto import ImportResultDto, MediaAssetDto
from media_house.modules.media_library.application.ports import ClipFetcher
from media_house.modules.media_library.domain.values import JsonValue
from media_house.modules.media_library.domain.vault import (
    KNOWN_BRANDS,
    VAULT_METADATA_KEY,
    Candidate,
    Hit,
    ProjectSignals,
    Recommendation,
    VaultEntry,
    VaultKind,
    VaultQuery,
    entity_of_file,
    fold,
    recommend,
    search,
    signals_from_text,
    slug,
)
from media_house.shared.errors import Err, Ok, Result, ValidationError


class VaultStore(Protocol):
    """The vault folder: files plus a JSON index. Raises ``InfrastructureError`` on I/O faults."""

    @property
    def root(self) -> Path: ...

    def load(self) -> list[VaultEntry]: ...

    def save(self, entries: Sequence[VaultEntry]) -> None: ...

    def copy_in(self, source: Path, kind: VaultKind, name: str) -> tuple[str, str]:
        """Copy ``source`` below the vault (``<kind>/<name><ext>``); returns (relative file,
        sha256). An identical file already there is reused."""
        ...

    def path(self, file: str) -> Path: ...


class _Library(Protocol):
    """The part of ``MediaLibrary`` the vault needs (kept local: ``contracts`` re-exports the
    vault, so importing ``MediaLibrary`` here would be a cycle)."""

    def import_file(
        self,
        path: Path,
        *,
        display_name: str | None = ...,
        tags: Sequence[str] = ...,
        metadata: Mapping[str, JsonValue] | None = ...,
    ) -> Result[ImportResultDto, Any]: ...

    def find_by_checksum(self, checksum: str) -> MediaAssetDto | None: ...

    def add_tags(self, asset_id: str, tags: Sequence[str]) -> Result[MediaAssetDto, Any]: ...

    def update_metadata(
        self, asset_id: str, patch: Mapping[str, JsonValue]
    ) -> Result[MediaAssetDto, Any]: ...


class CandidateReader(Protocol):
    """Reads a project file's facts for the recommender (size, alpha, plain background, text)."""

    def read(self, path: Path, role: str) -> Candidate | None: ...


#: Folder suffixes of the project convention (``03_pck`` -> ``pck``).
def role_of(folder: str) -> str:
    _, _, suffix = folder.partition("_")
    return suffix.casefold() if suffix else ""


@dataclass(frozen=True, slots=True)
class AddToVault:
    path: Path
    kind: VaultKind
    entity: str = ""
    aliases: tuple[str, ...] = ()
    brand: str = ""
    era: str = ""
    tags: tuple[str, ...] = ()
    licence: str = ""
    source: str = ""
    commercial_use: bool | None = None
    notes: str = ""
    credit: str = ""


def _aliases(entity: str, brand: str, given: Iterable[str]) -> tuple[str, ...]:
    out = list(given)
    words = entity.split()
    if len(words) > 1 and fold(words[0]) in {fold(b) for b in (*KNOWN_BRANDS, brand) if b}:
        out.append(" ".join(words[1:]))
    if fold(entity).endswith(" sued") or fold(entity).endswith(" nord"):
        out.append(words[0])  # "ALDI Sued" is spoken "ALDI Süd" and often just "ALDI"
        out.append(entity.replace("Sued", "Süd"))
    return tuple(dict.fromkeys(a for a in out if a and fold(a) != fold(entity)))


class AssetVault:
    """Add, find, sync and recommend vault assets."""

    def __init__(
        self,
        store: VaultStore,
        library: _Library,
        reader: CandidateReader,
        fetcher: ClipFetcher | None = None,
    ) -> None:
        self._store = store
        self._library = library
        self._reader = reader
        self._fetcher = fetcher

    @property
    def root(self) -> Path:
        return self._store.root

    def entries(self) -> list[VaultEntry]:
        return self._store.load()

    def search(self, query: VaultQuery) -> list[Hit]:
        return search(self._store.load(), query)

    # --- writing -------------------------------------------------------------------------
    def add(self, command: AddToVault) -> Result[VaultEntry, ValidationError]:
        if not command.path.is_file():
            return Err(ValidationError(f"not a file: {command.path}", user_message="Datei fehlt."))
        entity = command.entity or entity_of_file(command.path.stem)
        brand = command.brand or next(
            (b for b in KNOWN_BRANDS if fold(entity).split()[:1] == [fold(b)]), ""
        )
        name = slug(f"{entity} {command.era}".strip()) or slug(command.path.stem)
        file, sha = self._store.copy_in(command.path, command.kind, name)
        entries = self._store.load()
        same = next((e for e in entries if e.sha256 == sha), None)
        entry = VaultEntry(
            key=same.key if same else self._key(entries, command.kind, name),
            kind=command.kind,
            entity=entity,
            file=file,
            sha256=sha,
            aliases=_aliases(entity, brand, command.aliases),
            brand=brand,
            era=command.era,
            tags=tuple(dict.fromkeys(command.tags)),
            licence=command.licence,
            source=command.source or str(command.path),
            credit=command.credit,
            commercial_use=command.commercial_use,
            notes=command.notes,
            added=same.added if same else datetime.now(UTC).date().isoformat(),
            uses=same.uses if same else 0,
            last_used=same.last_used if same else "",
        )
        self._store.save([e for e in entries if e.sha256 != sha] + [entry])
        self._import(entry)
        return Ok(entry)

    def add_clip(
        self,
        url: str,
        *,
        entity: str,
        start: float | None = None,
        end: float | None = None,
        tags: Sequence[str] = (),
        aliases: Sequence[str] = (),
        era: str = "",
    ) -> Result[VaultEntry, ValidationError]:
        """Fetch a third-party video by URL, cut ``start``..``end`` (seconds), keep it in the vault
        as footage with its creator as the credit; it is then found by name like any vault asset."""
        if self._fetcher is None:
            return Err(
                ValidationError("no clip fetcher is configured", user_message="Clip-Abruf fehlt.")
            )
        fetched = self._fetcher.fetch(url, start, end)
        if isinstance(fetched, Err):
            return fetched
        clip = fetched.value
        return self.add(
            AddToVault(
                path=clip.path,
                kind=VaultKind.FOOTAGE,
                entity=entity,
                aliases=tuple(aliases),
                era=era,
                tags=("third-party", *tags),
                licence="third party: used with a visible credit, rights holder not asked",
                source=url,
                commercial_use=None,
                notes=clip.title,
                credit=clip.creator,
            )
        )

    def update(self, key: str, **changes: object) -> Result[VaultEntry, ValidationError]:
        entries = self._store.load()
        old = next((e for e in entries if e.key == key), None)
        if old is None:
            return Err(ValidationError(f"no vault entry {key}", user_message="Eintrag fehlt."))
        new = replace(old, **changes)  # type: ignore[arg-type]
        self._store.save([new if e.key == key else e for e in entries])
        self._import(new)
        return Ok(new)

    def remove(self, key: str) -> bool:
        """Drop an entry from the index (its file stays in the vault folder: nothing is
        deleted that a person did not delete by hand)."""
        entries = self._store.load()
        kept = [e for e in entries if e.key != key]
        if len(kept) == len(entries):
            return False
        self._store.save(kept)
        return True

    def record_use(self, keys: Iterable[str]) -> None:
        wanted = set(keys)
        if not wanted:
            return
        today = datetime.now(UTC).date().isoformat()
        entries = self._store.load()
        self._store.save(
            [
                replace(e, uses=e.uses + 1, last_used=today) if e.key in wanted else e
                for e in entries
            ]
        )

    # --- the home's library ----------------------------------------------------------------
    def sync(self) -> dict[str, str]:
        """Every entry as a tagged asset of this home's library: vault key -> asset id. Content
        already imported is found by checksum (no second copy)."""
        out: dict[str, str] = {}
        for e in self._store.load():
            if (asset_id := self._import(e)) is not None:
                out[e.key] = asset_id
        return out

    def _import(self, e: VaultEntry) -> str | None:
        path = self._store.path(e.file)
        if not path.is_file():
            return None
        meta: dict[str, JsonValue] = {VAULT_METADATA_KEY: _entry_json(e)}
        if e.kind is VaultKind.REACTION:
            meta["reaction"] = {**e.reaction_metadata(), "labels": []}
        found = self._library.find_by_checksum(e.sha256)
        if found is None:
            made = self._library.import_file(
                path, display_name=e.entity, tags=e.library_tags(), metadata=meta
            )
            return made.value.asset.id if isinstance(made, Ok) else None
        self._library.add_tags(found.id, e.library_tags())
        self._library.update_metadata(found.id, meta)
        return found.id

    # --- recommendations -------------------------------------------------------------------
    def scan(self, folder: Path, *, skip: Sequence[str] = ("12_yt-referenz",)) -> list[Candidate]:
        """Candidates of a project folder (``NN_role`` sub-folders; others have no role)."""
        out: list[Candidate] = []
        for path in sorted(folder.rglob("*")):
            if not path.is_file() or any(s in path.parts for s in skip):
                continue
            rel = path.relative_to(folder)
            role = role_of(rel.parts[0]) if len(rel.parts) > 1 else ""
            if (c := self._reader.read(path, role)) is not None:
                out.append(c)
        return out

    def recommend(
        self,
        folder: Path,
        *,
        text: str = "",
        season: str = "",
        brands: Sequence[str] = (),
    ) -> list[Recommendation]:
        """Which files of ``folder`` deserve a place in the vault, best first, with reasons.
        ``text``: the script and/or transcript (how often each entity is named, compared)."""
        candidates = self.scan(folder)
        kept = self._store.load()
        known_brands = {*brands, *(e.brand for e in kept if e.brand)}
        known_brands |= {c.name for c in candidates if c.role == "gfx" and c.media == "image"}
        signals: ProjectSignals = signals_from_text(
            text, [c.name for c in candidates], brands=known_brands, season=season
        )
        return recommend(candidates, kept, signals)

    def accept(self, picks: Iterable[Recommendation]) -> list[VaultEntry]:
        out: list[VaultEntry] = []
        for r in picks:
            made = self.add(
                AddToVault(
                    path=Path(r.candidate.path),
                    kind=r.kind,
                    entity=r.entity,
                    brand=r.brand,
                    era=r.era,
                    notes="; ".join(r.reasons),
                )
            )
            if isinstance(made, Ok):
                out.append(made.value)
        return out

    @staticmethod
    def _key(entries: Sequence[VaultEntry], kind: VaultKind, name: str) -> str:
        base = f"{kind.value}:{name}"
        taken = {e.key for e in entries}
        if base not in taken:
            return base
        n = 2
        while f"{base}-{n}" in taken:
            n += 1
        return f"{base}-{n}"


def _entry_json(e: VaultEntry) -> dict[str, JsonValue]:
    return {
        "key": e.key,
        "kind": e.kind.value,
        "entity": e.entity,
        "aliases": list(e.aliases),
        "brand": e.brand,
        "era": e.era,
        "licence": e.licence,
        "commercial_use": e.commercial_use,
    }


def entry_from_metadata(metadata: Mapping[str, JsonValue]) -> Mapping[str, JsonValue] | None:
    """The vault part of a library asset's metadata, if it has one."""
    v = metadata.get(VAULT_METADATA_KEY)
    return v if isinstance(v, dict) else None
