"""Thumbnail Studio domain: formats, reactions, designs, composition, concepts, score."""

import pytest

from media_house.modules.thumbnail_design.domain.composer import (
    TIMESTAMP_ZONE,
    WIDTH,
    LayerKind,
    compose,
)
from media_house.modules.thumbnail_design.domain.concepts import (
    Refinement,
    VideoIdea,
    propose_concepts,
    refine,
    suggest_caption,
    variations,
)
from media_house.modules.thumbnail_design.domain.design import (
    Caption,
    Concealment,
    Element,
    ElementKind,
    Emphasis,
    Side,
    TextPosition,
    ThumbnailDesign,
)
from media_house.modules.thumbnail_design.domain.formats import ThumbnailFormat, detect_format
from media_house.modules.thumbnail_design.domain.reaction_library import (
    POSES,
    Expression,
    Gaze,
    ReactionInfo,
    ReactionKind,
    ReactionNeed,
    ReactionStatus,
    pick_reaction,
    pose_prompt,
)
from media_house.modules.thumbnail_design.domain.scoring import score
from media_house.shared.errors import InvariantViolation


def reaction(
    asset_id: str, expression: Expression, gaze: Gaze = Gaze.CAMERA, **kw: object
) -> ReactionInfo:
    return ReactionInfo(asset_id=asset_id, name=asset_id, expression=expression, gaze=gaze, **kw)  # type: ignore[arg-type]


LIBRARY = (
    reaction("calm", Expression.NEUTRAL),
    reaction("shock_r", Expression.SHOCKED, Gaze.RIGHT),
    reaction("shock_l", Expression.SHOCKED, Gaze.LEFT),
    reaction("sus", Expression.SUSPICIOUS, Gaze.RIGHT),
    reaction("point", Expression.POINTING, Gaze.CAMERA, gesture="pointing right"),
    reaction(
        "pending", Expression.EXCITED, kind=ReactionKind.GENERATED, status=ReactionStatus.PENDING
    ),
)


class TestFormats:
    @pytest.mark.parametrize(
        ("title", "fmt"),
        [
            ("DIESE 10 FEUERWERK ARTIKEL BRAUCHST DU! Top 10", ThumbnailFormat.RANKING),
            (
                "Top 10 BESTE Lidl Feuerwerk Batterien für Silvester 2025/26!",
                ThumbnailFormat.RANKING,
            ),
            ("XXL 800€ Silvester Feuerwerk Einkaufstour 2025/26", ThumbnailFormat.HAUL),
            ("OFFIZIELLES Lidl Feuerwerk Prospekt 2025/26", ThumbnailFormat.BROCHURE),
            ("Billig vs Teuer: welche Batterie?", ThumbnailFormat.COMPARISON),
            ("Was ist in dieser geheimen Box?", ThumbnailFormat.MYSTERY),
            ("EXTREM LAUT: der Test", ThumbnailFormat.TEST),
            ("Feuerwerksverbot 2026?", ThumbnailFormat.NEWS),
        ],
    )
    def test_detects_the_channels_formats(self, title: str, fmt: ThumbnailFormat) -> None:
        assert detect_format(title).format is fmt

    def test_unknown_words_fall_back_to_product_with_low_confidence(self) -> None:
        guess = detect_format("Golden Empire")
        assert guess.format is ThumbnailFormat.PRODUCT
        assert guess.confidence < 0.5


class TestReactionLibrary:
    def test_metadata_round_trip(self) -> None:
        info = reaction(
            "x", Expression.SCARED, Gaze.LEFT, kind=ReactionKind.GENERATED, labels=("a",)
        )
        back = ReactionInfo.from_metadata("x", "x", info.to_metadata())
        assert back == info

    def test_generated_pictures_start_pending_and_are_not_used(self) -> None:
        info = ReactionInfo.from_metadata("g", "g", {"reaction": {"kind": "generated"}})
        assert info.status is ReactionStatus.PENDING
        assert not info.usable
        assert ReactionInfo.from_metadata("o", "o", {}).usable  # an original as it is

    def test_pick_prefers_the_expression_then_looking_into_the_picture(self) -> None:
        need = ReactionNeed((Expression.SHOCKED,), face_on_left=True)
        pick = pick_reaction(LIBRARY, need)
        assert pick is not None
        assert pick.reaction.asset_id == "shock_r"
        assert not pick.mirror

    def test_face_on_the_right_takes_the_left_looking_one(self) -> None:
        pick = pick_reaction(LIBRARY, ReactionNeed((Expression.SHOCKED,), face_on_left=False))
        assert pick is not None and pick.reaction.asset_id == "shock_l"

    def test_only_a_wrong_way_picture_is_mirrored(self) -> None:
        pick = pick_reaction([LIBRARY[2]], ReactionNeed((Expression.SHOCKED,), face_on_left=True))
        assert pick is not None and pick.mirror

    def test_pointing_counts_as_facing(self) -> None:
        pick = pick_reaction(LIBRARY, ReactionNeed((Expression.POINTING,), face_on_left=True))
        assert pick is not None and pick.reaction.asset_id == "point" and not pick.mirror

    def test_pending_poses_are_never_picked(self) -> None:
        pick = pick_reaction(LIBRARY, ReactionNeed((Expression.EXCITED,), face_on_left=True))
        assert pick is not None and pick.reaction.asset_id != "pending"

    def test_pose_prompt_puts_identity_first(self) -> None:
        text = pose_prompt(POSES[0], 5, "mullet haircut")
        assert text.index("identity") < text.index("Pose and expression")
        assert "5 attached photos" in text and "mullet haircut" in text


