"""The thumbnail review team on the real application: real renders, real measurements, the
render -> review -> fix -> re-render loop, the benchmark, and the vision reviewers (faked).

The designs use only drawn layers and pictures used as they are (mystery box, logo), so no
cut-out model is needed.
"""

from collections.abc import Iterator, Sequence
from pathlib import Path

import pytest
from PIL import Image

from media_house.bootstrap.application import Application, StartupOptions
from media_house.modules.media_library.application.contracts import MediaLibrary
from media_house.modules.thumbnail_design.application.contracts import (
    Advice,
    Caption,
    Element,
    ElementKind,
    Fix,
    ReviewContext,
    ReviewOptions,
    ThumbnailAdvisorSlot,
    ThumbnailDesign,
    ThumbnailFormat,
    ThumbnailReviewService,
    ThumbnailStudioService,
)
from media_house.shared.concurrency import JobContext
from media_house.shared.configuration import Environment
from media_house.shared.errors import Ok

pytestmark = pytest.mark.integration


@pytest.fixture
def app(tmp_path: Path) -> Iterator[Application]:
    application = Application.start(
        StartupOptions(env={}, home=tmp_path / "home", environment=Environment.TEST)
    )
    yield application
    application.shutdown()


def _picture(app: Application, path: Path, colour: tuple[int, int, int, int]) -> str:
    Image.new("RGBA", (400, 400), colour).save(path)
    imported = app.container.resolve(MediaLibrary).import_file(path)
    assert isinstance(imported, Ok), imported
    return imported.value.asset.id


def _design(logo: str) -> ThumbnailDesign:
    return ThumbnailDesign(
        format=ThumbnailFormat.MYSTERY,
        caption=Caption(("WAS IST DAS?",), "DAS?"),
        logo_id=logo,
        elements=(Element(ElementKind.MYSTERY_BOX),),
    )


class _FakeEyes:
    """A vision model stand-in: records what each reviewer was given."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, Advice, list[tuple[Path, int]]]] = []

    def concepts(self, brief: Advice) -> Advice | None:
        return None

    def describe_reaction(self, picture: Path) -> Advice | None:
        return None

    def describe_reference(self, picture: Path) -> Advice | None:
        return None

    def critique(self, picture: Path, context: Advice) -> tuple[str, ...]:
        return ()

    def look(
        self, system: str, payload: Advice, pictures: Sequence[tuple[Path, int]]
    ) -> Advice | None:
        self.calls.append((system, payload, list(pictures)))
        dims = payload["dimensions"]
        assert isinstance(dims, dict)
        return {
            "scores": dict.fromkeys(dims, 6),
            "issues": [
                {
                    "severity": "medium",
                    "category": "words_feel_generic",
                    "location": "bottom centre left",
                    "layer": "text",
                    "observation": "The words look like a default caption.",
                    "problem": "Generic type looks cheap.",
                    "recommendation": "Bigger, bolder words.",
                    "action": "enlarge_words",
                }
            ],
            "summary": "seen",
            "_model": "fake-eyes",
        }


def test_review_measures_the_real_picture_and_the_loop_keeps_the_best(
    app: Application, tmp_path: Path
) -> None:
    studio = app.container.resolve(ThumbnailStudioService)
    team = app.container.resolve(ThumbnailReviewService)
    logo = _picture(app, tmp_path / "logo.png", (255, 220, 0, 255))
    small = _design(logo).placed("mystery_box", scale=0.4)
    ctx = JobContext.detached()

    first = studio.render(small, ctx)
    assert isinstance(first, Ok), first
    assert "cell:00:colour" in first.value.measures and first.value.text_px > 0
    reviewed = team.review(first.value, ctx, options=ReviewOptions(vision=False))
    assert isinstance(reviewed, Ok), reviewed
    rv = reviewed.value
    assert not rv.vision and len(rv.agents) == 7
    small_issue = next(m for m in rv.issues if m.issue.category == "object_small")
    assert small_issue.issue.fix is Fix.ENLARGE_HERO and small_issue.objective
    stored = app.container.resolve(MediaLibrary).get(first.value.asset.id)
    assert isinstance(stored, Ok) and stored.value.metadata["review"]["total"] == rv.total  # type: ignore[index]

    run = team.refine_automatically(
        small,
        ctx,
        context=ReviewContext(title="Was ist das GEHEIME Lidl Produkt?"),
        options=ReviewOptions(vision=False, iterations=2),
    )
    assert isinstance(run, Ok), run
    iterations = run.value.iterations
    assert len(iterations) >= 2
    assert iterations[1].applied and iterations[1].fixes
    best = run.value.final
    assert best.review.total >= iterations[0].review.total
    assert best.rendered.measures["hero_share"] > iterations[0].rendered.measures["hero_share"]
    # the owner's requirements survive every round: words, logo, the secret box
    for it in iterations:
        d = it.rendered.design
        assert d.caption == small.caption and d.logo_id == logo
        assert d.element(ElementKind.MYSTERY_BOX) is not None
    # every round is its own library picture (revertible)
    assert len({it.rendered.asset.id for it in iterations}) == len(iterations)


def test_seven_independent_vision_reviewers_and_the_benchmark(
    app: Application, tmp_path: Path
) -> None:
    studio = app.container.resolve(ThumbnailStudioService)
    team = app.container.resolve(ThumbnailReviewService)
    eyes = _FakeEyes()
    app.container.resolve(ThumbnailAdvisorSlot).creative = eyes
    logo = _picture(app, tmp_path / "logo.png", (255, 220, 0, 255))
    reference = _picture(app, tmp_path / "reference.png", (40, 90, 220, 255))
    bench = team.set_benchmark(reference)
    assert isinstance(bench, Ok), bench
    assert team.benchmark()[0].source == "measured" and team.benchmark()[1] is not None

    ctx = JobContext.detached()
    rendered = studio.render(_design(logo), ctx)
    assert isinstance(rendered, Ok), rendered
    reviewed = team.review(rendered.value, ctx, context=ReviewContext(title="Was ist das?"))
    assert isinstance(reviewed, Ok), reviewed
    rv = reviewed.value
    assert rv.vision and len(eyes.calls) == 7
    systems = [c[0] for c in eyes.calls]
    assert len(set(systems)) == 7  # each reviewer has its own instructions
    by_role = {s.split(".")[0]: (p, pics) for s, p, pics in eyes.calls}
    mobile = next(v for k, v in by_role.items() if "MOBILE" in k)
    assert [side for _, side in mobile[1]] == [1280, 320, 160]
    director = next(v for k, v in by_role.items() if "CREATIVE DIRECTOR" in k)
    assert len(director[1]) == 2  # the picture and the benchmark
    for _, payload, _ in eyes.calls:  # nobody sees another reviewer's verdict or the scores
        assert "issues" not in payload and "scores" not in payload
    # the same defect from all seven (and the measured typography check) is ONE issue
    merged = next(
        m for m in rv.issues if m.issue.fix is Fix.ENLARGE_WORDS and m.issue.layer == "text"
    )
    assert len(merged.reviewers) == 7 and merged.objective
    assert {a.source for a in rv.agents} == {"measured", "vision:fake-eyes"}

    again = team.review(rendered.value, ctx, context=ReviewContext(title="Was ist das?"))
    assert isinstance(again, Ok)
    assert len(eyes.calls) == 7  # the stored vision verdicts were reused, not asked again
