from pathlib import Path

import pytest

from media_house.bootstrap.application import Application, StartupOptions
from media_house.bootstrap.lifecycle import StartupError, StartupPhase
from media_house.core.application.ports import Clock, ProcessRunner
from media_house.core.modules import Container
from media_house.modules.asset_relationships.application.contracts import (
    RelationshipCatalog,
    RelationshipEditor,
    RelationshipMaintenance,
)
from media_house.modules.asset_relationships.application.editing import RelationshipEditing
from media_house.modules.asset_relationships.application.query_relationships import (
    QueryRelationships,
)
from media_house.modules.asset_relationships.application.reconciliation import (
    ReconcileRelationships,
)
from media_house.modules.audio_improvement.application.contracts import AudioImprover, AudioMixing
from media_house.modules.audio_improvement.application.improve_audio import ImproveAudio
from media_house.modules.audio_improvement.application.mix_audio import MixAudio
from media_house.modules.audio_intelligence.application.contracts import AudioCatalog
from media_house.modules.audio_visual_alignment.application.align import AlignAudioVisual
from media_house.modules.audio_visual_alignment.application.contracts import (
    AlignmentCatalog,
    AudioVisualAligner,
)
from media_house.modules.media_inspection.application.contracts import (
    InspectionCatalog,
    MediaInspector,
    MediaRelations,
)
from media_house.modules.media_inspection.application.inspect_media import InspectMedia
from media_house.modules.media_inspection.application.related_media import FindRelatedMedia
from media_house.modules.proxy_manager.application.contracts import (
    ProxyCatalog,
    ProxyMaintenance,
    ProxyManager,
)
from media_house.modules.proxy_manager.application.ensure_proxy import EnsureProxy
from media_house.modules.video_improvement.application.calibration import CalibrateProfile
from media_house.modules.video_improvement.application.contracts import (
    VideoCalibration,
    VideoImprover,
)
from media_house.modules.video_improvement.application.improve_video import ImproveVideo
from media_house.modules.video_intelligence.application.analyze_video import AnalyzeVideo
from media_house.modules.video_intelligence.application.contracts import (
    VideoAnalyzer,
    VideoCatalog,
)
from media_house.modules.workspace.application.commands import CreateWorkspaceCommand
from media_house.modules.workspace.application.contracts import WorkspaceCatalog
from media_house.modules.workspace.application.create_workspace import CreateWorkspace
from media_house.shared.concurrency import JobScheduler
from media_house.shared.configuration import AppSettings, Environment
from media_house.shared.errors import ApplicationError, Ok
from media_house.shared.errors.handler import ErrorHandler
from media_house.shared.events import EventBus, EventPublisher
from media_house.shared.filesystem import AppPaths

pytestmark = pytest.mark.integration


def options(home: Path, **kwargs: object) -> StartupOptions:
    return StartupOptions(env={}, home=home, environment=Environment.TEST, **kwargs)  # type: ignore[arg-type]


def test_starts_with_default_modules_and_wires_everything(tmp_path: Path) -> None:
    application = Application.start(options(tmp_path))
    try:
        container = application.container
        for service in (
            AppSettings,
            AppPaths,
            ErrorHandler,
            EventBus,
            JobScheduler,
            ProcessRunner,
            Clock,
        ):
            assert container.resolve(service) is not None
        assert container.resolve(EventPublisher) is container.resolve(EventBus)
        assert {m.name for m in application.modules} == {
            "workspace",
            "control_center",
            "production_project",
            "style_memory",
            "variant_runner",
            "spoken_truth",
            "screen_recording_intelligence",
            "opportunity_engine",
            "style_gate",
            "media_library",
            "visual_asset_generation",
            "thumbnail_design",
            "visual_style_engine",
            "music_and_sound_design",
            "vfx_engine",
            "motion_graphics_engine",
            "transition_engine",
            "caption_engine",
            "edit_plan_compiler",
            "timeline_builder",
            "resolve_adapter",
            "audio_mix_engine",
            "review_orchestrator",
            "quality_control",
            "revision_engine",
            "final_polish",
            "render_manager",
            "export_validation",
            "resolve_export",
            "audio_intelligence",
            "audio_improvement",
            "media_inspection",
            "video_improvement",
            "video_intelligence",
            "content_intelligence",
            "audio_visual_alignment",
            "proxy_manager",
            "asset_relationships",
            "media_pipeline",
            "story_architecture",
            "editing_intelligence",
            "pacing_intelligence",
            "broll_intelligence",
            "continuity_intelligence",
            "reframing_intelligence",
            "ai_bridges",
        }
        # the real composition root wires both audio subsystems and their public contracts
        assert container.resolve(AudioImprover) is container.resolve(ImproveAudio)
        assert container.resolve(AudioMixing) is container.resolve(MixAudio)
        # media inspection is wired, and both audio modules receive its read-only catalog
        assert container.resolve(MediaInspector) is container.resolve(InspectMedia)
        assert container.resolve(InspectionCatalog) is container.resolve(InspectMedia)
        assert container.resolve(MediaRelations) is container.resolve(FindRelatedMedia)
        # video improvement is wired with the same read-only inspection catalog
        assert container.resolve(VideoImprover) is container.resolve(ImproveVideo)
        assert container.resolve(VideoCalibration) is container.resolve(CalibrateProfile)
        # video intelligence is wired on the inspector's public contract (it never probes itself)
        assert container.resolve(VideoAnalyzer) is container.resolve(AnalyzeVideo)
        # audio-visual alignment reads the owners' stored results through their catalogs
        assert container.resolve(AudioVisualAligner) is container.resolve(AlignAudioVisual)
        for catalog in (AudioCatalog, VideoCatalog, AlignmentCatalog):
            assert container.resolve(catalog) is not None
        # proxy manager is wired on the library and inspection contracts, with its own store
        assert container.resolve(ProxyManager) is container.resolve(EnsureProxy)
        assert container.resolve(ProxyCatalog) is not None
        assert container.resolve(ProxyMaintenance) is not None
        # asset relationships keep their own claims and read assets through the library contract
        assert container.resolve(RelationshipCatalog) is container.resolve(QueryRelationships)
        assert container.resolve(RelationshipEditor) is container.resolve(RelationshipEditing)
        assert container.resolve(RelationshipMaintenance) is container.resolve(
            ReconcileRelationships
        )
        assert (tmp_path / "data").is_dir()
    finally:
        application.shutdown()


