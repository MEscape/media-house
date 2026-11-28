"""Thumbnail review team (domain): each specialist finds its defects, the orchestrator merges,
settles conflicts and protects the owner's requirements, the fixes change only what they must.

Every scenario of the owner brief (2026-11-17, sec. 14) is a synthetic picture whose measured
facts carry exactly one defect; the team must name THAT defect, not return generic notes.
"""

from collections.abc import Mapping
from dataclasses import replace

import pytest

from media_house.modules.thumbnail_design.application.review import (
    ReviewContext,
    assemble,
    parse_vision,
    reference_focus,
)
from media_house.modules.thumbnail_design.domain.benchmark import OWNER_REFERENCE, Benchmark
from media_house.modules.thumbnail_design.domain.composer import compose
from media_house.modules.thumbnail_design.domain.critics import (
    Inspection,
    compare,
    measured_reviews,
    protected_of,
    quality,
)
from media_house.modules.thumbnail_design.domain.design import (
    Caption,
    Concealment,
    Element,
    ElementKind,
    Emphasis,
    ThumbnailDesign,
)
from media_house.modules.thumbnail_design.domain.fixes import apply_fix
from media_house.modules.thumbnail_design.domain.formats import ThumbnailFormat
from media_house.modules.thumbnail_design.domain.reaction_library import (
    Expression,
    Gaze,
    ReactionInfo,
)
from media_house.modules.thumbnail_design.domain.review import (
    CRITICAL_CAP,
    AgentReview,
    Dimension,
    Evidence,
    Fix,
    GateRule,
    Issue,
    PlannedFix,
    Reviewer,
    Severity,
    band_of,
    dimension_scores,
    merge,
    plan,
    region_cell,
    region_name,
)

Box = tuple[int, int, int, int]

POINTING = ReactionInfo(
    asset_id="me",
    name="pointing",
    expression=Expression.POINTING,
    gaze=Gaze.CAMERA,
    gesture="pointing right",
)
PRODUCT = "p1"

GOOD_DESIGN = ThumbnailDesign(
    format=ThumbnailFormat.PRODUCT,
    caption=Caption(("NEU BEI LIDL",), "LIDL"),
    reaction_id="me",
    products=(PRODUCT,),
    logo_id="logo",
    elements=(Element(ElementKind.SPARKS),),
)

GOOD_BOXES: dict[str, Box] = {
    "reaction": (0, 20, 780, 1080),
    "reaction:head": (300, 30, 760, 500),
    f"product:{PRODUCT}": (900, 380, 1700, 820),
    "logo": (930, 40, 1330, 420),
    "text": (100, 760, 1500, 1040),
}


def _cells(subject: float = 0.5, colour: float = 0.3, luma: float = 0.4) -> dict[str, float]:
    out = {}
    for r in range(3):
        for c in range(4):
            out[f"cell:{r}{c}:subject"] = subject
            out[f"cell:{r}{c}:colour"] = colour
            out[f"cell:{r}{c}:luma"] = luma
            out[f"cell:{r}{c}:detail"] = 0.4
    return out


GOOD_MEASURES: dict[str, float] = {
    "hero_share": 0.16,
    "hero_separation": 0.6,
    "hero_luma": 0.6,
    "background_luma": 0.2,
    "face_luma": 0.5,
    "colourfulness": 0.42,
    "dark_share": 0.07,
    "detail_mean": 0.43,
    "text_contrast": 0.8,
    "text_over_face": 0.0,
    "layer_count": 5.0,
    "mobile_hero_contrast": 0.5,
    "hero_warmth": 0.1,
    "background_cool": 0.05,
    f"visible:product:{PRODUCT}": 1.0,
    "visible:logo": 1.0,
    "bar:logo": 0.0,
    **_cells(),
}


