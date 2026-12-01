"""Comprehensive tests for context-aware Emoji Intelligence, selection, ranking & timing."""

from fractions import Fraction

from media_house.modules.caption_engine.domain.emoji_intelligence import (
    CATEGORIES,
    canonical_emoji,
)
from media_house.modules.caption_engine.domain.facts import (
    AiEmojiCandidateFact,
    AiEmojiSuggestionFact,
    IndexedEmojiFact,
    frac,
)
from media_house.modules.caption_engine.domain.serialization import plan_from_json, plan_to_json
from tests.support.caption_fakes import inputs, plan, transcript


def _emojis(p: object) -> list[tuple[str, str, str, str]]:
    """Return [(emoji, category, animation, exit_animation), ...] for a CaptionPlan."""
    from media_house.modules.caption_engine.domain.model import CaptionPlan

    assert isinstance(p, CaptionPlan)
    return [
        (e.emoji, e.category, e.animation, e.exit_animation) for s in p.segments for e in s.emojis
    ]


def test_literal_fast_car_selects_transport_and_fast_fly() -> None:
    p = plan(
        inputs(transcript("Das Auto fährt mit 200 km/h über die Autobahn.")),
        "shorts_haul",
    )
    found = _emojis(p)
    assert found, "should detect fast car on highway"
    glyph, category, entry, _exit = found[0]
    assert canonical_emoji(glyph) in {
        canonical_emoji("🏎️"),
        canonical_emoji("🚗"),
        canonical_emoji("💨"),
    }
    assert category == "TRANSPORT"
    assert entry == "fast_fly"


def test_figurative_price_explosion_avoids_literal_bomb_and_picks_money_trend() -> None:
    p = plan(
        inputs(transcript("Der Preis ist komplett explodiert.")),
        "shorts_haul",
    )
    found = _emojis(p)
    assert found, "should detect figurative price surge"
    glyphs = [canonical_emoji(g) for g, _, _, _ in found]
    assert canonical_emoji("💥") not in glyphs, "must NOT pick literal explosion for price surge"
    assert glyphs[0] in {canonical_emoji("📈"), canonical_emoji("💸"), canonical_emoji("🤯")}
    assert found[0][1] == "MONEY"


def test_humor_self_deprecation_picks_facepalm_or_skull_with_playful_spin() -> None:
    p = plan(
        inputs(transcript("Das war wahrscheinlich die dümmste Entscheidung meines Lebens.")),
        "shorts_haul",
    )
    found = _emojis(p)
    assert found
    glyph, category, entry, _exit = found[0]
    assert canonical_emoji(glyph) in {
        canonical_emoji("🤦"),
        canonical_emoji("💀"),
        canonical_emoji("😂"),
    }
    assert category == "HUMOR"
    assert entry == "spin_in"


def test_sarcasm_picks_ironic_reaction() -> None:
    p = plan(
        inputs(transcript("Na klar, das ist mal wieder super gelaufen.")),
        "shorts_haul",
    )
    found = _emojis(p)
    assert found
    glyph, category, entry, _exit = found[0]
    assert canonical_emoji(glyph) in {
        canonical_emoji("🙄"),
        canonical_emoji("🤡"),
        canonical_emoji("🙃"),
    }
    assert category == "SARCASM"
    assert entry == "spin_in"


def test_bargain_price_syncs_euro_emoji_to_spoken_price_word() -> None:
    p = plan(
        inputs(transcript("Das kostet tatsächlich nur 1,99 Euro!")),
        "shorts_haul",
    )
    all_emojis = [(s, e) for s in p.segments for e in s.emojis]
    assert all_emojis
    seg, emoji = all_emojis[0]
    word = next(w for w in seg.words if w.word_id == emoji.word_id)
    assert emoji.emoji in {"💶", "🤑", "🔥"}
    assert "1,99" in word.text or "Euro" in word.text or "nur" in word.text
    assert emoji.category == "MONEY"
    assert emoji.confidence >= 0.85


def test_fireworks_context_from_previous_sentence_triggers_explosive_climax() -> None:
    speech = "Wir testen diese riesige Silvester Batterie. Und dann geht das Ding komplett hoch!"
    p = plan(
        inputs(transcript(speech)),
        "shorts_haul",
        {"emoji.min_spacing": 2.0},
    )
    second_half = [
        e
        for s in p.segments
        if "hoch" in s.text.lower() or "ding" in s.text.lower()
        for e in s.emojis
    ]
    summary = [(s.text, [e.emoji for e in s.emojis]) for s in p.segments]
    assert second_half, f"expected fireworks climax emoji, got segments: {summary}"
    assert second_half[0].emoji in {"💥", "🎆", "🔥"}
    assert second_half[0].category == "FIREWORKS"
    assert second_half[0].animation in {"impact", "burst_up", "pop_bounce"}


def test_technology_and_emotional_sadness_choose_matched_animations() -> None:
    tech = plan(
        inputs(transcript("Diese künstliche Intelligenz läuft direkt auf dem Smartphone.")),
        "shorts_haul",
    )
    tech_emojis = _emojis(tech)
    assert tech_emojis and tech_emojis[0][0] in {"🤖", "📱", "💻"}
    assert tech_emojis[0][1] == "TECHNOLOGY"

    sad = plan(
        inputs(transcript("Das Ergebnis war leider sehr enttäuschend und traurig.")),
        "shorts_haul",
    )
    sad_emojis = _emojis(sad)
    assert sad_emojis and sad_emojis[0][0] in {"😢", "💔"}
    assert sad_emojis[0][2] == "gentle_drop"
    assert sad_emojis[0][3] == "drop_out"