def test_the_example_module_works_end_to_end_against_a_real_database(tmp_path: Path) -> None:
    application = Application.start(options(tmp_path))
    try:
        create = application.container.resolve(CreateWorkspace)
        assert isinstance(create.execute(CreateWorkspaceCommand("Real")), Ok)
        catalog = application.container.resolve(WorkspaceCatalog)
        assert [w.name for w in catalog.list_workspaces()] == ["Real"]
        assert (tmp_path / "data" / "workspaces.db").is_file()
    finally:
        application.shutdown()


def test_shutdown_is_idempotent_and_stops_background_work(tmp_path: Path) -> None:
    application = Application.start(options(tmp_path))
    scheduler = application.container.resolve(JobScheduler)
    application.shutdown()
    application.shutdown()
    with pytest.raises(ApplicationError):
        scheduler.submit("late", lambda _ctx: None)


def test_invalid_configuration_fails_in_the_configuration_phase(tmp_path: Path) -> None:
    bad = StartupOptions(
        env={"MEDIA_HOUSE_LOGGING__LEVEL": "LOUD"},
        home=tmp_path,
        environment=Environment.TEST,
    )
    with pytest.raises(StartupError) as caught:
        Application.start(bad)
    assert caught.value.phase is StartupPhase.CONFIGURATION
    assert "logging.level" in caught.value.user_message
    assert caught.value.error_id == caught.value.__cause__.error_id  # type: ignore[union-attr]


def test_unwritable_home_fails_in_the_environment_phase(tmp_path: Path) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("x", encoding="utf-8")
    with pytest.raises(StartupError) as caught:
        Application.start(options(blocker / "home"))
    assert caught.value.phase is StartupPhase.ENVIRONMENT


def test_a_module_that_fails_to_register_aborts_startup_cleanly(tmp_path: Path) -> None:
    class Broken:
        name = "broken"

        def register(self, container: Container) -> None:
            raise RuntimeError("module bug")

    with pytest.raises(StartupError) as caught:
        Application.start(options(tmp_path, modules=[Broken()]))
    assert caught.value.phase is StartupPhase.SERVICES
    assert isinstance(caught.value.__cause__, RuntimeError)


def test_home_directory_can_come_from_the_environment(tmp_path: Path) -> None:
    application = Application.start(
        StartupOptions(
            env={"MEDIA_HOUSE_HOME": str(tmp_path / "portable")}, environment=Environment.TEST
        ),
    )
    try:
        assert application.paths.data_dir == tmp_path / "portable" / "data"
    finally:
        application.shutdown()


def test_a_home_is_self_contained_unless_it_asks_for_the_machine_installs(tmp_path: Path) -> None:
    # E2E (O6): `run_pipeline --home` found no fetched models and no HyperFrames runtime.
    isolated = Application.start(options(tmp_path / "a"))
    shared = Application.start(options(tmp_path / "b", shared_installs=True))
    try:
        assert isolated.container.resolve(AppPaths).install_root is None
        assert shared.container.resolve(AppPaths).install_root == AppPaths.for_user().cache_dir
    finally:
        isolated.shutdown()
        shared.shutdown()