def inspect(
    design: ThumbnailDesign = GOOD_DESIGN,
    *,
    measures: Mapping[str, float] | None = None,
    boxes: Mapping[str, Box] | None = None,
    text_px: int = 180,
    reaction: ReactionInfo | None = POINTING,
    title: str = "Golden Empire: das neue FEUERWERK bei Lidl",
    benchmark: Benchmark = OWNER_REFERENCE,
) -> Inspection:
    return Inspection(
        design=design,
        composition=compose(design),
        measures={**GOOD_MEASURES, **(measures or {})},
        boxes={**GOOD_BOXES, **(boxes or {})},
        text_px=text_px,
        reaction=reaction,
        benchmark=benchmark,
        title=title,
        protected=protected_of(design),
    )


def found(x: Inspection) -> dict[str, Issue]:
    return {i.category: i for a in measured_reviews(x) for i in a.issues}


def review(x: Inspection, agents: tuple[AgentReview, ...] = ()) -> object:
    return assemble("a1", (*measured_reviews(x), *agents), x, GateRule(), vision=bool(agents))


class TestBaseline:
    def test_a_reference_like_picture_has_no_major_defect(self) -> None:
        issues = [i for a in measured_reviews(inspect()) for i in a.issues]
        assert not [i for i in issues if i.severity.rank >= Severity.HIGH.rank], issues

    def test_seven_independent_specialists_with_their_own_fields(self) -> None:
        agents = measured_reviews(inspect())
        assert [a.reviewer for a in agents] == list(Reviewer)
        owned = [set(a.scores) for a in agents]
        assert owned[3] == {Dimension.TYPOGRAPHY}
        assert {Dimension.MOBILE} == owned[5]
        assert all(a.source == "measured" for a in agents)

    def test_measurements_alone_never_claim_a_professional_concept(self) -> None:
        rv = review(inspect())
        assert rv.total <= 94  # type: ignore[attr-defined]
        concept = next(d for d in rv.dimensions if d.dimension is Dimension.CONCEPT)  # type: ignore[attr-defined]
        assert concept.points <= 0.75 * 15 + 1e-9


