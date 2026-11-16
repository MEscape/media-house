"""Where each file's audio stream starts on its container clock reaches every cut, and the noise
floor of an enhanced dialogue file is measured where the original was confirmed silent."""

import math
from fractions import Fraction
from pathlib import Path
from typing import Any

from media_house.modules.audio_mix_engine.application.create_spec import (
    CreateMixSpecification,
    CreateSpecCommand,
    MixConfig,
)
from media_house.modules.audio_mix_engine.application.sources import DialogueSource, SoundFiles
from media_house.modules.audio_mix_engine.domain.joins import QuietRegion, floor_db
from media_house.modules.audio_mix_engine.domain.spec import AudioMixSpecification, SourceRef
from media_house.modules.audio_mix_engine.domain.timebase import stream_sample
from media_house.modules.audio_mix_engine.domain.values import RoomTone
from media_house.shared.errors import Err, Ok, Result, ValidationError
from tests.support.asset_dto import make_asset
from tests.unit.audio_mix_engine.test_dialogue_sources import Library, files
from tests.unit.timeline_builder import fixtures as bf

RATE = 48_000


def ref(source_id: str, offset: float | None) -> SourceRef:
    return SourceRef(
        source_id, source_id, source_id, "original", source_id, RATE, 2, None, True,
        audio_offset=offset,
    )  # fmt: skip


# --- the one conversion -------------------------------------------------------------------------
def test_container_time_becomes_a_sample_of_the_stream_after_its_offset() -> None:
    assert stream_sample(Fraction(2), RATE, Fraction(1, 2)) == 72_000
    assert stream_sample(Fraction(2), RATE, Fraction(-1024, RATE)) == 97_024  # priming
    assert stream_sample(Fraction(1, 4), RATE, Fraction(1, 2)) == -12_000  # before the stream


# --- the played file's offset -------------------------------------------------------------------
def test_the_recording_plays_from_its_own_stream_offset(tmp_path: Path) -> None:
    library = Library(files(tmp_path, "rec"))

    found = SoundFiles(library).resolve([ref("rec", 0.5)])  # type: ignore[arg-type]

    assert found["rec"].audio_offset == Fraction(1, 2)


def test_an_enhancement_padded_to_the_container_origin_plays_from_zero(tmp_path: Path) -> None:
    library = Library(files(tmp_path, "rec", "enh"))
    chosen = (DialogueSource("rec", "enh", leading_pad_seconds=0.5),)

    found = SoundFiles(library).resolve(  # type: ignore[arg-type]
        [ref("rec", 0.5)], chosen, frozenset({"rec"})
    )

    assert found["rec"].played_asset_id == "enh" and found["rec"].audio_offset == 0


def test_an_unpadded_enhancement_keeps_the_streams_offset(tmp_path: Path) -> None:
    # a stream starting before the origin is not padded: the enhancement starts where it does
    library = Library(files(tmp_path, "rec", "enh"))

    found = SoundFiles(library).resolve(  # type: ignore[arg-type]
        [ref("rec", -1024 / RATE)], (DialogueSource("rec", "enh"),), frozenset({"rec"})
    )

    assert found["rec"].audio_offset == Fraction(-1024, RATE)


def test_an_unknown_offset_stays_unknown(tmp_path: Path) -> None:
    library = Library(files(tmp_path, "rec", "enh"))

    found = SoundFiles(library).resolve(  # type: ignore[arg-type]
        [ref("rec", None)], (DialogueSource("rec", "enh", leading_pad_seconds=0.5),),
        frozenset({"rec"}),
    )  # fmt: skip

    assert found["rec"].audio_offset is None


