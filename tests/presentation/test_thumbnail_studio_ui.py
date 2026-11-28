"""Thumbnail Studio page: Create and My reactions against a fake facade."""

import os
import threading
from dataclasses import asdict, dataclass, field, replace
from importlib import resources
from pathlib import Path
from string import Template
from typing import cast

import pytest
from PIL import Image
from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QMessageBox, QPushButton, QScrollArea, QWidget
from pytestqt.qtbot import QtBot

from media_house.modules.control_center.application.creative_studio import (
    CreativeStudio,
    DesignRow,
    DesignState,
    IdeaForm,
    IssueRow,
    LayerRow,
    ReactionRow,
    ReviewRow,
    RoundRow,
)
from media_house.modules.control_center.application.thumbnail_studio import AssetRow
from media_house.modules.control_center.presentation.contributor import ControlCenterUiContributor
from media_house.modules.control_center.presentation.viewmodels.studio_viewmodel import (
    ReactionsViewModel,
    StudioViewModel,
)
from media_house.modules.control_center.presentation.views.studio_view import (
    CreateView,
    PoseDialog,
    ReactionsView,
    ThumbnailStudioPage,
)
from media_house.presentation.components.studio import Disclosure
from media_house.presentation.qt.dispatcher import UiDispatcher
from media_house.presentation.qt.job_bridge import UiJobRunner
from media_house.presentation.qt.status import StatusReporter
from media_house.presentation.styling.theme import DARK, LIGHT
from media_house.shared.concurrency import JobContext, ThreadPoolJobScheduler
from media_house.shared.errors import Err, Ok, OperationCancelledError, Result
from media_house.shared.errors.handler import ErrorHandler, ErrorReport
from tests.support.fakes import HeldDeliveryScheduler, ImmediateJobScheduler

pytestmark = pytest.mark.presentation


LAYERS = (
    LayerRow("reaction", "Face", (0, 30, 760, 1080)),
    LayerRow("product:box", "Hero product", (900, 300, 1500, 900)),
    LayerRow("text", "Words", (80, 760, 1500, 1040)),
)


def _row(label: str, path: str, design: str, score: int) -> DesignRow:
    return DesignRow(
        label=label,
        asset_id=f"t_{design}",
        path=path,
        design=design,
        score=score,
        score_lines=("Attention: 18/20",),
        good=("One element clearly dominates the frame.",),
        layers=LAYERS,
    )


def _review(asset_id: str, total: int) -> ReviewRow:
    def issue(i: int, sev: str, title: str, fixable: bool) -> IssueRow:
        return IssueRow(
            index=i,
            severity=sev,
            title=title,
            reviewers="Composition & space",
            location="right",
            observation="The object covers 6 % of the frame.",
            problem="Not dominant.",
            recommendation="Enlarge it.",
            expected="",
            fix="Enlarge the main object" if fixable else "",
            fixable=fixable,
            objective=True,
            box=(900, 300, 1500, 900),
        )

    return ReviewRow(
        asset_id=asset_id,
        total=total,
        band="Noticeable improvements required",
        passed=False,
        vision=True,
        capped=False,
        quality="Richness 70% · Clarity 90% · Cohesion 80%",
        dimensions=("Concept: 10/15",),
        agents=("Creative director (vision · m): seen",),
        issues=(issue(0, "high", "Object small", True), issue(1, "low", "Repeats title", False)),
        plan=("Enlarge the main object",),
        conflicts=(),
        advice=(),
        keep=("Typography",),
        comparison=("Colour richness: weaker (60% of the reference)",),
        review=None,
    )