class TestDesign:
    def test_caption_runs_colour_the_accent_once(self) -> None:
        assert Caption(("Feuerwerk",), "werk").runs() == ((("FEUER", False), ("WERK", True)),)
        assert Caption(("Nur bei", "Lidl"), "lidl").runs()[1] == (("LIDL", True),)

    @pytest.mark.parametrize("lines", [(), ("a", "b", "c"), ("viel zu viele wörter hier",)])
    def test_caption_refuses_what_does_not_read_on_a_phone(self, lines: tuple[str, ...]) -> None:
        with pytest.raises(InvariantViolation):
            Caption(lines)

    def test_clutter_is_refused(self) -> None:
        with pytest.raises(InvariantViolation):
            ThumbnailDesign(
                reaction_id="r",
                elements=(
                    Element(ElementKind.ARROW),
                    Element(ElementKind.SPARKS),
                    Element(ElementKind.WARNING),
                    Element(ElementKind.QUESTION),
                ),
            )

    def test_price_tag_needs_a_price(self) -> None:
        with pytest.raises(InvariantViolation):
            Element(ElementKind.PRICE_TAG)

    def test_config_round_trip(self) -> None:
        design = ThumbnailDesign(
            caption=Caption(("Top 10",), "10"),
            reaction_id="r",
            products=("a", "b"),
            elements=(Element(ElementKind.PRICE_TAG, "9,99 €"),),
            face_side=Side.RIGHT,
            concealment=Concealment.PARTIAL,
        )
        assert ThumbnailDesign.from_config(design.to_config()) == design


class TestComposer:
    def test_face_sits_on_its_side_and_content_on_the_other(self) -> None:
        design = ThumbnailDesign(
            caption=Caption(("Feuerwerk",)), reaction_id="r", products=("p",), logo_id="l"
        )
        left = compose(design)
        face, hero = left.layer("reaction"), left.layer("product:p")
        assert face is not None and hero is not None
        assert face.box.cx < WIDTH / 2 < hero.box.cx
        right = compose(
            ThumbnailDesign(
                caption=Caption(("Feuerwerk",)),
                reaction_id="r",
                products=("p",),
                face_side=Side.RIGHT,
            )
        )
        face_r, hero_r = right.layer("reaction"), right.layer("product:p")
        assert face_r is not None and hero_r is not None
        assert face_r.box.cx > WIDTH / 2 > hero_r.box.cx

    def test_ranking_puts_the_secret_box_in_the_middle_on_top(self) -> None:
        design = ThumbnailDesign(products=("a", "b"), elements=(Element(ElementKind.MYSTERY_BOX),))
        kinds = [layer.kind for layer in compose(design).layers]
        assert kinds[-1] is LayerKind.MYSTERY_BOX  # drawn last = in front

    def test_nothing_important_under_the_duration_chip(self) -> None:
        for side in Side:
            design = ThumbnailDesign(
                reaction_id="r",
                products=("p",),
                face_side=side,
                elements=(Element(ElementKind.PRICE_TAG, "9,99 €"), Element(ElementKind.WARNING)),
            )
            for layer in compose(design).layers:
                if layer.kind in (LayerKind.PRICE_TAG, LayerKind.WARNING):
                    b = layer.box
                    assert not (b.x1 > TIMESTAMP_ZONE[0] and b.y1 > TIMESTAMP_ZONE[1])

    def test_same_design_same_layers(self) -> None:
        design = ThumbnailDesign(caption=Caption(("x",)), products=("p", "q", "r"))
        assert compose(design) == compose(design)


