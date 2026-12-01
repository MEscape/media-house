"""Create (or find) the audio mix specification of a built timeline.

The timeline owns where each sound is and the intended ducking, fades and crossfades; this adds
the technical behaviour of a mix profile and a delivery profile, and stores the result as one
document. An identical specification (same content hash) is found, not stored again.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field, replace

from media_house.core.application.ports import Clock
from media_house.modules.audio_mix_engine.application.ports import AudioBackend
from media_house.modules.audio_mix_engine.application.sources import (
    DialogueSource,
    played_offset,
)
from media_house.modules.audio_mix_engine.application.store import MixStore
from media_house.modules.audio_mix_engine.application.views import to_facts
from media_house.modules.audio_mix_engine.domain.build import MixOverrides, build_spec
from media_house.modules.audio_mix_engine.domain.errors import (
    AudioMixError,
    NothingToMix,
    SpecificationInvalid,
    TimelineNotMixable,
)
from media_house.modules.audio_mix_engine.domain.facts import MixFacts, SourceFact
from media_house.modules.audio_mix_engine.domain.joins import QuietRegion, floor_db
from media_house.modules.audio_mix_engine.domain.profile import (
    choose_delivery,
    choose_profile,
    level_targets,
)
from media_house.modules.audio_mix_engine.domain.spec import AudioMixSpecification
from media_house.modules.audio_mix_engine.domain.timebase import exact_seconds, stream_sample
from media_house.modules.audio_mix_engine.domain.values import SUPPORTED_BUILT_SCHEMAS, Severity
from media_house.modules.media_library.application.contracts import (
    MediaAssetDto,
    MediaError,
    MediaLibrary,
)
from media_house.modules.timeline_builder.application.contracts import (
    BuiltTimeline,
    BuiltTimelineCatalog,
    InvalidBuiltDocument,
)
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import Err, Ok, Result
from media_house.shared.logging import get_logger

_log = get_logger(__name__)

#: The part of a confirmed-silent region decoded to measure an enhanced file's floor (seconds).
#: shortcut: a long region's floor is read from its first second; decode all of it if floors are
#: ever seen to drift within a region.
_FLOOR_SECONDS = 1

type MixError = MediaError | AudioMixError | InvalidBuiltDocument


@dataclass(frozen=True, slots=True)
class MixConfig:
    #: ``None``: from the creator identity's format profile, else the default.
    profile: str | None = None
    delivery: str | None = None
    #: Changes a person recorded (bus levels, clip gains): a revision, not a rebuild.
    overrides: MixOverrides = field(default_factory=MixOverrides)
    #: Where the voice is, in timeline samples, when something more exact than the dialogue clips
    #: is known (speech analysis); ``None``: the dialogue clips.
    speech_spans: tuple[tuple[int, int], ...] | None = None
    #: Bring dialogue clips gently toward the profile's dialogue loudness.
    level_dialogue: bool = True
    #: Measure music and effects and place them against the dialogue (the profile's targets).
    level_mix: bool = True
    #: Check the stems by recombining them through the master and comparing with the mix.
    verify_recombination: bool = True
    #: How many times the master may be re-rendered to reach the loudness target.
    max_corrections: int = 2
    #: Confirmed-silent regions with their noise floor, by source asset id, from the analysis
    #: (for room tone under dialogue joins); ``None``: unknown, so no room tone is laid.
    quiet_regions: tuple[tuple[str, tuple[QuietRegion, ...]], ...] | None = None
    #: Check every rendered dialogue join of the final mix for clicks and level steps.
    check_joins: bool = True
    #: Where each source file's first audio stream starts on its container clock (seconds), by
    #: asset id, as the media inspection found it (reused, never re-probed); a source not listed
    #: is probed once (minimal: its first decoded frame) and remembered by its checksum.
    audio_offsets: tuple[tuple[str, float], ...] = ()


@dataclass(frozen=True, slots=True)
class CreateSpecCommand:
    timeline: BuiltTimeline | None = None
    anchor_asset_id: str | None = None
    timeline_id: str | None = None
    config: MixConfig = field(default_factory=MixConfig)
    #: Recordings whose dialogue is heard from a selected, sample-aligned derived asset: room
    #: tone's floors are then measured on that asset inside the recording's silent regions.
    dialogue_sources: tuple[DialogueSource, ...] = ()


@dataclass(frozen=True, slots=True)
class SpecResult:
    spec: AudioMixSpecification
    asset: MediaAssetDto
    created: bool
    timeline: BuiltTimeline


class CreateMixSpecification:
    def __init__(
        self,
        library: MediaLibrary,
        catalog: BuiltTimelineCatalog,
        store: MixStore,
        clock: Clock,
        backend: AudioBackend | None = None,
    ) -> None:
        self._library = library
        self._catalog = catalog
        self._store = store
        self._clock = clock
        #: For the minimal probes: where a stream starts, an enhanced file's floor.
        self._backend = backend

    def execute(self, command: CreateSpecCommand) -> Result[SpecResult, MixError]:
        timeline = command.timeline
        anchor_id = command.anchor_asset_id or (timeline.anchor_asset_id if timeline else None)
        if anchor_id is None:
            return Err(TimelineNotMixable(["no timeline and no anchor recording were given"]))
        anchor = self._library.get(anchor_id)
        if isinstance(anchor, Err):
            return anchor
        if timeline is None:
            latest = self._catalog.latest(anchor_id, timeline_id=command.timeline_id)
            if isinstance(latest, Err):
                return latest
            if latest.value is None:
                return Err(TimelineNotMixable(["no built timeline is stored for the recording"]))
            timeline = latest.value[0]
        if timeline.schema_version not in SUPPORTED_BUILT_SCHEMAS:
            return Err(
                TimelineNotMixable(
                    [f"the built timeline's schema {timeline.schema_version} is not readable"]
                )
            )
        config = command.config
        facts = self._with_offsets(anchor.value, to_facts(timeline), config.audio_offsets)
        quiet = self._quiet(anchor.value, facts, config.quiet_regions, command.dialogue_sources)
        try:
            profile = choose_profile(config.profile, facts.format_profile)
            delivery = choose_delivery(config.delivery, facts.format_profile)
        except AudioMixError as exc:
            return Err(exc)
        built = build_spec(
            facts, profile, delivery,
            created_at=self._clock.now().isoformat(),
            overrides=config.overrides,
            speech_spans=config.speech_spans,
            levels=level_targets(profile, delivery) if config.level_mix else None,
            quiet=quiet,
        )  # fmt: skip
        if built.spec is None:
            return Err(NothingToMix())
        problems = [i.message for i in built.errors]
        if problems:
            return Err(SpecificationInvalid(problems))
        spec = built.spec
        found = self._store.find_spec(anchor_id, spec.content_hash)
        if isinstance(found, Err):
            return found
        if found.value is not None:
            return Ok(SpecResult(found.value[0], found.value[1], created=False, timeline=timeline))
        stored = self._store.save_spec(anchor.value, spec)
        if isinstance(stored, Err):
            return stored
        _log.info(
            "Audio mix specification created",
            specification_id=spec.specification_id,
            clips=len(spec.clips),
            warnings=sum(1 for i in spec.warnings if i.severity is not Severity.INFO),
        )
        return Ok(SpecResult(spec, stored.value, created=True, timeline=timeline))

    # --- what the specification takes from the files themselves --------------------------------
    def _with_offsets(
        self, anchor: MediaAssetDto, facts: MixFacts, given: Sequence[tuple[str, float]]
    ) -> MixFacts:
        """Every played source with its audio stream's offset: the inspection's when given, else
        probed once per file content (cached by checksum), else unknown."""
        known = dict(given)
        played = {c.asset_id for c in facts.clips if c.asset_id is not None}
        wanted = [s for s in facts.sources if s.asset_id in played and s.asset_id not in known]
        known |= self._probe(anchor, wanted)
        sources = tuple(replace(s, audio_offset=known.get(s.asset_id)) for s in facts.sources)
        return replace(facts, sources=sources)

    def _probe(self, anchor: MediaAssetDto, sources: list[SourceFact]) -> dict[str, float]:
        if self._backend is None or not sources:
            return {}
        keys = {s.asset_id: f"audio_offset|{s.checksum or s.asset_id}" for s in sources}
        values = self._store.load_levels(anchor.id, sorted(set(keys.values())))
        if values is None:
            values = {}
            for s in sources:
                path = self._library.local_path(s.asset_id)
                found = None
                if not isinstance(path, Err) and path.value.is_file():
                    found = self._backend.audio_start(path.value, CancellationToken())
                values[keys[s.asset_id]] = found
            saved = self._store.save_levels(anchor, values)
            if isinstance(saved, Err):
                _log.warning("Probed audio offsets not stored", reason=str(saved.error))
        return {a: v for a, k in keys.items() if (v := values.get(k)) is not None}

    def _quiet(
        self,
        anchor: MediaAssetDto,
        facts: MixFacts,
        regions: tuple[tuple[str, tuple[QuietRegion, ...]], ...] | None,
        dialogue: Sequence[DialogueSource],
    ) -> dict[str, list[QuietRegion]] | None:
        """The confirmed-silent regions by source. A recording whose dialogue plays an enhanced
        asset keeps its regions (the asset is sample-aligned with it), with the floor measured on
        that asset there; a floor that cannot be measured leaves its region out."""
        if regions is None:
            return None
        found = {source: list(rs) for source, rs in regions}
        for chosen in dialogue:
            if chosen.original_asset_id in found:
                found[chosen.original_asset_id] = self._enhanced_floors(
                    anchor, facts, chosen, found[chosen.original_asset_id]
                )
        return found

    def _enhanced_floors(
        self,
        anchor: MediaAssetDto,
        facts: MixFacts,
        chosen: DialogueSource,
        regions: list[QuietRegion],
    ) -> list[QuietRegion]:
        source = facts.source(chosen.original_asset_id)
        rate = source.sample_rate if source else None
        recorded = source.audio_offset if source else None
        offset = played_offset(None if recorded is None else exact_seconds(recorded), chosen)
        asset = self._library.get(chosen.asset_id)
        path = self._library.local_path(chosen.asset_id)
        backend = self._backend
        if (
            backend is None or not rate or offset is None
            or isinstance(asset, Err) or isinstance(path, Err) or not path.value.is_file()
        ):  # fmt: skip
            return []
        where = offset

        def part(r: QuietRegion) -> tuple[int, int]:
            first = stream_sample(exact_seconds(r.start_seconds), rate, where)
            last = stream_sample(exact_seconds(r.end_seconds), rate, where)
            return first, min(last - first, _FLOOR_SECONDS * rate)

        parts = {r: part(r) for r in regions}
        keys = {r: f"floor|{asset.value.checksum}|{rate}|{a}|{n}" for r, (a, n) in parts.items()}
        values = self._store.load_levels(anchor.id, sorted(set(keys.values())))
        if values is None:
            values = {}
            for r, (first, count) in parts.items():
                samples = (
                    backend.excerpt(path.value, first, count, rate, CancellationToken())
                    if first >= 0 and count > 0
                    else None
                )
                values[keys[r]] = None if samples is None else floor_db(samples, rate)
            saved = self._store.save_levels(anchor, values)
            if isinstance(saved, Err):
                _log.warning("Measured floors not stored", reason=str(saved.error))
        return [
            replace(r, level_db=level)
            for r in regions
            if (level := values.get(keys[r])) is not None
        ]
