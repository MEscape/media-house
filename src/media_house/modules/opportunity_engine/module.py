"""Module registration. The planner is pure; the suggester is built with the brief's data files
(catalog, fit, profile, compliance, inventory), read once when it is first asked for."""

from dataclasses import replace

from media_house.core.modules import Container, DependencyError
from media_house.modules.content_intelligence.application.contracts import TaskTextGenerator
from media_house.modules.motion_graphics_engine.application.contracts import SCENE_PARTS
from media_house.modules.opportunity_engine.application.advisor import OpportunityAdvisorSlot
from media_house.modules.opportunity_engine.application.beat_planner import SemanticBeatPlanner
from media_house.modules.opportunity_engine.application.contracts import (
    OpportunityPlanner,
    OpportunitySuggester,
)
from media_house.modules.opportunity_engine.application.from_words import (
    PlanningData,
    SuggestCommand,
    SuggestFromWords,
    SuggestResult,
)
from media_house.modules.opportunity_engine.application.plan import PlanOpportunitiesUseCase
from media_house.modules.opportunity_engine.domain.beats import PartInfo
from media_house.modules.opportunity_engine.infrastructure.beat_cache import FileBeatCache
from media_house.modules.opportunity_engine.infrastructure.data_files import (
    data_root,
    load_catalog,
    load_inventory,
    load_profile,
    load_rules,
)
from media_house.modules.spoken_truth.application.contracts import SpokenTruthBuilder
from media_house.shared.filesystem import AppPaths


class _LazySuggester:
    """Reads the data files at the first suggestion, so an install without them still starts."""

    def __init__(
        self,
        builder: SpokenTruthBuilder,
        advisor_slot: OpportunityAdvisorSlot | None = None,
        generator: TaskTextGenerator | None = None,
        cache: FileBeatCache | None = None,
    ) -> None:
        self._builder = builder
        self._slot = advisor_slot
        self._generator = generator
        self._cache = cache
        self._inner: SuggestFromWords | None = None

    def suggest(self, cmd: SuggestCommand) -> SuggestResult:
        if self._inner is None:
            self._inner = _suggester(self._builder, self._generator, self._cache)
        result = self._inner.suggest(cmd)
        if self._slot is not None and self._slot.advisor is not None:
            chosen_labels = tuple(c.realisation.component for c in result.plan.chosen[:12])
            notes = self._slot.advisor.advise(cmd.script_text or "", chosen_labels)
            if notes:
                return replace(result, ai_notes=tuple(notes))
        return result


def _parts() -> dict[str, PartInfo]:
    """The graphics engine's scene parts as the beat planner reads them."""
    return {
        p.name: PartInfo(p.name, p.stage.value, p.required, p.use or p.note, p.fields, p.images)
        for p in SCENE_PARTS.values()
        # pictures reach the screen through showcases and still cues; decorative parts,
        # overlays and transitions are the director's, not a sentence's
        if p.images == (0, 0) and p.stage.value != "overlay" and p.name not in _DECORATIVE
    }


#: Parts that decorate rather than inform: never chosen for a sentence by the beat planner.
_DECORATIVE = frozenset(
    {"text_path", "fluid_type", "glitch_text", "extrude_text", "blob_morph", "dynamic_words",
     "stack_headline", "grid_sheet", "logo_sting", "end_screen", "title"}
)  # fmt: skip


def _suggester(
    builder: SpokenTruthBuilder,
    generator: TaskTextGenerator | None = None,
    cache: FileBeatCache | None = None,
) -> SuggestFromWords:
    root = data_root()
    data = PlanningData(
        catalog=load_catalog(
            root / "catalog/motion_catalog.json", root / "catalog/fit/lidl_kw46.json"
        ),
        profile=load_profile(root / "catalog/profiles/ranking_sponsored_dense.json"),
        rules=load_rules(root / "compliance/lidl_kw46.json"),
        inventory=load_inventory(root / "catalog/inventory_lidl_kw46.json"),
        profiles={"shorts_dense": load_profile(root / "catalog/profiles/shorts_dense.json")},
    )
    return SuggestFromWords(builder, data, SemanticBeatPlanner(generator, cache), _parts())


class OpportunityEngineModule:
    name: str = "opportunity_engine"

    def register(self, container: Container) -> None:
        container.register_factory(OpportunityAdvisorSlot, lambda _c: OpportunityAdvisorSlot())
        container.register_factory(OpportunityPlanner, lambda c: PlanOpportunitiesUseCase())
        container.register_factory(
            OpportunitySuggester,
            lambda c: _LazySuggester(
                c.resolve(SpokenTruthBuilder),
                c.resolve(OpportunityAdvisorSlot),
                _optional_generator(c),
                FileBeatCache(c.resolve(AppPaths).cache_dir / "semantic_beats"),
            ),
        )


def _optional_generator(container: Container) -> TaskTextGenerator | None:
    try:
        return container.resolve(TaskTextGenerator)
    except DependencyError:
        return None
