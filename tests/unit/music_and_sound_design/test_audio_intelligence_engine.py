"""Comprehensive tests for the upgraded Audio Intelligence, Sound Design, Music Direction,
Mixing Hierarchy, and Multi-Track Resolve Timeline architecture (all 20 scenarios)."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from fractions import Fraction

from media_house.core.domain import Rational
from media_house.modules.audio_mix_engine.domain.build import build_spec
from media_house.modules.audio_mix_engine.domain.facts import InstructionFact
from media_house.modules.audio_mix_engine.domain.levels import (
    COMEDY,
    EMOJI_POP,
    MAJOR_IMPACT,
    SOFT_IMPACT,
    SUBTLE_TRANSITION,
    TRANSITION,
    UI_CLICK,
    UI_POP,
    Placement,
    place,
)
from media_house.modules.audio_mix_engine.domain.profile import (
    SHORTS_LEVELS,
    delivery_profile,
    level_targets,
    mix_profile,
)
from media_house.modules.audio_mix_engine.domain.values import Interpolation
from media_house.modules.edit_plan_compiler.domain.tracks import TrackPlanner
from media_house.modules.edit_plan_compiler.domain.values import TrackRole
from media_house.modules.music_and_sound_design.application.advisor import (
    CreativeSfxProposal,
    MusicBreakProposal,
    MusicDirectionProposal,
    SoundDirectionAdvice,
)
from media_house.modules.music_and_sound_design.application.plan_sound_design import _apply_advice
from media_house.modules.music_and_sound_design.domain.library import (
    SoundAsset,
    SoundIndex,
    StatedMusic,
)
from media_house.modules.music_and_sound_design.domain.planner import (
    PlanInputs,
    PlanMeta,
    plan_sound_design,
)
from media_house.modules.music_and_sound_design.domain.profile import SoundDesignConfig
from media_house.modules.music_and_sound_design.domain.values import (
    Declined,
    EventSource,
    MusicMode,
)
from tests.support.sound_fakes import (
    event,
    music,
    section,
    sfx,
    speech,
    timeline,
)
from tests.unit.audio_mix_engine import fixtures as mix_f

NOW = datetime(2026, 12, 2, 10, 0, tzinfo=UTC)


def _sec(v: Rational) -> float:
    return v.numerator / v.denominator


def _sfx(
    asset_id: str,
    categories: tuple[str, ...] = ("pop",),
    *,
    title: str = "",
    tags: tuple[str, ...] = (),
    duration: float = 0.5,
    peak_at: float = 0.01,
    peak_dbfs: float = -3.0,
    rms: float = -12.0,
) -> SoundAsset:
    base = sfx(asset_id, categories, duration=duration, peak_at=peak_at, rms=rms)
    assert base.sfx is not None
    m = replace(base.sfx.measurement, peak_dbfs=peak_dbfs)
    return replace(
        base,
        title=title or base.title,
        tags=tags,
        sfx=replace(base.sfx, measurement=m),
    )


def _music(
    asset_id: str,
    categories: tuple[str, ...] = ("upbeat_positive",),
    *,
    title: str = "",
    bpm: float = 120.0,
    stated: StatedMusic | None = None,
) -> SoundAsset:
    base = music(asset_id, categories, bpm=bpm)
    return replace(base, title=title or base.title, stated=stated)


def _default_library() -> SoundIndex:
    return SoundIndex(
        [
            _music("m_up", ("upbeat_positive", "hype_energetic"), title="Wake Up", bpm=140.0),
            _music("m_chill", ("chill_lofi", "ambient_neutral"), title="Sunset", bpm=90.0),
            _sfx("pop1", ("pop",), title="Pop 31 subtle", tags=("pop_soft",)),
            _sfx("wh1", ("whoosh",), title="transition elastic", duration=0.8, peak_at=0.3),
            _sfx("imp1", ("impact",), title="soft impact punch", duration=0.6, peak_at=0.1),
        ]
    )


def _plan(
    tl,
    config: SoundDesignConfig | None = None,
    index: SoundIndex | None = None,
    **extra_inputs: object,
):
    cfg = config or SoundDesignConfig()
    prof = cfg.resolve(tl.story_format)
    inp = PlanInputs(
        timeline=tl,
        index=index or _default_library(),
        **extra_inputs,  # type: ignore[arg-type]
    )
    return plan_sound_design(inp, cfg, prof, now=NOW, meta=PlanMeta())


def test_mixing_hierarchy_voice_always_dominates_all_sfx_and_music() -> None:
    """Scenarios 1, 2, 4, 5, 18: strict hierarchy voice > impact > transition > pop > click."""
    ref = -16.0
    targets = SHORTS_LEVELS
    music_under = place(
        Placement(
            clip_id="m",
            role="music",
            measured_lufs=-12.0,
            gain_db=0.0,
            extra_db=0.0,
            bus_gain_db=-6.0,
            duck_db=targets.duck_depth_db,
            under_speech=True,
        ),
        reference_lufs=ref,
        targets=targets,
    )
    assert music_under.measured_lufs is not None
    music_heard = music_under.measured_lufs + music_under.static_gain_db
    assert ref - 24.0 <= music_heard <= ref - 18.0

    def heard(profile: str, under_speech: bool = False) -> float:
        lv = place(
            Placement(
                clip_id=f"s:{profile}",
                role="sfx",
                measured_lufs=-18.0,
                gain_db=0.0,
                extra_db=0.0,
                bus_gain_db=-4.0,
                level_class=profile,
                under_speech=under_speech,
            ),
            reference_lufs=ref,
            targets=targets,
        )
        assert lv.measured_lufs is not None
        return lv.measured_lufs + lv.static_gain_db

    # Hierarchy order strictly preserved
    assert (
        ref
        > heard(MAJOR_IMPACT)
        > heard(SOFT_IMPACT)
        > heard(TRANSITION)
        > heard(UI_POP)
        > heard(SUBTLE_TRANSITION)
        > heard(UI_CLICK)
        > heard(EMOJI_POP)
    )
    # Emoji pop sits 24-32 dB under speaking voice
    assert ref - 32.0 <= heard(EMOJI_POP) <= ref - 24.0
    # Voice-aware SFX ducking lowers prominent SFX further when overlapping active speech
    assert heard(MAJOR_IMPACT, under_speech=True) < heard(MAJOR_IMPACT, under_speech=False)
    assert heard(COMEDY, under_speech=True) < heard(COMEDY, under_speech=False)
    # Hard safety cap: even extreme config cannot put SFX within 6 LU of voice
    capped = place(
        Placement(
            clip_id="cap",
            role="sfx",
            measured_lufs=-18.0,
            gain_db=0.0,
            extra_db=0.0,
            bus_gain_db=0.0,
            level_class=MAJOR_IMPACT,
            under_speech=False,
        ),
        reference_lufs=ref,
        targets=replace(targets, sfx_impact_lu=0.0),
    )
    assert capped.target_lufs <= ref - targets.sfx_cap_lu


def test_emoji_sfx_subtle_varied_and_never_uses_rejected_kenney_plucks() -> None:
    """Scenarios 5, 17: emojis get soft pops with variation, never Kenney pluck/drop."""
    idx = SoundIndex(
        [
            _sfx("kenney_pluck", ("pop",), title="interface-sounds / pluck_001", peak_dbfs=-0.2),
            _sfx("kenney_drop", ("pop",), title="interface-sounds / drop_001", peak_dbfs=-0.2),
            _sfx(
                "studio_pop_1",
                ("pop",),
                title="Pop 31 subtle",
                tags=("pop_soft", "subtle"),
                peak_dbfs=-1.0,
            ),
            _sfx(
                "studio_pop_2",
                ("pop",),
                title="UI Droplet 06",
                tags=("pop_soft", "droplet"),
                peak_dbfs=-4.0,
            ),
        ]
    )
    tl = timeline(
        duration=20.0,
        events=(
            event("e1", 3.0, "emoji", source=EventSource.CAPTION, strength=1.0),
            event("e2", 6.0, "emoji", source=EventSource.CAPTION, strength=1.0),
        ),
    )
    p = _plan(tl, SoundDesignConfig(profile="shorts_haul", short_form=True), idx)
    assert len(p.sfx) == 2
    used = [s.asset.asset_id for s in p.sfx]
    assert "kenney_pluck" not in used and "kenney_drop" not in used
    assert len(set(used)) == 2  # variation across consecutive emojis!
    assert all(s.mix_profile == "EMOJI_POP" for s in p.sfx)
    assert all(s.gain_db <= -10.0 for s in p.sfx)


def test_deterministic_animation_events_and_graphic_exits() -> None:
    """Scenarios 6, 7, 8, 16: cards, wipes, text animations, exits, no colliding impacts."""
    idx = SoundIndex(
        [
            _sfx("pop1", ("pop",), title="Pop 31"),
            _sfx(
                "sw1",
                ("whoosh", "swish_swipe"),
                title="transition elastic fast",
                duration=0.8,
                peak_at=0.3,
            ),
            _sfx(
                "rev1",
                ("whoosh", "swish_swipe"),
                title="reverse soft exit",
                tags=("reverse_whoosh", "exit", "soft"),
                duration=0.8,
                peak_at=0.4,
            ),
            _sfx(
                "imp1",
                ("impact",),
                title="soft impact punch",
                tags=("soft_impact", "punch"),
                duration=0.6,
                peak_at=0.1,
            ),
            _sfx(
                "imp2",
                ("impact", "cinematic_hit"),
                title="heavy bass boom",
                tags=("bass", "hit"),
                duration=0.9,
                peak_at=0.1,
            ),
            _sfx("clk1", ("click",), title="UI glass tick", tags=("tick", "glass"), duration=0.2),
            _sfx(
                "reg1",
                ("cash_register",),
                title="cash register coins",
                tags=("coin", "register"),
                duration=1.0,
                peak_at=0.1,
            ),
        ]
    )
    tl = timeline(
        duration=30.0,
        events=(
            event("card_land", 4.0, "drop", source=EventSource.GRAPHICS, strength=0.9),
            event("clash_imp", 4.1, "fx_impact", source=EventSource.GRAPHICS, strength=0.7),
            event("price", 5.2, "price_reveal", source=EventSource.GRAPHICS, strength=1.0),
            event("wipe", 9.0, "wipe_in", source=EventSource.GRAPHICS, strength=0.8),
            event("exit", 11.5, "graphic_exit", source=EventSource.GRAPHICS, strength=0.5),
            event("text", 15.0, "text_reveal", source=EventSource.GRAPHICS, strength=0.8),
            event("scr_clk", 18.0, "ui_click", source=EventSource.EDIT, strength=0.8),
        ),
    )
    p = _plan(tl, SoundDesignConfig(profile="shorts_haul", short_form=True), idx)
    placed_ids = {s.sync_event_id for s in p.sfx}
    assert {"card_land", "price", "wipe", "exit", "text", "scr_clk"} <= placed_ids
    # Second weaker impact 100 ms from stronger impact is blocked to avoid low-end mud
    assert "clash_imp" not in placed_ids
    declined = {n.sync_event_id: n.declined for n in p.no_sfx}
    assert declined["clash_imp"] is Declined.TOO_CLOSE


def test_riser_contextual_validation_and_climax_peak_alignment() -> None:
    """Scenarios 9, 11: risers need lead-in + visual payoff, space >=8s, align peak."""
    riser_asset = _sfx(
        "riser_short",
        ("riser",),
        title="Sinematic Riser Short 1.8s",
        duration=2.0,
        peak_at=1.7,
    )
    idx = SoundIndex(
        [
            riser_asset,
            _sfx(
                "imp1",
                ("impact", "cinematic_hit"),
                title="bass boom",
                duration=0.8,
                peak_at=0.1,
            ),
        ]
    )
    tl = timeline(
        duration=40.0,
        events=(
            # Too early (0.5s < 1.2s min lead) -> blocked
            event("r_early", 0.5, "reveal", source=EventSource.EDIT, strength=1.0),
            # Valid major reveal with paired visual impact at 12.0s -> placed!
            event("r_good", 12.0, "reveal", source=EventSource.EDIT, strength=1.0),
            event("v_payoff", 12.0, "rank_reveal", source=EventSource.GRAPHICS, strength=0.9),
            # Another riser only 4s later -> blocked by 8s min riser spacing!
            event("r_spam", 16.0, "reveal", source=EventSource.EDIT, strength=1.0),
            event("v_payoff2", 16.0, "rank_reveal", source=EventSource.GRAPHICS, strength=0.9),
            # Riser with NO visual payoff nearby -> blocked!
            event("r_orphan", 30.0, "reveal", source=EventSource.EDIT, strength=1.0),
        ),
    )
    p = _plan(tl, SoundDesignConfig(profile="ranking"), idx)
    placed_risers = [s for s in p.sfx if s.sync_kind == "reveal"]
    assert [r_ev.sync_event_id for r_ev in placed_risers] == ["r_good"]
    # Climax peak (1.7s + up to 0.08s resolve) lands right at 12.0s (not 2s early!)
    riser_start = _sec(placed_risers[0].timeline_start)
    assert 10.1 <= riser_start <= 10.4


def test_yungbrooke_music_intelligence_skips_quiet_intro_and_avoids_vocals_under_speech() -> None:
    """Scenarios 12, 20: prefers clean instrumental over vocal track & skips quiet intro."""
    vocal_track = _music(
        "yb_vocal",
        ("hype_energetic",),
        title="No Worries",
        bpm=148.0,
        stated=StatedMusic(
            track_id="yb_no_worries",
            bpm=148.0,
            moods=("ENERGETIC", "AGGRESSIVE"),
            usages=("INTRO", "TRANSITION"),
            energy_score=0.9,
            vocals_present=True,
            main_content_suitability=0.2,
            best_start_seconds=6.0,
        ),
    )
    clean_track = _music(
        "yb_clean",
        ("hype_energetic", "upbeat_positive"),
        title="Wake Up",
        bpm=152.0,
        stated=StatedMusic(
            track_id="yb_wake_up",
            bpm=152.0,
            moods=("ENERGETIC", "PLAYFUL", "HAPPY"),
            usages=("PRODUCT_SHOWCASE", "MAIN_CONTENT", "INTRO"),
            energy_score=0.86,
            vocals_present=False,
            main_content_suitability=0.95,
            best_start_seconds=12.0,
        ),
    )
    idx = SoundIndex([vocal_track, clean_track])
    tl = timeline(
        duration=25.0,
        sections=(section("s1", 0, 25, "explanation"),),
        speech_spans=(speech(0.5, 24.0),),
    )
    p = _plan(tl, SoundDesignConfig(profile="shorts_haul", short_form=True), idx)
    assert p.music and p.music[0].asset is not None
    assert p.music[0].asset.asset_id == "yb_clean"  # avoided vocal track under speech!
    # Skipped quiet intro using curated best_start_seconds = 12.0s!
    assert _sec(p.music[0].segments[0].source_start) == 12.0


def test_intentional_music_breaks_and_dynamic_automation_in_no_speech_sections() -> None:
    """Scenarios 13, 14, 15: music breaks carve silence; no-speech pauses lift smoothly."""
    tl = timeline(
        duration=35.0,
        sections=(section("s1", 0, 35, "body"),),
        speech_spans=(speech(1.0, 10.0), speech(18.0, 28.0)),
    )
    p = _plan(
        tl,
        SoundDesignConfig(profile="generic"),
        music_breaks=((Fraction(12), Fraction(13), "comedic punchline pause"),),
    )
    # Intentional silence recorded in music_free
    assert any(
        m.mode is MusicMode.INTENTIONAL_SILENCE and "punchline" in m.reason for m in p.music_free
    )
    # Dynamic automation points lift smoothly in the 10-18s no-speech montage and 28-35s outro
    assert len(p.music_automation) >= 4
    assert any(pt.gain_db > 0.0 for pt in p.music_automation)

    # Verify audio_mix_engine converts music_gain instructions into SMOOTH Automation on music bus
    facts = mix_f.facts_of()
    ins = InstructionFact(
        mix_id="x:music_gain:0",
        kind="music_gain",
        clip_ids=("mus1",),
        start_sample=0,
        end_sample=0,
        key="music",
        depth_db=0.0,
        attack_seconds=None,
        release_seconds=None,
        curve="",
        at_sample=0,
        before_seconds=None,
        after_seconds=None,
    )
    ins2 = InstructionFact(
        mix_id="x:music_gain:1",
        kind="music_gain",
        clip_ids=("mus1",),
        start_sample=48000,
        end_sample=48000,
        key="music",
        depth_db=3.0,
        attack_seconds=None,
        release_seconds=None,
        curve="",
        at_sample=48000,
        before_seconds=None,
        after_seconds=None,
    )
    built = build_spec(
        replace(facts, instructions=(*facts.instructions, ins, ins2)),
        mix_profile("generic"),
        delivery_profile("youtube"),
        created_at="2026-12-02T10:00:00Z",
    )
    assert built.spec is not None
    assert len(built.spec.automation) == 1
    assert built.spec.automation[0].interpolation is Interpolation.SMOOTH


def test_creative_ai_advice_validates_strictly_against_real_catalog() -> None:
    """Scenario 10: AI creative proposals use real assets and NEVER invent nonexistent IDs."""
    horn = _sfx("real_horn", ("comedy",), title="Clown Horn 01", tags=("horn", "comedy"))
    idx = SoundIndex([horn, _music("yb1", ("hype_energetic",), title="Wake Up")])
    tl = timeline(duration=25.0, sections=(section("s1", 0, 25, "body"),))
    cfg = SoundDesignConfig(profile="generic")
    prof = cfg.resolve("generic")
    advice = SoundDirectionAdvice(
        creative_sfx=(
            CreativeSfxProposal(
                timestamp_seconds=8.0,
                sfx_kind="comedy_horn",
                asset_id="real_horn",
                mix_profile="COMEDY",
                confidence=0.92,
                reason="funny punchline",
            ),
            CreativeSfxProposal(
                timestamp_seconds=12.0,
                sfx_kind="comedy_horn",
                asset_id="invented_fake_file.wav",
                mix_profile="COMEDY",
                confidence=0.95,
                reason="hallucinated asset",
            ),
            CreativeSfxProposal(
                timestamp_seconds=15.0,
                sfx_kind="comedy_horn",
                asset_id="real_horn",
                mix_profile="COMEDY",
                confidence=0.40,
                reason="low confidence ignored",
            ),
        ),
        music_direction=MusicDirectionProposal(
            preferred_track_ids=("yb1", "nonexistent_track"),
            preferred_moods=("PLAYFUL",),
            breaks=(MusicBreakProposal(start_seconds=7.5, end_seconds=8.4, reason="punchline"),),
        ),
    )
    base_inputs = PlanInputs(timeline=tl, index=idx)
    enriched = _apply_advice(base_inputs, advice, prof, cfg)
    # Low-confidence ignored; hallucinated asset_id NOT pinned; nonexistent track stripped
    assert enriched.preferred_track_ids == ("yb1",)
    assert not any(d.asset_id == "invented_fake_file.wav" for d in enriched.decisions)
    assert len(enriched.music_breaks) == 1
    p = plan_sound_design(enriched, cfg, prof, now=NOW, meta=PlanMeta())
    assert any(s.asset.asset_id == "real_horn" and s.track_tier == "contextual" for s in p.sfx)


def test_resolve_multitrack_sfx_organization_stays_editable() -> None:
    """Scenario 19: Resolve track planner preserves separate named tracks per SFX tier."""
    tp = TrackPlanner()
    tp.lane_for(TrackRole.DIALOGUE, Fraction(0), Fraction(10))
    tp.lane_for(TrackRole.MUSIC, Fraction(0), Fraction(10))
    l_man = tp.lane_for(TrackRole.SFX, Fraction(1), Fraction(2), preferred_lane=1)
    l_ctx = tp.lane_for(TrackRole.SFX, Fraction(1), Fraction(2), preferred_lane=2)
    l_cin = tp.lane_for(TrackRole.SFX, Fraction(1), Fraction(2), preferred_lane=3)
    assert (l_man, l_ctx, l_cin) == (1, 2, 3)
    sfx_tracks = [t for t in tp.tracks() if t.role is TrackRole.SFX]
    assert [t.label for t in sfx_tracks] == [
        "Sound effects - Graphics",
        "Sound effects - Contextual",
        "Sound effects - Cinematic",
    ]


def test_all_creative_presets_pass_profile_validation_and_level_targets() -> None:
    """Scenario 20: all creative sound & mix presets validate cleanly."""
    presets = (
        "generic",
        "ranking",
        "brochure_review",
        "unboxing",
        "shorts_haul",
        "shorts_meme",
        "shorts_versus",
        "nye_uncut",
    )
    for name in presets:
        p_long = SoundDesignConfig(profile=name, short_form=False).resolve()
        p_short = SoundDesignConfig(profile=name, short_form=True).resolve()
        assert p_long.problems() == [], name
        assert p_short.problems() == [], name
    for m_name in ("generic", "talking_head", "tutorial", "product_demo", "cinematic"):
        mp = mix_profile(m_name)
        for d_name in ("youtube", "shorts", "social", "broadcast_r128"):
            lt = level_targets(mp, delivery_profile(d_name))
            assert lt.music_under_speech_lu >= 18.0
            assert lt.sfx_emoji_lu > lt.sfx_click_lu > lt.sfx_ui_lu > lt.sfx_impact_lu


def test_library_settings_resolves_all_asset_folders_under_media_house_assets(
    tmp_path,
) -> None:
    """All shared asset folders resolve from one canonical MediaHouseAssets root."""
    from media_house.shared.configuration import DEFAULT_ASSETS_ROOT, LibrarySettings

    default = LibrarySettings()
    root = DEFAULT_ASSETS_ROOT.expanduser()
    assert default.resolved_assets_root() == root
    assert default.resolved_vault_dir() == root / "library"
    assert default.resolved_emoji_dir() == root / "emoji"
    assert default.resolved_sound_manifest() == root / "manifest.json"
    assert default.resolved_brand_dir() == root / "brand"
    assert default.resolved_vfx_dir() == root / "vfx"
    assert default.resolved_broll_dir() == root / "broll"
    assert default.resolved_memes_dir() == root / "memes"
    assert default.auto_sync_sound_library is True

    custom = LibrarySettings(assets_root=str(tmp_path / "CustomAssets"))
    assert custom.resolved_sound_manifest() == tmp_path / "CustomAssets" / "manifest.json"
    assert custom.resolved_vault_dir() == tmp_path / "CustomAssets" / "library"
    assert custom.resolved_brand_dir() == tmp_path / "CustomAssets" / "brand"


def test_jev_cross_verification_vetoes_figurative_traps_and_keeps_genuine_hits() -> None:
    """Jev Stage-2 verifier filters figurative/off-tone proposals while keeping real hits."""
    from media_house.bootstrap.ai_bridges import _SoundDesignAdvisorBridge
    from media_house.core.modules import Container
    from media_house.modules.content_intelligence.application.contracts import (
        DecisionAnswer,
        DecisionOutcome,
        DecisionService,
    )
    from media_house.modules.music_and_sound_design.application.advisor import (
        NarrativePhrase,
        SoundDirectionRequest,
    )
    from media_house.shared.concurrency import CancellationToken

    class _FakeJev:
        def is_enabled(self) -> bool:
            return True

        def identity(self) -> str:
            return "jev:typesafe/jev-1.14"

        def decide(self, state, questions, cancellation, **_kw):
            answers = {}
            for key in questions:
                item = state[key]
                is_trap = "explodiert" in item["spoken_line"] or "schauen" in item["spoken_line"]
                answers[key] = DecisionAnswer(
                    kind="noul",
                    probability=0.12 if is_trap else 0.89,
                )
            return DecisionOutcome(model="typesafe/jev-1.14", answers=answers)

    c = Container()
    c.register_instance(DecisionService, _FakeJev())  # type: ignore[arg-type]
    bridge = _SoundDesignAdvisorBridge(c)
    req = SoundDirectionRequest(
        profile_name="shorts_haul",
        story_format="short",
        short_form=True,
        duration_seconds=30.0,
        transcript=(
            NarrativePhrase(
                start_seconds=0.0, end_seconds=4.0, text="Die Preise sind komplett explodiert."
            ),
            NarrativePhrase(
                start_seconds=10.0,
                end_seconds=14.0,
                text="Jetzt zünden wir die 100-Schuss Batterie!",
            ),
            NarrativePhrase(
                start_seconds=20.0, end_seconds=24.0, text="Und dann schauen wir uns heute Aldi an."
            ),
            NarrativePhrase(
                start_seconds=30.0, end_seconds=34.0, text="Aber jetzt seid ihr dran!"
            ),
        ),
        visual_moments=(),
        music_catalog=(),
        sfx_catalog=(),
    )
    sfx_in = [
        CreativeSfxProposal(
            timestamp_seconds=2.0,
            sfx_kind="explosion",
            asset_id="exp1",
            mix_profile="MAJOR_IMPACT",
            confidence=0.9,
            reason="figurative",
        ),
        CreativeSfxProposal(
            timestamp_seconds=12.0,
            sfx_kind="explosion",
            asset_id="exp1",
            mix_profile="MAJOR_IMPACT",
            confidence=0.9,
            reason="literal launch",
        ),
    ]
    breaks_in = [
        MusicBreakProposal(start_seconds=21.0, end_seconds=22.0, reason="awkward mid-sentence"),
        MusicBreakProposal(start_seconds=31.0, end_seconds=31.8, reason="CTA pivot"),
    ]
    kept_sfx, kept_breaks = bridge._verify_with_jev(req, sfx_in, breaks_in, CancellationToken())
    assert [s.reason for s in kept_sfx] == ["literal launch"]
    assert [b.reason for b in kept_breaks] == ["CTA pivot"]