@dataclass
class FakeCreative:
    picture: str
    calls: list[tuple[str, object]] = field(default_factory=list)
    rows: list[ReactionRow] = field(default_factory=list)
    saved: list[AssetRow] = field(default_factory=list)
    imported: list[AssetRow] = field(default_factory=list)
    render_error: str = ""
    proposal_error: str = ""

    def background_formats(self) -> frozenset[str]:
        return frozenset()

    def videos(self) -> tuple[AssetRow, ...]:
        return (AssetRow("vid", "lidl video"),)

    def pictures(self) -> tuple[AssetRow, ...]:
        return (
            AssetRow("box", "Golden Empire", self.picture),
            AssetRow("lidl", "Lidl", self.picture),
            *self.imported,
        )

    def reactions(self) -> tuple[ReactionRow, ...]:
        return tuple(self.rows)

    def detect(self, title: str) -> tuple[str, str, float]:
        return "ranking", "Ranking / Top N", 0.9

    def propose(
        self, form: IdeaForm, ctx: JobContext
    ) -> Result[tuple[str, tuple[DesignRow, ...]], str]:
        self.calls.append(("propose", form))
        if self.proposal_error:
            return Err(self.proposal_error)
        return Ok(
            (
                "Ranking / Top N · words from the title",
                (
                    _row("Reaction + hero", self.picture, "a", 81),
                    _row("Big object", self.picture, "b", 88),
                    _row("Top N", self.picture, "c", 74),
                ),
            )
        )

    def render(
        self, design: object, video_id: str, ctx: JobContext, label: str = ""
    ) -> Result[DesignRow, str]:
        self.calls.append(("render", design))
        if self.render_error:
            return Err(self.render_error)
        return Ok(_row(label, self.picture, str(design), 90))

    def refine(self, design: object, action: str) -> tuple[object, str]:
        self.calls.append(("refine", (design, action)))
        return f"{design}+{action}", "changed"

    def variations(
        self, design: object, video_id: str, ctx: JobContext
    ) -> Result[tuple[DesignRow, ...], str]:
        return Ok((_row("A · stronger reaction", self.picture, "v1", 85),))

    def critique(self, row: DesignRow) -> tuple[str, ...]:
        return ("Make the words bigger.",)

    def benchmark_name(self) -> str:
        return "FEUERWERK x Lidl"

    def set_benchmark(self, asset_id: str) -> Result[str, str]:
        self.calls.append(("benchmark", asset_id))
        return Ok("New benchmark")

    def review(
        self, row: DesignRow, video_id: str, ctx: JobContext, *, title: str, vision: bool
    ) -> Result[ReviewRow, str]:
        self.calls.append(("review", (row.asset_id, title, vision)))
        return Ok(_review(row.asset_id, 72))

    def fix_selected(
        self,
        row: DesignRow,
        review: ReviewRow,
        indexes: object,
        video_id: str,
        ctx: JobContext,
        *,
        title: str,
        vision: bool,
    ) -> Result[tuple[RoundRow, ...], str]:
        self.calls.append(("fix", tuple(indexes)))  # type: ignore[arg-type]
        better = _row(row.label, self.picture, "fixed", 80)
        return Ok(
            (
                RoundRow(
                    index=0,
                    row=row,
                    review=review,
                    applied=(),
                    resolved=(),
                    introduced=(),
                    best=False,
                ),
                RoundRow(
                    index=1,
                    row=better,
                    review=_review(better.asset_id, 84),
                    applied=("Main object enlarged.",),
                    resolved=("Object small",),
                    introduced=(),
                    best=True,
                ),
            )
        )

    def improve(
        self,
        row: DesignRow,
        focus: str,
        video_id: str,
        ctx: JobContext,
        *,
        title: str,
        vision: bool,
        rounds: int,
    ) -> Result[tuple[RoundRow, ...], str]:
        self.calls.append(("improve", (focus, rounds, vision)))
        first = RoundRow(
            index=0,
            row=row,
            review=_review(row.asset_id, 70),
            applied=(),
            resolved=(),
            introduced=(),
            best=False,
        )
        r1 = _row(row.label, self.picture, "r1", 86)
        r2 = _row(row.label, self.picture, "r2", 79)
        return Ok(
            (
                first,
                RoundRow(
                    index=1,
                    row=r1,
                    review=_review(r1.asset_id, 86),
                    applied=("Bigger bursts.",),
                    resolved=("Empty region",),
                    introduced=(),
                    best=True,
                ),
                RoundRow(
                    index=2,
                    row=r2,
                    review=_review(r2.asset_id, 79),
                    applied=("Words bigger.",),
                    resolved=(),
                    introduced=("Tangent",),
                    best=False,
                ),
            )
        )

    @staticmethod
    def state(design: object) -> DesignState:
        return DesignState(
            line1="TOP 10",
            line2="",
            accent_word="10",
            accent="yellow",
            reaction_id="r1",
            face_side="left",
            text_top=False,
            glow=0.45,
            intensity=0.6,
            elements=frozenset(),
            price="",
            has_face=True,
        )

    @staticmethod
    def edit(design: object, state: DesignState) -> Result[object, str]:
        return Ok(f"{design}|{state.line1}")

    def budget(self) -> tuple[str, int]:
        return "AI spend today 0.10 of 2.00 USD", 3

    def disclaimer(self) -> str:
        return "not a CTR prediction"

    def export(self, asset_id: str, destination: Path) -> Result[Path, str]:
        return Ok(destination)

    def elements(self) -> tuple[AssetRow, ...]:
        return (AssetRow("star", "Star", self.picture),)

    def presets(self) -> tuple[AssetRow, ...]:
        return tuple(self.saved)

    @staticmethod
    def place(
        design: object,
        layer: str,
        *,
        dx: float = 0,
        dy: float = 0,
        scale: float = 1,
        turn: float = 0,
    ) -> object:
        return f"{design}@{layer}:{dx:.0f},{dy:.0f},{scale:.2f},{turn:.0f}"

    @staticmethod
    def hide(design: object, layer: str) -> object:
        return f"{design}-{layer}"

    @staticmethod
    def reset(design: object, layer: str = "") -> object:
        return f"{design}~{layer or 'all'}"

    @staticmethod
    def add_element(design: object, asset_id: str) -> Result[object, str]:
        return Ok(f"{design}+el:{asset_id}")

    def save_preset(self, asset_id: str, name: str) -> Result[AssetRow, str]:
        row = AssetRow(asset_id, name, self.picture)
        self.saved.append(row)
        return Ok(row)

    def delete_preset(self, asset_id: str) -> Result[None, str]:
        self.saved = [r for r in self.saved if r.asset_id != asset_id]
        return Ok(None)

    def apply_preset(self, design: object, preset_id: str) -> Result[tuple[object, str], str]:
        return Ok((f"{design}<{preset_id}", "Look taken from the preset."))

    def update_reaction(self, row: ReactionRow, **changes: object) -> Result[ReactionRow, str]:
        self.calls.append(("update", (row.asset_id, changes)))
        status = str(changes.get("status", row.status))
        updated = replace(
            row,
            status=status,
            name=str(changes.get("name", row.name)),
            expression=str(changes.get("expression", row.expression)),
            gaze=str(changes.get("gaze", row.gaze)),
            usable=status == "approved",
        )
        self.rows = [updated if item.asset_id == row.asset_id else item for item in self.rows]
        return Ok(updated)

    def import_picture(self, path: Path) -> Result[AssetRow, str]:
        row = AssetRow(f"imported-{path.stem}", path.stem, self.picture)
        self.imported.append(row)
        return Ok(row)

    def read_reference(self, asset_id: str, ctx: JobContext) -> Result[object, str]:
        self.calls.append(("read_reference", asset_id))
        return Ok(asset_id)

    @staticmethod
    def describe_reference(reading: object) -> str:
        return f"Reference: {reading}"

    def apply_reference(
        self, design: object, reading: object, influence: str
    ) -> tuple[object, str]:
        self.calls.append(("apply_reference", reading))
        return f"{design}+ref:{reading}", "Reference applied."


