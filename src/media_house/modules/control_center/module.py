"""Module registration: the Control Center owns no data and registers only its UI.

Every service it uses is another module's public contract, resolved lazily when a page is first
opened (after the desktop bootstrap registered ``UiJobRunner`` / ``StatusReporter``).
"""

from media_house.core.application.ports import ProcessRunner
from media_house.core.modules import Container, DependencyError
from media_house.modules.content_intelligence.application.contracts import (
    AiRouterStatus,
    AiStatusProvider,
)
from media_house.modules.control_center.application.creative_studio import CreativeStudio
from media_house.modules.control_center.application.cut_review import CutReview
from media_house.modules.control_center.application.project_workspace import ProjectWorkspace
from media_house.modules.control_center.application.resolve_status import CheckResolveStatus
from media_house.modules.control_center.application.review_workspace import ReviewWorkspace
from media_house.modules.control_center.application.sound_library import SoundLibraryService
from media_house.modules.control_center.application.thumbnail_studio import ThumbnailStudio
from media_house.modules.control_center.infrastructure.ffmpeg_audio_clips import FfmpegAudioClips
from media_house.modules.control_center.presentation.contributor import ControlCenterUiContributor
from media_house.modules.control_center.presentation.viewmodels.brief_to_cut_viewmodel import (
    BriefToCutViewModel,
)
from media_house.modules.control_center.presentation.viewmodels.cut_review_viewmodel import (
    CutReviewViewModel,
)
from media_house.modules.control_center.presentation.viewmodels.project_workspace_viewmodel import (
    ProjectWorkspaceViewModel,
)
from media_house.modules.control_center.presentation.viewmodels.resolve_viewmodel import (
    ResolveViewModel,
)
from media_house.modules.control_center.presentation.viewmodels.review_viewmodel import (
    ReviewViewModel,
)
from media_house.modules.control_center.presentation.viewmodels.sound_library_viewmodel import (
    SoundLibraryViewModel,
)
from media_house.modules.control_center.presentation.viewmodels.studio_viewmodel import (
    ReactionsViewModel,
    StudioViewModel,
)
from media_house.modules.control_center.presentation.viewmodels.style_review_viewmodel import (
    StyleReviewViewModel,
)
from media_house.modules.control_center.presentation.viewmodels.thumbnail_viewmodel import (
    ThumbnailViewModel,
)
from media_house.modules.editing_intelligence.application.contracts import (
    EditReviewer,
    EditReviewQueue,
)
from media_house.modules.media_library.application.contracts import MediaLibrary
from media_house.modules.music_and_sound_design.application.contracts import (
    SoundLibraryCatalog,
    SoundLibraryImporter,
)
from media_house.modules.production_project.application.contracts import ProductionWorkflow
from media_house.modules.render_manager.application.contracts import RenderProfiles
from media_house.modules.resolve_adapter.application.contracts import ResolveInspector
from media_house.modules.resolve_export.application.contracts import ExportApprovalService
from media_house.modules.review_orchestrator.application.contracts import (
    ReviewCatalog,
    ReviewSessions,
)
from media_house.modules.revision_engine.application.contracts import (
    RevisionCatalog,
    RevisionDecider,
)
from media_house.modules.style_memory.application.contracts import StyleReview
from media_house.modules.thumbnail_design.application.contracts import (
    ReactionCollection,
    ReactionLibrary,
    ReactionSuggester,
    ThumbnailDesigner,
    ThumbnailExporter,
    ThumbnailReviewService,
    ThumbnailStudioService,
)
from media_house.presentation.extension import UiContributor
from media_house.presentation.qt.job_bridge import UiJobRunner
from media_house.presentation.qt.status import StatusReporter
from media_house.shared.configuration import AppSettings
from media_house.shared.filesystem import AppPaths


