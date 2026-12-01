"""Fakes for the cut review (A09): a review queue, a reviewer that records its commands, a
decoder of synthetic sound and a library that knows one original recording."""

from dataclasses import dataclass, field, replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from media_house.modules.control_center.application.cut_review import (
    CutReview,
    PreviewWindow,
    RenderedPreview,
)
from media_house.modules.editing_intelligence.application.contracts import (
    PlanEditCommand,
    ReviewEditCommand,
    ReviewItem,
    ReviewQueue,
    VerdictRecord,
    WordSpan,
)
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import Err, NotFoundError, Ok, Result, ValidationError
from tests.support.asset_dto import make_asset


def item(**changes: Any) -> ReviewItem:
    """A pending 1 s pause trim at 10 to 11 s between two words, in a 60 s recording."""
    base = ReviewItem(
        key="a1:10/1-11/1:pause",
        kind="pause",
        asset_id="a1",
        start=10.0,
        end=11.0,
        proposed=None,
        reason="silence between sentences",
        confidence=0.4,
        provenance="boundaries word_aligned / word_aligned; needs_review; evidence: audio",
        pending=True,
        applied=False,
        review="",
        verdict=None,
        stale="",
        moves_video=True,
        decision_id="dec:0:u001",
        source_duration=60.0,
        words=(WordSpan(9.0, 9.6), WordSpan(11.3, 11.8)),
        words_known=True,
    )
    return replace(base, **changes)


def queue(*items: ReviewItem, history: tuple[VerdictRecord, ...] = ()) -> ReviewQueue:
    return ReviewQueue(
        plan_asset_id="plan-2",
        plan_version=2,
        profile="talking_head",
        items=items or (item(),),
        history=history,
        orphaned=(),
        command=PlanEditCommand(("a1",)),
    )


@dataclass
class Queues:
    found: ReviewQueue | None = field(default_factory=queue)
    asked: list[str] = field(default_factory=list)

    def execute(self, asset_id: str, *, profile: str | None = None) -> Any:
        self.asked.append(asset_id)
        return Ok(self.found)


@dataclass
class Reviewer:
    commands: list[ReviewEditCommand] = field(default_factory=list)
    refuse: str = ""

    def execute(self, command: ReviewEditCommand, ctx: object) -> Any:
        self.commands.append(command)
        if self.refuse:
            return Err(ValidationError(self.refuse, user_message=self.refuse))
        return Ok(SimpleNamespace(plan=SimpleNamespace(plan_version=3)))


@dataclass
class Clips:
    """Renders a recording of ``duration`` seconds; remembers what it was asked."""

    duration: float = 60.0
    rendered: list[tuple[PreviewWindow, Path, Path]] = field(default_factory=list)
    fail: str = ""

    def render(
        self,
        source: Path,
        window: PreviewWindow,
        *,
        original: Path,
        proposed: Path,
        cancellation: CancellationToken,
    ) -> Result[RenderedPreview, str]:
        if self.fail:
            return Err(self.fail)
        self.rendered.append((window, original, proposed))
        seconds = max(0.0, min(window.end, self.duration) - window.start)
        return Ok(RenderedPreview(seconds, ((-0.5, 0.5),) * 10))


class Library:
    def search(self, query: object = None) -> Any:
        return SimpleNamespace(items=[make_asset("a1", display_name="interview")])

    def local_path(self, asset_id: str) -> Any:
        if asset_id != "a1":
            return Err(NotFoundError(asset_id))
        return Ok(Path("/media/a1.mp4"))


def build(
    tmp_path: Path,
    *,
    queues: Queues | None = None,
    reviewer: Reviewer | None = None,
    clips: Clips | None = None,
) -> tuple[CutReview, Queues, Reviewer, Clips]:
    queues, reviewer, clips = queues or Queues(), reviewer or Reviewer(), clips or Clips()
    review = CutReview(
        library=Library(),  # type: ignore[arg-type]
        queue=queues,
        reviewer=reviewer,
        clips=clips,
        out_dir=tmp_path,
    )
    return review, queues, reviewer, clips
