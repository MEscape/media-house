"""Versions and vocabulary of the audio mix engine.

A vocabulary addition bumps ``VOCABULARY_VERSION`` and is additive; a change of shape bumps
``SCHEMA_VERSION`` (older stored documents are then refused, never reinterpreted).
"""

from enum import StrEnum

#: 2: music and effects are levelled against the dialogue; the voice make-up is calibrated.
#: 3: dialogue joins: a short overlapping crossfade only where removed source is there to overlap,
#:    else per-side fades; optional room tone; one half-up rounding rule for every endpoint.
ENGINE_VERSION = 3
SCHEMA_VERSION = 1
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


class BusRole(StrEnum):
    DIALOGUE = "dialogue"
    PRODUCTION = "production"
    MUSIC = "music"
    SFX = "sfx"
    AMBIENCE = "ambience"
    MASTER = "master"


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