class TestScenarios:
    """The owner brief's test list: each defect is named specifically."""

    def test_face_too_small(self) -> None:
        issue = found(inspect(boxes={"reaction:head": (300, 600, 420, 760)}))["face_small"]
        assert issue.severity.rank >= Severity.HIGH.rank
        assert issue.fix is Fix.ENLARGE_FACE and issue.layer == "reaction"
        assert "%" in issue.observation

    def test_face_size_is_judged_by_the_concept(self) -> None:
        small_head = {"reaction:head": (300, 600, 440, 830)}  # ~21 % of the height
        led_by_object = replace(GOOD_DESIGN, emphasis=Emphasis.OBJECT)
        assert "face_small" in found(inspect(boxes=small_head))
        assert "face_small" not in found(inspect(led_by_object, boxes=small_head))

    def test_object_too_small(self) -> None:
        issues = found(inspect(measures={"hero_share": 0.04}))
        assert issues["object_small"].fix is Fix.ENLARGE_HERO
        assert issues["object_small"].layer == f"product:{PRODUCT}"
        assert "object_vanishes_small" in issues  # the mobile reviewer sees it too

    def test_empty_regions_are_named_by_place(self) -> None:
        empty = {
            f"cell:{r}{c}:{k}": 0.0
            for r in range(2)
            for c in (2, 3)
            for k in ("subject", "colour", "luma")
        }
        issues = [i for a in measured_reviews(inspect(measures=empty)) for i in a.issues]
        regions = {i.location for i in issues if i.category == "empty_region"}
        assert regions == {region_name(r, c) for r in range(2) for c in (2, 3)}
        assert all(i.fix is Fix.FILL_EMPTY for i in issues if i.category == "empty_region")
        assert any(i.category == "underdeveloped" and i.severity is Severity.HIGH for i in issues)

    def test_intentional_negative_space_in_a_minimal_concept_is_not_a_defect(self) -> None:
        minimal = replace(GOOD_DESIGN, emphasis=Emphasis.OBJECT, elements=())
        one = {f"cell:01:{k}": 0.0 for k in ("subject", "colour", "luma")}
        assert "empty_region" not in found(inspect(minimal, measures=one))
        assert "empty_region" in found(inspect(measures=one))

    def test_poorly_aligned_elements(self) -> None:
        issues = found(inspect(boxes={"logo": (1500, 40, 1914, 420)}, measures={"bar:logo": 0.12}))
        assert issues["tangent"].fix is Fix.BRING_INSIDE and issues["tangent"].layer == "logo"
        assert issues["bar_collision"].fix is Fix.CLEAR_BAR

    def test_inconsistent_lighting(self) -> None:
        issues = found(
            inspect(measures={"face_luma": 0.2, "hero_separation": 0.2, "hero_luma": 0.22})
        )
        assert issues["face_dark"].fix is Fix.MORE_PUNCH
        assert issues["hero_blends"].severity is Severity.HIGH
        assert "hero_not_lit" in issues

    def test_cheap_typography(self) -> None:
        design = replace(GOOD_DESIGN, caption=Caption(("NEU BEI LIDL",)))
        issues = found(inspect(design, text_px=78, measures={"text_contrast": 0.3}))
        assert issues["words_unreadable"].severity is Severity.CRITICAL  # 13 px in the feed
        assert issues["words_low_contrast"].severity is Severity.HIGH
        assert issues["no_accent"].severity is Severity.LOW

    def test_weak_hierarchy(self) -> None:
        issues = found(inspect(boxes={"logo": (900, 40, 1700, 520)}))
        assert issues["logo_competes"].fix is Fix.SHRINK_LOGO

    def test_overcrowded(self) -> None:
        issues = found(inspect(measures={"layer_count": 9.0}))
        assert issues["overloaded"].severity is Severity.HIGH
        assert issues["overloaded"].fix is Fix.SIMPLIFY
        assert "noise_small" in issues

    def test_wrong_density_dark_and_flat(self) -> None:
        issues = found(inspect(measures={"dark_share": 0.35, "colourfulness": 0.15}))
        assert issues["too_dark"].severity is Severity.HIGH
        assert issues["flat_colour"].severity is Severity.HIGH

    def test_poorly_integrated_assets(self) -> None:
        issues = found(
            inspect(
                design=GOOD_DESIGN.with_element(Element(ElementKind.ARROW)),
                measures={f"visible:product:{PRODUCT}": 0.5},
                boxes={"arrow": (400, 200, 700, 400)},
            )
        )
        assert issues["covered"].fix is Fix.UNCOVER
        assert issues["element_on_face"].layer == "arrow"

    def test_words_over_the_product_foot_are_layering_not_a_defect(self) -> None:
        assert "covered" not in found(inspect(measures={f"visible:product:{PRODUCT}": 0.82}))

    def test_no_interaction_between_face_and_object(self) -> None:
        calm = ReactionInfo(asset_id="me", name="calm", expression=Expression.EXCITED)
        assert found(inspect(reaction=calm))["no_interaction"].fix is Fix.ADD_ARROW
        assert "no_interaction" not in found(inspect())

    def test_mystery_without_a_gap_and_a_misleading_word(self) -> None:
        design = replace(
            GOOD_DESIGN, format=ThumbnailFormat.MYSTERY, elements=(), caption=Caption(("VERBOTEN",))
        )
        issues = found(inspect(design, title="Was ist das neue Lidl Produkt?"))
        assert issues["format_invisible"].fix is Fix.ADD_SIGNATURE
        assert issues["no_gap"].severity is Severity.HIGH
        assert issues["unsupported_claim"].severity is Severity.HIGH
        assert issues["unsupported_claim"].fix is None  # honesty is never auto-"fixed"

    def test_a_comparison_without_two_products_gets_advice_not_an_impossible_fix(self) -> None:
        design = replace(GOOD_DESIGN, format=ThumbnailFormat.COMPARISON)
        issue = found(inspect(design))["format_invisible"]
        assert issue.fix is None and "VS" in issue.recommendation

    def test_quality_has_three_sides(self) -> None:
        rich, clear, cohesive = quality(inspect())
        crowded = quality(inspect(measures={"layer_count": 10.0}))
        assert min(rich, clear, cohesive) > 0.8
        assert crowded[1] < clear