@pytest.fixture
def creative(tmp_path: Path) -> FakeCreative:
    picture = tmp_path / "p.png"
    Image.new("RGB", (1920, 1080), (5, 5, 10)).save(picture)
    rows = [
        ReactionRow(
            asset_id="r1",
            name="Shocked",
            path=str(picture),
            expression="shocked",
            gaze="right",
            status="pending",
            kind="generated",
            favorite=False,
            usable=False,
            pose_id="shocked_hands_head_r",
            info=None,
        )
    ]
    return FakeCreative(str(picture), rows=rows)


@pytest.fixture
def jobs(dispatcher: UiDispatcher, unhandled_errors: list[ErrorReport]) -> UiJobRunner:
    return UiJobRunner(
        ImmediateJobScheduler(), dispatcher, on_unhandled_error=unhandled_errors.append
    )


@pytest.fixture
def create(qtbot: QtBot, creative: FakeCreative, jobs: UiJobRunner) -> CreateView:
    if os.name == "nt" and not QFontDatabase.families():
        fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        for filename in ("segoeui.ttf", "seguisb.ttf", "segoeuib.ttf"):
            QFontDatabase.addApplicationFont(str(fonts / filename))
    vm = StudioViewModel(cast(CreativeStudio, creative), jobs, StatusReporter())
    view = CreateView(vm)
    qtbot.addWidget(view)
    vm.load()
    view.video.setCurrentIndex(view.video.findData("vid"))
    return view


def test_concepts_from_the_idea(create: CreateView, creative: FakeCreative) -> None:
    assert not create.generate.isEnabled()  # nothing to start from yet
    create.title.setText("Top 10 BESTE Lidl Batterien")
    create.title.editingFinished.emit()
    assert "Ranking" in create.detected.text()
    assert not create.detected.isHidden()
    create.product_pick.setCurrentIndex(create.product_pick.findData("box"))
    create.add_product.click()
    create.logo.setCurrentIndex(create.logo.findData("lidl"))
    create.price.setText("29,99 €")
    create.generate.click()

    form = creative.calls[-1][1]
    assert isinstance(form, IdeaForm)
    assert (form.title, form.product_ids, form.logo_id, form.price) == (
        "Top 10 BESTE Lidl Batterien",
        ("box",),
        "lidl",
        "29,99 €",
    )
    assert create.strip.count() == 3
    assert "88" in create.score.text()  # the best concept is shown first
    assert create.preview.has_picture()


def test_creation_requires_real_source_and_hides_unavailable_tools(create: CreateView) -> None:
    create.video.setCurrentIndex(0)
    create.title.setText("My next video")
    assert not create.generate.isEnabled()
    assert "picture" in create.input_hint.text()
    assert not create.inspector.isTabVisible(1)
    assert create.preview_stack.currentIndex() == 0
    create.add_product.click()
    assert create.generate.isEnabled()
    create.generate.click()
    assert create.inspector.isTabVisible(1)
    assert create.preview_stack.currentIndex() == 1
    assert create.strip.count() == 3


def test_automatic_background_keeps_title_only_creation_available(create: CreateView) -> None:
    create.video.setCurrentIndex(0)
    create._vm.background_formats = frozenset({"ranking"})
    create.title.setText("A video with a generated background")
    assert create.generate.isEnabled()


def test_cached_background_availability_tracks_the_selected_format(create: CreateView) -> None:
    create.video.setCurrentIndex(0)
    create._vm.background_formats = frozenset({"ranking"})
    create.title.setText("A ranking video")
    assert create.generate.isEnabled()
    create.format.setCurrentIndex(create.format.findData("mystery"))
    assert not create.generate.isEnabled()
    assert "picture" in create.input_hint.text()
    create.format.setCurrentIndex(create.format.findData("ranking"))
    assert create.generate.isEnabled()