class TestConcepts:
    def test_three_distinct_concepts(self) -> None:
        idea = VideoIdea(
            title="Top 10 BESTE Lidl Batterien", products=("a", "b", "c"), logo_id="lidl"
        )
        guess, concepts = propose_concepts(idea, LIBRARY)
        assert guess.format is ThumbnailFormat.RANKING
        assert len(concepts) == 3
        assert len({c.design for c in concepts}) == 3
        twist = concepts[2].design
        assert twist.element(ElementKind.MYSTERY_BOX) is not None
        assert twist.caption is not None and "10" in twist.caption.caps[0]

    def test_words_come_from_the_title(self) -> None:
        caption = suggest_caption(VideoIdea(title="XXL 800€ Einkaufstour"), ThumbnailFormat.HAUL)
        assert caption is not None and caption.caps == ("800 €",)

    def test_mystery_hides_the_hero(self) -> None:
        _, concepts = propose_concepts(VideoIdea(title="Was ist das?", products=("p",)), LIBRARY)
        assert concepts[2].design.concealment is Concealment.SILHOUETTE

    def test_valid_ai_words_are_used_and_bad_ones_ignored(self) -> None:
        from media_house.modules.thumbnail_design.domain.concepts import CaptionAdvice

        idea = VideoIdea(title="Golden Empire bei Lidl", products=("p",))
        _, concepts = propose_concepts(
            idea,
            LIBRARY,
            (
                CaptionAdvice(("Feuerwerk",), "werk"),
                CaptionAdvice(("viel zu lange wörter hier drin",)),
            ),
        )
        assert concepts[0].design.caption == Caption(("Feuerwerk",), "werk")
        second = concepts[1].design.caption
        assert second is None or "VIEL" not in second.caps[0]

    def test_no_face_when_switched_off(self) -> None:
        _, concepts = propose_concepts(
            VideoIdea(title="Top 5", products=("p",), use_face=False), LIBRARY
        )
        assert all(c.design.reaction_id is None for c in concepts)

    def test_refinements_change_one_thing(self) -> None:
        design = ThumbnailDesign(caption=Caption(("x",)), reaction_id="calm", products=("p", "q"))
        stronger, _ = refine(design, Refinement.STRONGER_REACTION, LIBRARY)
        assert stronger.reaction_id in {"shock_r", "point"} and stronger.emphasis is Emphasis.FACE
        bigger, _ = refine(design, Refinement.BIGGER_OBJECT, LIBRARY)
        assert bigger.products == ("p",) and bigger.emphasis is Emphasis.OBJECT
        mystery, _ = refine(design, Refinement.MORE_MYSTERY, LIBRARY)
        assert mystery.concealment is Concealment.PARTIAL
        moved, _ = refine(design, Refinement.MOVE_TEXT, LIBRARY)
        assert moved.text_position is TextPosition.TOP and not moved.text_band

    def test_variations_are_distinct(self) -> None:
        design = ThumbnailDesign(caption=Caption(("x",)), reaction_id="calm", products=("p", "q"))
        out = variations(design, LIBRARY)
        assert len({d for _, d, _ in out}) == len(out) >= 4


class TestScore:
    def test_measured_good_picture_scores_high_and_explains(self) -> None:
        design = ThumbnailDesign(
            caption=Caption(("Feuerwerk",), "werk"), reaction_id="shock_r", products=("p",)
        )
        card = score(
            design,
            compose(design),
            measures={
                "face_share": 0.25,
                "hero_share": 0.12,
                "layer_count": 3,
                "text_over_face": 0.2,
                "subject_share": 0.5,
                "hero_separation": 0.5,
                "text_contrast": 0.8,
                "background_luma": 0.08,
            },
            boxes={"text": (100, 800, 1500, 1030)},
            text_px=160,
            reaction=LIBRARY[1],
        )
        assert card.total >= 85
        assert card.readable_small and card.strong_hook
        assert sum(c.maximum for c in card.categories) == 100

    def test_weak_points_are_named(self) -> None:
        design = ThumbnailDesign(caption=Caption(("Viele Worte", "noch mehr")), reaction_id="calm")
        card = score(
            design,
            compose(design),
            measures={
                "face_share": 0.05,
                "layer_count": 8,
                "subject_share": 0.1,
                "background_luma": 0.4,
            },
            boxes={},
            text_px=80,
            reaction=LIBRARY[0],
        )
        assert card.total < 60
        assert not card.readable_small
        assert any("small" in w for w in card.weak)
