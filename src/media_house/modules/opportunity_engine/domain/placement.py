"""Which layer a catalog entry lives on, what it needs, and which function it serves."""

from media_house.modules.opportunity_engine.domain.model import (
    AssetInventory,
    CatalogEntry,
    Feasibility,
    Layer,
    Profile,
)

PERSISTENT = frozenset(
    {
        "cam_disclosure_label",
        "tx_cart_checkout",
        "tx_progress_step_counter",
        "dat_ranking_leaderboard",
    }
)
ACCENT = frozenset(
    {
        "tx_kinetic_word_pop",
        "tx_kinetic_typography",
        "tx_marker_highlight_swipe",
        "tx_handdrawn_circle_arrow",
        "dat_stamp_slam",
        "tx_toast_notification",
        "tx_source_tag_footnote",
        "cre_speech_thought_bubbles",
        "map_checklist_ticks",
        "map_strike_through_price",
        "tx_callout_leader_line",
        "pap_sticky_notes",
        "dat_handwriting_reveal",
        "cam_glitch_rgb_text",
        "cre_rgb_split_glitch",
    }
)
FOOTAGE = frozenset(
    {
        "cre_reaction_insert",
        "cre_strategic_broll_insertion",
        "cre_meme_cutaway",
        "pap_ken_burns",
    }
)
NEEDS_BY_SIGNAL: dict[str, str] = {
    "screen_recording_present": "screen_recording",
    "packshot_available": "packshot",
    "flyer_available": "flyer",
    "reaction_clip_available": "reaction",
    "pointing_gesture": "reaction_direction",
    "speaker_title_phrase_with_matte": "speaker_matte",
    "footage_plus_title_word": "fireworks_background",
}
#: Capabilities that are footage-bound; their absence blocks the realisation.
BLOCKING = frozenset({"mask", "matte", "tracking", "depth", "3d", "screen_event_timeline", "ocr"})
JOKE = frozenset({"joke_punchline", "peak_punchline", "gag_beat"})
COMPARE = frozenset(
    {
        "versus_comparison",
        "two_state_contrast",
        "superlative",
        "two_measures_per_item",
        "before_after",
        "delta_comparison",
        "multi_attribute_items",
        "one_measure_per_item_list",
    }
)
LEGAL = frozenset({"disclosure_required", "claim_sourced", "estimate_value"})
BRAND = frozenset({"brand_logo_moment", "product_intro"})
TRANSITIONY = frozenset({"topic_shift", "scene_end"})


def layer_of(entry: CatalogEntry) -> Layer:
    if entry.id in PERSISTENT:
        return Layer.PERSISTENT
    if entry.tier == "EDIT":
        return Layer.FOOTAGE if entry.id in FOOTAGE else Layer.EDIT
    if entry.tier == "SFX":
        return Layer.SOUND
    if entry.id in FOOTAGE:
        return Layer.FOOTAGE
    if entry.id in ACCENT:
        return Layer.ACCENT
    return Layer.EVENT


def function_of(entry: CatalogEntry, signal_id: str) -> str:
    if signal_id in JOKE:
        return "joke"
    if signal_id in COMPARE:
        return "compare"
    if signal_id in LEGAL:
        return "legal"
    if signal_id in BRAND:
        return "brand"
    if signal_id in TRANSITIONY or entry.group == "transition":
        return "transition"
    if signal_id in ("idle_stretch", "every_cut", "block_boundary", "silence_gag"):
        return "rhythm"
    if signal_id in ("climax", "impact", "emphasis_word", "flagship_title", "key_phrase_emphasis"):
        return "emphasise"
    return "inform"


def needs_of(entry: CatalogEntry) -> tuple[str, ...]:
    needs: list[str] = []
    for t in entry.triggers:
        n = NEEDS_BY_SIGNAL.get(t)
        if n and entry.triggers[0] == t:
            needs.append(n)
    return tuple(needs)


def has_asset(need: str, a: AssetInventory) -> bool:
    return {
        "screen_recording": a.screen_recording,
        "packshot": bool(a.packshots),
        "flyer": a.flyer or a.archive,
        "reaction": bool(a.reactions),
        "reaction_direction": any(r.direction for r in a.reactions),
        "speaker_matte": a.speaker_matte,
        "fireworks_background": a.fireworks_background,
    }.get(need, True)


def feasibility_of(entry: CatalogEntry, profile: Profile, assets: AssetInventory) -> Feasibility:
    missing = [c for c in entry.capabilities if c not in profile.capabilities and c != "none"]
    if any(c in BLOCKING for c in missing):
        return Feasibility.BLOCKED
    if any(not has_asset(n, assets) for n in needs_of(entry)):
        return Feasibility.NEEDS_ASSET
    if missing or entry.implemented is None:
        return Feasibility.BUILD
    return Feasibility.READY