def test_review_issue_explanations_are_visible_after_selection(create: CreateView) -> None:
    create.title.setText("A studio video")
    create.generate.click()
    create._vm.run_review()
    create.rv_issues.setCurrentRow(0)
    assert create.rv_detail.text()
    assert not create.rv_detail.isHidden()


def test_contextual_notes_and_critique_remain_visible(create: CreateView) -> None:
    create.title.setText("A studio video")
    create.generate.click()
    create._vm.note_changed.emit("Keep this successful adjustment.")
    assert not create.note.isHidden()
    create._vm.critique_changed.emit(("Make the headline easier to read.",))
    assert not create.critique.isHidden()
    create._vm.current_changed.emit(create._vm.current)
    assert create.note.text() == "Keep this successful adjustment."


def test_busy_feedback_preserves_inputs_and_resets_indeterminate_progress(
    create: CreateView,
) -> None:
    create.title.setText("A video in progress")
    create.progress.setRange(0, 100)
    create.progress.setValue(95)
    create._on_busy(True)
    create._on_progress(0, 0, "Rendering the next concept")
    assert create.progress.maximum() == 0
    assert create.status.text() == "Rendering the next concept"
    assert create.title.isReadOnly()
    assert not create.fine_tune.isEnabled()
    assert not create.generate.isEnabled()
    assert not create.add_product.isEnabled()
    create._on_busy(False)
    assert create.title.text() == "A video in progress"
    assert not create.title.isReadOnly()
    assert create.generate.isEnabled()


@pytest.mark.parametrize("size", [(720, 440), (1000, 480), (1160, 660), (1640, 840), (2280, 1200)])
@pytest.mark.parametrize("dark", [False, True])
def test_thumbnail_controls_fit_supported_content_sizes(
    qtbot: QtBot, create: CreateView, size: tuple[int, int], dark: bool
) -> None:
    stylesheet = (
        resources.files("media_house.presentation")
        .joinpath("resources/styles/base.qss")
        .read_text(encoding="utf-8")
    )
    create.setStyleSheet(Template(stylesheet).substitute(asdict(DARK if dark else LIGHT)))
    create.resize(*size)
    create.show()
    create.title.setText("A studio video")
    create.generate.click()
    create.layer_pick.setCurrentIndex(create.layer_pick.findData("text"))
    create.layer_pick.activated.emit(create.layer_pick.currentIndex())
    create.inspector.setCurrentIndex(1)
    for disclosure in create.findChildren(Disclosure):
        disclosure.toggle.setChecked(True)
    for inspector_index in (0, 1):
        create.inspector.setCurrentIndex(inspector_index)
        qtbot.wait(20)
        assert create.width() == size[0]
        for area in create.findChildren(QScrollArea):
            if area.isVisibleTo(create):
                assert area.horizontalScrollBar().maximum() == 0, [
                    (type(child).__name__, child.accessibleName(), child.minimumSizeHint().width())
                    for child in area.widget().findChildren(QWidget)
                    if child.minimumSizeHint().width() > area.viewport().width()
                ]
        for button in create.findChildren(QPushButton):
            if button.isVisibleTo(create):
                assert button.width() >= button.minimumSizeHint().width(), button.text()
    assert create.preview.width() >= 300


def test_one_click_refinement_renders_and_can_be_undone(
    create: CreateView, creative: FakeCreative
) -> None:
    create.title.setText("x")
    create.generate.click()
    assert not create.undo.isEnabled()
    create.refine_buttons[0].click()
    assert creative.calls[-1] == ("render", "b+stronger_reaction")
    assert create.undo.isEnabled()
    create.undo.click()
    assert creative.calls[-1] == ("render", "b")


def test_fine_tune_applies_the_values(create: CreateView, creative: FakeCreative) -> None:
    create.title.setText("x")
    create.generate.click()
    assert create.ft_line1.text() == "TOP 10"
    create.ft_line1.setText("TOP 5")
    create.ft_apply.click()
    assert creative.calls[-1] == ("render", "b|TOP 5")


def test_unapplied_adjustments_cannot_export_or_be_replaced_by_another_design(
    create: CreateView,
) -> None:
    create.title.setText("A studio video")
    create.generate.click()
    create.ft_line1.setText("A carefully written replacement")

    assert not create.export.isEnabled()
    assert not create.strip.isEnabled()
    assert not create.rv_run.isEnabled()
    assert "Apply" in create.status.text()


def test_failed_adjustment_preserves_its_fields_for_retry(
    create: CreateView, creative: FakeCreative
) -> None:
    create.title.setText("A studio video")
    create.generate.click()
    previous = create._vm.current
    create.ft_line1.setText("Keep these words")
    creative.render_error = "Try rendering again."
    create.ft_apply.click()

    assert create._vm.current is previous
    assert create.ft_line1.text() == "Keep these words"
    assert not create.export.isEnabled()
    assert create.ft_apply.isEnabled()


def test_republishing_current_row_does_not_replace_an_unapplied_adjustment(
    create: CreateView,
) -> None:
    create.title.setText("A studio video")
    create.generate.click()
    create.ft_line1.setText("Keep these words")

    create._vm.current_changed.emit(create._vm.current)

    assert create.ft_line1.text() == "Keep these words"


