"""Versions and vocabulary of the audio mix engine.

A vocabulary addition bumps ``VOCABULARY_VERSION`` and is additive; a change of shape bumps
``SCHEMA_VERSION`` (older stored documents are then refused, never reinterpreted).
"""

from enum import StrEnum

#: 2: music and effects are levelled against the dialogue; the voice make-up is calibrated.
#: 3: dialogue joins: a short overlapping crossfade only where removed source is there to overlap,
#:    else per-side fades; optional room tone; one half-up rounding rule for every endpoint.
#: 4: a clip's fade-in and fade-out each keep their own shape (a crossfade on one end no longer
#:    makes the other end's fade equal-power).
#: 5: a clip is cut from its file's audio stream counted from the stream's own first sample (the
#:    stream's offset on the container clock is subtracted); an enhanced dialogue's room-tone floor
#:    is measured on the enhanced file.
#: 6: full SFX mixing hierarchy, voice-aware SFX ducking, dynamic music automation, smooth ducking,
#:    accurate short-transient loudness measurement, and bus dynamics on music/SFX.
ENGINE_VERSION = 6
#: 2: a clip carries ``fade_in_curve`` and ``fade_out_curve`` instead of one ``fade_curve``.
SCHEMA_VERSION = 2
#: 2: join kinds and room-tone outcomes.
VOCABULARY_VERSION = 2
#: 3: the profile carries a join policy.
PROFILE_VERSION = 3

SPEC_DOCUMENT_TYPE = "audio_mix_specification"
SPEC_OPERATION = "audio_mix_specification"
RESULT_DOCUMENT_TYPE = "audio_mix_result"
RESULT_OPERATION = "audio_mix_result"
STEM_OPERATION = "audio_mix_stem"
MIX_OPERATION = "audio_mix_render"
LEVELS_OPERATION = "audio_mix_levels"

#: The built-timeline schema versions this engine reads.
SUPPORTED_BUILT_SCHEMAS = frozenset({1})

MASTER = "master"

#: The shapes a clip's fade can have.
FADE_CURVES = frozenset({"linear", "equal_power"})


class BusRole(StrEnum):
    DIALOGUE = "dialogue"
    PRODUCTION = "production"
    MUSIC = "music"
    SFX = "sfx"
    AMBIENCE = "ambience"
    MASTER = "master"


#: The shapes a clip's fade can have.
FADE_CURVES = frozenset({"linear", "equal_power"})


class Severity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class Certainty(StrEnum):
    """How sure a finding is."""

    CONFIRMED = "confirmed"  # a measured technical failure
    LIKELY = "likely"  # a probable audio quality problem
    RECOMMENDATION = "recommendation"  # subjective
    INTENTIONAL = "intentional"  # the plan says it is meant


class Provenance(StrEnum):
    """Who decided a value in the specification."""

    COMPILED = "compiled"  # an instruction of the timeline / sound design
    PROFILE = "profile"  # a mix profile's default
    AUTOMATIC = "automatic"  # a technical adjustment the engine derived
    HUMAN = "human"  # an override a person recorded


class JobState(StrEnum):
    QUEUED = "queued"
    RESOLVING = "resolving"
    LEVELLING = "levelling"
    RENDERING_STEMS = "rendering_stems"
    MIXING = "mixing"
    MEASURING = "measuring"
    CORRECTING = "correcting"
    VALIDATING = "validating"
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"
    CANCELLED = "cancelled"


class DependencyState(StrEnum):
    RESOLVED = "resolved"
    MISSING = "missing"


class Interpolation(StrEnum):
    LINEAR = "linear"
    SMOOTH = "smooth"  # raised cosine


class JoinKind(StrEnum):
    """What a join between two abutting dialogue clips actually is in the rendered mix."""

    CROSSFADE = "crossfade"  # both clips extended into removed source and overlapped
    FADES = "fades"  # no overlap: each side fades on its own
    HARD_CUT = "hard_cut"  # no overlap and no fade on at least one side
    CONTINUOUS = "continuous"  # the source runs on unbroken: nothing to hide


class RoomTone(StrEnum):
    """Whether room tone was laid under a join, and why (not)."""

    ADDED = "added"
    NOT_NEEDED = "not_needed"  # the noise floors on both sides are close
    UNKNOWN = "unknown"  # no noise-floor facts for a side
    DISABLED = "disabled"  # the profile turns it off
    NO_QUIET_REGION = "no_quiet_region"  # no confirmed-silent region long enough
