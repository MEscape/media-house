"""What the Control Center adds to the shell: four pages and one menu action.

Background work shows in the shell's existing "Background Jobs" dock (every job goes through
``UiJobRunner``); no second job monitor is contributed.
"""

from collections.abc import Callable
from functools import partial

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QVBoxLayout, QWidget

from media_house.modules.control_center.presentation import strings
from media_house.modules.control_center.presentation.viewmodels.brief_to_cut_viewmodel import (
    BriefToCutViewModel,
)
from media_house.modules.control_center.presentation.viewmodels.cut_review_viewmodel import (
    CutReviewViewModel,
)
from media_house.modules.control_center.presentation.viewmodels.pipeline_viewmodel import (
    AiStatusSnapshotLike,
    PipelineViewModel,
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
from media_house.modules.control_center.presentation.views.brief_to_cut_view import (
    BriefToCutView,
)
from media_house.modules.control_center.presentation.views.cut_review_view import CutReviewView
from media_house.modules.control_center.presentation.views.pipeline_view import PipelineView
from media_house.modules.control_center.presentation.views.project_workspace_view import (
    ProjectWorkspaceView,
)
from media_house.modules.control_center.presentation.views.resolve_view import ResolveView
from media_house.modules.control_center.presentation.views.review_view import ReviewView
from media_house.modules.control_center.presentation.views.sound_library_view import (
    SoundLibraryView,
)
from media_house.modules.control_center.presentation.views.studio_view import (
    CreateView,
    ReactionsView,
    ThumbnailStudioPage,
)
from media_house.modules.control_center.presentation.views.style_review_view import (
    StyleReviewView,
)
from media_house.modules.control_center.presentation.views.thumbnail_view import ThumbnailView
from media_house.modules.production_project.application.contracts import Project
from media_house.presentation.components.studio import action_button, text_label
from media_house.presentation.extension import ActionContribution, UiRegistry, ViewContribution
from media_house.presentation.qt.studio_context import ProjectIdentity, StudioContext


class ControlCenterUiContributor:
    def __init__(
        self,
        *,
        resolve: Callable[[], ResolveViewModel],
        sounds: Callable[[], SoundLibraryViewModel],
        review: Callable[[], ReviewViewModel],
        thumbnail: Callable[[], ThumbnailViewModel],
        brief_to_cut: Callable[[], BriefToCutViewModel] | None = None,
        style_review: Callable[[], StyleReviewViewModel] | None = None,
        projects: Callable[[], ProjectWorkspaceViewModel] | None = None,
        ai_status: Callable[[], AiStatusSnapshotLike | None] | None = None,
        studio: Callable[[], tuple[StudioViewModel, ReactionsViewModel]] | None = None,
        cut_review: Callable[[], CutReviewViewModel] | None = None,
    ) -> None:
        self._cut_review_factory = cut_review
        self._studio_factory = studio
        self._resolve_factory = resolve
        self._sounds_factory = sounds
        self._review_factory = review
        self._thumbnail_factory = thumbnail
        self._brief_factory = brief_to_cut
        self._style_factory = style_review
        self._projects_factory = projects
        self._ai_status_factory = ai_status
        self._resolve: ResolveViewModel | None = None
        self._brief: BriefToCutView | None = None
        self._thumbnail_page: ThumbnailStudioPage | None = None
        self._review_page: ReviewView | None = None
        self._project_pages: dict[bool, ProjectWorkspaceView] = {}
        self._context: StudioContext | None = None

    def contribute(self, registry: UiRegistry) -> None:
        self._context = registry.context
        if self._projects_factory is not None:
            registry.add_action(
                ActionContribution(
                    "studio.new_project",
                    "New video project…",
                    "File",
                    self._new_project,
                    "Ctrl+N",
                )
            )
            registry.add_view(
                ViewContribution(
                    "control_center.home",
                    "Home",
                    lambda: self._projects_view(home=True),
                    group="Workspace",
                    order=0,
                    description="Recent videos and your next production step",
                )
            )
            registry.add_view(
                ViewContribution(
                    "control_center.projects",
                    "Projects",
                    self._projects_view,
                    group="Workspace",
                    order=10,
                    description="Create, find and continue a video project",
                )
            )
        registry.add_view(
            ViewContribution(
                "control_center.pipeline",
                strings.NAV_PIPELINE,
                lambda: PipelineView(PipelineViewModel(ai_status=self._ai_status_factory)),
                group="Tools",
                order=80,
                description="Advanced processing catalogue and dependencies",
                advanced=True,
            )
        )
        registry.add_view(
            ViewContribution(
                "control_center.resolve",
                strings.NAV_RESOLVE,
                lambda: ResolveView(self._resolve_vm()),
                group="Tools",
                order=20,
                description="Check the editing integration and supported operations",
                advanced=True,
            )
        )
        if self._brief_factory is not None:
            registry.add_view(
                ViewContribution(
                    "control_center.brief_to_cut",
                    "Project workspace",
                    self._brief_view,
                    group="Workspace",
                    order=20,
                    description="Brief, story, scenes, recordings and production package",
                    requires_project=True,
                    close_guard=self._confirm_project_close,
                )
            )
        if self._style_factory is not None:
            registry.add_view(
                ViewContribution(
                    "control_center.style_review",
                    strings.NAV_STYLE_REVIEW,
                    self._style_view,
                    group="Tools",
                    order=30,
                    description="Review and manage learned creative preferences",
                    advanced=True,
                )
            )
        registry.add_view(
            ViewContribution(
                "control_center.sounds",
                strings.NAV_SOUNDS,
                self._sounds_view,
                group="Create",
                order=30,
                description="Music, effects and commercial clearance",
            )
        )
        registry.add_view(
            ViewContribution(
                "control_center.review",
                "Review & delivery",
                self._review_view,
                group="Finish",
                order=10,
                description="Review timelines, resolve feedback and authorize export",
                close_guard=self._confirm_review_close,
            )
        )
        if self._cut_review_factory is not None:
            registry.add_view(
                ViewContribution(
                    "control_center.cut_review",
                    "Cut review",
                    self._cut_review_view,
                    group="Finish",
                    order=5,
                    description="Hear each proposed cut in context and accept, reject or adjust it",
                )
            )
        registry.add_view(
            ViewContribution(
                "control_center.thumbnail",
                strings.NAV_THUMBNAIL,
                self._thumbnail_view,
                group="Create",
                order=20,
                description="Design, compare and export real thumbnail variants",
                close_guard=self._confirm_thumbnail_close,
            )
        )
        registry.add_action(
            ActionContribution(
                "control_center.resolve.test",
                strings.ACTION_TEST_CONNECTION,
                strings.MENU,
                lambda: self._resolve_vm().test_connection(),
            )
        )

    def _resolve_vm(self) -> ResolveViewModel:
        if self._resolve is None:
            self._resolve = self._resolve_factory()
        return self._resolve

    def _brief_view(self) -> BriefToCutView:
        assert self._brief_factory is not None  # noqa: S101 - registered only when given
        if self._brief is None:
            viewmodel = self._brief_factory()
            viewmodel.project_changed.connect(self._publish_project)
            self._brief = BriefToCutView(viewmodel)
        return self._brief

    def _confirm_project_close(self) -> bool:
        return self._brief is None or self._brief.confirm_close()

    def _projects_view(self, *, home: bool = False) -> ProjectWorkspaceView:
        assert self._projects_factory is not None  # noqa: S101 - registered only when given
        assert self._context is not None  # noqa: S101 - assigned at contribution time
        if home not in self._project_pages:
            self._project_pages[home] = ProjectWorkspaceView(
                self._projects_factory(), self._context, self._open_project, home=home
            )
        return self._project_pages[home]

    def _new_project(self) -> None:
        if self._context is not None:
            self._context.navigate("control_center.projects")
            self._projects_view().new_project()

    def _open_project(self, project_id: str, step: int, tab: int | None) -> None:
        view = self._brief_view()
        if not view.open_project(project_id, step=step, tab=tab):
            if self._context is not None:
                self._context.navigate("control_center.brief_to_cut")
            return
        if self._context is not None:
            self._context.navigate("control_center.brief_to_cut")

    def _publish_project(self, project: Project) -> None:
        if self._context is not None:
            self._context.set_project(
                ProjectIdentity(
                    project.project_id, project.settings.title, project.timeline_anchor
                ),
                view_id="control_center.brief_to_cut",
            )

    def _style_view(self) -> StyleReviewView:
        assert self._style_factory is not None  # noqa: S101 - registered only when given
        viewmodel = self._style_factory()
        view = StyleReviewView(viewmodel)
        viewmodel.load()
        return view

    def _sounds_view(self) -> SoundLibraryView:
        viewmodel = self._sounds_factory()
        view = SoundLibraryView(viewmodel)
        viewmodel.refresh()
        return view

    def _review_view(self) -> ReviewView:
        viewmodel = self._review_factory()
        view = ReviewView(viewmodel)
        self._review_page = view
        self._bind_project_recording(view, view.anchor)
        if self._context is not None:
            view.import_requested.connect(partial(self._context.navigate, "media_library.main"))
        if self._context is not None and self._context.project is not None:
            anchor = self._context.project.anchor_asset_id
            if anchor:
                viewmodel.anchors_changed.connect(
                    lambda _rows: self._preselect(view.anchor, anchor),
                    Qt.ConnectionType.SingleShotConnection,
                )
        viewmodel.load()
        return view

    def _cut_review_view(self) -> CutReviewView:
        assert self._cut_review_factory is not None  # noqa: S101 - registered only when given
        viewmodel = self._cut_review_factory()
        view = CutReviewView(viewmodel)
        self._bind_project_recording(view, view.recording)
        viewmodel.load()
        return view

    def _thumbnail_view(self) -> QWidget:
        classic = self._classic_thumbnail_view()
        if self._studio_factory is None:
            return classic
        create_vm, reactions_vm = self._studio_factory()
        create = CreateView(create_vm)
        self._bind_project_recording(create, create.video, position=0)
        if self._context is not None and self._context.project is not None:
            create.title.setText(self._context.project.title)
        reactions = ReactionsView(reactions_vm)
        reactions_vm.rows_changed.connect(create_vm.reactions_changed.emit)
        reactions_vm.row_changed.connect(lambda _row: create_vm.load())
        if self._context is not None and self._context.project is not None:
            anchor = self._context.project.anchor_asset_id
            if anchor:
                create_vm.catalogue_changed.connect(
                    lambda _v, _p: self._preselect(create.video, anchor),
                    Qt.ConnectionType.SingleShotConnection,
                )
        create_vm.load()
        reactions_vm.load()
        self._thumbnail_page = ThumbnailStudioPage(create, reactions, classic)
        return self._thumbnail_page

    def _confirm_thumbnail_close(self) -> bool:
        return self._thumbnail_page is None or self._thumbnail_page.confirm_close()

    def _confirm_review_close(self) -> bool:
        return self._review_page is None or self._review_page.confirm_close()

    def _classic_thumbnail_view(self) -> ThumbnailView:
        viewmodel = self._thumbnail_factory()
        view = ThumbnailView(viewmodel)
        self._bind_project_recording(view, view.video)
        if self._context is not None and self._context.project is not None:
            anchor = self._context.project.anchor_asset_id
            if anchor:
                viewmodel.catalogue_changed.connect(
                    lambda _catalogue: self._preselect(view.video, anchor),
                    Qt.ConnectionType.SingleShotConnection,
                )
        viewmodel.load()
        return view

    @staticmethod
    def _preselect(combo: QComboBox, asset_id: str) -> None:
        index = combo.findData(asset_id)
        if index >= 0:
            combo.setCurrentIndex(index)

    def _bind_project_recording(
        self, view: QWidget, combo: QComboBox, *, position: int = 1
    ) -> None:
        if self._context is None:
            return
        context = self._context
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        note = text_label("", "muted")
        layout.addWidget(note, 1)

        def use_current() -> None:
            identity = context.project
            if identity is not None:
                if combo.findData(identity.anchor_asset_id) >= 0:
                    self._preselect(combo, identity.anchor_asset_id)
                else:
                    note.setText(
                        "This project's recording is not in this list. Choose a recording below."
                    )

        button = action_button("Use project recording", use_current, "tertiary")
        layout.addWidget(button)

        def changed(identity: ProjectIdentity | None) -> None:
            row.setVisible(identity is not None)
            button.setEnabled(identity is not None and bool(identity.anchor_asset_id))
            button.setVisible(identity is not None and bool(identity.anchor_asset_id))
            note.setText(
                f"Project: {identity.title}. Recording selection below is independent."
                if identity is not None
                else ""
            )
            button.setToolTip("Use the current project's known recording. You can change it below.")

        context.project_changed.connect(changed)
        changed(context.project)
        root = view.layout()
        if isinstance(root, QVBoxLayout):
            root.insertWidget(position, row)
