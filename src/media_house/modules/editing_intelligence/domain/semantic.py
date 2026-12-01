"""Word-referenced editorial proposals and conservative, deterministic validation.

Model confidence is evidence, not permission to cut. Source timing, speaker continuity,
retained replacements and conflicting proposals are checked independently of the advisor.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from itertools import pairwise

from media_house.modules.editing_intelligence.domain.facts import WordFact


class SpeechClassification(StrEnum):
    VALID_SPEECH = "VALID_SPEECH"
    UNNECESSARY_SILENCE = "UNNECESSARY_SILENCE"
    NATURAL_PAUSE = "NATURAL_PAUSE"
    THINKING_PAUSE = "THINKING_PAUSE"
    FILLER_WORD = "FILLER_WORD"
    VERBAL_STUMBLE = "VERBAL_STUMBLE"
    UNINTENTIONAL_REPETITION = "UNINTENTIONAL_REPETITION"
    ABANDONED_SENTENCE = "ABANDONED_SENTENCE"
    INCORRECT_STATEMENT = "INCORRECT_STATEMENT"
    SELF_CORRECTION = "SELF_CORRECTION"
    FAILED_TAKE = "FAILED_TAKE"
    RETAKE = "RETAKE"
    RESTART = "RESTART"
    UNINTENDED_SPEECH = "UNINTENDED_SPEECH"
    BACKGROUND_NOISE = "BACKGROUND_NOISE"
    INTENTIONAL_PAUSE = "INTENTIONAL_PAUSE"


KEEP_CLASSIFICATIONS = frozenset(
    {
        SpeechClassification.VALID_SPEECH,
        SpeechClassification.NATURAL_PAUSE,
        SpeechClassification.THINKING_PAUSE,
        SpeechClassification.INTENTIONAL_PAUSE,
        SpeechClassification.SELF_CORRECTION,
        SpeechClassification.RETAKE,
    }
)
REMOVE_CLASSIFICATIONS = frozenset(
    {
        SpeechClassification.FILLER_WORD,
        SpeechClassification.VERBAL_STUMBLE,
        SpeechClassification.UNINTENTIONAL_REPETITION,
        SpeechClassification.ABANDONED_SENTENCE,
        SpeechClassification.INCORRECT_STATEMENT,
        SpeechClassification.FAILED_TAKE,
        SpeechClassification.RESTART,
        SpeechClassification.UNINTENDED_SPEECH,
    }
)
_LOCAL_REPAIR = frozenset(
    {
        SpeechClassification.FILLER_WORD,
        SpeechClassification.VERBAL_STUMBLE,
        SpeechClassification.UNINTENTIONAL_REPETITION,
    }
)


@dataclass(frozen=True, slots=True, kw_only=True)
class SpeechEdit:
    first_word_id: str
    last_word_id: str
    classification: SpeechClassification
    confidence: float
    reason: str
    replacement_word_ids: tuple[str, ...] = ()
    explicit_rejection: bool = False


@dataclass(frozen=True, slots=True, kw_only=True)
class SpeechQuery:
    asset_id: str
    words: tuple[WordFact, ...]
    central_word_ids: frozenset[str]


@dataclass(frozen=True, slots=True, kw_only=True)
class ValidatedSpeechEdit:
    proposal: SpeechEdit
    first: int
    last: int
    executable: bool
    validation: str


def speech_windows(
    asset_id: str, words: Sequence[WordFact], *, core: int = 160, context: int = 80
) -> tuple[SpeechQuery, ...]:
    """Bounded, overlapping context; each starting word belongs to exactly one core.

    Every multi-word passage can contain a repair without an acoustic pause. Selection must
    not depend on language-specific rejection phrases. Existing router caching avoids repeat
    requests; lookahead is supplied before any proposal reaches timeline assembly.
    """
    if core < 1 or context < 0:
        raise ValueError("core must be positive and context nonnegative")
    if len(words) < 2:
        return ()
    return tuple(
        SpeechQuery(
            asset_id=asset_id,
            words=tuple(words[max(0, start - context) : start + core + context]),
            central_word_ids=frozenset(str(w.index) for w in words[start : start + core]),
        )
        for start in range(0, len(words), core)
    )


def reliable_words(words: Sequence[WordFact], minimum: float = 0.7) -> bool:
    return bool(words) and all(
        w.timing == "aligned"
        and math.isfinite(w.start)
        and math.isfinite(w.end)
        and 0 <= w.start < w.end
        and w.confidence is not None
        and math.isfinite(w.confidence)
        and minimum <= w.confidence <= 1
        for w in words
    )


def validate_speech_edits(
    words: Sequence[WordFact], proposals: Sequence[SpeechEdit], minimum: float
) -> tuple[ValidatedSpeechEdit, ...]:
    """Unknown references are ignored; unsafe known spans remain reviewable suggestions.

    Conflicts across overlapping context windows fail closed, including a later proposal
    removing a replacement an earlier proposal promises to keep.
    """
    positions = {str(w.index): i for i, w in enumerate(words)}
    if len(positions) != len(words):
        return ()
    located: list[tuple[SpeechEdit, int, int]] = []
    seen: set[SpeechEdit] = set()
    for proposal in proposals:
        first = positions.get(proposal.first_word_id)
        last = positions.get(proposal.last_word_id)
        if first is None or last is None or first > last or proposal in seen:
            continue
        seen.add(proposal)
        located.append((proposal, first, last))
    result: list[ValidatedSpeechEdit] = []
    for proposal, first, last in located:
        reason = "PASSED"
        span = words[first : last + 1]
        replacement = [positions.get(w) for w in proposal.replacement_word_ids]
        referenced = [words[p] for p in replacement if p is not None]
        category = proposal.classification
        if (
            isinstance(proposal.confidence, bool)
            or not math.isfinite(proposal.confidence)
            or not minimum <= proposal.confidence <= 1
            or not proposal.reason.strip()
        ):
            reason = "insufficient semantic confidence or explanation"
        elif category not in KEEP_CLASSIFICATIONS | REMOVE_CLASSIFICATIONS:
            reason = "classification requires acoustic evidence"
        elif category in KEEP_CLASSIFICATIONS and any(
            not math.isfinite(w.start) or not math.isfinite(w.end) or not 0 <= w.start < w.end
            for w in span
        ):
            reason = "invalid protected word timing"
        elif category in REMOVE_CLASSIFICATIONS:
            evidence = (*span, *referenced)
            if any(p is None or p <= last for p in replacement):
                reason = "replacement must name subsequent retained words"
            elif category is not SpeechClassification.FILLER_WORD and not replacement:
                reason = "removal needs a retained replacement"
            elif category not in _LOCAL_REPAIR and not proposal.explicit_rejection:
                reason = "no explicit rejection of the earlier take"
            elif not reliable_words(evidence):
                reason = "missing, estimated or low-confidence word timing"
            elif any(a.end > b.start for a, b in pairwise(span)):
                reason = "overlapping word timestamps"
            elif len({w.speaker for w in evidence if w.speaker is not None}) > 1:
                reason = "speaker changes across the proposed repair"
        result.append(
            ValidatedSpeechEdit(
                proposal=proposal,
                first=first,
                last=last,
                executable=reason == "PASSED",
                validation=reason,
            )
        )
    eligible = [checked for checked in result if checked.executable]
    resolved: list[ValidatedSpeechEdit] = []
    for checked in result:
        if not checked.executable or checked.proposal.classification not in REMOVE_CLASSIFICATIONS:
            resolved.append(checked)
            continue
        retained_positions = [positions[w] for w in checked.proposal.replacement_word_ids]
        reason = "PASSED"
        if any(
            other is not checked
            and (
                (other.first <= checked.last and checked.first <= other.last)
                or any(other.first <= p <= other.last for p in retained_positions)
            )
            for other in eligible
            if other.proposal.classification in REMOVE_CLASSIFICATIONS
        ):
            reason = "conflicting cuts or replacement removed by another proposal"
        elif any(
            other.first <= checked.last and checked.first <= other.last
            for other in eligible
            if other.proposal.classification in KEEP_CLASSIFICATIONS
        ):
            reason = "the interval is explicitly protected"
        resolved.append(replace(checked, executable=reason == "PASSED", validation=reason))
    return tuple(resolved)