def test_reset_adjustments_keeps_current_design_and_releases_actions(create: CreateView) -> None:
    create.title.setText("A studio video")
    create.generate.click()
    row = create._vm.current
    history = list(create._vm._undo)
    create.ft_line1.setText("Draft")
    create.preset_name.setText("New look")
    assert create.has_unapplied_adjustments
    assert not create.preset_save.isEnabled()

    create.ft_reset.click()

    assert create._vm.current is row
    assert create._vm._undo == history
    assert create.ft_line1.text() == "TOP 10"
    assert not create.has_unapplied_adjustments
    assert create.export.isEnabled()
    assert create.preset_save.isEnabled()


def test_catalogue_refresh_preserves_failed_render_feedback(
    create: CreateView, creative: FakeCreative
) -> None:
    create.title.setText("A studio video")
    create.generate.click()
    creative.render_error = "Please retry the render."
    create._vm.refine("first")
    error = create.error.text()

    create._vm.load()

    assert error and create.error.text() == error


@pytest.mark.parametrize("operation", ["refine", "preset"])
def test_thumbnail_lookups_run_off_thread_with_feedback_before_they_finish(
    create: CreateView,
    creative: FakeCreative,
    qtbot: QtBot,
    dispatcher: UiDispatcher,
    monkeypatch: pytest.MonkeyPatch,
    operation: str,
) -> None:
    create.title.setText("A studio video")
    create.generate.click()
    before = create._vm.current
    started, release = threading.Event(), threading.Event()
    threads: list[threading.Thread] = []
    heartbeat: list[bool] = []

    def change(design: object, _action: str) -> tuple[object, str]:
        threads.append(threading.current_thread())
        started.set()
        release.wait(3)
        return f"{design}+changed", "Changed"

    monkeypatch.setattr(creative, "refine", change)
    monkeypatch.setattr(creative, "apply_preset", lambda design, key: Ok(change(design, key)))
    scheduler = ThreadPoolJobScheduler(max_workers=1, error_handler=ErrorHandler())
    errors: list[ErrorReport] = []
    create._vm._jobs = UiJobRunner(scheduler, dispatcher, errors.append)
    try:
        if operation == "refine":
            create._vm.refine("larger")
        else:
            create._vm.apply_preset("a-look")
        assert create._busy and not create.export.isEnabled()
        qtbot.waitUntil(started.is_set, timeout=1000)
        QTimer.singleShot(0, lambda: heartbeat.append(True))
        qtbot.waitUntil(lambda: bool(heartbeat), timeout=1000)
        assert threads == [threads[0]] and threads[0] is not threading.main_thread()
        assert create._vm.current is before
        release.set()
        qtbot.waitUntil(lambda: not create._busy, timeout=3000)
        assert create._vm.current is not before
        assert not errors
    finally:
        release.set()
        qtbot.waitUntil(lambda: create._vm._pending == 0, timeout=3000)
        scheduler.shutdown(timeout=3)


def test_benchmark_getter_uses_loaded_cache_without_library_io(
    creative: FakeCreative, jobs: UiJobRunner, monkeypatch: pytest.MonkeyPatch
) -> None:
    reads: list[bool] = []
    monkeypatch.setattr(creative, "benchmark_name", lambda: reads.append(True) or "A benchmark")
    vm = StudioViewModel(cast(CreativeStudio, creative), jobs, StatusReporter())
    assert vm.benchmark_name() == ""
    assert reads == []
    vm.load()
    assert vm.benchmark_name() == "A benchmark"
    assert reads == [True]


def test_old_thumbnail_catalogue_cannot_remove_a_new_import(
    create: CreateView, creative: FakeCreative, dispatcher: UiDispatcher
) -> None:
    scheduler = HeldDeliveryScheduler()
    create._vm._jobs = UiJobRunner(scheduler, dispatcher, lambda _report: None)
    create._vm.load()
    creative.imported.append(AssetRow("new-picture", "New picture", creative.picture))
    create._vm.load()
    scheduler.pending[1]()
    scheduler.pending[0]()

    assert create.product_pick.findData("new-picture") >= 0


def test_old_benchmark_read_cannot_replace_a_successful_benchmark_change(
    create: CreateView, dispatcher: UiDispatcher
) -> None:
    scheduler = HeldDeliveryScheduler()
    create._vm._jobs = UiJobRunner(scheduler, dispatcher, lambda _report: None)
    create._vm.load()
    create._vm.set_benchmark("another-reference")
    scheduler.pending[1]()
    scheduler.pending[0]()

    assert create._vm.benchmark_name() == "New benchmark"
    assert "New benchmark" in create.rv_bench.text()


def _master_to_widget(create: CreateView, x: float, y: float) -> QPoint:
    canvas = create.preview
    f = min(canvas.width() / 1920, canvas.height() / 1080)
    ox, oy = (canvas.width() - 1920 * f) / 2, (canvas.height() - 1080 * f) / 2
    return QPoint(round(ox + x * f), round(oy + y * f))


