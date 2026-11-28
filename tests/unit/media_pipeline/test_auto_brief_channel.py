"""One shared brand folder gives every video its intro and outro; a project's own wins."""

from pathlib import Path

from media_house.modules.media_pipeline.application.auto_brief import (
    AutoBriefCommand,
    _shared_channel,
)
from media_house.modules.media_pipeline.application.executors import StageSettings
from media_house.modules.media_pipeline.domain.auto_brief import Role


def _command(files: tuple[Path, ...], channel_dir: Path | None) -> AutoBriefCommand:
    return AutoBriefCommand(
        files=files, recordings=(), settings=StageSettings(), channel_dir=channel_dir
    )


def test_a_project_without_bookends_gets_the_shared_ones(tmp_path: Path) -> None:
    brand = tmp_path / "brand"
    brand.mkdir()
    for name in ("mesc_intro.mov", "mesc_outro.mov", "banner.png"):
        (brand / name).write_bytes(b"x")
    got = _shared_channel(_command((), brand))
    assert [(p.name, role) for p, role in got] == [
        ("mesc_intro.mov", Role.CHANNEL),
        ("mesc_outro.mov", Role.CHANNEL),
    ]


def test_the_projects_own_intro_wins_and_the_missing_outro_is_filled(tmp_path: Path) -> None:
    brand = tmp_path / "brand"
    brand.mkdir()
    for name in ("mesc_intro.mov", "mesc_outro.mov"):
        (brand / name).write_bytes(b"x")
    own = tmp_path / "proj" / "06_gfx" / "my_intro.mp4"
    own.parent.mkdir(parents=True)
    own.write_bytes(b"x")
    got = _shared_channel(_command((own,), brand))
    assert [p.name for p, _ in got] == ["mesc_outro.mov"]


def test_no_shared_folder_means_nothing_extra(tmp_path: Path) -> None:
    assert _shared_channel(_command((), None)) == []
    assert _shared_channel(_command((), tmp_path / "missing")) == []