# --- the floor of a stretch ---------------------------------------------------------------------
def test_the_floor_is_the_median_level_of_its_frames() -> None:
    quiet = [0.001 * math.sin(i) for i in range(RATE // 2)]
    loud_blip = [0.5] * (RATE // 50)  # one loud frame does not move a median

    level = floor_db(quiet + loud_blip, RATE)

    assert level is not None and -64.0 < level < -62.0  # 0.001 * sin: -63 dBFS RMS
    assert floor_db([0.0] * 10, RATE) is None  # shorter than a frame


# --- the specification: offsets reused, else probed once, and enhanced floors -------------------
class Store:
    def __init__(self) -> None:
        self.cached: dict[str, float | None] = {}
        self.saved: list[dict[str, float | None]] = []

    def find_spec(self, anchor_id: str, content_hash: str) -> Result[None, Any]:
        return Ok(None)

    def save_spec(self, anchor: Any, spec: AudioMixSpecification) -> Result[Any, Any]:
        return Ok(make_asset("spec"))

    def load_levels(self, anchor_id: str, keys: list[str]) -> dict[str, float | None] | None:
        return {k: self.cached[k] for k in keys} if set(keys) <= set(self.cached) else None

    def save_levels(self, anchor: Any, values: dict[str, float | None]) -> Result[Any, Any]:
        self.saved.append(dict(values))
        self.cached.update(values)
        return Ok(make_asset("levels"))


class SpecLibrary:
    def __init__(self, tmp: Path) -> None:
        self.tmp = tmp

    def get(self, asset_id: str) -> Result[Any, Any]:
        return Ok(make_asset(asset_id, checksum=f"sha-{asset_id}"))

    def local_path(self, asset_id: str) -> Result[Path, Any]:
        path = self.tmp / f"{asset_id}.wav"
        path.write_bytes(b"x")
        return Ok(path)


class Backend:
    def __init__(self, starts: dict[str, float | None], level: float = 0.01) -> None:
        self.starts = starts
        self.level = level
        self.probed: list[str] = []
        self.excerpts: list[tuple[str, int, int]] = []

    def audio_start(self, path: Path, cancellation: Any) -> float | None:
        self.probed.append(path.stem)
        return self.starts.get(path.stem)

    def excerpt(
        self, path: Path, start: int, count: int, rate: int, cancellation: Any
    ) -> tuple[float, ...] | None:
        self.excerpts.append((path.stem, start, count))
        return tuple(self.level * (-1) ** i for i in range(count))


class Clock:
    def now(self) -> Any:
        from datetime import UTC, datetime

        return datetime(2026, 11, 16, tzinfo=UTC)


class Catalog:
    def latest(self, anchor_id: str, timeline_id: str | None = None) -> Result[None, Any]:
        return Err(ValidationError("not used"))


def creator(tmp: Path, store: Store, backend: Backend | None) -> CreateMixSpecification:
    fakes: tuple[Any, ...] = (SpecLibrary(tmp), Catalog(), store, Clock(), backend)
    return CreateMixSpecification(*fakes)


def create(
    tmp: Path, backend: Backend | None, config: MixConfig, *dialogue: DialogueSource
) -> tuple[AudioMixSpecification, Store]:
    store = Store()
    made = creator(tmp, store, backend).execute(
        CreateSpecCommand(timeline=bf.built(), config=config, dialogue_sources=dialogue)
    )
    assert isinstance(made, Ok), made
    return made.value.spec, store


def offsets(spec: AudioMixSpecification) -> dict[str, float | None]:
    return {s.source_id: s.audio_offset for s in spec.sources}


def test_inspected_offsets_are_used_and_only_the_rest_are_probed(tmp_path: Path) -> None:
    backend = Backend({"song1": 0.0, "whoosh1": 0.025})

    spec, store = create(tmp_path, backend, MixConfig(audio_offsets=(("rec1", 0.5),)))

    assert offsets(spec)["rec1"] == 0.5
    assert offsets(spec)["whoosh1"] == 0.025
    assert "rec1" not in backend.probed and sorted(backend.probed) == ["song1", "whoosh1"]
    # found again by the file's checksum: not probed twice
    again = Backend({})
    made = creator(tmp_path, store, again).execute(
        CreateSpecCommand(timeline=bf.built(), config=MixConfig(audio_offsets=(("rec1", 0.5),)))
    )
    assert isinstance(made, Ok) and again.probed == []
    assert offsets(made.value.spec)["whoosh1"] == 0.025


def test_without_inspection_or_backend_the_offset_is_unknown(tmp_path: Path) -> None:
    spec, _ = create(tmp_path, None, MixConfig())

    assert set(offsets(spec).values()) == {None}


def test_the_offset_is_part_of_what_the_specification_is(tmp_path: Path) -> None:
    early, _ = create(tmp_path, Backend({}), MixConfig(audio_offsets=(("rec1", 0.0),)))
    late, _ = create(tmp_path, Backend({}), MixConfig(audio_offsets=(("rec1", 0.5),)))

    assert early.content_hash != late.content_hash


QUIET = (("rec1", (QuietRegion(13.0, 14.0, -40.0), QuietRegion(20.0, 23.0, -70.0))),)


def test_an_enhanced_dialogue_gets_its_own_floor_in_the_originals_silences(
    tmp_path: Path,
) -> None:
    backend = Backend({}, level=0.001)  # -60 dBFS: far below the original's -40 / -70
    chosen = DialogueSource("rec1", "enh", leading_pad_seconds=0.5)

    config = MixConfig(audio_offsets=(("rec1", 0.5),), quiet_regions=QUIET)
    spec, store = create(tmp_path, backend, config, chosen)

    # the enhancement is padded to the container origin: container time is its own time
    assert backend.excerpts == [("enh", 13 * RATE, RATE), ("enh", 20 * RATE, RATE)]
    floors = [v for k, v in store.cached.items() if k.startswith("floor|")]
    assert floors and all(v is not None and abs(v + 60.0) < 0.5 for v in floors)
    # the join is judged on the enhanced floors (equal: no bed), not left unknown
    [join] = spec.joins
    assert join.room_tone is RoomTone.NOT_NEEDED
    assert join.floor_out_db is not None and abs(join.floor_out_db + 60.0) < 0.5
    # measured once: a second specification reads the floors back by the file's checksum
    again = Backend({}, level=0.001)
    made = creator(tmp_path, store, again).execute(
        CreateSpecCommand(timeline=bf.built(), config=config, dialogue_sources=(chosen,))
    )
    assert isinstance(made, Ok) and again.excerpts == []
    assert made.value.spec.joins == spec.joins


def test_the_original_keeps_the_analysis_floor_and_nothing_is_decoded(tmp_path: Path) -> None:
    backend = Backend({})

    spec, _ = create(
        tmp_path, backend, MixConfig(audio_offsets=(("rec1", 0.5),), quiet_regions=QUIET)
    )

    assert backend.excerpts == []
    assert spec.joins[0].room_tone is RoomTone.ADDED  # -40 against -70: a bed


def test_an_enhanced_file_that_cannot_be_measured_leaves_room_tone_unknown(
    tmp_path: Path,
) -> None:
    chosen = DialogueSource("rec1", "enh", leading_pad_seconds=0.5)

    spec, _ = create(tmp_path, None, MixConfig(quiet_regions=QUIET), chosen)

    assert spec.joins[0].room_tone is RoomTone.UNKNOWN
