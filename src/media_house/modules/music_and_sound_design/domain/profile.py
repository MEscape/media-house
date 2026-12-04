"""Sound identity and format profiles: every creative number of this module lives here.

Precedence (each step touches only the keys it names): system defaults -> the channel's sound
identity (``CHANNEL``) -> a format profile (``PROFILES``) -> project overrides (dotted paths,
``SoundDesignConfig.overrides``) -> section overrides -> per-item person decisions (in the
command). The sound identity is the channel's own, versioned, and independent of the visual
identity: no audio setting is derived from colours or fonts.

Every user-facing knob carries ``dataclasses.field`` metadata (``label``, ``help``, ``unit``,
``min``, ``max``, ``step``, ``choices``, ``kind``, ``advanced``) for a future settings UI;
``problems()`` enforces exactly those ranges and choices (it reads the same metadata), so the
description and the check cannot drift.

The format profiles come from the channel discovery (MEsc, a German fireworks channel). The
audio facts there were measured (loudness, silence) but the music/SFX habits are assumptions;
the values are a starting point for the owner, not a measurement.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field, fields, is_dataclass, replace
from typing import Any, Final

from media_house.modules.music_and_sound_design.domain.errors import InvalidSoundConfig
from media_house.modules.music_and_sound_design.domain.library import LicencePolicy
from media_house.modules.music_and_sound_design.domain.values import (
    PROFILE_VERSION,
    EventSource,
    MusicPresence,
    Need,
    SectionRole,
    SfxAlign,
)

type OverrideValue = str | int | float | bool | list[str] | tuple[str, ...] | None

_PRESENCES: Final = tuple(p.value for p in MusicPresence)
_ROLES: Final = tuple(r.value for r in SectionRole)
_UNDER_SPEECH: Final = ("never", "soft_only", "allow")
_OVER_PRESERVED: Final = ("off", "duck")


def knob(
    default: Any,
    label: str,
    help: str = "",  # noqa: A002 - the metadata key of the convention
    *,
    unit: str | None = None,
    min: float | None = None,  # noqa: A002
    max: float | None = None,  # noqa: A002
    step: float | None = None,
    choices: tuple[str, ...] | None = None,
    kind: str | None = None,
    advanced: bool = False,
) -> Any:
    meta: dict[str, object] = {"label": label, "help": help, "advanced": advanced}
    for key, value in (
        ("unit", unit),
        ("min", min),
        ("max", max),
        ("step", step),
        ("choices", choices),
        ("kind", kind),
    ):
        if value is not None:
            meta[key] = value
    return field(default=default, metadata=meta)


def _presence(default: MusicPresence, role: str) -> Any:
    return knob(
        default.value,
        f"Music in {role}",
        "feature = music in front, bed = under speech, off = no music, silence = deliberate"
        " silence",
        choices=_PRESENCES,
    )


def _energy(default: float, role: str) -> Any:
    return knob(
        default,
        f"Energy in {role}",
        "Wanted musical energy (0 calm .. 1 intense), matched against MEASURED tempo,"
        " onset rate and level",
        unit="fraction",
        min=0.0,
        max=1.0,
        step=0.05,
    )


def _categories(default: tuple[str, ...], role: str) -> Any:
    return knob(
        default,
        f"Music categories for {role}",
        "Library categories to choose from, best first (the owner's manifest vocabulary)",
        kind="categories",
    )


@dataclass(frozen=True, slots=True)
class RolePresence:
    hook: str = _presence(MusicPresence.FEATURE, "the hook")
    intro: str = _presence(MusicPresence.BED, "the intro")
    body: str = _presence(MusicPresence.BED, "the body")
    explanation: str = _presence(MusicPresence.BED, "explanations")
    demonstration: str = _presence(MusicPresence.OFF, "demonstrations and tests")
    reveal: str = _presence(MusicPresence.FEATURE, "reveals")
    recap: str = _presence(MusicPresence.BED, "the recap")
    call_to_action: str = _presence(MusicPresence.BED, "the call to action")
    outro: str = _presence(MusicPresence.FEATURE, "the outro")

    def of(self, role: SectionRole) -> MusicPresence:
        return MusicPresence(str(getattr(self, role.value)))


@dataclass(frozen=True, slots=True)
class RoleEnergy:
    hook: float = _energy(0.75, "the hook")
    intro: float = _energy(0.5, "the intro")
    body: float = _energy(0.5, "the body")
    explanation: float = _energy(0.35, "explanations")
    demonstration: float = _energy(0.5, "demonstrations")
    reveal: float = _energy(0.85, "reveals")
    recap: float = _energy(0.5, "the recap")
    call_to_action: float = _energy(0.55, "the call to action")
    outro: float = _energy(0.65, "the outro")

    def of(self, role: SectionRole) -> float:
        return float(getattr(self, role.value))


_UPBEAT: Final = ("upbeat_positive", "hype_energetic")


@dataclass(frozen=True, slots=True)
class RoleCategories:
    hook: tuple[str, ...] = _categories(("hype_energetic", "upbeat_positive"), "the hook")
    intro: tuple[str, ...] = _categories(_UPBEAT, "the intro")
    body: tuple[str, ...] = _categories(("upbeat_positive", "chill_lofi"), "the body")
    explanation: tuple[str, ...] = _categories(("chill_lofi", "upbeat_positive"), "explanations")
    demonstration: tuple[str, ...] = _categories(("chill_lofi",), "demonstrations")
    reveal: tuple[str, ...] = _categories(("hype_energetic", "cinematic_epic"), "reveals")
    recap: tuple[str, ...] = _categories(("upbeat_positive",), "the recap")
    call_to_action: tuple[str, ...] = _categories(_UPBEAT, "the call to action")
    outro: tuple[str, ...] = _categories(("upbeat_positive", "festive_new_year"), "the outro")

    def of(self, role: SectionRole) -> tuple[str, ...]:
        value: tuple[str, ...] = getattr(self, role.value)
        return value


@dataclass(frozen=True, slots=True)
class MusicRules:
    presence: RolePresence = field(default_factory=RolePresence)
    energy: RoleEnergy = field(default_factory=RoleEnergy)
    categories: RoleCategories = field(default_factory=RoleCategories)
    no_section_role: str = knob(
        SectionRole.BODY.value,
        "Role without sections",
        "The role of the whole video when the timeline has no sections (no-speech path)",
        choices=_ROLES,
    )
    tempo_min_bpm: float = knob(
        70.0, "Slowest tempo", "Preferred tempo range (soft)", unit="bpm", min=30, max=250, step=1
    )
    tempo_max_bpm: float = knob(
        180.0, "Fastest tempo", "Preferred tempo range (soft)", unit="bpm", min=30, max=250, step=1
    )
    min_cue_seconds: float = knob(
        4.0,
        "Shortest music cue",
        "Music shorter than this is not started (it would only flicker in)",
        unit="s",
        min=0.0,
        max=60.0,
        step=0.5,
    )
    max_tracks: int = knob(
        4, "Most tracks per video", "Fewer changes sound more consistent", min=1, max=20, step=1
    )
    change_on_role_change: bool = knob(
        True, "Change music with the section role", "A new role may get a new track"
    )
    fade_in_seconds: float = knob(
        0.5, "Fade in", unit="s", min=0.0, max=10.0, step=0.1, kind="seconds"
    )
    fade_out_seconds: float = knob(
        2.0, "Fade out", unit="s", min=0.0, max=15.0, step=0.1, kind="seconds"
    )
    crossfade_seconds: float = knob(
        1.0,
        "Crossfade",
        "The outgoing track's tail under the incoming one",
        unit="s",
        min=0.0,
        max=10.0,
        step=0.1,
        kind="seconds",
    )
    natural_ending: bool = knob(
        True,
        "Use the track's own ending",
        "Back-time the last cue so the track ends naturally instead of fading",
    )
    skip_quiet_intro: bool = knob(
        False,
        "Skip a track's quiet intro",
        "An opening cue starts where the track plays rather than on a quiet ambient intro",
    )
    enable_music_switching: bool = knob(
        True,
        "Allow narrative music switching",
        "Switch tracks intentionally on major narrative or emotional shifts",
    )
    enable_music_breaks: bool = knob(
        True,
        "Allow intentional music breaks",
        "Briefly mute music on comedic punchlines, dramatic pauses, or major reveals",
    )
    enable_dynamic_automation: bool = knob(
        True,
        "Dynamic music volume automation",
        "Smoothly lift music in pauses/montages and lower under dense speech",
    )
    mood_override: str = knob(
        "",
        "Preferred music mood",
        "Optional explicit mood tag (e.g. ENERGETIC, EMOTIONAL, DARK, PLAYFUL, CALM)",
    )
    beat_align: bool = knob(True, "Start cues on a downbeat")
    reuse_penalty: float = knob(
        0.3,
        "Avoid recently used tracks",
        "Score penalty for a track used by the previous plans given in the command",
        unit="fraction",
        min=0.0,
        max=1.0,
        step=0.05,
        advanced=True,
    )
    min_tempo_confidence: float = knob(
        0.15,
        "Trust beats above",
        "Below this tempo confidence a track is not beat-aligned",
        unit="fraction",
        min=0.0,
        max=1.0,
        step=0.05,
        advanced=True,
    )


@dataclass(frozen=True, slots=True)
class MixIntent:
    """Levels and ducking as INTENT. audio_improvement does the dynamics and the mastering."""

    speech_reference_lufs: float = knob(
        -16.0,
        "Speech reference",
        "Assumed speech loudness the music and SFX levels are planned against",
        unit="LUFS",
        min=-30.0,
        max=-8.0,
        step=0.5,
        advanced=True,
    )
    bed_below_speech_lu: float = knob(
        20.0,
        "Music bed below speech",
        "How far music sits below speech while someone talks (typically 18-24 LU)",
        unit="LU",
        min=6.0,
        max=40.0,
        step=0.5,
    )
    duck_depth_db: float = knob(
        6.5,
        "Ducking depth",
        "How much louder music is between speech than under it",
        unit="dB",
        min=0.0,
        max=30.0,
        step=0.5,
    )
    duck_attack_seconds: float = knob(
        0.14, "Duck attack", unit="s", min=0.01, max=2.0, step=0.01, kind="seconds"
    )
    duck_release_seconds: float = knob(
        0.55, "Duck release", unit="s", min=0.05, max=5.0, step=0.05, kind="seconds"
    )
    speech_merge_gap_seconds: float = knob(
        1.2,
        "Keep ducked through pauses shorter than",
        "Avoids pumping between words",
        unit="s",
        min=0.0,
        max=5.0,
        step=0.1,
    )
    sfx_below_speech_lu: float = knob(
        6.0,
        "Effects below speech",
        "Level of a full-strength effect relative to speech",
        unit="LU",
        min=0.0,
        max=30.0,
        step=0.5,
    )
    sfx_strength_range_db: float = knob(
        6.0,
        "Effect level range",
        "A weak event's effect is this much quieter than a full-strength one",
        unit="dB",
        min=0.0,
        max=20.0,
        step=0.5,
    )
    max_boost_db: float = knob(
        12.0,
        "Largest boost",
        "A quiet file is never raised more than this",
        unit="dB",
        min=0.0,
        max=24.0,
        step=0.5,
        advanced=True,
    )
    feature_lift_db: float = knob(
        4.0,
        "Featured music lift",
        "Music in front (no speech planned) plays this much louder than a bed between words",
        unit="dB",
        min=0.0,
        max=12.0,
        step=0.5,
    )
    headroom_dbfs: float = knob(
        -1.0,
        "Peak warning above",
        "Predicted stem peaks above this are reported as a clipping risk",
        unit="dBFS",
        min=-12.0,
        max=0.0,
        step=0.5,
        advanced=True,
    )


@dataclass(frozen=True, slots=True)
class SfxRule:
    """Which events may get which kind of effect, and how it is laid against the event."""

    source: str = knob(
        EventSource.GRAPHICS.value, "Event source", choices=tuple(e.value for e in EventSource)
    )
    kind: str = knob("", "Event kind", "The owner's event kind, e.g. rank_reveal, zoom, emoji")
    purpose: str = knob("", "Purpose", "Why the sound is there (recorded in the plan)")
    categories: tuple[str, ...] = knob((), "Effect categories", kind="categories")
    min_strength: float = knob(
        0.6,
        "Only events at least this strong",
        unit="fraction",
        min=0.0,
        max=1.0,
        step=0.05,
    )
    align: str = knob(SfxAlign.PEAK.value, "Lands on", choices=tuple(a.value for a in SfxAlign))
    offset_seconds: float = knob(
        0.0, "Offset", unit="s", min=-2.0, max=2.0, step=0.01, kind="seconds"
    )
    need: str = knob(
        Need.OPTIONAL.value,
        "When the library has none",
        "Priority of the missing-asset recommendation",
        choices=tuple(n.value for n in Need),
    )
    max_seconds: float = knob(3.0, "Longest effect", unit="s", min=0.05, max=30.0, step=0.05)
    min_seconds: float = knob(0.0, "Shortest effect", unit="s", min=0.0, max=30.0, step=0.05)
    role: str = knob(
        "",
        "Sound slot",
        "Every moment with the same slot gets the same sound for the whole video (a pop, a short,"
        " a medium and a long whoosh, an impact). Empty = the first category",
    )
    soft: bool = knob(False, "Soft (may sit under speech)")
    gain_db: float = knob(0.0, "Extra gain", unit="dB", min=-60.0, max=12.0, step=0.5)
    prefer: tuple[str, ...] = knob(
        (),
        "Preferred words",
        "Words in a sound's title or tags that say it fits the moment (ranked first)",
        kind="words",
    )
    avoid: tuple[str, ...] = knob(
        (),
        "Avoided words",
        "A sound whose title or tags has one of these is not chosen while another fits",
        kind="words",
    )
    mix_profile: str = knob(
        "",
        "Mixing priority profile",
        "Relative loudness class (EMOJI_POP, UI_CLICK, SUBTLE_TRANSITION, UI_POP, TRANSITION,"
        " SOFT_IMPACT, MEDIUM_ACCENT, COMEDY, RISER, MAJOR_IMPACT)",
    )
    track_tier: str = knob(
        "mandatory",
        "Track tier",
        "Resolve track grouping: mandatory (graphics), contextual (creative), or cinematic",
    )


def _rule(
    source: EventSource,
    kind: str,
    purpose: str,
    categories: tuple[str, ...],
    *,
    min_strength: float = 0.6,
    align: SfxAlign = SfxAlign.PEAK,
    need: Need = Need.OPTIONAL,
    max_seconds: float = 3.0,
    min_seconds: float = 0.0,
    role: str = "",
    soft: bool = False,
    gain_db: float = 0.0,
    prefer: tuple[str, ...] = (),
    avoid: tuple[str, ...] = (),
    mix_profile: str = "",
    track_tier: str = "mandatory",
) -> SfxRule:
    return SfxRule(
        source=source.value,
        kind=kind,
        purpose=purpose,
        categories=categories,
        min_strength=min_strength,
        align=align.value,
        need=need.value,
        max_seconds=max_seconds,
        min_seconds=min_seconds,
        role=role,
        soft=soft,
        gain_db=gain_db,
        prefer=prefer,
        avoid=avoid,
        mix_profile=mix_profile,
        track_tier=track_tier,
    )


#: What makes a sound wrong for a light accent (water, toys, a weapon, a room's objects).
_NOT_UI = ("water", "soap", "cartoon", "pluck")
_NOT_HIT = ("bell", "glass", "wood", "metal", "explosion", "cannon")
_NOT_WHOOSH = ("sword", "cloth", "paper", "sand", "rocket", "magic", "tunnel", "vacuum", "windy")
#: The words that say a sound fits (a hit lands, a whoosh passes, a pop is short and dry).
_HIT = ("bass", "hit", "boom", "cinematic", "punch")
_WHOOSH = ("fast", "whoosh", "transition", "elastic")
_SOFT_POP = ("droplet", "pop_soft", "explainer", "subtle", "warm", "pop")


_G, _T, _C, _E, _CR = (
    EventSource.GRAPHICS,
    EventSource.TRANSITION,
    EventSource.CAPTION,
    EventSource.EDIT,
    EventSource.CREATIVE,
)
_SHORT, _MEDIUM, _LONG = (0.0, 1.1), (0.9, 2.0), (1.7, 3.6)
_WH = ("whoosh", "swish_swipe")
DEFAULT_RULES: Final = (
    # --- Mandatory deterministic motion-graphics & UI rules ---
    _rule(_G, "rank_reveal", "rank reveal accent", ("impact", "cinematic_hit"),
          need=Need.RECOMMENDED, soft=True, gain_db=-4.0, prefer=_HIT, avoid=_NOT_HIT,
          role="impact", mix_profile="MAJOR_IMPACT", track_tier="cinematic"),
    _rule(_G, "price_reveal", "price accent", ("pop", "bell_ding"), min_strength=0.7, soft=True,
          gain_db=-8.0, max_seconds=0.8, prefer=("pop", "warm", "dry", "ding"), avoid=_NOT_UI,
          role="pop", mix_profile="UI_POP", track_tier="mandatory"),
    _rule(_G, "pop_in", "graphic pops in", ("pop",), min_strength=0.7, soft=True, gain_db=-8.0,
          max_seconds=0.8, prefer=("pop", "warm", "dry", "explainer"), avoid=_NOT_UI,
          role="pop", mix_profile="UI_POP", track_tier="mandatory"),
    _rule(_G, "text_reveal", "text headline reveals", ("pop", "swish_swipe"), min_strength=0.7,
          soft=True, gain_db=-10.0, max_seconds=0.8, prefer=("soft", "warm", "pop", "swipe"),
          avoid=_NOT_UI, role="pop_soft", mix_profile="UI_POP", track_tier="mandatory"),
    _rule(_G, "fly_in", "graphic flies in", _WH, min_strength=0.7, soft=True, gain_db=-7.0,
          min_seconds=_SHORT[0], max_seconds=_SHORT[1], prefer=("small", "fast", "elastic"),
          avoid=_NOT_WHOOSH, role="whoosh_short", mix_profile="TRANSITION", track_tier="mandatory"),
    _rule(_G, "wipe_in", "graphic wipes in", _WH, min_strength=0.6, soft=True, gain_db=-7.0,
          min_seconds=_SHORT[0], max_seconds=_MEDIUM[1], prefer=("swipe", "slide", "elastic"),
          avoid=_NOT_WHOOSH, role="whoosh_short", mix_profile="TRANSITION", track_tier="mandatory"),
    _rule(_G, "wipe_out", "graphic wipes out", _WH, min_strength=0.4, soft=True, gain_db=-12.0,
          min_seconds=_SHORT[0], max_seconds=_MEDIUM[1], prefer=("reverse_whoosh", "exit", "soft"),
          avoid=_NOT_WHOOSH, role="whoosh_exit", mix_profile="SUBTLE_TRANSITION",
          track_tier="mandatory"),
    _rule(_G, "graphic_exit", "graphic exits", _WH, min_strength=0.4, soft=True, gain_db=-13.0,
          min_seconds=_SHORT[0], max_seconds=_MEDIUM[1], prefer=("reverse_whoosh", "exit", "soft"),
          avoid=_NOT_WHOOSH, role="whoosh_exit", mix_profile="SUBTLE_TRANSITION",
          track_tier="mandatory"),
    _rule(_G, "drop", "card lands", ("impact", "pop"), min_strength=0.6, soft=True,
          gain_db=-5.0, max_seconds=1.5, prefer=("soft_impact", "punch", "bass", "hit"),
          avoid=_NOT_HIT, role="impact_soft", mix_profile="SOFT_IMPACT", track_tier="mandatory"),
    _rule(_G, "camera_impact", "camera punch-in", ("impact",), min_strength=0.5, soft=True,
          gain_db=-6.0, max_seconds=1.2, prefer=("soft_impact", "punch", "tight"),
          avoid=_NOT_HIT, role="impact_soft", mix_profile="SOFT_IMPACT", track_tier="mandatory"),
    _rule(_G, "reveal", "product reveal", _WH, min_strength=0.7, need=Need.RECOMMENDED,
          soft=True, gain_db=-6.0, min_seconds=_MEDIUM[0], max_seconds=_MEDIUM[1],
          prefer=("elastic", "cinematic", "whoosh", "fast"), avoid=_NOT_WHOOSH,
          role="whoosh_medium", mix_profile="TRANSITION", track_tier="mandatory"),
    _rule(_G, "showcase", "full-screen card", _WH, min_strength=0.7, need=Need.RECOMMENDED,
          soft=True, gain_db=-6.0, min_seconds=_MEDIUM[0], max_seconds=_LONG[1],
          prefer=("elastic", "cinematic", "whoosh", "fast"), avoid=_NOT_WHOOSH,
          role="whoosh_long", mix_profile="TRANSITION", track_tier="mandatory"),
    _rule(_G, "page_turn", "brochure or paper page turns", ("paper_page_turn", "swish_swipe"),
          min_strength=0.5, soft=True, gain_db=-9.0, max_seconds=1.8, prefer=("page", "paper"),
          role="page_turn", mix_profile="TRANSITION", track_tier="mandatory"),
    _rule(_G, "hero_open", "the Short opens on its claim: a big hit", ("cinematic_hit", "explosion"),
          min_strength=0.5, need=Need.RECOMMENDED, soft=True, gain_db=-8.0, max_seconds=2.5,
          prefer=_HIT, avoid=_NOT_HIT, role="impact", mix_profile="MAJOR_IMPACT",
          track_tier="mandatory"),
    _rule(_G, "cinema_open", "cinematic bars close", ("impact", "cinematic_hit"), min_strength=0.5,
          need=Need.RECOMMENDED, soft=True, gain_db=-6.0, prefer=_HIT, avoid=_NOT_HIT,
          role="impact", mix_profile="MAJOR_IMPACT", track_tier="cinematic"),
    _rule(_G, "cinema_riser", "a riser leads into the cinematic bars", ("riser",),
          min_strength=0.5, align=SfxAlign.END, soft=True, gain_db=-9.0, max_seconds=3.5,
          mix_profile="RISER", track_tier="cinematic"),
    _rule(_G, "tape_rewind", "the video rewinds into the previous part", _WH, min_strength=0.5,
          soft=True, gain_db=-6.0, min_seconds=_MEDIUM[0], max_seconds=_MEDIUM[1],
          prefer=("fast", "whoosh"), avoid=_NOT_WHOOSH, role="whoosh_medium",
          mix_profile="TRANSITION", track_tier="mandatory"),
    _rule(_G, "typing", "text or address is typed", ("typewriter_keyboard", "digital_tech"),
          min_strength=0.5, align=SfxAlign.START, soft=True, gain_db=-12.0, max_seconds=1.5,
          prefer=("text", "typing", "keyboard"), mix_profile="UI_CLICK", track_tier="mandatory"),
    _rule(_G, "register", "basket total or purchase", ("cash_register", "money"), min_strength=0.6,
          soft=True, gain_db=-6.0, max_seconds=1.6, role="register",
          mix_profile="MEDIUM_ACCENT", track_tier="mandatory"),
    _rule(_G, "counter", "a figure counts up", ("click", "countdown_beeps"), min_strength=0.6,
          soft=True, gain_db=-14.0, max_seconds=0.5, prefer=("tick", "scroll", "glass", "click"),
          avoid=_NOT_UI, role="tick", mix_profile="UI_CLICK", track_tier="mandatory"),
    _rule(_G, "tick", "a clock or timer runs", ("click", "countdown_beeps"), min_strength=0.6,
          soft=True, gain_db=-14.0, max_seconds=0.5, prefer=("tick", "glass", "click"),
          avoid=_NOT_UI, role="tick", mix_profile="UI_CLICK", track_tier="mandatory"),
    _rule(_G, "highlight", "graphic emphasis beat", ("click", "pop"), min_strength=0.5,
          soft=True, gain_db=-15.0, max_seconds=0.5, prefer=("subtle", "tick", "tap", "micro"),
          avoid=_NOT_UI, role="tick", mix_profile="UI_CLICK", track_tier="mandatory"),
    _rule(_G, "notify", "a chip or notice appears", ("ui_notification", "bell_ding", "pop"),
          min_strength=0.6, soft=True, gain_db=-9.0, max_seconds=1.2, avoid=_NOT_UI,
          role="notify", mix_profile="UI_NOTIFICATION", track_tier="mandatory"),
    _rule(_G, "cta_appear", "call-to-action", ("bell_ding", "ui_notification", "correct_success"),
          min_strength=0.5, soft=True, gain_db=-9.0, max_seconds=1.2,
          prefer=("ding", "cta", "confirmation", "uplifting"), avoid=_NOT_UI,
          role="notify", mix_profile="UI_NOTIFICATION", track_tier="mandatory"),
    _rule(_G, "ui_click", "a UI element is activated", ("click", "digital_tech"),
          min_strength=0.5, soft=True, gain_db=-14.0, max_seconds=0.5,
          prefer=("select", "click", "subtle", "tap"), avoid=_NOT_UI,
          role="click", mix_profile="UI_CLICK", track_tier="mandatory"),
    # Screen clicks emitted by media_pipeline with EventSource.EDIT
    _rule(_E, "ui_click", "a button is clicked on the recorded screen", ("click",),
          min_strength=0.5, soft=True, gain_db=-14.0, max_seconds=0.5,
          prefer=("select", "mouse", "click"), avoid=_NOT_UI,
          role="click", mix_profile="UI_CLICK", track_tier="mandatory"),
    # VFX overlays (vfx_engine effect decisions drawn as overlay parts)
    _rule(_G, "fx_vehicle", "a vehicle drives through the picture", ("vehicle_pass",),
          min_strength=0.5, soft=True, gain_db=-9.0, max_seconds=3.0,
          mix_profile="MEDIUM_ACCENT", track_tier="contextual"),
    _rule(_G, "fx_doorbell", "a doorbell rings", ("doorbell",), min_strength=0.5, soft=True,
          gain_db=-7.0, max_seconds=2.0, mix_profile="MEDIUM_ACCENT", track_tier="contextual"),
    _rule(_G, "fx_cash", "money rains down", ("cash_register", "money"), min_strength=0.5,
          soft=True, gain_db=-6.0, max_seconds=1.8, mix_profile="MEDIUM_ACCENT",
          track_tier="contextual"),
    _rule(_G, "fx_coins", "coins burst", ("money", "cash_register"), min_strength=0.5,
          soft=True, gain_db=-8.0, max_seconds=1.4, prefer=("coin", "coins", "cash"),
          mix_profile="MEDIUM_ACCENT", track_tier="contextual"),
    _rule(_G, "fx_party", "confetti cannons", ("celebration", "crowd_cheer_applause"),
          min_strength=0.5, soft=True, gain_db=-8.0, max_seconds=2.5,
          mix_profile="MEDIUM_ACCENT", track_tier="contextual"),
    _rule(_G, "fx_sparkle", "sparks burst", ("fireworks", "bell_ding"), min_strength=0.5, soft=True,
          gain_db=-11.0, max_seconds=1.6, prefer=("crackl", "spark", "fizz"),
          mix_profile="UI_NOTIFICATION", track_tier="contextual"),
    _rule(_G, "fx_firework", "aerial shells burst", ("fireworks",), min_strength=0.5,
          soft=True, gain_db=-8.0, max_seconds=3.0, mix_profile="MAJOR_IMPACT",
          track_tier="cinematic"),
    _rule(_G, "fx_impact", "a shockwave hits", ("impact", "cinematic_hit"), min_strength=0.5,
          soft=True, gain_db=-4.0, prefer=_HIT, avoid=_NOT_HIT,
          role="impact", mix_profile="MAJOR_IMPACT", track_tier="cinematic"),
    _rule(_G, "fx_zap", "lightning or glitch strikes", ("glitch", "digital_tech", "weather"),
          min_strength=0.5, soft=True, gain_db=-10.0, max_seconds=1.2,
          mix_profile="MEDIUM_ACCENT", track_tier="contextual"),
    _rule(_G, "fx_shine", "glints twinkle", ("bell_ding", "correct_success", "ui_notification"),
          min_strength=0.5, soft=True, gain_db=-13.0, max_seconds=1.0,
          mix_profile="UI_NOTIFICATION", track_tier="mandatory"),
    _rule(_G, "logo_sting", "branded logo reveal", ("ui_notification", "bell_ding", "pop"),
          min_strength=0.5, align=SfxAlign.START, need=Need.RECOMMENDED, soft=True, gain_db=-10.0,
          max_seconds=1.5, prefer=("confirmation", "uplifting", "ding", "chime", "subtle"),
          avoid=("music-jingles", "jingles_", *_NOT_UI),
          mix_profile="UI_NOTIFICATION", track_tier="mandatory"),
    # --- Transition rules (thresholds aligned to TransitionEvent.strength = intensity / 4) ---
    _rule(_T, "zoom", "zoom transition", _WH, min_strength=0.5, soft=True, gain_db=-7.0,
          min_seconds=_SHORT[0], max_seconds=_MEDIUM[1], prefer=_WHOOSH, avoid=_NOT_WHOOSH,
          role="whoosh_medium", mix_profile="TRANSITION", track_tier="mandatory"),
    _rule(_T, "whip_pan", "whip transition", _WH, min_strength=0.5, soft=True, gain_db=-7.0,
          min_seconds=_SHORT[0], max_seconds=_MEDIUM[1], prefer=_WHOOSH, avoid=_NOT_WHOOSH,
          role="whoosh_medium", mix_profile="TRANSITION", track_tier="mandatory"),
    _rule(_T, "slide", "slide transition", _WH, min_strength=0.5, soft=True, gain_db=-8.0,
          min_seconds=_SHORT[0], max_seconds=_MEDIUM[1], prefer=("swipe", "slide", "elastic"),
          avoid=_NOT_WHOOSH, role="whoosh_short", mix_profile="TRANSITION", track_tier="mandatory"),
    _rule(_T, "push", "push transition", _WH, min_strength=0.5, soft=True, gain_db=-8.0,
          min_seconds=_SHORT[0], max_seconds=_MEDIUM[1], prefer=("swipe", "elastic", "fast"),
          avoid=_NOT_WHOOSH, role="whoosh_short", mix_profile="TRANSITION", track_tier="mandatory"),
    _rule(_T, "wipe", "wipe transition", _WH, min_strength=0.5, soft=True, gain_db=-8.0,
          min_seconds=_SHORT[0], max_seconds=_MEDIUM[1], prefer=("swipe", "wipe", "fast"),
          avoid=_NOT_WHOOSH, role="whoosh_short", mix_profile="TRANSITION", track_tier="mandatory"),
    _rule(_T, "flash", "flash transition", ("cinematic_hit", "impact"), min_strength=0.7,
          soft=False, gain_db=-4.0, prefer=_HIT, avoid=_NOT_HIT,
          role="impact", mix_profile="MAJOR_IMPACT", track_tier="cinematic"),
    _rule(_T, "glitch", "glitch transition", ("glitch", "digital_tech"), min_strength=0.5,
          soft=True, gain_db=-9.0, max_seconds=1.5, mix_profile="MEDIUM_ACCENT",
          track_tier="mandatory"),
    _rule(_T, "zoom_tunnel", "zoom tunnel transition", ("whoosh",), min_strength=0.5, soft=True,
          gain_db=-7.0, min_seconds=_MEDIUM[0], max_seconds=_LONG[1],
          role="whoosh_long", mix_profile="TRANSITION", track_tier="mandatory"),
    _rule(_T, "pixel_dissolve", "pixel dissolve transition", _WH, min_strength=0.5,
          soft=True, gain_db=-8.0, min_seconds=_MEDIUM[0], max_seconds=_LONG[1],
          avoid=_NOT_WHOOSH, role="whoosh_long", mix_profile="TRANSITION", track_tier="mandatory"),
    # --- Captions & Emojis: ALWAYS ultra-subtle, never dominant! ---
    _rule(_C, "emoji", "subtle emoji accent", ("pop",), min_strength=0.85, soft=True,
          gain_db=-18.0, max_seconds=0.8, prefer=_SOFT_POP, avoid=_NOT_UI,
          role="pop_soft", mix_profile="EMOJI_POP", track_tier="mandatory"),
    _rule(_C, "keyword", "subtle key word accent", ("pop", "click"), min_strength=0.9, soft=True,
          gain_db=-16.0, max_seconds=0.6, prefer=("subtle", "pop_soft", "explainer", "tap"),
          avoid=_NOT_UI, role="pop_soft", mix_profile="UI_CLICK", track_tier="mandatory"),
    # --- Script stage directions ---
    _rule(_E, "direction_record_scratch", "script asks for a record scratch",
          ("record_scratch",), min_strength=0.5, align=SfxAlign.START, need=Need.RECOMMENDED,
          soft=True, gain_db=-5.0, max_seconds=2.0, mix_profile="COMEDY", track_tier="contextual"),
    _rule(_E, "direction_cash_register", "script asks for a till", ("cash_register",),
          min_strength=0.5, align=SfxAlign.START, soft=True, gain_db=-6.0, max_seconds=2.0,
          mix_profile="MEDIUM_ACCENT", track_tier="contextual"),
    _rule(_E, "direction_crowd_cheer_applause", "script asks for applause",
          ("crowd_cheer_applause", "celebration"), min_strength=0.5, align=SfxAlign.START,
          soft=True, gain_db=-8.0, max_seconds=4.0, mix_profile="MEDIUM_ACCENT",
          track_tier="contextual"),
    _rule(_E, "direction_fail_buzzer", "script asks for a buzzer", ("fail_buzzer", "comedy"),
          min_strength=0.5, align=SfxAlign.START, soft=True, gain_db=-6.0, max_seconds=2.0,
          mix_profile="COMEDY", track_tier="contextual"),
    # A Short opens with a hit at its first frame (a riser belongs before a reveal, not here)
    _rule(_E, "opening_hit", "the Short opens with a hit", ("cinematic_hit", "impact"),
          min_strength=0.5, align=SfxAlign.START, need=Need.RECOMMENDED, soft=True, gain_db=-9.0,
          max_seconds=2.0, prefer=_HIT, avoid=_NOT_HIT, role="impact", mix_profile="MAJOR_IMPACT",
          track_tier="mandatory"),
    # An emotion a stock clip shows (cover clips with an ``emotion``): its sound where it cuts in
    _rule(_E, "direction_correct_success", "a stock clip says yes", ("correct_success", "bell_ding"),
          min_strength=0.5, align=SfxAlign.START, soft=True, gain_db=-9.0, max_seconds=1.5,
          mix_profile="MEDIUM_ACCENT", track_tier="contextual"),
    _rule(_E, "direction_laugh", "a stock clip laughs", ("laugh",), min_strength=0.5,
          align=SfxAlign.START, soft=True, gain_db=-10.0, max_seconds=2.5,
          mix_profile="COMEDY", track_tier="contextual"),
    _rule(_E, "direction_comedy", "a stock clip is funny or fails", ("comedy",), min_strength=0.5,
          align=SfxAlign.START, soft=True, gain_db=-7.0, max_seconds=2.0,
          mix_profile="COMEDY", track_tier="contextual"),
    _rule(_E, "direction_fireworks", "script asks for fireworks", ("fireworks",),
          min_strength=0.5, align=SfxAlign.START, soft=True, gain_db=-7.0, max_seconds=4.0,
          mix_profile="MAJOR_IMPACT", track_tier="cinematic"),
    _rule(_E, "section_change", "section change", _WH, min_strength=0.75, soft=True, gain_db=-7.0,
          min_seconds=_MEDIUM[0], max_seconds=_LONG[1], prefer=_WHOOSH, avoid=_NOT_WHOOSH,
          role="whoosh_long", mix_profile="TRANSITION", track_tier="mandatory"),
    _rule(_E, "reveal", "justified cinematic riser", ("riser",), min_strength=0.95,
          align=SfxAlign.END, soft=True, gain_db=-7.0, min_seconds=0.8, max_seconds=4.0,
          prefer=("riser_short", "riser_medium", "riser", "cinematic"),
          mix_profile="RISER", track_tier="cinematic"),
    # --- Contextual AI Creative Sound Design rules (placed ONLY via contextual reasoning) ---
    _rule(_CR, "comedy_horn", "comedic horn accent", ("comedy", "funny_meme"), min_strength=0.5,
          align=SfxAlign.START, soft=True, gain_db=-6.0, max_seconds=1.5,
          prefer=("horn", "honk", "clown"), mix_profile="COMEDY", track_tier="contextual"),
    _rule(_CR, "comedy_boing", "comedic boing accent", ("comedy", "funny_meme"), min_strength=0.5,
          align=SfxAlign.START, soft=True, gain_db=-6.0, max_seconds=2.0,
          prefer=("boing", "spring"), mix_profile="COMEDY", track_tier="contextual"),
    _rule(_CR, "comedy_fail", "comedic fail accent", ("comedy", "fail_buzzer"), min_strength=0.5,
          align=SfxAlign.START, soft=True, gain_db=-6.0, max_seconds=2.5,
          prefer=("cartoon_fail", "error", "wrong"), mix_profile="COMEDY", track_tier="contextual"),
    _rule(_CR, "comedy_crash", "comedic crash punchline", ("comedy",), min_strength=0.5,
          align=SfxAlign.PEAK, soft=True, gain_db=-6.0, max_seconds=2.2,
          prefer=("crash", "drumset"), mix_profile="COMEDY", track_tier="contextual"),
    _rule(_CR, "comedy_whistle", "comedic whistle accent", ("comedy", "whistle"), min_strength=0.5,
          align=SfxAlign.START, soft=True, gain_db=-7.0, max_seconds=2.0,
          prefer=("whistle", "siren"), mix_profile="COMEDY", track_tier="contextual"),
    _rule(_CR, "comedy_bonk", "comedic bonk impact", ("comedy",), min_strength=0.5,
          align=SfxAlign.PEAK, soft=True, gain_db=-6.0, max_seconds=1.8,
          prefer=("bonk", "funny_impact"), mix_profile="COMEDY", track_tier="contextual"),
    _rule(_CR, "record_scratch", "comedic record scratch", ("record_scratch",), min_strength=0.5,
          align=SfxAlign.START, soft=True, gain_db=-6.0, max_seconds=2.0,
          mix_profile="COMEDY", track_tier="contextual"),
    _rule(_CR, "cash_register", "contextual cash register", ("cash_register", "money"),
          min_strength=0.5, align=SfxAlign.START, soft=True, gain_db=-6.0, max_seconds=2.0,
          mix_profile="MEDIUM_ACCENT", track_tier="contextual"),
    _rule(_CR, "coins", "contextual coin accent", ("money", "cash_register"), min_strength=0.5,
          align=SfxAlign.START, soft=True, gain_db=-8.0, max_seconds=2.0, prefer=("coin", "coins"),
          mix_profile="MEDIUM_ACCENT", track_tier="contextual"),
    _rule(_CR, "bell_ding", "contextual positive bell ding", ("bell_ding", "correct_success"),
          min_strength=0.5, align=SfxAlign.PEAK, soft=True, gain_db=-9.0, max_seconds=1.5,
          prefer=("bell", "ding"), mix_profile="UI_NOTIFICATION", track_tier="contextual"),
    _rule(_CR, "celebration", "contextual celebration", ("celebration", "crowd_cheer_applause"),
          min_strength=0.5, align=SfxAlign.START, soft=True, gain_db=-7.0, max_seconds=3.0,
          mix_profile="MEDIUM_ACCENT", track_tier="contextual"),
    _rule(_CR, "cinematic_impact", "contextual dramatic impact", ("cinematic_hit", "impact"),
          min_strength=0.6, align=SfxAlign.PEAK, soft=True, gain_db=-3.0, max_seconds=4.0,
          prefer=_HIT, avoid=_NOT_HIT, mix_profile="MAJOR_IMPACT", track_tier="cinematic"),
    _rule(_CR, "riser", "contextual justified riser", ("riser",), min_strength=0.6,
          align=SfxAlign.END, soft=True, gain_db=-7.0, min_seconds=0.8, max_seconds=4.0,
          prefer=("riser_short", "riser_medium", "riser"),
          mix_profile="RISER", track_tier="cinematic"),
    _rule(_CR, "explosion", "contextual explosion", ("explosion", "impact"), min_strength=0.6,
          align=SfxAlign.PEAK, soft=True, gain_db=-4.0, max_seconds=4.5, prefer=("explosion",),
          mix_profile="MAJOR_IMPACT", track_tier="cinematic"),
    _rule(_CR, "thunder", "contextual thunder boom", ("weather", "cinematic_hit"), min_strength=0.6,
          align=SfxAlign.PEAK, soft=True, gain_db=-6.0, max_seconds=4.0, prefer=("thunder", "boom"),
          mix_profile="MAJOR_IMPACT", track_tier="cinematic"),
    _rule(_CR, "digital_glitch", "contextual digital glitch", ("glitch", "digital_tech"),
          min_strength=0.5, align=SfxAlign.PEAK, soft=True, gain_db=-9.0, max_seconds=1.5,
          mix_profile="MEDIUM_ACCENT", track_tier="contextual"),
    _rule(_CR, "suspense_drone", "contextual suspense tension bed", ("suspense_drone",),
          min_strength=0.6, align=SfxAlign.START, soft=True, gain_db=-14.0, max_seconds=5.0,
          mix_profile="AMBIENCE", track_tier="cinematic"),
)  # fmt: skip


#: transition_engine kinds that deliberately get NO effect (restraint: cuts, blends and fades
#: are heard through the picture, not an added sound). Every other kind has a rule above.
SILENT_TRANSITIONS: Final = frozenset(
    {
        "hard_cut",
        "match_cut",
        "action_cut",
        "jump_cut",
        "cross_dissolve",
        "fade_in",
        "fade_out",
        "dip_to_black",
        "dip_to_white",
        "motion_match",
        "blur",
        "shape",
        "mask_reveal",
    }
)


@dataclass(frozen=True, slots=True)
class SfxRules:
    enabled: bool = knob(True, "Sound effects")
    max_per_minute: float = knob(
        6.0, "Most effects per minute", unit="per min", min=0.0, max=60.0, step=0.5
    )
    min_spacing_seconds: float = knob(
        1.5, "Least time between effects", unit="s", min=0.0, max=30.0, step=0.1
    )
    spacing_per_kind: bool = knob(
        False,
        "Spacing only between sounds of one kind",
        "A pop, a whoosh and an impact may sound together; only two of the same kind keep the"
        " spacing (a Short: a card's whoosh, pop and impact stack)",
    )
    under_speech: str = knob(
        "soft_only",
        "Effects under speech",
        "never, only soft ones (pops, clicks), or any",
        choices=_UNDER_SPEECH,
    )
    one_sound_per_kind: bool = knob(
        False,
        "Lock one sound per kind of moment",
        "When off, varies cleanly across matching library assets using repeat_window",
    )
    repeat_window: int = knob(
        3,
        "Do not repeat a sound within",
        "Number of previous effects that may not use the same file (only without one sound per"
        " kind)",
        min=0,
        max=20,
        step=1,
    )
    mandatory_animation_sfx: bool = knob(
        True, "Mandatory animation SFX", "Always place deterministic SFX on visual graphic events"
    )
    contextual_sfx: bool = knob(
        True, "Contextual creative SFX", "Allow context-aware AI creative sound design"
    )
    comedy_sfx: bool = knob(
        True, "Comedy effects", "Allow comedic accents (horn, boing, fail, record scratch)"
    )
    cinematic_sfx: bool = knob(
        True, "Cinematic effects", "Allow cinematic impacts, hits, and dramatic accents"
    )
    riser_usage: bool = knob(
        True, "Justified risers", "Allow risers only before validated major reveals"
    )
    emoji_sfx_enabled: bool = knob(
        True, "Subtle emoji SFX", "Allow ultra-subtle pops when caption emojis appear"
    )
    emoji_gain_db: float = knob(
        -18.0,
        "Emoji SFX relative gain",
        "Extra attenuation applied to caption emoji pops so they stay decorative",
        unit="dB",
        min=-32.0,
        max=-6.0,
        step=1.0,
    )
    rules: tuple[SfxRule, ...] = knob(DEFAULT_RULES, "Event rules", kind="rules")

    def rule_for(self, source: EventSource, kind: str) -> SfxRule | None:
        return next((r for r in self.rules if r.source == source.value and r.kind == kind), None)


@dataclass(frozen=True, slots=True)
class SilenceRules:
    reveal_dropout_seconds: float = knob(
        0.0,
        "Music drop before a reveal",
        "Music stops this long before a held reveal (0 = never)",
        unit="s",
        min=0.0,
        max=5.0,
        step=0.1,
    )
    min_music_gap_seconds: float = knob(
        3.0,
        "Shortest music pause",
        "A music-free gap shorter than this is bridged with the bed (unless the audio is"
        " preserved)",
        unit="s",
        min=0.0,
        max=30.0,
        step=0.5,
    )
    max_dead_air_seconds: float = knob(
        2.0,
        "Longest stretch without any sound",
        "Longer stretches without speech, music or clip sound are reported",
        unit="s",
        min=0.0,
        max=30.0,
        step=0.5,
    )


@dataclass(frozen=True, slots=True)
class OriginalAudioRules:
    preserve_fireworks: bool = knob(
        True,
        "Preserve fireworks audio",
        "Original bangs and crackle are the content: no music over them by default",
    )
    content_roles: tuple[str, ...] = knob(
        (SectionRole.DEMONSTRATION.value,),
        "Roles whose clip sound is the content",
        kind="roles",
    )
    source_audio_is_content: bool = knob(
        False,
        "Clip sound is the content",
        "Every clip without speech keeps its own sound in front (compilations, uncut footage)",
    )
    incidental_speech_share: float = knob(
        0.1,
        "Incidental speech below",
        "Speech covering less of a clip than this share (shouts over fireworks) does not make it"
        " a speech clip: its own sound stays the content",
        unit="fraction",
        min=0.0,
        max=1.0,
        step=0.05,
    )
    event_strength: float = knob(
        0.6,
        "Loud original moments from",
        "Original-audio events at least this strong are protected",
        unit="fraction",
        min=0.0,
        max=1.0,
        step=0.05,
    )
    music_over_preserved: str = knob(
        "off",
        "Music over preserved sound",
        "off = no music, duck = music ducked under it",
        choices=_OVER_PRESERVED,
    )
    duck_db: float = knob(
        10.0,
        "Duck under preserved sound",
        unit="dB",
        min=0.0,
        max=40.0,
        step=0.5,
    )


CHANNEL_IDENTITY: Final = "mesc_channel"
CHANNEL_IDENTITY_VERSION: Final = 1


@dataclass(frozen=True, slots=True)
class SoundProfile:
    name: str
    description: str
    version: int = 1
    identity: str = CHANNEL_IDENTITY
    identity_version: int = CHANNEL_IDENTITY_VERSION
    music: MusicRules = field(default_factory=MusicRules)
    mix: MixIntent = field(default_factory=MixIntent)
    sfx: SfxRules = field(default_factory=SfxRules)
    silence: SilenceRules = field(default_factory=SilenceRules)
    original_audio: OriginalAudioRules = field(default_factory=OriginalAudioRules)

    def problems(self) -> list[str]:
        found = _metadata_problems(self, "")
        if self.music.tempo_min_bpm >= self.music.tempo_max_bpm:
            found.append("music.tempo_min_bpm is not below music.tempo_max_bpm")
        for role in SectionRole:
            if not all(c.strip() for c in self.music.categories.of(role)):
                found.append(f"music.categories.{role.value}: empty category name")
        for i, rule in enumerate(self.sfx.rules):
            if not rule.kind.strip() or not rule.categories:
                found.append(f"sfx.rules[{i}]: needs a kind and at least one category")
        for role_name in self.original_audio.content_roles:
            if role_name not in _ROLES:
                found.append(f"original_audio.content_roles: unknown role {role_name!r}")
        return found


def _metadata_problems(target: object, prefix: str) -> list[str]:
    found: list[str] = []
    for f in fields(target):  # type: ignore[arg-type]
        value = getattr(target, f.name)
        path = f"{prefix}{f.name}"
        if is_dataclass(value):
            found += _metadata_problems(value, path + ".")
            continue
        if isinstance(value, tuple) and value and is_dataclass(value[0]):
            for i, item in enumerate(value):
                found += _metadata_problems(item, f"{path}[{i}].")
            continue
        meta = f.metadata
        low, high, choices = meta.get("min"), meta.get("max"), meta.get("choices")
        if isinstance(value, int | float) and not isinstance(value, bool):
            if low is not None and value < low:
                found.append(f"{path} must be at least {low}")
            if high is not None and value > high:
                found.append(f"{path} must be at most {high}")
        if choices is not None and value not in choices:
            found.append(f"{path} must be one of {', '.join(choices)}")
    return found


# --- built-in profiles ---------------------------------------------------------------------
CHANNEL: Final = SoundProfile(
    name="generic",
    description="The channel's sound identity: a clear voice over a quiet, upbeat bed, few"
    " effects, and fireworks heard as they are.",
)


def _format(name: str, description: str, **groups: object) -> SoundProfile:
    return replace(CHANNEL, name=name, description=description, **groups)  # type: ignore[arg-type]


_BASE = CHANNEL
_OFF = MusicPresence.OFF.value
_BED = MusicPresence.BED.value
_FEATURE = MusicPresence.FEATURE.value

PROFILES: Final[dict[str, SoundProfile]] = {
    p.name: p
    for p in (
        CHANNEL,
        _format(
            "ranking",
            "Top-N countdown: a continuous bed under the voice-over, a restrained accent on each"
            " rank reveal, test footage with its own sound.",
            music=replace(
                _BASE.music,
                categories=replace(
                    _BASE.music.categories,
                    hook=("hype_energetic", "suspense_build"),
                    reveal=("hype_energetic", "cinematic_epic"),
                ),
                presence=replace(_BASE.music.presence, hook=_BED, reveal=_BED),
            ),
            silence=replace(_BASE.silence, reveal_dropout_seconds=0.5),
            # one voice carries it: the bed stays far back, and every card that pops in gets
            # its small sound at one steady level (owner review 2026-11-10)
            mix=replace(
                _BASE.mix,
                speech_reference_lufs=-18.0,
                bed_below_speech_lu=24.0,
                duck_depth_db=4.0,
                speech_merge_gap_seconds=2.0,
                sfx_below_speech_lu=9.0,
                sfx_strength_range_db=2.0,
            ),
            sfx=replace(_BASE.sfx, max_per_minute=8.0, min_spacing_seconds=2.0),
        ),
        _format(
            "brochure_review",
            "Catalogue review: speech-dominated (about 170 wpm), so the bed sits lower and"
            " effects are rare (page turns).",
            music=replace(
                _BASE.music,
                presence=replace(_BASE.music.presence, hook=_BED, reveal=_BED),
                categories=replace(_BASE.music.categories, body=("chill_lofi", "upbeat_positive")),
            ),
            mix=replace(_BASE.mix, bed_below_speech_lu=20.0),
            sfx=replace(
                _BASE.sfx,
                max_per_minute=4.0,
                rules=(
                    *DEFAULT_RULES,
                    _rule(
                        _G,
                        "page_turn",
                        "page turn",
                        ("paper_page_turn",),
                        min_strength=0.6,
                        soft=True,
                    ),
                ),
            ),
        ),
        _format(
            "shopping_tour",
            "Shopping tour: crowd and laughter are kept; a bed on travel scenes; a whoosh on the"
            " zoom transitions.",
            music=replace(
                _BASE.music,
                categories=replace(_BASE.music.categories, body=("chill_lofi", "upbeat_positive")),
            ),
            original_audio=replace(_BASE.original_audio, music_over_preserved="duck"),
        ),
        _format(
            "unboxing",
            "Unboxing: the real sound of opening the boxes matters more than added effects;"
            " minimal background music.",
            music=replace(
                _BASE.music,
                presence=replace(_BASE.music.presence, body=_BED, explanation=_OFF),
                categories=replace(_BASE.music.categories, body=("chill_lofi",)),
            ),
            mix=replace(_BASE.mix, bed_below_speech_lu=22.0),
            sfx=replace(_BASE.sfx, max_per_minute=3.0),
            original_audio=replace(_BASE.original_audio, music_over_preserved="duck"),
        ),
        _format(
            "compilation",
            "Product-video compilation: manufacturer audio and bangs dominate; music only around"
            " them.",
            music=replace(
                _BASE.music,
                presence=replace(_BASE.music.presence, body=_OFF, explanation=_OFF),
                categories=replace(
                    _BASE.music.categories, outro=("festive_new_year", "hype_energetic")
                ),
            ),
            sfx=replace(_BASE.sfx, max_per_minute=3.0),
            original_audio=replace(_BASE.original_audio, source_audio_is_content=True),
        ),
        _format(
            "nye_uncut",
            "Midnight uncut: one continuous take; the fireworks are the soundtrack.",
            music=replace(
                _BASE.music,
                presence=RolePresence(
                    hook=_OFF,
                    intro=_OFF,
                    body=_OFF,
                    explanation=_OFF,
                    demonstration=_OFF,
                    reveal=_OFF,
                    recap=_OFF,
                    call_to_action=_OFF,
                    outro=_OFF,
                ),
            ),
            sfx=replace(_BASE.sfx, enabled=False),
            original_audio=replace(_BASE.original_audio, source_audio_is_content=True),
        ),
        _format(
            "shorts_meme",
            "Meme Short: one loopable shot with music in front; a pop on an emoji is allowed.",
            music=replace(
                _BASE.music,
                no_section_role=SectionRole.HOOK.value,
                presence=replace(_BASE.music.presence, body=_FEATURE),
                categories=replace(
                    _BASE.music.categories,
                    hook=("funny_meme", "hype_energetic"),
                    body=("funny_meme", "upbeat_positive"),
                ),
                min_cue_seconds=2.0,
                fade_out_seconds=0.5,
            ),
            sfx=replace(_BASE.sfx, max_per_minute=10.0, min_spacing_seconds=1.5),
        ),
        _format(
            "shorts_product_test",
            "Product-test Short: title card with music, then the raw night test with its own"
            " sound.",
            music=replace(_BASE.music, min_cue_seconds=1.5, fade_out_seconds=0.5),
            original_audio=replace(_BASE.original_audio, source_audio_is_content=True),
        ),
        _format(
            "shorts_versus",
            "Versus poll Short (r8A57tnbyKA, 8 s, no speech, -21.4 LUFS): A -> VS -> B -> clock ->"
            " result; music in front with a little tension for the clock, effects on the poll"
            " graphics.",
            music=replace(
                _BASE.music,
                no_section_role=SectionRole.HOOK.value,
                presence=replace(_BASE.music.presence, body=_FEATURE),
                categories=replace(
                    _BASE.music.categories,
                    hook=("suspense_build", "hype_energetic"),
                    body=("suspense_build", "upbeat_positive"),
                ),
                min_cue_seconds=2.0,
                fade_out_seconds=0.5,
            ),
            sfx=replace(_BASE.sfx, max_per_minute=10.0, min_spacing_seconds=1.5),
        ),
        _format(
            "shorts_haul",
            "Haul Short: fast voice-over montage (about 220 wpm) over an energetic bed; a register"
            " or bell accent on prices.",
            music=replace(
                _BASE.music,
                categories=replace(
                    _BASE.music.categories,
                    body=("hype_energetic", "upbeat_positive"),
                    explanation=("hype_energetic", "upbeat_positive"),
                    demonstration=("hype_energetic", "upbeat_positive"),
                    hook=("hype_energetic", "upbeat_positive"),
                ),
                energy=replace(
                    _BASE.music.energy,
                    hook=0.82,
                    body=0.76,
                    explanation=0.75,
                    demonstration=0.75,
                ),
                skip_quiet_intro=True,
                min_cue_seconds=2.0,
                fade_out_seconds=0.5,
            ),
            sfx=replace(_BASE.sfx, max_per_minute=14.0, min_spacing_seconds=1.2),
        ),
    )
}
DEFAULT_PROFILE: Final = "generic"

#: Mixing hierarchy gain offsets for Shorts (dB added to ``sfx_below_speech_lu``):
#: decorations sit far under voice; landings/impacts sit closer without competing with speech.
_SHORTS_CLASS_GAIN: Final[dict[tuple[str, str], float]] = {
    (_C.value, "emoji"): -18.0,
    (_C.value, "keyword"): -16.0,
    (_G.value, "counter"): -13.0,
    (_G.value, "tick"): -13.0,
    (_G.value, "highlight"): -14.0,
    (_G.value, "ui_click"): -13.0,
    (_E.value, "ui_click"): -13.0,
    (_G.value, "graphic_exit"): -12.0,
    (_G.value, "wipe_out"): -11.0,
    (_G.value, "text_reveal"): -9.0,
    (_G.value, "notify"): -9.0,
    (_G.value, "cta_appear"): -8.0,
    (_G.value, "pop_in"): -7.0,
    (_G.value, "cut"): -9.0,
    (_G.value, "fly_in"): -7.0,
    (_G.value, "wipe_in"): -7.0,
    (_G.value, "page_turn"): -8.0,
    (_G.value, "price_reveal"): -5.0,
    (_G.value, "drop"): -3.0,
    (_G.value, "rank_reveal"): -2.0,
    (_G.value, "fx_impact"): -2.0,
}

#: The sources whose every moment gets an effect in a Short (the edit's own cues keep restraint).
_SHORTS_SOURCES: Final = frozenset({_G.value, _T.value, _C.value})
_SHORTS_MIN_STRENGTH: Final = 0.5
#: A Short is dense: deterministic animations get crisp varied sounds while keeping hierarchy.
_SHORTS_PER_MINUTE: Final = 40.0
_SHORTS_SPACING: Final = 0.7


def for_shorts(profile: SoundProfile) -> SoundProfile:
    """A 9:16 Short: deterministic visual events earn crisp, varied, strictly hierarchized SFX;
    voice stays dominant while music skips quiet intros and sits cleanly under speech."""
    rules = tuple(
        replace(r, min_strength=min(r.min_strength, _SHORTS_MIN_STRENGTH))
        if r.source in _SHORTS_SOURCES
        else r
        for r in profile.sfx.rules
    )
    # money named in a Short gets a crisp till/coin accent (never overpowering speech)
    rules = tuple(
        replace(
            r,
            purpose="money named: till/coin accent",
            categories=("cash_register",),
            role="register",
            prefer=("coin", "register"),
            avoid=(),
            max_seconds=1.6,
            gain_db=-5.0,
            mix_profile="MEDIUM_ACCENT",
        )
        if r.source == _G.value and r.kind == "price_reveal"
        else r
        for r in rules
    )
    rules = tuple(
        replace(r, gain_db=_SHORTS_CLASS_GAIN[(r.source, r.kind)])
        if (r.source, r.kind) in _SHORTS_CLASS_GAIN
        else r
        for r in rules
    )
    rules = tuple(
        replace(r, role="pop_soft", prefer=_SOFT_POP, mix_profile="EMOJI_POP")
        if r.source == _C.value and r.kind == "emoji"
        else replace(r, role="pop_soft", mix_profile="UI_CLICK")
        if r.source == _C.value and r.kind == "keyword"
        else r
        for r in rules
    )
    if not any(r.source == _G.value and r.kind == "cut" for r in rules):
        rules += (
            _rule(_G, "cut", "graphic appears", ("pop",), min_strength=_SHORTS_MIN_STRENGTH,
                  soft=True, gain_db=-9.0, max_seconds=0.6, prefer=_SOFT_POP, avoid=_NOT_UI,
                  role="pop_soft", mix_profile="UI_POP", track_tier="mandatory"),
        )  # fmt: skip
    return replace(
        profile,
        music=replace(profile.music, skip_quiet_intro=True),
        mix=replace(
            profile.mix,
            bed_below_speech_lu=19.5,
            duck_depth_db=6.5,
            duck_attack_seconds=0.12,
            duck_release_seconds=0.50,
            sfx_below_speech_lu=10.0,
        ),
        sfx=replace(
            profile.sfx,
            max_per_minute=_SHORTS_PER_MINUTE,
            min_spacing_seconds=_SHORTS_SPACING,
            spacing_per_kind=True,
            under_speech="allow",
            one_sound_per_kind=False,
            repeat_window=3,
            rules=rules,
        ),
    )


#: Story format (story_architecture) -> format profile.
STORY_FORMAT_PROFILE: Final[dict[str, str]] = {
    "generic": "generic",
    "top_n": "ranking",
    "product_introduction": "brochure_review",
    "review": "brochure_review",
    "unboxing": "unboxing",
    "talking_head": "generic",
    "tutorial": "generic",
    "interview": "generic",
    "podcast": "generic",
    "documentary": "compilation",
    "short": "shorts_haul",
}


# --- configuration -------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class SectionOverride:
    """Overrides for one timeline section (dotted paths, e.g. ``music.presence.body``)."""

    section_id: str
    overrides: Mapping[str, OverrideValue]


@dataclass(frozen=True, slots=True)
class SoundDesignConfig:
    #: A built-in profile name; ``None`` -> by story format -> ``DEFAULT_PROFILE``.
    profile: str | None = None
    #: A profile built in code wins over ``profile``.
    custom: SoundProfile | None = None
    #: Project overrides by dotted path, e.g. ``{"mix.bed_below_speech_lu": 20}``.
    overrides: Mapping[str, OverrideValue] = field(default_factory=dict)
    section_overrides: tuple[SectionOverride, ...] = ()
    licence: LicencePolicy = field(default_factory=LicencePolicy)
    #: The video is a 9:16 Short: ``for_shorts`` applies on top of the profile.
    short_form: bool = False

    def resolve(self, story_format: str | None = None) -> SoundProfile:
        if self.custom is not None:
            base = self.custom
        else:
            name = self.profile or STORY_FORMAT_PROFILE.get(story_format or "", DEFAULT_PROFILE)
            if name not in PROFILES:
                raise InvalidSoundConfig(
                    f"unknown profile {name!r}; choose one of {', '.join(sorted(PROFILES))}"
                )
            base = PROFILES[name]
        if self.short_form:
            base = for_shorts(base)
        profile = apply_overrides(base, self.overrides)
        problems = profile.problems()
        if problems:
            raise InvalidSoundConfig("; ".join(problems[:5]))
        return profile

    def for_section(self, profile: SoundProfile, section_id: str) -> SoundProfile:
        found = [o for o in self.section_overrides if o.section_id == section_id]
        for override in found:
            profile = apply_overrides(profile, override.overrides)
        if found and (problems := profile.problems()):
            raise InvalidSoundConfig(f"section {section_id}: " + "; ".join(problems[:5]))
        return profile

    def fingerprint(self, profile: SoundProfile) -> dict[str, object]:
        """Everything about the configuration that changes a plan (metadata never does)."""
        return {
            "profile": _plain(profile),
            "profile_schema": PROFILE_VERSION,
            "section_overrides": sorted(
                [o.section_id, sorted((k, _plain(v)) for k, v in o.overrides.items())]
                for o in self.section_overrides
            ),
            "licence": _plain(self.licence),
        }


def _plain(value: object) -> object:
    if is_dataclass(value) and not isinstance(value, type):
        return {f.name: _plain(getattr(value, f.name)) for f in fields(value)}
    if isinstance(value, tuple | list):
        return [_plain(v) for v in value]
    return value


def apply_overrides(profile: SoundProfile, overrides: Mapping[str, OverrideValue]) -> SoundProfile:
    for path, value in sorted(overrides.items()):
        profile = _override(profile, path.split("."), value, path)
    return profile


def _override(target: Any, parts: list[str], value: OverrideValue, path: str) -> Any:
    head, rest = parts[0], parts[1:]
    if not is_dataclass(target) or head not in {f.name for f in fields(target)}:
        raise InvalidSoundConfig(f"unknown setting {path!r}")
    if head in ("name", "identity", "identity_version", "rules"):
        raise InvalidSoundConfig(f"{path!r} cannot be overridden")
    current = getattr(target, head)
    new = _override(current, rest, value, path) if rest else _coerce(current, value, path)
    instance: Any = target
    return replace(instance, **{head: new})


def _coerce(current: object, value: OverrideValue, path: str) -> object:
    """``value`` as the type of the setting it replaces (int is accepted for float settings)."""
    if is_dataclass(current):
        raise InvalidSoundConfig(f"{path!r} is a group of settings, not a single value")
    if isinstance(current, tuple):
        if isinstance(value, list | tuple) and all(isinstance(v, str) for v in value):
            return tuple(value)
        raise InvalidSoundConfig(f"{path}: expected a list of names, got {value!r}")
    if isinstance(current, bool):
        ok = isinstance(value, bool)
    elif isinstance(current, float):
        ok = isinstance(value, int | float) and not isinstance(value, bool)
    elif isinstance(current, int):
        ok = isinstance(value, int) and not isinstance(value, bool)
    else:
        ok = isinstance(value, type(current))
    if not ok:
        raise InvalidSoundConfig(f"{path}: expected {type(current).__name__}, got {value!r}")
    return float(value) if isinstance(current, float) else value  # type: ignore[arg-type]
