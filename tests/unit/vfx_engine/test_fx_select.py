"""Overlay effect selection: context, query, decision and budget (``domain/fx_select``)."""

from itertools import pairwise

from media_house.modules.vfx_engine.domain.fx_select import (
    FX_STYLES,
    FxContext,
    FxElement,
    FxSentence,
    cue_scores,
    decide,
    moments,
)
from media_house.modules.vfx_engine.infrastructure.fx_catalog_file import JsonFxCatalog

RAIN = FxElement(
    "money_rain",
    "fx_money_rain",
    "money",
    "Geldregen",
    "Geld regnet",
    {"money_high": 1.0},
    weight=3,
)
COINS = FxElement("coin_burst", "fx_coin_burst", "money", "Münzen", "Münzen", {"bargain": 1.0})
GLINT = FxElement(
    "glint", "fx_glint", "light", "Glanz", "Glanz", {"new_shiny": 1.0}, weight=1, style="clean"
)
SPOT = FxElement(
    "spot",
    "fx_spotlight",
    "attention",
    "Spot",
    "Spot",
    {"attention_detail": 1.0},
    needs_target=True,
)
PARTS = frozenset({"fx_money_rain", "fx_coin_burst", "fx_glint", "fx_spotlight"})


def _decide(sentences, sims=(), style="creator_fun", ctx=None, catalog=(RAIN, COINS, GLINT)):
    ctx = ctx or FxContext()
    found = moments(sentences, list(sims))
    return decide(
        found, catalog, {}, FX_STYLES[style], ctx, available_parts=PARTS, total_seconds=120.0
    )


def test_a_large_sum_said_with_weight_gets_money_rain_but_a_small_price_does_not():
    s = (
        FxSentence("Die Hysteria kostet 16,76 €.", 5.0, 7.0),
        FxSentence("Das hat mich insgesamt fast 300 Euro gekostet.", 40.0, 43.0),
    )
    kept, _ = _decide(s)
    assert [d.element.element_id for d in kept] == ["money_rain"]
    assert 40.0 <= kept[0].at <= 43.0
    assert "amount 300" in kept[0].reason


def test_meaning_without_keyword_counts():
    # no cue word at all: only the semantic source says "celebration"
    s = (FxSentence("Wir sind am Ziel angekommen.", 10.0, 12.0),)
    party = FxElement(
        "party", "fx_glint", "c", "Party", "Party", {"celebration": 1.0}, style="clean", weight=1
    )
    kept, _ = _decide(s, sims=[{"celebration": 0.8}], catalog=(party,))
    assert kept and kept[0].element.element_id == "party"


def test_a_keyword_alone_is_weaker_than_meaning_and_keyword():
    weak = moments((FxSentence("Code eingeben.", 0, 1),), [{}])[0].intents.get("bargain", 0)
    both = moments((FxSentence("Mit dem Code spart ihr richtig.", 0, 1),), [{"bargain": 0.75}])[0]
    assert both.intents["bargain"] > weak


def test_safety_passage_blocks_overlays_nearby():
    s = (
        FxSentence("Haltet Abstand und tragt eine Schutzbrille, nur für Erwachsene.", 50.0, 54.0),
        FxSentence("Insgesamt 505 Euro ausgegeben!", 56.0, 58.0),
    )
    kept, rejected = _decide(s)
    assert kept == ()
    assert any(r.why == "blocked passage" for r in rejected)


def test_budget_gap_and_repetition_limit_the_overlays():
    s = tuple(
        FxSentence(f"Insgesamt {100 + i} Euro ausgegeben!", 10.0 * i, 10.0 * i + 2)
        for i in range(12)
    )
    kept, rejected = _decide(s)
    gaps = [b.at - a.at for a, b in pairwise(kept)]
    assert all(g >= FX_STYLES["creator_fun"].min_gap for g in gaps)
    assert (
        sum(d.element.element_id == "money_rain" for d in kept)
        <= FX_STYLES["creator_fun"].max_per_element
    )
    assert rejected


def test_clean_style_never_uses_loud_comic_elements():
    s = (FxSentence("Das hat mich insgesamt fast 300 Euro gekostet.", 40.0, 43.0),)
    kept, rejected = _decide(s, style="clean")
    assert kept == ()
    assert any("style clean" in r.why for r in rejected)


def test_target_elements_need_a_target_and_take_it_into_their_spec():
    s = (FxSentence("Schaut mal genau hier, dieser Preis.", 20.0, 22.0),)
    sims = [{"attention_detail": 0.8}]
    kept, _ = _decide(s, sims=sims, catalog=(SPOT,))
    assert kept == ()
    target = FxContext(targets=((19.0, 23.0, {"x": 0.7, "y": 0.4, "w": 0.2, "h": 0.1}),))
    kept, _ = _decide(s, sims=sims, catalog=(SPOT,), ctx=target)
    assert kept and kept[0].spec["x"] == 0.7


def test_busy_frame_lowers_visual_fit():
    s = (FxSentence("Das hat mich insgesamt fast 300 Euro gekostet.", 40.0, 43.0),)
    free, _ = _decide(s)
    busy, _ = _decide(s, ctx=FxContext(busy=((39.0, 45.0),)))
    assert free and (not busy or busy[0].scores.visual_fit < free[0].scores.visual_fit)


