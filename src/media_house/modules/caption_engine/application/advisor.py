"""Optional AI advisory ports for Caption Engine (styling tips & batched semantic emoji AI)."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(frozen=True, slots=True, kw_only=True)
class EmojiContextBatchItem:
    """One caption group with its surrounding sentences sent to the batched AI classifier."""

    group_id: str
    caption_text: str
    words: tuple[str, ...]
    previous_sentence: str = ""
    current_sentence: str = ""
    next_sentence: str = ""
    beat_function: str = ""
    caveat: bool = False


@dataclass(frozen=True, slots=True, kw_only=True)
class AiEmojiCandidateDto:
    emoji: str
    category: str
    relevance: float
    reason: str
    word_index: int = 0
    animation_style: str = ""
    timing_strategy: str = "keyword"


@dataclass(frozen=True, slots=True, kw_only=True)
class AiEmojiGroupDto:
    group_id: str
    candidates: tuple[AiEmojiCandidateDto, ...] = ()
    confidence: float = 0.0
    tone: str = ""
    figurative: bool = False


@runtime_checkable
class CaptionStylingAdvisor(Protocol):
    """Supplies optional phrasing/emphasis advice on top of deterministic caption planning."""

    def advise_styling(self, texts: tuple[str, ...]) -> tuple[str, ...]: ...


@runtime_checkable
class EmojiIntelligenceAdvisor(Protocol):
    """Batched semantic emoji classification via the budgeted AI router (e.g. OpenRouter)."""

    def identity(self) -> str: ...

    def classify_batch(
        self,
        items: Sequence[EmojiContextBatchItem],
        *,
        categories: tuple[str, ...],
        style_preset: str,
        language: str,
    ) -> tuple[AiEmojiGroupDto, ...]: ...


@dataclass(slots=True)
class CaptionAdvisorSlot:
    """Mutable composition-root slot allowing bootstrap to attach caption & emoji AI advisors."""

    advisor: CaptionStylingAdvisor | None = None
    emoji_advisor: EmojiIntelligenceAdvisor | None = None
