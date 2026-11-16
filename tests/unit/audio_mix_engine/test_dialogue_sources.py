"""A selected dialogue source replaces the recording for its dialogue clips, and nothing else."""

from pathlib import Path

from media_house.modules.audio_mix_engine.application.sources import DialogueSource, SoundFiles
from media_house.modules.audio_mix_engine.domain.spec import SourceRef
from media_house.shared.errors import Err, Ok, ValidationError
from tests.support.asset_dto import make_asset


class Library:
    def __init__(self, files: dict[str, Path]) -> None:
        self.files = files

    def get(self, asset_id: str) -> object:
        if asset_id not in self.files:
            return Err(ValidationError(f"unknown {asset_id}"))
        return Ok(make_asset(asset_id, checksum=asset_id * 4))

    def local_path(self, asset_id: str) -> object:
        found = self.files.get(asset_id)
        return Ok(found) if found else Err(ValidationError(f"unknown {asset_id}"))


def ref(source_id: str, asset_id: str) -> SourceRef:
    return SourceRef(source_id, asset_id, asset_id, "original", source_id, 48_000, 2, None, True)


def files(tmp_path: Path, *ids: str) -> dict[str, Path]:
    made = {}
    for asset_id in ids:
        made[asset_id] = tmp_path / f"{asset_id}.wav"
        made[asset_id].write_bytes(b"x")
    return made


def test_dialogue_plays_the_selected_derived_asset_with_its_own_checksum(tmp_path: Path) -> None:
    library = Library(files(tmp_path, "rec", "enh", "song"))
    chosen = (DialogueSource("rec", "enh", "accepted"),)

    found = SoundFiles(library).resolve(  # type: ignore[arg-type]
        [ref("rec", "rec"), ref("song", "song")], chosen, frozenset({"rec"})
    )

    assert found["rec"].path == tmp_path / "enh.wav"
    assert found["rec"].checksum == "enh" * 4  # stems made from the recording are not reused
    assert found["rec"].played_asset_id == "enh" and found["rec"].exists
    assert found["song"].path == tmp_path / "song.wav" and found["song"].played_asset_id is None


def test_a_recording_not_played_as_dialogue_keeps_its_own_sound(tmp_path: Path) -> None:
    library = Library(files(tmp_path, "rec", "enh"))

    found = SoundFiles(library).resolve(  # type: ignore[arg-type]
        [ref("rec", "rec")], (DialogueSource("rec", "enh"),), frozenset()
    )

    assert found["rec"].path == tmp_path / "rec.wav" and found["rec"].played_asset_id is None


def test_a_vanished_derived_asset_is_unavailable_not_silently_swapped(tmp_path: Path) -> None:
    library = Library(files(tmp_path, "rec"))

    found = SoundFiles(library).resolve(  # type: ignore[arg-type]
        [ref("rec", "rec")], (DialogueSource("rec", "gone"),), frozenset({"rec"})
    )

    assert not found["rec"].exists and found["rec"].played_asset_id == "gone"
