"""Level design: where music and effects sit against the levelled dialogue.

The dialogue is brought to the profile's dialogue target (``plan.dialogue_trims``). Music and
effects are then measured clip by clip and placed RELATIVE to that dialogue level, so the balance
never depends on how loud a library file happens to be:

* music under speech sits ``music_under_speech_lu`` below the dialogue; where nobody speaks it may
  come up to ``music_in_gaps_lu`` below (the speech duck is the difference);
* every effect is normalised by its loudest MOMENTARY loudness (400 ms windows, so a short pop is
  not judged by the silence around it) to the target of its kind: impacts, whooshes, interface
  sounds; nothing is set louder than the dialogue (``sfx_cap_lu``).

Pure: measurements in, gains out. The same numbers give the static gain of every clip for an
editing application that has no buses and no ducking (``ClipLevel.static_gain_db``).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from media_house.modules.audio_mix_engine.domain.result import ClipLevel, OutputIssue
from media_house.modules.audio_mix_engine.domain.values import Certainty, Severity

IMPACT, WHOOSH, UI, OTHER = "impact", "whoosh", "ui", "other"
# Granular mixing hierarchy profiles (aligned with music_and_sound_design MixProfileClass)
EMOJI_POP = "EMOJI_POP"
UI_CLICK = "UI_CLICK"
SUBTLE_TRANSITION = "SUBTLE_TRANSITION"
UI_POP = "UI_POP"
TRANSITION = "TRANSITION"
UI_NOTIFICATION = "UI_NOTIFICATION"
SOFT_IMPACT = "SOFT_IMPACT"
MEDIUM_ACCENT = "MEDIUM_ACCENT"
COMEDY = "COMEDY"
RISER = "RISER"
MAJOR_IMPACT = "MAJOR_IMPACT"
AMBIENCE = "AMBIENCE"

_DECORATIVE_PROFILES = frozenset({EMOJI_POP, UI_CLICK, SUBTLE_TRANSITION})

#: The sound library's effect categories -> fallback level class (when no explicit mix_profile
#: instruction was compiled). An unknown category is ``other``.
SFX_CLASSES: Mapping[str, str] = {
    **dict.fromkeys(("impact", "cinematic_hit", "fireworks", "explosion"), IMPACT),
    **dict.fromkeys(
        (
            "whoosh",
            "swish_swipe",
            "riser",
            "glitch",
            "record_scratch",
            "transition",
            "paper_page_turn",
        ),
        WHOOSH,
    ),
    **dict.fromkeys(
        (
            "pop", "click", "ui_notification", "countdown_beeps", "correct_success",
            "fail_buzzer", "camera_shutter", "typewriter_keyboard", "scribble_marker",
            "cash_register", "money", "bell_ding", "digital_tech", "retro_game",
            "jingle_stinger", "comedy", "funny_meme", "celebration",
        ),
        UI,
    ),
}  # fmt: skip


@dataclass(frozen=True, slots=True)
class LevelTargets:
    """LU below the levelled dialogue (speaking voice = reference).

    Hierarchy:
    1. Main speech (reference)
    2. Background music during speech: ~18-24 dB below voice (smoothly lifting in pauses)
    3. SFX by mixing priority:
       - Major impacts: ~8-14 dB below voice
       - Soft impacts / comedy / accents: ~11-14 dB below voice
       - Transitions / risers: ~12-18 dB below voice
       - UI pops / notifications: ~15-18 dB below voice
       - Subtle exit transitions: ~18-20 dB below voice
       - UI clicks / ticks / counters: ~20-26 dB below voice
       - Emoji pops: ~24-30 dB below voice (ultra-subtle!)
    """

    music_under_speech_lu: float = 20.0
    music_in_gaps_lu: float = 13.5
    sfx_impact_lu: float = 10.0
    sfx_whoosh_lu: float = 15.0
    sfx_ui_lu: float = 16.5
    sfx_other_lu: float = 15.0
    sfx_emoji_lu: float = 26.5
    sfx_click_lu: float = 22.5
    sfx_subtle_transition_lu: float = 19.0
    sfx_soft_impact_lu: float = 12.5
    sfx_comedy_lu: float = 12.0
    sfx_riser_lu: float = 14.5
    sfx_ambience_lu: float = 24.0
    #: Voice-aware SFX ducking: extra attenuation when non-decorative SFX overlap active speech.
    sfx_under_speech_duck_db: float = 2.5
    #: No effect is ever set closer to dialogue than this (voice always dominates).
    sfx_cap_lu: float = 6.0
    #: A quiet music file is never raised more than this.
    max_boost_db: float = 18.0
    #: A quiet/short SFX is never boosted more than this (prevents blowing up tiny pops).
    max_sfx_boost_db: float = 6.0
    #: Validation: music further below the dialogue than this is inaudible.
    max_music_gap_lu: float = 26.0
    #: Validation: effects of one kind may differ by this much after levelling.
    max_sfx_spread_lu: float = 4.0

    @property
    def duck_depth_db(self) -> float:
        """How far a speech duck lowers the music: from the gap level to the under-speech level."""
        return max(0.0, self.music_under_speech_lu - self.music_in_gaps_lu)

    def sfx_lu(self, level_class: str) -> float:
        return {
            IMPACT: self.sfx_impact_lu,
            MAJOR_IMPACT: self.sfx_impact_lu,
            SOFT_IMPACT: self.sfx_soft_impact_lu,
            COMEDY: self.sfx_comedy_lu,
            MEDIUM_ACCENT: self.sfx_soft_impact_lu + 0.5,
            WHOOSH: self.sfx_whoosh_lu,
            TRANSITION: self.sfx_whoosh_lu,
            RISER: self.sfx_riser_lu,
            UI: self.sfx_ui_lu,
            UI_POP: self.sfx_ui_lu,
            UI_NOTIFICATION: self.sfx_ui_lu,
            SUBTLE_TRANSITION: self.sfx_subtle_transition_lu,
            UI_CLICK: self.sfx_click_lu,
            EMOJI_POP: self.sfx_emoji_lu,
            AMBIENCE: self.sfx_ambience_lu,
        }.get(level_class, self.sfx_other_lu)


def sfx_class(categories: Sequence[str], mix_profile: str = "") -> str:
    if mix_profile:
        return mix_profile
    return next((SFX_CLASSES[c] for c in categories if c in SFX_CLASSES), OTHER)


@dataclass(frozen=True, slots=True)
class Placement:
    """One music or effect clip as the level design sees it."""

    clip_id: str
    role: str  # music | sfx
    #: Integrated loudness (music) or active peak loudness (effect) of the part it plays.
    measured_lufs: float | None
    #: The clip's gain as compiled, and a person's change on top of it (kept as it is).
    gain_db: float
    extra_db: float
    #: The profile's gain of the clip's bus (a person's bus change still acts on top).
    bus_gain_db: float
    level_class: str = OTHER
    #: Music: the depth of the speech duck acting on it in the mix (``None``: none).
    duck_db: float | None = None
    #: Clip overlaps active speech.
    under_speech: bool = True


def place(p: Placement, *, reference_lufs: float, targets: LevelTargets) -> ClipLevel:
    """The trim that puts a clip on its hierarchical target after its bus, and the static gain
    an application without buses or ducking plays it at (its under-speech level)."""
    if p.role == "music":
        static_target = reference_lufs - targets.music_under_speech_lu
        if p.duck_db is not None:
            target = static_target + p.duck_db  # the duck brings it down under speech
        elif p.under_speech:
            target = static_target
        else:
            target = reference_lufs - targets.music_in_gaps_lu
        level_class = "music"
        max_boost = targets.max_boost_db
    else:
        level_class = p.level_class
        below = max(targets.sfx_lu(level_class), targets.sfx_cap_lu)
        # Voice-aware SFX ducking: keep prominent SFX extra polite when overlapping speech
        if p.under_speech and level_class not in _DECORATIVE_PROFILES:
            below += targets.sfx_under_speech_duck_db
        target = reference_lufs - below
        static_target = target
        max_boost = targets.max_sfx_boost_db
    if p.measured_lufs is None:
        return ClipLevel(
            p.clip_id, p.role, level_class, None, None, 0.0, p.gain_db + p.extra_db + p.bus_gain_db
        )
    level = min(target - p.measured_lufs, max_boost)
    static = min(static_target - p.measured_lufs, max_boost)
    return ClipLevel(
        clip_id=p.clip_id,
        role=p.role,
        level_class=level_class,
        measured_lufs=p.measured_lufs,
        target_lufs=round(target, 1),
        trim_db=round(level - p.bus_gain_db - p.gain_db, 1),
        static_gain_db=round(static + p.extra_db, 1),
    )


def level_issues(levels: Sequence[ClipLevel], targets: LevelTargets) -> tuple[OutputIssue, ...]:
    """Effects of one kind that still differ after levelling (a file too quiet to be raised far
    enough), and music or effects that could not be measured (played at their compiled gain)."""
    found: list[OutputIssue] = []
    by_class: dict[str, list[ClipLevel]] = {}
    for lv in levels:
        if lv.role not in {"music", "sfx"}:
            continue
        if lv.measured_lufs is None:
            found.append(
                OutputIssue(
                    "level_not_measured", Severity.INFO, Certainty.RECOMMENDATION,
                    f"{lv.clip_id} could not be measured: it plays at its compiled gain",
                    element_id=lv.clip_id,
                )
            )  # fmt: skip
        elif lv.role == "sfx":
            by_class.setdefault(lv.level_class, []).append(lv)
    for level_class, group in sorted(by_class.items()):
        heard = [
            lv.measured_lufs + lv.static_gain_db for lv in group if lv.measured_lufs is not None
        ]
        spread = max(heard, default=0.0) - min(heard, default=0.0)
        if spread > targets.max_sfx_spread_lu:
            found.append(
                OutputIssue(
                    "sfx_levels_inconsistent", Severity.WARNING, Certainty.LIKELY,
                    f"{level_class} effects differ by {spread:.1f} LU after levelling "
                    f"(at most {targets.max_sfx_spread_lu:g})",
                    evidence=", ".join(f"{lv.clip_id} {lv.static_gain_db:+.1f} dB" for lv in group),
                )
            )  # fmt: skip
    return tuple(found)
