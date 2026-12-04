"""The Opportunity Engine's vocabulary.

One shared timeline anchored on spoken words; every candidate visual, every decision and every
rejection refers to word ids. The engine over-generates (all realisations of all catalog types),
then curates under hard rules and soft budgets and says why each candidate was dropped.
"""

from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum

# --- inputs (mapped by the application layer from other modules' contracts) ---------------------


@dataclass(frozen=True, slots=True)
class SpeechWord:
    id: str
    text: str
    start: float
    end: float
    #: Acoustic emphasis 0..1 when audio analysis gave one.
    emphasis: float = 0.0


@dataclass(frozen=True, slots=True)
class SpeechScene:
    scene_id: str
    title: str
    start: float
    end: float
    optional: bool = False


@dataclass(frozen=True, slots=True)
class SpeechNumber:
    id: str
    text: str
    value: Decimal
    unit: str
    word_ids: tuple[str, ...]
    start: float
    end: float
    #: ``verified`` (matches a fact), ``unverified`` or ``conflict`` (speech and script differ).
    status: str = "unverified"
    fact: str = ""
    scene_id: str | None = None


@dataclass(frozen=True, slots=True)
class SpeechDirection:
    scene_id: str
    text: str
    after_word_id: str | None
    time: float


@dataclass(frozen=True, slots=True)
class FactIn:
    label: str
    value: Decimal
    unit: str = ""
    entity: str = ""
    attribute: str = ""


@dataclass(frozen=True, slots=True)
class Reaction:
    emotion: str
    #: ``left``, ``right``, ``up``, ``down``, ``camera`` or ``""`` when unknown.
    direction: str = ""
    asset_id: str = ""


@dataclass(frozen=True, slots=True)
class AssetInventory:
    """What exists. Counts and flags only; the semantic index is a later layer."""

    talking_head: bool = True
    speaker_matte: bool = False
    screen_recording: bool = False
    reactions: tuple[Reaction, ...] = ()
    packshots: tuple[str, ...] = ()
    fireworks_background: bool = False
    logos: tuple[str, ...] = ()
    archive: bool = False
    flyer: bool = False
    alarm_gag: bool = False
    music: bool = True
    sfx: bool = True


@dataclass(frozen=True, slots=True)
class Speech:
    words: tuple[SpeechWord, ...]
    scenes: tuple[SpeechScene, ...] = ()
    numbers: tuple[SpeechNumber, ...] = ()
    directions: tuple[SpeechDirection, ...] = ()
    fps: float = 25.0


# --- catalog -----------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class CatalogEntry:
    id: str
    group: str
    name: str
    triggers: tuple[str, ...]
    capabilities: tuple[str, ...]
    tier: str
    style_risk: str
    compliance_flags: tuple[str, ...]
    implemented: str | None
    origin: str


@dataclass(frozen=True, slots=True)
class Fit:
    verdict: str
    scenes: tuple[str, ...]
    reason: str


@dataclass(frozen=True, slots=True)
class Catalog:
    entries: tuple[CatalogEntry, ...]
    fit: dict[str, Fit]
    signals: frozenset[str]

    def entry(self, entry_id: str) -> CatalogEntry | None:
        return next((e for e in self.entries if e.id == entry_id), None)


@dataclass(frozen=True, slots=True)
class Profile:
    """Soft budgets and policies (identity v3 format profile ``ranking_sponsored_dense``)."""

    name: str = "ranking_sponsored_dense"
    #: Capabilities the build can rely on today.
    capabilities: frozenset[str] = frozenset()
    #: Targeted candidates per chosen item (over-generation factor, reported only).
    max_event_graphics_at_once: int = 1
    max_accents_at_once: int = 2
    max_persistent: int = 3
    #: A visual change at least every this many seconds (idle pass fills longer stretches).
    max_idle_s: float = 2.5
    #: Seconds a chosen visual of each layer holds by default.
    hold_s: dict[str, float] = field(default_factory=dict)
    lead_frames: int = 3
    closed_card_list: frozenset[str] = frozenset()
    card_like: frozenset[str] = frozenset()
    #: Catalog entries a profile flag has to allow (transitions, glitch, wipes ...).
    gated: frozenset[str] = frozenset()
    allowed_gates: frozenset[str] = frozenset()
    #: Minimum seconds between two chosen items with the same component.
    repeat_gap_s: float = 8.0
    #: Items whose adjusted value is below this are not placed (density control); the idle
    #: pass is exempt.
    min_value: float = 0.0
    #: A model-proposed scene keeps this far (s) from a composed one, a full-screen one this far
    #: from the previous full-screen scene; ``dense_beats``: the model is asked for a part for
    #: nearly every sentence (a Short) instead of the odd one.
    scene_clear_s: float = 2.5
    scene_full_apart_s: float = 12.0
    dense_beats: bool = False
    #: How long a supplied picture (a brochure page) stays full-screen / beside the speaker (s).
    still_full_s: float = 5.5
    still_side_s: float = 4.0
    #: Two cues may overlap this much (s) before the later one is left out.
    scene_overlap_ok_s: float = 0.0
    #: Composed parts hold this share of their usual length (a Short plays them shorter).
    hold_scale: float = 1.0
    #: Scene parts this profile never draws (a Short: small cards that sit on the speaker's face).
    scene_blocked: frozenset[str] = frozenset()
    #: When not empty, the ONLY scene parts this profile draws (a Short: the channel's own set;
    #: a model that proposes a checklist or a chat bubble for every sentence is never trusted).
    scene_allowed: frozenset[str] = frozenset()