class TestOrchestrator:
    def _issue(
        self,
        reviewer: Reviewer,
        sev: Severity,
        fix: Fix | None,
        ev: Evidence,
        layer: str = "reaction",
    ) -> Issue:
        return Issue(
            reviewer=reviewer,
            category="x",
            severity=sev,
            dimension=Dimension.FACE,
            observation="o",
            problem="p",
            recommendation="r",
            layer=layer,
            fix=fix,
            evidence=ev,
        )

    def _agent(self, reviewer: Reviewer, *issues: Issue, source: str = "measured") -> AgentReview:
        return AgentReview(
            reviewer=reviewer,
            scores={Dimension.FACE: 0.5},
            issues=issues,
            summary="",
            source=source,
        )

    def test_same_defect_from_two_specialists_is_one_objective_issue(self) -> None:
        a = self._agent(
            Reviewer.COMPOSITION,
            self._issue(Reviewer.COMPOSITION, Severity.MEDIUM, Fix.ENLARGE_FACE, Evidence.VISION),
        )
        b = self._agent(
            Reviewer.MOBILE,
            self._issue(Reviewer.MOBILE, Severity.HIGH, Fix.ENLARGE_FACE, Evidence.VISION),
            source="vision:m",
        )
        merged = merge((a, b))
        assert len(merged) == 1 and merged[0].objective
        assert merged[0].issue.severity is Severity.HIGH
        assert set(merged[0].reviewers) == {Reviewer.COMPOSITION, Reviewer.MOBILE}

    def test_one_models_critical_opinion_alone_does_not_block(self) -> None:
        a = self._agent(
            Reviewer.CREATIVE_DIRECTOR,
            self._issue(Reviewer.CREATIVE_DIRECTOR, Severity.CRITICAL, None, Evidence.VISION),
            source="vision:m",
        )
        merged = merge((a,))
        assert merged[0].issue.severity is Severity.HIGH and not merged[0].objective

    def test_critical_measured_defect_caps_the_score(self) -> None:
        x = inspect(replace(GOOD_DESIGN, caption=Caption(("NEU BEI LIDL",))), text_px=60)
        rv = review(x)
        assert rv.capped and rv.total == CRITICAL_CAP and not rv.passed  # type: ignore[attr-defined]
        assert band_of(rv.total).value == "major"  # type: ignore[attr-defined]

    def test_richness_vs_clutter_is_settled_by_the_weaker_side(self) -> None:
        x = inspect(
            measures={
                "layer_count": 10.0,
                **{f"cell:0{c}:{k}": 0.0 for c in (2, 3) for k in ("subject", "colour", "luma")},
            }
        )
        rv = review(x)
        fixes = {f.fix for f in rv.plan.fixes}  # type: ignore[attr-defined]
        assert Fix.SIMPLIFY in fixes and not fixes & {Fix.FILL_EMPTY, Fix.ADD_BURSTS}
        assert rv.plan.conflicts  # type: ignore[attr-defined]

    def test_at_most_three_fixes_and_tried_ones_are_not_repeated(self) -> None:
        x = inspect(
            measures={
                "hero_share": 0.04,
                "face_luma": 0.2,
                "dark_share": 0.3,
                "colourfulness": 0.1,
            },
            text_px=100,
        )
        rv = review(x)
        first = rv.plan.fixes  # type: ignore[attr-defined]
        assert 1 <= len(first) <= 3
        again = plan(
            rv.issues,
            rv.dimensions,
            richness=rv.richness,
            clarity=rv.clarity,  # type: ignore[attr-defined]
            tried=first,
        )
        assert not {(f.fix, f.layer) for f in first} & {(f.fix, f.layer) for f in again.fixes}

    def test_focus_limits_the_fixes(self) -> None:
        x = inspect(measures={"hero_share": 0.04}, text_px=100)
        rv = review(x)
        typo = plan(
            rv.issues,
            rv.dimensions,
            richness=rv.richness,
            clarity=rv.clarity,  # type: ignore[attr-defined]
            focus=frozenset({Fix.ENLARGE_WORDS}),
        )
        assert {f.fix for f in typo.fixes} == {Fix.ENLARGE_WORDS}

    def test_reference_comparison_names_the_gaps(self) -> None:
        rows = {r.aspect: r for r in compare(inspect(measures={"colourfulness": 0.2}))}
        assert rows["Colour richness"].verdict == "weaker" and rows["Colour richness"].gap
        assert rows["Object prominence"].verdict == "on par"
        rv = review(inspect(measures={"colourfulness": 0.2}))
        assert Fix.ADD_BURSTS in reference_focus(rv)  # type: ignore[arg-type]

    def test_vision_lifts_a_dimension_only_a_little_above_the_measurement(self) -> None:
        measured = self._agent(Reviewer.COMPOSITION, source="measured")
        seen = AgentReview(
            reviewer=Reviewer.COMPOSITION,
            scores={Dimension.FACE: 1.0},
            issues=(),
            summary="",
            source="vision:m",
        )
        face = next(d for d in dimension_scores((measured, seen)) if d.dimension is Dimension.FACE)
        assert face.points == pytest.approx(0.65 * 10)