def test_drag_a_layer_moves_it_once(
    qtbot: QtBot, create: CreateView, creative: FakeCreative
) -> None:
    create.resize(1400, 900)
    create.show()
    qtbot.waitExposed(create)
    create.title.setText("x")
    create.generate.click()
    canvas = create.preview
    start = _master_to_widget(create, 1200, 600)  # the hero product (over the face's box edge)
    end = _master_to_widget(create, 1000, 500)
    qtbot.mousePress(canvas, Qt.MouseButton.LeftButton, pos=start)  # type: ignore[no-untyped-call]
    assert canvas.selected == "product:box"
    assert create.layer_pick.currentData() == "product:box"
    qtbot.mouseMove(canvas, end)  # type: ignore[no-untyped-call]
    qtbot.mouseRelease(canvas, Qt.MouseButton.LeftButton, pos=end)  # type: ignore[no-untyped-call]
    name, design = creative.calls[-1]
    assert name == "render"
    assert isinstance(design, str) and design.startswith("b@product:box:")
    dx, dy = (float(v) for v in design.split(":")[-1].split(",")[:2])
    assert -230 < dx < -170 and -130 < dy < -70  # master pixels, whatever the widget size
    assert create.undo.isEnabled()


def test_layer_buttons_hide_reset_and_resize(
    qtbot: QtBot, create: CreateView, creative: FakeCreative
) -> None:
    create.title.setText("x")
    create.generate.click()
    assert not create.hide_layer.isEnabled()  # nothing selected yet
    create.layer_pick.setCurrentIndex(create.layer_pick.findData("text"))
    create.layer_pick.activated.emit(create.layer_pick.currentIndex())
    assert create.preview.selected == "text"
    create.hide_layer.click()
    assert creative.calls[-1] == ("render", "b-text")
    create.reset_all.click()
    assert creative.calls[-1] == ("render", "b-text~all")
    create.layer_pick.setCurrentIndex(create.layer_pick.findData("reaction"))
    create.layer_pick.activated.emit(create.layer_pick.currentIndex())
    create.bigger.click()  # settles after a short pause: one render for many clicks
    create.bigger.click()
    qtbot.waitUntil(lambda: str(creative.calls[-1][1]).startswith("b-text~all@reaction"))
    assert creative.calls[-1] == ("render", "b-text~all@reaction:0,0,1.32,0")


def test_own_elements_and_presets(create: CreateView, creative: FakeCreative) -> None:
    create.title.setText("x")
    create.generate.click()
    assert create.element_pick.count() == 1
    create.element_add.click()
    assert creative.calls[-1] == ("render", "b+el:star")
    assert not create.preset_save.isEnabled()  # needs a name
    create.preset_name.setText("Lidl ranking")
    create.preset_save.click()
    assert [r.name for r in creative.saved] == ["Lidl ranking"]
    assert create.preset_pick.count() == 1
    create.preset_apply.click()
    assert creative.calls[-1] == ("render", "b+el:star<t_b+el:star")
    create.preset_delete.click()
    assert create.preset_pick.count() == 0


def test_reactions_review(qtbot: QtBot, creative: FakeCreative, jobs: UiJobRunner) -> None:
    vm = ReactionsViewModel(cast(CreativeStudio, creative), jobs)
    view = ReactionsView(vm)
    qtbot.addWidget(view)
    vm.load()
    assert view.grid.count() == 1
    view.grid.setCurrentRow(0)
    assert "pending" in view.state.text()
    view.approve.click()
    assert creative.calls[-1] == ("update", ("r1", {"status": "approved"}))
    assert "approved" in view.state.text()


def test_pose_dialog_never_preselects_more_than_the_budget(qtbot: QtBot) -> None:
    dialog = PoseDialog(set(), budget=("AI spend today 0.40 of 0.50 USD", 2))
    qtbot.addWidget(dialog)
    assert len(dialog.chosen()) == 2
    assert "0.40" in dialog.limits.text() and dialog.ok.isEnabled()
    dialog.list.item(5).setCheckState(Qt.CheckState.Checked)
    assert not dialog.ok.isEnabled()


def test_pose_dialog_skips_poses_you_have(qtbot: QtBot) -> None:
    dialog = PoseDialog({"shocked_hands_head_r"})
    qtbot.addWidget(dialog)
    chosen = dialog.chosen()
    assert "shocked_hands_head_r" not in chosen and len(chosen) >= 10
    assert "USD" in dialog.cost.text()


