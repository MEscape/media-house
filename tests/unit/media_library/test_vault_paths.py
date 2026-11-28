"""Vault defaults preserve the existing location without requiring an OS profile for overrides."""

import os
from pathlib import Path

import pytest

from media_house.modules.media_library.infrastructure.vault_store import vault_root


def test_explicit_vault_does_not_resolve_an_operating_system_home(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unavailable() -> Path:
        raise RuntimeError("No OS user profile in this isolated process")

    monkeypatch.setattr(Path, "home", unavailable)
    assert vault_root(str(tmp_path)) == tmp_path


def test_default_vault_location_preserves_existing_user_data(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("USERPROFILE" if os.name == "nt" else "HOME", str(tmp_path))
    assert vault_root() == tmp_path / "Documents" / "MediaHouseAssets" / "library"