class ControlCenterModule:
    name: str = "control_center"

    def register(self, container: Container) -> None:
        container.add_to_collection(
            UiContributor,
            lambda c: ControlCenterUiContributor(
                resolve=lambda: ResolveViewModel(
                    CheckResolveStatus(c.resolve(ResolveInspector)),
                    c.resolve(UiJobRunner),
                    c.resolve(StatusReporter),
                ),
                sounds=lambda: SoundLibraryViewModel(
                    SoundLibraryService(
                        c.resolve(SoundLibraryCatalog),
                        c.resolve(SoundLibraryImporter),
                        default_manifest=c.resolve(AppSettings).library.resolved_sound_manifest(),
                    ),
                    c.resolve(UiJobRunner),
                    c.resolve(StatusReporter),
                ),
                review=lambda: ReviewViewModel(
                    _review_workspace(c), c.resolve(UiJobRunner), c.resolve(StatusReporter)
                ),
                brief_to_cut=lambda: BriefToCutViewModel(
                    lambda: c.resolve(ProductionWorkflow),
                    c.resolve(UiJobRunner),
                    c.resolve(StatusReporter),
                ),
                projects=lambda: ProjectWorkspaceViewModel(
                    ProjectWorkspace(lambda: c.resolve(ProductionWorkflow)), c.resolve(UiJobRunner)
                ),
                style_review=lambda: StyleReviewViewModel(
                    c.resolve(StyleReview), c.resolve(UiJobRunner)
                ),
                thumbnail=lambda: ThumbnailViewModel(
                    ThumbnailStudio(
                        library=c.resolve(MediaLibrary),
                        designer=c.resolve(ThumbnailDesigner),
                        suggester=c.resolve(ReactionSuggester),
                        reactions=c.resolve(ReactionCollection),
                        exporter=c.resolve(ThumbnailExporter),
                    ),
                    c.resolve(UiJobRunner),
                    c.resolve(StatusReporter),
                ),
                ai_status=lambda: _optional_ai_status(c),
                studio=lambda: _studio_viewmodels(c),
                cut_review=lambda: CutReviewViewModel(
                    _cut_review(c), c.resolve(UiJobRunner), c.resolve(StatusReporter)
                ),
            ),
        )


def _optional_ai_status(c: Container) -> AiRouterStatus | None:
    try:
        provider = c.resolve(AiStatusProvider)
    except DependencyError:
        return None
    return provider.status()


def _review_workspace(c: Container) -> ReviewWorkspace:
    return ReviewWorkspace(
        library=c.resolve(MediaLibrary),
        reviews=c.resolve(ReviewCatalog),
        sessions=c.resolve(ReviewSessions),
        revisions=c.resolve(RevisionCatalog),
        decider=c.resolve(RevisionDecider),
        approvals=c.resolve(ExportApprovalService),
        profiles=c.resolve(RenderProfiles),
    )


def _spend_numbers(c: Container) -> tuple[float, float, float, float] | None:
    status = _optional_ai_status(c)
    if status is None:
        return None
    return (
        status.daily_spend_usd,
        status.daily_budget_usd,
        status.run_spend_usd,
        status.per_run_budget_usd,
    )


def _cut_review(c: Container) -> CutReview:
    return CutReview(
        library=c.resolve(MediaLibrary),
        queue=c.resolve(EditReviewQueue),
        reviewer=c.resolve(EditReviewer),
        clips=FfmpegAudioClips(c.resolve(ProcessRunner)),
        out_dir=c.resolve(AppPaths).cache_dir / "cut_review",
    )


def _studio_viewmodels(c: Container) -> tuple[StudioViewModel, ReactionsViewModel]:
    """One facade shared by the Create and My reactions tabs."""
    studio = CreativeStudio(
        library=c.resolve(MediaLibrary),
        studio=c.resolve(ThumbnailStudioService),
        reactions=c.resolve(ReactionLibrary),
        exporter=c.resolve(ThumbnailExporter),
        spend=lambda: _spend_numbers(c),
        reviewer=c.resolve(ThumbnailReviewService),
        automatic_background=c.resolve(AppSettings).ai.image_generation_enabled,
    )
    jobs = c.resolve(UiJobRunner)
    return StudioViewModel(studio, jobs, c.resolve(StatusReporter)), ReactionsViewModel(
        studio, jobs
    )