def test_same_inputs_same_decisions():
    s = tuple(
        FxSentence(t, 20.0 * i, 20.0 * i + 2)
        for i, t in enumerate(["Insgesamt 300 Euro!", "Ein Schnäppchen mit Rabatt."])
    )
    assert _decide(s) == _decide(s)


def test_cues_match_word_starts_not_inside_words():
    found, _ = cue_scores("Die Neuheit ist da.")
    assert "new_shiny" in found
    none, _ = cue_scores("Der Kunde ist da.")  # 'neu' must not match inside 'Kunde'
    assert "new_shiny" not in none


def test_repository_catalog_loads_and_names_known_parts():
    from media_house.modules.motion_graphics_engine.domain.scene_parts import SCENE_PARTS

    elements = JsonFxCatalog().elements()
    assert len(elements) >= 12
    assert all(e.part in SCENE_PARTS for e in elements if e.part)
    assert all(e.intents and e.description for e in elements)


def test_one_small_price_alone_is_not_a_lot_of_money():
    kept, _ = _decide((FxSentence("Die kostet 17,95 Euro.", 5.0, 7.0),))
    assert all(d.element.element_id != "money_rain" for d in kept)


def test_one_category_is_capped_and_fragments_carry_nothing():
    rain2 = FxElement(
        "money_rain_b", "fx_money_rain", "money", "Geld 2", "Geld", {"money_high": 1.0}
    )
    rain3 = FxElement(
        "money_rain_c", "fx_money_rain", "money", "Geld 3", "Geld", {"money_high": 1.0}
    )
    rain4 = FxElement(
        "money_rain_d", "fx_money_rain", "money", "Geld 4", "Geld", {"money_high": 1.0}
    )
    s = tuple(
        FxSentence(f"Insgesamt habe ich {100 + i} Euro ausgegeben!", 30.0 * i, 30.0 * i + 2)
        for i in range(10)
    )
    kept, _ = _decide(s, catalog=(RAIN, rain2, rain3, rain4))
    assert len(kept) == FX_STYLES["creator_fun"].max_per_category
    frag, _ = _decide((FxSentence("300 Euro!", 1.0, 1.5),))
    assert frag == ()


FIREWORK = FxElement(
    "firework", "fx_firework", "pyro", "Feuerwerk", "Feuerwerk", {"fireworks_show": 1.0}
)
DELIVERY = FxElement(
    "delivery", "fx_delivery", "delivery", "Lieferung", "Lieferung", {"delivery": 1.0}
)


def test_delivery_is_understood_from_the_words() -> None:
    s = (
        FxSentence("Und das komplette Paket wird direkt zu mir nach Hause geliefert.", 30.0, 34.0),
    )
    found = moments(s, [{"delivery": 0.62}])  # the sentence model's similarity to the prototypes
    assert max(found[0].intents, key=lambda k: found[0].intents[k]) == "delivery"
    assert found[0].intents["delivery"] >= 0.6


def test_effects_under_the_channels_quality_bar_are_never_chosen() -> None:
    cheap = FxElement("coins", "fx_coin_burst", "money", "M", "M", {"bargain": 1.0}, quality=0.6)
    s = (FxSentence("Richtig billige Biester, ein echtes Schnäppchen mit Rabatt.", 5.0, 8.0),)
    kept, rejected = _decide(s, sims=[{"bargain": 0.62}], catalog=(cheap,))
    assert not kept
    assert any("quality" in r.why for r in rejected)


def test_the_channels_own_topic_needs_a_sentence_about_exactly_that() -> None:
    # a fireworks channel: "fliegen in den Himmel" alone is no reason for a firework overlay
    s = (FxSentence("Fette Moskitos, die in den Himmel fliegen.", 5.0, 8.0),)
    parts = PARTS | {"fx_firework"}
    found = moments(s, [{"fireworks_show": 0.45}])
    kept, rejected = decide(
        found, (FIREWORK,), {}, FX_STYLES["creator_fun"], FxContext(topic=frozenset({"pyro"})),
        available_parts=parts, total_seconds=120.0,
    )  # fmt: skip
    assert not kept


def test_an_effect_never_serves_a_side_meaning_of_the_sentence() -> None:
    zap = FxElement("zap", "fx_lightning", "energy", "Blitz", "Blitz", {"energy_lightning": 1.0})
    s = (FxSentence("Fette Moskitos, die in den Himmel fliegen.", 5.0, 8.0),)
    found = moments(s, [{"fireworks_show": 0.72, "energy_lightning": 0.6}])
    kept, rejected = decide(
        found, (FIREWORK, zap), {(0, "zap"): 0.7}, FX_STYLES["creator_fun"],
        FxContext(topic=frozenset({"pyro"})),
        available_parts=PARTS | {"fx_firework", "fx_lightning"}, total_seconds=120.0,
    )  # fmt: skip
    assert not kept
    assert any(r.element_id == "zap" and "side meaning" in r.why for r in rejected)


def test_money_named_in_the_speakers_highlight_is_a_money_moment_even_when_cheap():
    said = (
        FxSentence("Die dicken Brummer für 8,99 Euro.", 0, 2),
        FxSentence("Und mein persönliches Highlight für gerade mal 1,99 Euro.", 3, 6),
    )
    plain, highlight = moments(said, [{}, {}])
    assert highlight.intents["money_high"] >= 0.85
    assert plain.intents.get("money_high", 0.0) < 0.85