def test_clause_level_negation_blocks_positive_emoji() -> None:
    p1 = plan(inputs(transcript("Das ist gar nicht so krass.")), "shorts_haul")
    p2 = plan(inputs(transcript("Das lohnt sich überhaupt nicht.")), "shorts_haul")
    assert not [e for s in p1.segments for e in s.emojis]
    assert not [e for s in p2.segments for e in s.emojis]


def test_long_and_short_captions_handle_timing_safely() -> None:
    long_speech = (
        "Heute schauen wir uns im Detail an ob dieses riesige Paket für 29,99 Euro "
        "wirklich ein absolut geniales Schnäppchen ist oder eine komplette Katastrophe."
    )
    p_long = plan(inputs(transcript(long_speech)), "shorts_haul")
    for s in p_long.segments:
        for e in s.emojis:
            assert frac(s.timeline_start) <= frac(e.timeline_start) < frac(s.timeline_end)

    # Very short 1-word caption (< STICKER_ROOM = 0.4s) should not flash a sticker
    p_short = plan(inputs(transcript("Krass!", word=0.15)), "shorts_haul")
    for s in p_short.segments:
        if frac(s.timeline_end) - frac(s.timeline_start) < Fraction(2, 5):
            assert not s.emojis


def test_multiple_emojis_per_caption_when_enabled_and_staggered() -> None:
    p = plan(
        inputs(transcript("Der Preis ist komplett explodiert!")),
        "shorts_haul",
        {"emoji.max_per_caption": 2, "emoji.min_confidence": 0.65},
    )
    multi = [s for s in p.segments if len(s.emojis) >= 2]
    assert multi, "expected 2 complementary high-confidence emojis when max_per_caption=2"
    e0, e1 = multi[0].emojis[0], multi[0].emojis[1]
    assert canonical_emoji(e0.emoji) != canonical_emoji(e1.emoji)
    assert e0.emoji_id != e1.emoji_id
    assert frac(e1.local_start) >= frac(e0.local_start)


def test_repeated_emoji_prevention_blocks_consecutive_duplicates() -> None:
    speech = "Das Auto rast. Das Auto fährt schnell. Das Auto auf der Autobahn."
    p = plan(
        inputs(transcript(speech)),
        "shorts_haul",
        {"emoji.min_spacing": 2.0, "emoji.repeat_spacing": 30.0},
    )
    chosen = [canonical_emoji(e.emoji) for s in p.segments for e in s.emojis]
    assert len(chosen) == len(set(chosen)), f"duplicate emoji within repeat window: {chosen}"


def test_timing_strategies_adjust_local_start() -> None:
    t = transcript("Das kostet wirklich nur 1,99 Euro!")
    p_kw = plan(inputs(t), "shorts_haul", {"emoji.timing_strategy": "keyword"})
    p_start = plan(inputs(t), "shorts_haul", {"emoji.timing_strategy": "caption_start"})
    e_kw = next(e for s in p_kw.segments for e in s.emojis)
    e_start = next(e for s in p_start.segments for e in s.emojis)
    assert frac(e_start.local_start) == Fraction(0)
    assert frac(e_kw.local_start) >= frac(e_start.local_start)


def test_ai_suggestions_are_validated_against_local_emoji_catalog_and_round_trip() -> None:
    catalog = (
        IndexedEmojiFact(
            emoji="🍕",
            code="1f355",
            category="FOOD",
            name="pizza",
            keywords_de=("pizza",),
            default_animation="drop_in",
        ),
        IndexedEmojiFact(
            emoji="🔥",
            code="1f525",
            category="EMPHASIS",
            name="fire",
            keywords_de=("feuer",),
            default_animation="impact",
        ),
    )
    base_inputs = inputs(transcript("Das schmeckt heute richtig gut."))
    probe_plan = plan(base_inputs, "shorts_haul")
    gid = probe_plan.segments[0].segment_id

    ai_sugg = (
        AiEmojiSuggestionFact(
            group_id=gid,
            confidence=0.95,
            tone="excited",
            candidates=(
                # Non-existent emoji in catalog must be rejected cleanly
                AiEmojiCandidateFact(
                    emoji="🦄",
                    category="ANIMALS",
                    relevance=0.99,
                    reason="not in catalog",
                    word_index=1,
                ),
                AiEmojiCandidateFact(
                    emoji="🍕",
                    category="FOOD",
                    relevance=0.93,
                    reason="Describes tasty pizza context",
                    word_index=1,
                    animation_style="drop_in",
                ),
            ),
        ),
    )
    enriched = inputs(transcript("Das schmeckt heute richtig gut."))
    from dataclasses import replace

    enriched = replace(enriched, emoji_catalog=catalog, ai_emoji_suggestions=ai_sugg)
    p = plan(enriched, "shorts_haul")
    seg = p.segment(gid)
    assert seg is not None and seg.emojis
    assert seg.emojis[0].emoji == "🍕"
    assert seg.emojis[0].animation == "drop_in"
    assert seg.emojis[0].category == "FOOD"
    assert plan_from_json(plan_to_json(p)) == p


def test_disabled_emojis_produce_zero_emoji_decisions() -> None:
    p = plan(
        inputs(transcript("Das kostet nur 1,99 Euro und geht komplett hoch!")),
        "shorts_haul",
        {"emoji.enabled": False},
    )
    assert all(not s.emojis for s in p.segments)
    assert len(CATEGORIES) >= 23
