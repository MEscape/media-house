"""``SpokenTruth``: what was really said, word by word, and how it differs from the script.

The recognised speech is the truth. The script is a hypothesis: it is used to repair recogniser
errors (only where the audio evidence allows it) and to find scene boundaries, never to overwrite
what was heard. Every later anchor (graphic, B-roll, sound) references a word id from here.
"""

from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum


class DivergenceKind(StrEnum):
    #: Same words (case, punctuation and number formatting aside): not stored as a divergence.
    IDENTICAL = "identical"
    #: Filler, contraction, inflection: the same meaning.
    MINOR = "minor"
    #: A different word, number or name was said.
    SUBSTITUTION = "substitution"
    #: Close enough in sound or spelling that the recogniser may simply have misheard.
    ASR_UNCERTAIN = "asr_uncertain"
    OMISSION = "omission"
    INSERTION = "insertion"
    REORDER = "reorder"
    #: A phrase said again (false start or second take inside the recording).
    RETAKE = "retake"
    #: A sentence the script marks optional (slot, OPTIONAL block) that was not said.
    OPTIONAL_DROPPED = "optional_dropped"


class PauseKind(StrEnum):
    BREATH = "breath"
    PAUSE = "pause"
    SCENE_GAP = "scene_gap"


class MentionSource(StrEnum):
    SPEECH = "speech"
    SCRIPT = "script"


class NumberStatus(StrEnum):
    VERIFIED = "verified"
    UNVERIFIED = "unverified"
    CONFLICT = "conflict"


@dataclass(frozen=True, slots=True)
class SpokenWord:
    id: str
    text: str
    start: float
    end: float
    #: Recogniser confidence 0..1; ``None`` when the engine gave none.
    confidence: float | None = None


@dataclass(frozen=True, slots=True)
class Direction:
    """A stage direction of the script (``[Blick aufs Konto]``) and where it sits."""

    scene_id: str
    text: str
    #: Number of spoken script tokens before it in the whole script.
    at_token: int


@dataclass(frozen=True, slots=True)
class DirectionAnchor:
    """A direction placed on the real speech: right after ``after_word_id``."""

    scene_id: str
    text: str
    after_word_id: str | None
    time: float


@dataclass(frozen=True, slots=True)
class ScriptToken:
    text: str
    scene_id: str
    #: Position in the script's spoken tokens (0-based).
    index: int
    optional: bool = False


@dataclass(frozen=True, slots=True)
class ScriptScene:
    scene_id: str
    title: str
    #: Spoken text with directions, slots and markers removed.
    spoken: str
    optional: bool
    #: Slot names the scene's sentences wait for (``KALIBER_MM``).
    slots: tuple[str, ...] = ()
    #: Approximate window the script states (seconds), a prior only.
    prior_start: float | None = None
    prior_end: float | None = None


@dataclass(frozen=True, slots=True)
class Divergence:
    id: str
    kind: DivergenceKind
    scene_id: str | None
    script_text: str
    spoken_text: str
    word_ids: tuple[str, ...]
    #: Where it happened in the recording (seconds); for an omission the neighbouring words.
    start: float
    end: float
    #: The divergence changes a number: a planned graphic that shows the script's value is wrong.
    number_related: bool = False
    note: str = ""


@dataclass(frozen=True, slots=True)
class NumberMention:
    id: str
    source: MentionSource
    text: str
    value: Decimal
    unit: str
    scene_id: str | None
    #: Spoken mentions only: the words that carry it.
    word_ids: tuple[str, ...] = ()
    start: float | None = None
    end: float | None = None
    status: NumberStatus = NumberStatus.UNVERIFIED
    #: The fact the value was matched to (``"Preis Pure Impact"``), when verified.
    fact: str = ""


@dataclass(frozen=True, slots=True)
class NumberConflict:
    id: str
    spoken: NumberMention | None
    script: NumberMention | None
    reason: str
    scene_id: str | None
    #: What the owner may do: keep the graphic correct and flag the spoken error, ask for a pickup
    #: or cut the sentence. Never decided silently.
    options: tuple[str, ...] = (
        "keep the graphic correct and flag the spoken error",
        "ask for a pickup of the sentence",
        "cut the sentence",
    )


@dataclass(frozen=True, slots=True)
class Pause:
    start: float
    end: float
    kind: PauseKind
    after_word_id: str


@dataclass(frozen=True, slots=True)
class SceneSpan:
    """A script scene found in the speech: boundaries come from the real words, not the script."""

    scene_id: str
    title: str
    start: float
    end: float
    first_word_id: str
    last_word_id: str
    #: Share of the scene's script words that were found in the speech (0..1).
    coverage: float
    optional: bool = False
    #: The scene's window the script stated, for comparison.
    prior_start: float | None = None
    prior_end: float | None = None


@dataclass(frozen=True, slots=True)
class Fact:
    """A number from the fact table (the number ledger's seed)."""

    label: str
    value: Decimal
    unit: str = ""
    #: The row (``Pure Impact``) and column (``Preis``) of a two-dimensional table.
    entity: str = ""
    attribute: str = ""


@dataclass(frozen=True, slots=True)
class SpokenTruth:
    source_id: str
    words: tuple[SpokenWord, ...]
    scenes: tuple[SceneSpan, ...] = ()
    divergences: tuple[Divergence, ...] = ()
    numbers: tuple[NumberMention, ...] = ()
    conflicts: tuple[NumberConflict, ...] = ()
    pauses: tuple[Pause, ...] = ()
    #: Cut points: the middle of every pause of at least ``cut_pause`` seconds.
    cut_points: tuple[float, ...] = ()
    #: Words per second over the voiced stretches.
    speech_rate: float = 0.0
    script_present: bool = False
    #: Script directions placed on the speech (reaction and gag cues).
    directions: tuple[DirectionAnchor, ...] = ()
    version: int = 1
    notes: tuple[str, ...] = field(default=())

    def word(self, word_id: str) -> SpokenWord | None:
        return next((w for w in self.words if w.id == word_id), None)