class TestFixes:
    def _apply(
        self,
        design: ThumbnailDesign,
        fix: Fix,
        layer: str = "",
        location: str = "",
        boxes: Mapping[str, Box] = GOOD_BOXES,
    ) -> tuple[ThumbnailDesign, str]:
        return apply_fix(
            design,
            PlannedFix(fix, layer, location),
            boxes=boxes,
            reactions=(POINTING,),
            protected=protected_of(GOOD_DESIGN),
        )

    def test_enlarging_the_face_steps_through_the_layouts_then_scales(self) -> None:
        led = replace(GOOD_DESIGN, emphasis=Emphasis.OBJECT)
        one, _ = self._apply(led, Fix.ENLARGE_FACE)
        two, _ = self._apply(one, Fix.ENLARGE_FACE)
        three, _ = self._apply(two, Fix.ENLARGE_FACE)
        assert (one.emphasis, two.emphasis) == (Emphasis.BALANCED, Emphasis.FACE)
        assert three.edit_of("reaction").scale > 1.0

    def test_enlarging_the_hero_keeps_it_inside_and_keeps_everything_else(self) -> None:
        out, _ = self._apply(GOOD_DESIGN, Fix.ENLARGE_HERO)
        edit = out.edit_of(f"product:{PRODUCT}")
        assert edit.scale == pytest.approx(1.15)
        assert out.caption == GOOD_DESIGN.caption and out.reaction_id == GOOD_DESIGN.reaction_id

    def test_bursts_are_added_then_grown(self) -> None:
        bare = replace(GOOD_DESIGN, elements=())
        added, _ = self._apply(bare, Fix.ADD_BURSTS)
        assert added.element(ElementKind.SPARKS) is not None
        grown, note = self._apply(added, Fix.ADD_BURSTS)
        assert grown.edit_of("sparks:0").scale > 1 and "Bigger" in note

    def test_more_mystery_makes_a_silhouette_with_a_question_mark(self) -> None:
        out, _ = self._apply(replace(GOOD_DESIGN, format=ThumbnailFormat.MYSTERY), Fix.MORE_MYSTERY)
        assert out.concealment is Concealment.SILHOUETTE
        assert out.element(ElementKind.QUESTION) is not None

    def test_clearing_the_bar_moves_left(self) -> None:
        out, _ = self._apply(
            GOOD_DESIGN, Fix.CLEAR_BAR, "logo", boxes={**GOOD_BOXES, "logo": (1500, 40, 1900, 420)}
        )
        assert out.edit_of("logo").dx < 0

    def test_simplify_never_removes_what_the_owner_asked_for(self) -> None:
        owners = replace(GOOD_DESIGN, elements=(Element(ElementKind.QUESTION),))
        out, note = apply_fix(
            owners,
            PlannedFix(Fix.SIMPLIFY),
            boxes=GOOD_BOXES,
            reactions=(POINTING,),
            protected=protected_of(owners),
        )
        assert out.element(ElementKind.QUESTION) is not None and out.logo_id == "logo"
        assert out.edit_of("logo").scale < 1 and "your choice" in note
        added = owners.with_element(Element(ElementKind.ARROW))
        out, _ = apply_fix(
            added,
            PlannedFix(Fix.SIMPLIFY),
            boxes=GOOD_BOXES,
            reactions=(POINTING,),
            protected=protected_of(owners),
        )
        assert out.element(ElementKind.ARROW) is None  # the review's own addition goes first

    def test_fill_empty_grows_the_nearest_content_towards_the_region(self) -> None:
        out, note = self._apply(GOOD_DESIGN, Fix.FILL_EMPTY, location="middle far right")
        edit = out.edit_of(f"product:{PRODUCT}")
        assert edit.dx > 0 and edit.scale > 1 and "far right" in note


