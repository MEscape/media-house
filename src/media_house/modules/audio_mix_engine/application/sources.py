"""The sound files a mix plays, as they are in the Media Library NOW.

The timeline may be older than the library: a file can have been removed or replaced since. The
original recording is never touched; the file used is the one the timeline points at (the
original, or the improved derivative the compiler chose), unless the run selected a
``DialogueSource`` for that recording: then its dialogue clips play the selected derived asset.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from media_house.modules.audio_mix_engine.domain.spec import SourceRef
from media_house.modules.audio_mix_engine.domain.timebase import exact_seconds
from media_house.modules.media_library.application.contracts import MediaLibrary
from media_house.shared.errors import Err

#: The metadata key under which the sound library import describes a library file.
_LIBRARY_KEY = "sound_library"


@dataclass(frozen=True, slots=True)
class DialogueSource:
    """Play a recording's dialogue from a derived asset instead of the recording itself.

    Only for a derived asset PROVEN sample-aligned with the recording's first audio stream (same
    sample rate, measured shift within filter phase, any leading pad stated): the timeline's
    source times then address the same sound, so word timings measured on the original stay valid.
    """

    #: The recording the timeline's dialogue clips point at.
    original_asset_id: str
    #: The derived asset that is heard instead.
    asset_id: str
    #: Why this asset (the selection and its evidence); recorded in the mix's processing log.
    reason: str = ""
    #: Silence the derived asset holds before the recording's stream (the stream's offset turned
    #: into samples, so the asset starts at the container's origin).
    leading_pad_seconds: float = 0.0


@dataclass(frozen=True, slots=True)
class SoundFile:
    asset_id: str
    path: Path | None
    exists: bool
    #: Its content is not what the timeline was built from.
    changed: bool
    checksum: str | None
    #: The sound library's categories of the file (``impact``, ``whoosh``, ``pop`` ...), if any.
    categories: tuple[str, ...] = ()
    #: The derived asset played instead of the timeline's recording (``None``: the recording).
    played_asset_id: str | None = None
    #: Where the played file's first audio sample sits on the container clock of the source
    #: ranges (seconds); ``None``: not known.
    audio_offset: Fraction | None = None


class SoundFiles:
    def __init__(self, library: MediaLibrary) -> None:
        self._library = library

    def resolve(
        self,
        sources: Iterable[SourceRef],
        dialogue: Sequence[DialogueSource] = (),
        dialogue_source_ids: frozenset[str] = frozenset(),
    ) -> dict[str, SoundFile]:
        """Every source's file. A source in ``dialogue_source_ids`` whose recording has a
        ``DialogueSource`` resolves to that derived asset: its file and its checksum (so stems
        and levels made from the recording are never reused for it)."""
        chosen = {d.original_asset_id: d for d in dialogue}
        found: dict[str, SoundFile] = {}
        for ref in sorted(sources, key=lambda s: s.source_id):
            asset = self._library.get(ref.asset_id)
            path = self._library.local_path(ref.asset_id)
            if isinstance(asset, Err) or isinstance(path, Err) or not path.value.is_file():
                found[ref.source_id] = SoundFile(ref.source_id, None, False, False, None)
                continue
            changed = ref.checksum is not None and asset.value.checksum != ref.checksum
            offset = None if ref.audio_offset is None else exact_seconds(ref.audio_offset)
            played = chosen.get(ref.asset_id) if ref.source_id in dialogue_source_ids else None
            if played is not None:
                found[ref.source_id] = self._derived(ref.source_id, played, changed, offset)
                continue
            found[ref.source_id] = SoundFile(
                ref.source_id, path.value, True, changed, asset.value.checksum,
                _categories(asset.value.metadata), audio_offset=offset,
            )  # fmt: skip
        return found

    def _derived(
        self, source_id: str, chosen: DialogueSource, changed: bool, offset: Fraction | None
    ) -> SoundFile:
        """The selected derived asset in place of the recording (missing = not available)."""
        asset_id = chosen.asset_id
        asset = self._library.get(asset_id)
        path = self._library.local_path(asset_id)
        if isinstance(asset, Err) or isinstance(path, Err) or not path.value.is_file():
            return SoundFile(source_id, None, False, changed, None, played_asset_id=asset_id)
        return SoundFile(
            source_id, path.value, True, changed, asset.value.checksum, played_asset_id=asset_id,
            audio_offset=played_offset(offset, chosen),
        )  # fmt: skip


def played_offset(offset: Fraction | None, chosen: DialogueSource) -> Fraction | None:
    """Where a derived asset's first sample sits on the recording's container clock: the
    recording's stream offset less the silence the asset holds before that stream."""
    if offset is None:
        return None
    return offset - exact_seconds(chosen.leading_pad_seconds)


def _categories(metadata: Mapping[str, object]) -> tuple[str, ...]:
    """The categories the sound library import recorded on the asset (metadata, not a guess)."""
    entry = metadata.get(_LIBRARY_KEY)
    found = entry.get("categories") if isinstance(entry, Mapping) else None
    return tuple(c for c in found if isinstance(c, str)) if isinstance(found, list) else ()
