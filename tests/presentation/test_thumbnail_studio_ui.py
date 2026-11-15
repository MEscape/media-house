"""Thumbnail Studio page: Create and My reactions against a fake facade."""

from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import cast

import pytest
from PIL import Image
from pytestqt.qtbot import QtBot

from media_house.modules.control_center.application.creative_studio import (
    CreativeStudio,
    DesignRow,
    DesignState,
    IdeaForm,
    ReactionRow,
)
from media_house.modules.control_center.application.thumbnail_studio import AssetRow
from media_house.modules.control_center.presentation.viewmodels.studio_viewmodel import (
    ReactionsViewModel,
    StudioViewModel,
)
from media_house.modules.control_center.presentation.views.studio_view import (
    CreateView,
    PoseDialog,
    ReactionsView,
)
from media_house.presentation.qt.dispatcher import UiDispatcher
from media_house.presentation.qt.job_bridge import UiJobRunner
from media_house.presentation.qt.status import StatusReporter
from media_house.shared.concurrency import JobContext
from media_house.shared.errors import Ok, Result
from media_house.shared.errors.handler import ErrorReport
from tests.support.fakes import ImmediateJobScheduler

pytestmark = pytest.mark.presentation


def _row(label: str, path: str, design: str, score: int) -> DesignRow:
    return DesignRow(
        label=label,
        asset_id=f"t_{design}",
        path=path,
        design=design,
        score=score,
        score_lines=("Attention: 18/20",),
        good=("One element clearly dominates the frame.",),
    )


@dataclass
class FakeCreative:
    picture: str
    calls: list[tuple[str, object]] = field(default_factory=list)
    rows: list[ReactionRow] = field(default_factory=list)

    def videos(self) -> tuple[AssetRow, ...]:
        return (AssetRow("vid", "lidl video"),)

    def pictures(self) -> tuple[AssetRow, ...]:
        return (
            AssetRow("box", "Golden Empire", self.picture),
            AssetRow("lidl", "Lidl", self.picture),
        )

    def reactions(self) -> tuple[ReactionRow, ...]:
        return tuple(self.rows)

    def detect(self, title: str) -> tuple[str, str, float]:
        return "ranking", "Ranking / Top N", 0.9

    def propose(
        self, form: IdeaForm, ctx: JobContext
    ) -> Result[tuple[str, tuple[DesignRow, ...]], str]:
        self.calls.append(("propose", form))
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

    def disclaimer(self) -> str:
        return "not a CTR prediction"

    def export(self, asset_id: str, destination: Path) -> Result[Path, str]:
        return Ok(destination)

    def update_reaction(self, row: ReactionRow, **changes: object) -> Result[ReactionRow, str]:
        self.calls.append(("update", (row.asset_id, changes)))
        return Ok(replace(row, status=str(changes.get("status", row.status))))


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
    vm = StudioViewModel(cast(CreativeStudio, creative), jobs, StatusReporter())
    view = CreateView(vm)
    qtbot.addWidget(view)
    vm.load()
    return view


def test_concepts_from_the_idea(create: CreateView, creative: FakeCreative) -> None:
    assert not create.generate.isEnabled()  # nothing to start from yet
    create.title.setText("Top 10 BESTE Lidl Batterien")
    create.title.editingFinished.emit()
    assert "Ranking" in create.detected.text()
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


def test_pose_dialog_skips_poses_you_have(qtbot: QtBot) -> None:
    dialog = PoseDialog({"shocked_hands_head_r"})
    qtbot.addWidget(dialog)
    chosen = dialog.chosen()
    assert "shocked_hands_head_r" not in chosen and len(chosen) >= 10
    assert "USD" in dialog.cost.text()