class TestVisionReply:
    def test_reply_is_validated_and_never_guessed(self) -> None:
        raw = {
            "scores": {"composition": 6, "face": 11, "typography": 9},  # typography: not owned
            "issues": [
                {
                    "severity": "high",
                    "category": "face_small",
                    "location": "top centre left",
                    "layer": "reaction",
                    "observation": "face ~9 %",
                    "action": "enlarge_face",
                },
                {"severity": "urgent", "observation": "bad severity"},
                {
                    "severity": "low",
                    "observation": "glitch",
                    "action": "make_it_pop",
                    "layer": "nonexistent",
                    "location": "somewhere",
                },
            ],
            "summary": "ok",
            "_model": "gemini-x",
        }
        r = parse_vision(Reviewer.COMPOSITION, raw, GOOD_BOXES)
        assert r is not None and r.source == "vision:gemini-x"
        assert r.scores == {Dimension.COMPOSITION: 0.6, Dimension.FACE: 1.0}
        assert len(r.issues) == 2
        first, second = r.issues
        assert first.fix is Fix.ENLARGE_FACE and first.box == GOOD_BOXES["reaction"]
        assert first.evidence is Evidence.VISION
        assert second.fix is None and second.layer == "" and second.location == ""

    def test_a_reply_without_scores_is_dropped(self) -> None:
        assert parse_vision(Reviewer.MOBILE, {"issues": []}, GOOD_BOXES) is None


class TestBenchmark:
    def test_round_trip_and_measured_replacement(self) -> None:
        again = Benchmark.from_json(OWNER_REFERENCE.to_json())
        assert again == replace(OWNER_REFERENCE, source=OWNER_REFERENCE.source)
        stats = {
            "colourfulness": 0.3,
            **{f"cell:{r}{c}:colour": 0.1 for r in range(3) for c in range(4)},
        }
        other = OWNER_REFERENCE.with_picture_stats(stats, "other")
        assert other.colourfulness == 0.3 and other.cell_colour == (0.1,) * 12
        assert other.hero_share == OWNER_REFERENCE.hero_share and other.source == "measured"

    def test_regions_round_trip(self) -> None:
        assert region_cell(region_name(2, 3)) == (2, 3)
        assert region_cell("nowhere") is None


def test_review_context_defaults() -> None:
    assert ReviewContext().title == ""


def test_words_cut_by_the_frame_are_found_and_not_grown_further() -> None:
    cut = {"text": (300, 760, 1920, 1040)}
    issue = found(inspect(boxes=cut))["words_cut"]
    assert issue.fix is Fix.SHRINK_WORDS and issue.severity is Severity.HIGH
    out, note = apply_fix(
        GOOD_DESIGN,
        PlannedFix(Fix.ENLARGE_WORDS, "text"),
        boxes={**GOOD_BOXES, **cut},
        reactions=(POINTING,),
        protected=protected_of(GOOD_DESIGN),
    )
    assert out == GOOD_DESIGN and "span the frame" in note
