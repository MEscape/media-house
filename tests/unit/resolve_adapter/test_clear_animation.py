"""A changed camera plan rebuilds the clip's Fusion composition instead of stacking another."""

from pathlib import Path

import pytest

from tests.unit.resolve_adapter.test_backend import connected


class _Item:
    def __init__(self, comps: list[str]) -> None:
        self.comps = comps

    def GetFusionCompNameList(self) -> list[str]:  # noqa: N802
        return list(self.comps)

    def DeleteFusionCompByName(self, name: str) -> bool:  # noqa: N802
        self.comps.remove(name)
        return True


def test_every_fusion_composition_of_the_clip_is_removed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    be, _ = connected(tmp_path)
    item = _Item(["Composition 1", "Composition 2"])
    monkeypatch.setattr(be, "_find_item", lambda _id: item)

    assert be.clear_animation("item-1") is True
    assert item.comps == []


def test_a_clip_without_compositions_is_already_clear(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    be, _ = connected(tmp_path)
    monkeypatch.setattr(be, "_find_item", lambda _id: _Item([]))

    assert be.clear_animation("item-1") is True