def test_ai_quality_review_panel(create: CreateView, creative: FakeCreative) -> None:
    create.title.setText("Golden Empire bei Lidl")
    create.generate.click()
    assert not create.rv_fix.isEnabled()  # nothing reviewed yet
    create.rv_run.click()
    assert creative.calls[-1] == ("review", ("t_b", "Golden Empire bei Lidl", True))
    assert "72/100" in create.rv_score.text()
    assert create.rv_issues.count() == 2
    high, low = create.rv_issues.item(0), create.rv_issues.item(1)
    assert high.checkState() is Qt.CheckState.Checked  # fixable and high: pre-ticked
    assert not low.flags() & Qt.ItemFlag.ItemIsUserCheckable  # no automatic fix
    assert create.preview._findings  # the defects are drawn on the canvas
    create.rv_issues.setCurrentRow(0)
    assert "Enlarge it." in create.rv_detail.text()
    assert "Colour richness" in create.rv_compare.text()

    create.rv_fix.click()
    assert creative.calls[-1] == ("fix", (0,))
    assert "84/100" in create.rv_score.text()
    assert create.rv_rounds.count() == 2

    # autonomous rounds keep the best one (round 1), not the last one
    create.rv_vision.setChecked(False)
    create.rv_focus[1].click()  # "Improve visual density"
    assert creative.calls[-1] == ("improve", ("density", 3, False))
    assert "86/100" in create.rv_score.text()
    assert create.rv_rounds.count() == 3 and "★" in create.rv_rounds.item(1).text()
    # every round can be reopened
    create.rv_rounds.itemClicked.emit(create.rv_rounds.item(2))
    assert "79/100" in create.rv_score.text()
    create.undo.click()
    assert creative.calls[-1][0] == "render"

    create.rv_auto.setChecked(False)
    create.rv_focus[0].click()
    assert creative.calls[-1] == ("improve", ("critical", 1, False))