# --- signals and opportunities -----------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Signal:
    id: str
    word_ids: tuple[str, ...]
    start: float
    end: float
    strength: float
    evidence: str
    scene_id: str | None = None
    #: Small bag of facts a realisation needs (``number_ids``, ``entity`` ...).
    params: tuple[tuple[str, str], ...] = ()

    def param(self, key: str, default: str = "") -> str:
        return next((v for k, v in self.params if k == key), default)


class Feasibility(StrEnum):
    #: A skin/component exists and every input is there.
    READY = "ready"
    #: The component does not exist yet but only needs building on the existing primitives.
    BUILD = "build_component"
    #: Footage or an asset is missing (becomes an asset-gap request).
    NEEDS_ASSET = "needs_asset"
    #: A capability the pipeline does not have yet (mask, tracking, depth, 3D, event timeline).
    BLOCKED = "blocked_capability"


class Layer(StrEnum):
    PERSISTENT = "persistent"
    EVENT = "event_graphic"
    ACCENT = "accent"
    FOOTAGE = "footage"
    EDIT = "edit_move"
    SOUND = "sound"


@dataclass(frozen=True, slots=True)
class Realisation:
    kind: str  # graphic | broll | combined | edit_move | sound
    component: str
    layer: Layer
    feasibility: Feasibility
    tier: str = ""
    needs: tuple[str, ...] = ()
    params: tuple[tuple[str, str], ...] = ()
    #: Another catalog id the realisation is combined with (``combined`` only).
    with_component: str = ""
    note: str = ""


@dataclass(frozen=True, slots=True)
class Anchor:
    word_id: str
    time: float
    lead_frames: int
    hold_s: float


@dataclass(frozen=True, slots=True)
class Value:
    clarity: float
    memorability: float
    rhythm: float
    #: Structural passes (block grammar, scoreboards, hand-offs, callbacks) outrank sweep matches.
    priority: float = 0.0

    @property
    def total(self) -> float:
        base = 0.5 * self.clarity + 0.3 * self.memorability + 0.2 * self.rhythm
        return round(base + self.priority, 4)


@dataclass(frozen=True, slots=True)
class Opportunity:
    id: str
    scene_id: str | None
    units: tuple[str, ...]
    function: str
    realisations: tuple[Realisation, ...]
    anchor: Anchor
    value: Value
    constraints: tuple[str, ...] = ()
    conflicts_with: tuple[str, ...] = ()
    state_ref: str = ""
    signals: tuple[str, ...] = ()
    catalog_id: str = ""
    stage: str = "sweep"
    #: Numbers (``SpeechNumber.id``) the realisation prints.
    number_ids: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Chosen:
    opportunity_id: str
    realisation: Realisation
    start: float
    end: float
    anchor_word_id: str
    scene_id: str | None
    rationale: str
    value: float


class RejectReason(StrEnum):
    BUDGET = "budget"
    CONFLICT = "conflict"
    LOWER_VALUE = "lower_value"
    COMPLIANCE = "compliance"
    INFEASIBLE = "infeasible"
    NUMBER = "number_unverified"
    FIT = "brief_fit"
    STYLE = "style"
    REPEAT = "repeat"


@dataclass(frozen=True, slots=True)
class Rejected:
    opportunity_id: str
    component: str
    reason: RejectReason
    detail: str
    scene_id: str | None = None
    value: float = 0.0


@dataclass(frozen=True, slots=True)
class Gap:
    """What the pipeline cannot do today and what the owner should shoot or build."""

    kind: str  # pickup | build | capability
    description: str
    scene_id: str | None
    opportunity_id: str
    spec: str = ""


@dataclass(frozen=True, slots=True)
class LedgerEntry:
    id: str
    label: str
    value: Decimal
    unit: str
    source: str  # speech | fact | derived
    status: str  # verified | unverified | conflict
    formula: str = ""
    display: str = ""
    word_ids: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class CoverageStats:
    voiced_seconds: float
    covered_seconds: float
    longest_idle_s: float
    idle_stretches: tuple[tuple[float, float], ...]
    changes_per_10s: float


@dataclass(frozen=True, slots=True)
class OpportunityPlan:
    signals: tuple[Signal, ...]
    opportunities: tuple[Opportunity, ...]
    chosen: tuple[Chosen, ...]
    rejected: tuple[Rejected, ...]
    gaps: tuple[Gap, ...]
    ledger: tuple[LedgerEntry, ...]
    coverage: CoverageStats
    profile: str
    notes: tuple[str, ...] = ()
