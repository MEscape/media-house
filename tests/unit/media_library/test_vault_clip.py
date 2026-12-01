"""A clip fetched by URL is kept in the vault as footage, its creator as the credit."""

from pathlib import Path

from media_house.modules.media_library.application.ports import FetchedClip
from media_house.modules.media_library.application.vault import AssetVault
from media_house.modules.media_library.domain.vault import VaultKind
from media_house.modules.media_library.infrastructure.vault_store import (
    FileCandidateReader,
    JsonVaultStore,
)
from media_house.shared.errors import Err, Ok, Result, ValidationError


class _Library:
    """Only what the vault calls: imports are refused (no home needed)."""

    def import_file(self, path: Path, **_: object) -> object:
        return object()

    def find_by_checksum(self, checksum: str) -> None:
        return None

    def add_tags(self, asset_id: str, tags: object) -> object:
        return object()

    def update_metadata(self, asset_id: str, patch: object) -> object:
        return object()


class _Fetcher:
    def __init__(self, source: Path) -> None:
        self.source = source
        self.asked: list[tuple[str, float | None, float | None]] = []

    def fetch(
        self, url: str, start: float | None, end: float | None
    ) -> Result[FetchedClip, ValidationError]:
        self.asked.append((url, start, end))
        return Ok(FetchedClip(self.source, "Hammer Single Shots", "Roeder Feuerwerk", url, 3.6))


class _Broken:
    def fetch(
        self, url: str, start: float | None, end: float | None
    ) -> Result[FetchedClip, ValidationError]:
        return Err(ValidationError("offline", user_message="Der Clip konnte nicht geladen werden."))


def _vault(tmp_path: Path, fetcher: object) -> AssetVault:
    return AssetVault(
        JsonVaultStore(tmp_path / "vault"),
        _Library(),  # type: ignore[arg-type]
        FileCandidateReader(),
        fetcher,  # type: ignore[arg-type]
    )


def test_a_fetched_clip_is_kept_as_footage_with_its_creator_as_credit(tmp_path: Path) -> None:
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"not really a video")
    fetcher = _Fetcher(clip)
    vault = _vault(tmp_path, fetcher)

    made = vault.add_clip("https://example.org/v", entity="Gaoo Hammer", start=18.6, end=22.2)

    assert isinstance(made, Ok)
    entry = made.value
    assert entry.kind is VaultKind.FOOTAGE
    assert entry.credit == "Roeder Feuerwerk" and entry.source == "https://example.org/v"
    assert "third-party" in entry.tags and entry.commercial_use is None  # not cleared: said so
    assert fetcher.asked == [("https://example.org/v", 18.6, 22.2)]
    # the credit survives the index file
    again = _vault(tmp_path, fetcher).entries()
    assert [e.credit for e in again] == ["Roeder Feuerwerk"]


def test_a_failed_fetch_keeps_nothing_and_says_why(tmp_path: Path) -> None:
    vault = _vault(tmp_path, _Broken())

    result = vault.add_clip("https://example.org/v", entity="X")

    assert isinstance(result, Err) and "geladen" in result.error.user_message
    assert vault.entries() == []