@pytest.mark.parametrize("failure", ["expected", "unexpected", "cancelled"])
def test_failed_edits_undo_and_redo_preserve_history(
    create: CreateView, creative: FakeCreative, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    create.title.setText("A video")
    create.generate.click()
    vm = create._vm
    vm.refine("first")
    vm.refine("second")
    vm.undo()
    before = vm.current
    undo, redo = list(vm._undo), list(vm._redo)

    def fail(*_args: object, **_kwargs: object) -> Result[DesignRow, str]:
        if failure == "unexpected":
            raise RuntimeError("Renderer failed")
        if failure == "cancelled":
            raise OperationCancelledError("Rendering cancelled")
        return Err("Rendering failed; try again.")

    monkeypatch.setattr(creative, "render", fail)
    for operation in (lambda: vm.refine("third"), vm.undo, vm.redo):
        operation()
        assert vm.current is before
        assert vm._undo == undo
        assert vm._redo == redo
        assert create.error.text()
        assert create.undo.isEnabled() and create.redo.isEnabled()


def test_failed_new_concepts_keep_previous_design_provenance(
    create: CreateView, creative: FakeCreative
) -> None:
    create.title.setText("First video")
    create.generate.click()
    previous, video, title = create._vm.current, create._vm.video_id, create._vm.title
    creative.proposal_error = "No usable pictures."
    create._vm.propose(IdeaForm(title="Another video", video_id="another-recording"))
    assert create._vm.current is previous
    assert (create._vm.video_id, create._vm.title) == (video, title)


def test_new_concepts_clear_previous_review_rounds(create: CreateView) -> None:
    create.title.setText("First video")
    create.generate.click()
    create._vm.run_review()
    create._vm.fix_selected([0])
    assert create._vm.rounds
    create.title.setText("Next video")
    create.generate.click()
    assert not create._vm.rounds and create.rv_rounds.count() == 0


def test_busy_review_discards_debounced_canvas_gesture(
    qtbot: QtBot, create: CreateView, creative: FakeCreative
) -> None:
    create.title.setText("A video")
    create.generate.click()
    create.preview.select("text")
    create.preview.nudge(scale=1.1)
    assert create.preview._settle.isActive()
    create._vm.run_review()
    qtbot.wait(500)
    assert not any(name == "render" for name, _value in creative.calls)


def test_reference_reading_matches_the_selected_picture(
    create: CreateView, creative: FakeCreative
) -> None:
    create.title.setText("A video")
    create.generate.click()
    assert not create.ref_apply.isEnabled()
    create._vm.read_reference("box")
    assert create.ref_apply.isEnabled()
    create.ref_pick.setCurrentIndex(create.ref_pick.findData("lidl"))
    assert not create.ref_apply.isEnabled() and not create._vm.reference_ready
    create._vm.apply_reference("medium")
    assert not any(name == "apply_reference" for name, _value in creative.calls)
    create._vm.read_reference("lidl")
    create.ref_apply.click()
    assert ("apply_reference", "lidl") in creative.calls


def test_imported_reference_is_selected_and_read_after_catalogue_refresh(
    create: CreateView, creative: FakeCreative
) -> None:
    create._vm.import_picture(creative.picture, "reference")
    assert create.ref_pick.currentData() == "imported-p"
    assert create._vm.reference_ready
    assert "imported-p" in create.ref_text.text()


def test_failed_preset_save_preserves_name_for_retry(
    create: CreateView, creative: FakeCreative, monkeypatch: pytest.MonkeyPatch
) -> None:
    create.title.setText("A video")
    create.generate.click()
    monkeypatch.setattr(creative, "save_preset", lambda *_args: Err("Could not save preset."))
    create.preset_name.setText("My carefully chosen look")
    create.preset_save.click()
    assert create.preset_name.text() == "My carefully chosen look"
    assert "Could not save" in create.error.text()


def test_reaction_details_survive_approval_and_catalogue_refresh(
    qtbot: QtBot, creative: FakeCreative, jobs: UiJobRunner
) -> None:
    vm = ReactionsViewModel(cast(CreativeStudio, creative), jobs)
    view = ReactionsView(vm)
    qtbot.addWidget(view)
    vm.load()
    view.grid.setCurrentRow(0)
    view.name.setText("A carefully named reaction")
    view.approve.click()
    vm.load()
    assert view.name.text() == "A carefully named reaction"
    assert "Unsaved details" in view.state.text()
    assert view.save.isEnabled()
    view.save.click()
    assert not view.save.isEnabled()
    assert "Unsaved" not in view.state.text()


def test_approved_reaction_immediately_unblocks_face_only_creation(
    qtbot: QtBot, creative: FakeCreative, jobs: UiJobRunner, monkeypatch: pytest.MonkeyPatch
) -> None:
    create_vm = StudioViewModel(cast(CreativeStudio, creative), jobs, StatusReporter())
    reaction_vm = ReactionsViewModel(cast(CreativeStudio, creative), jobs)
    contributor = ControlCenterUiContributor(
        resolve=lambda: pytest.fail("Unused"),
        sounds=lambda: pytest.fail("Unused"),
        review=lambda: pytest.fail("Unused"),
        thumbnail=lambda: pytest.fail("Unused"),
        studio=lambda: (create_vm, reaction_vm),
    )
    monkeypatch.setattr(contributor, "_classic_thumbnail_view", QWidget)
    page = contributor._thumbnail_view()
    assert isinstance(page, ThumbnailStudioPage)
    qtbot.addWidget(page)
    page.create_view.title.setText("A face-led video")
    assert not page.create_view.generate.isEnabled()
    page.reactions_view.grid.setCurrentRow(0)
    page.reactions_view.approve.click()
    assert page.create_view.use_face.isEnabled()
    page.create_view.use_face.setChecked(True)
    assert page.create_view.generate.isEnabled()


@pytest.mark.parametrize(
    ("answer", "expected"),
    [(QMessageBox.StandardButton.Cancel, False), (QMessageBox.StandardButton.Discard, True)],
)
@pytest.mark.parametrize("draft_kind", ["reaction", "adjustments"])
def test_close_preserves_thumbnail_draft_until_explicit_discard(
    qtbot: QtBot,
    create: CreateView,
    creative: FakeCreative,
    jobs: UiJobRunner,
    monkeypatch: pytest.MonkeyPatch,
    answer: QMessageBox.StandardButton,
    expected: bool,
    draft_kind: str,
) -> None:
    reaction_vm = ReactionsViewModel(cast(CreativeStudio, creative), jobs)
    reactions = ReactionsView(reaction_vm)
    page = ThumbnailStudioPage(create, reactions, QWidget())
    qtbot.addWidget(page)
    reaction_vm.load()
    reactions.grid.setCurrentRow(0)
    if draft_kind == "reaction":
        reactions.name.setText("An unsaved reaction name")
    else:
        create.title.setText("A studio video")
        create.generate.click()
        create.ft_line1.setText("An unapplied caption")
    monkeypatch.setattr(QMessageBox, "warning", lambda *_args: answer)
    try:
        assert page.confirm_close() is expected
        if draft_kind == "reaction":
            assert reactions.name.text() == "An unsaved reaction name"
        else:
            assert create.ft_line1.text() == "An unapplied caption"
    finally:
        create.setParent(None)


def test_returning_to_thumbnail_refreshes_pictures_without_losing_adjustments(
    qtbot: QtBot, create: CreateView, creative: FakeCreative, jobs: UiJobRunner
) -> None:
    reaction_vm = ReactionsViewModel(cast(CreativeStudio, creative), jobs)
    reactions = ReactionsView(reaction_vm)
    page = ThumbnailStudioPage(create, reactions, QWidget())
    qtbot.addWidget(page)
    try:
        page.show()
        create.title.setText("A studio video")
        create.generate.click()
        row = create._vm.current
        create.ft_line1.setText("An unapplied caption")
        page.hide()
        creative.imported.append(AssetRow("external", "Imported elsewhere", creative.picture))
        page.show()

        assert create.product_pick.findData("external") >= 0
        assert create._vm.current is row
        assert create.ft_line1.text() == "An unapplied caption"
        assert create.has_unapplied_adjustments
    finally:
        create.setParent(None)


def test_return_during_render_queues_one_catalogue_refresh_until_idle(
    qtbot: QtBot,
    create: CreateView,
    creative: FakeCreative,
    jobs: UiJobRunner,
    dispatcher: UiDispatcher,
) -> None:
    reactions = ReactionsView(ReactionsViewModel(cast(CreativeStudio, creative), jobs))
    page = ThumbnailStudioPage(create, reactions, QWidget())
    qtbot.addWidget(page)
    scheduler = HeldDeliveryScheduler()
    create._vm._jobs = UiJobRunner(scheduler, dispatcher, lambda _report: None)
    try:
        page.show()
        create._vm.propose(IdeaForm(title="A studio video", video_id="vid"))
        page.hide()
        creative.imported.append(AssetRow("external", "Imported elsewhere", creative.picture))
        page.show()
        assert len(scheduler.pending) == 1
        scheduler.pending[0]()
        assert len(scheduler.pending) == 2
        scheduler.pending[1]()

        assert create.product_pick.findData("external") >= 0
        assert not create._busy
    finally:
        create.setParent(None)
