"""Optional AI Sound & Music Direction advisor port (composition-root slot pattern).

Keeps ``music_and_sound_design`` 100% free of HTTP/LLM/OpenRouter imports while allowing
``bootstrap/ai_bridges.py`` to plug in a batched structured OpenRouter advisor for:
- Contextual creative SFX placement (comedy, money, cinematic accents, justified risers),
- Narrative-aware YungBrooke music mood/usage selection and intentional music breaks.

Every proposal is validated strictly against the real ``SoundIndex`` before use: the advisor
can never invent asset paths or nonexistent files, and planning degrades cleanly to pure
deterministic rules when no advisor is attached or when it is unavailable.
"""

from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

from media_house.shared.concurrency import CancellationToken


@dataclass(frozen=True, slots=True, kw_only=True)
class CatalogMusicSummary:
    """Compact factual summary of one real YungBrooke track from the library."""

    asset_id: str
    track_id: str
    title: str
    duration_seconds: float
    bpm: float | None
    moods: tuple[str, ...]
    usages: tuple[str, ...]
    energy_level: str
    vocals_present: bool
    description: str


@dataclass(frozen=True, slots=True, kw_only=True)
class CatalogSfxSummary:
    """Compact factual summary of one real SFX asset from the library."""

    asset_id: str
    title: str
    categories: tuple[str, ...]
    duration_seconds: float
    mix_profile: str
    intended_usage: str


@dataclass(frozen=True, slots=True, kw_only=True)
class NarrativePhrase:
    """One spoken sentence/phrase on the timeline."""

    start_seconds: float
    end_seconds: float
    text: str


@dataclass(frozen=True, slots=True, kw_only=True)
class VisualMoment:
    """One visual event on the timeline for context-aware creative SFX reasoning."""

    event_id: str
    source: str
    kind: str
    at_seconds: float
    strength: float
    context_text: str = ""


@dataclass(frozen=True, slots=True, kw_only=True)
class SoundDirectionRequest:
    """Batched timeline context sent once per video to the creative audio director."""

    profile_name: str
    story_format: str
    short_form: bool
    duration_seconds: float
    transcript: tuple[NarrativePhrase, ...]
    visual_moments: tuple[VisualMoment, ...]
    music_catalog: tuple[CatalogMusicSummary, ...]
    sfx_catalog: tuple[CatalogSfxSummary, ...]
    allow_comedy: bool = True
    allow_cinematic: bool = True
    allow_risers: bool = True
    allow_music_breaks: bool = True
    source_asset_id: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class CreativeSfxProposal:
    """One contextual creative SFX decision validated against real catalog asset IDs."""

    timestamp_seconds: float
    sfx_kind: str
    asset_id: str = ""
    mix_profile: str = "MEDIUM_ACCENT"
    confidence: float = 0.8
    reason: str = ""
    start_offset_ms: int = 0


@dataclass(frozen=True, slots=True, kw_only=True)
class MusicBreakProposal:
    """An intentional short music silence for a comedic punchline, dramatic pause, or reveal."""

    start_seconds: float
    end_seconds: float
    reason: str


@dataclass(frozen=True, slots=True, kw_only=True)
class MusicDirectionProposal:
    """High-level music direction over the YungBrooke library."""

    preferred_track_ids: tuple[str, ...] = ()
    preferred_moods: tuple[str, ...] = ()
    preferred_usages: tuple[str, ...] = ()
    breaks: tuple[MusicBreakProposal, ...] = ()
    reason: str = ""


@dataclass(frozen=True, slots=True, kw_only=True)
class SoundDirectionAdvice:
    """Validated batched output from the creative sound & music director."""

    creative_sfx: tuple[CreativeSfxProposal, ...] = ()
    music_direction: MusicDirectionProposal | None = None
    provider_identity: str = ""


@runtime_checkable
class SoundDesignAdvisor(Protocol):
    """Port implemented by ``bootstrap/ai_bridges.py`` using OpenRouter / TaskTextGenerator."""

    def identity(self) -> str: ...

    def advise(
        self, request: SoundDirectionRequest, cancellation: CancellationToken
    ) -> SoundDirectionAdvice | None: ...


@dataclass(slots=True)
class SoundDesignAdvisorSlot:
    """Mutable holder wired at startup so ``music_and_sound_design`` never imports AI modules."""

    advisor: SoundDesignAdvisor | None = field(default=None)
