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
    NON_SPEECH = "NON_SPEECH"
    OBJECT_HANDLING = "OBJECT_HANDLING"
    PACKAGING_NOISE = "PACKAGING_NOISE"
    INTENTIONAL_PRODUCT_SOUND = "INTENTIONAL_PRODUCT_SOUND"
    MEANINGFUL_DEMONSTRATION = "MEANINGFUL_DEMONSTRATION"
    UNNECESSARY_ACTIVITY = "UNNECESSARY_ACTIVITY"


KEEP_CLASSIFICATIONS = frozenset(
    {
        SpeechClassification.VALID_SPEECH,
        SpeechClassification.NATURAL_PAUSE,
        SpeechClassification.THINKING_PAUSE,
        SpeechClassification.INTENTIONAL_PAUSE,
        SpeechClassification.INTENTIONAL_PRODUCT_SOUND,
        SpeechClassification.MEANINGFUL_DEMONSTRATION,
        SpeechClassification.SELF_CORRECTION,
        SpeechClassification.RETAKE,
    }
)
#: Gap-level classifications that require acoustic evidence (never authorized from text alone).
GAP_CUT_CLASSIFICATIONS = frozenset(
    {
        SpeechClassification.UNNECESSARY_SILENCE,
        SpeechClassification.NON_SPEECH,
        SpeechClassification.OBJECT_HANDLING,
        SpeechClassification.PACKAGING_NOISE,
        SpeechClassification.UNNECESSARY_ACTIVITY,
    }
)
GAP_KEEP_CLASSIFICATIONS = frozenset(
    {
        SpeechClassification.NATURAL_PAUSE,
        SpeechClassification.THINKING_PAUSE,
        SpeechClassification.INTENTIONAL_PAUSE,
        SpeechClassification.INTENTIONAL_PRODUCT_SOUND,
        SpeechClassification.MEANINGFUL_DEMONSTRATION,
    }
)
ACOUSTIC_ONLY_CLASSIFICATIONS = GAP_CUT_CLASSIFICATIONS | frozenset(
    {SpeechClassification.BACKGROUND_NOISE}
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
#: Classifications that may remove an unmarked retake/restart when the replacement clearly
#: restarts the same opening phrase after a flub or break.
_RESTART_CLASSIFICATIONS = frozenset(
    {
        SpeechClassification.FAILED_TAKE,
        SpeechClassification.RESTART,
        SpeechClassification.ABANDONED_SENTENCE,
    }
)
#: Recognition confidence asked of a word, by the part it plays in a removal.
#:
#: A recogniser is least sure of exactly the words a speaker gets wrong: a garbled product name,
#: a slip, a half-said number. Requiring the usual 0.7 of every word in the removed take (the
#: first release of this check) made the commonest repairs "needs review" and left the wrong
#: take in the video. The removed words only need real, finite, aligned times and enough
#: confidence not to be recogniser noise; the words that stay carry the evidence that a corrected
#: version exists; the words beside the cut (``removal_boundary_problem``) keep the full 0.7
#: because the cut lands against their edges.
REMOVED_WORD_CONFIDENCE = 0.3
REPLACEMENT_WORD_CONFIDENCE = 0.5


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
class GapContext:
    """Surrounding speech and measured acoustics of one inter-word gap for contextual judgment."""

    asset_id: str
    gap_id: str
    left_word_index: int
    right_word_index: int
    start: float
    end: float
    duration: float
    silence_ratio: float | None
    voiced_share: float | None
    handling_seconds: float
    packaging_seconds: float
    peak_relative_db: float | None
    has_impulse: bool
    has_breath: bool
    looking_away: float
    before_text: str
    after_text: str
    profile_name: str
    profile_description: str

    @property
    def has_non_speech_activity(self) -> bool:
        return self.packaging_seconds > 0.0 or self.handling_seconds > 0.0 or self.has_impulse


@dataclass(frozen=True, slots=True, kw_only=True)
class GapVerdict:
    """Contextual AI classification of a single inter-word gap (evidence, never overrides voice)."""

    gap_id: str
    left_word_index: int
    right_word_index: int
    classification: SpeechClassification
    confidence: float
    keep: bool
    reason: str
    probabilities: tuple[tuple[str, float], ...] = ()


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


def _norm_token(word: WordFact) -> str:
    return "".join(ch for ch in (word.text or word.raw).casefold() if ch.isalnum())


def is_structural_restart(span: Sequence[WordFact], replacement: Sequence[WordFact]) -> bool:
    """True when ``replacement`` clearly restarts the opening phrase of a flubbed/broken ``span``.

    Language-agnostic structural evidence for unmarked retakes (speaker stumbles, pauses, and
    re-delivers the sentence without saying a verbal rejection marker like 'cut' or 'nochmal').
    """
    if len(span) < 3 or len(replacement) < 2:
        return False
    left = [_norm_token(w) for w in span[:6]]
    right = [_norm_token(w) for w in replacement[:6]]
    left = [t for t in left if t]
    right = [t for t in right if t]
    if len(left) < 2 or len(right) < 2:
        return False
    best_run = 0
    for i in range(min(2, len(left))):
        for j in range(min(3, len(right))):
            k = 0
            while i + k < len(left) and j + k < len(right) and left[i + k] == right[j + k]:
                k += 1
            if k > best_run:
                best_run = k
    if best_run < 2:
        return False
    return (
        best_run >= 3
        or (span[-1].raw or "").rstrip().endswith("...")
        or (replacement[0].start - span[-1].end) >= 0.4
        or any(w.confidence is not None and w.confidence < 0.65 for w in span)
    )


#: Verbs that end both halves of "verkauft werden und gezündet werden": said twice, written once.
_ELLIDED = frozenset(
    "werden wird wurde wurden sind ist war waren haben hat hatte kann können muss müssen darf "  # noqa: SIM905
    "dürfen soll sollen".split()
)
#: How many words may lie between the two (the first verb, "und", the second half).
_ELLIPSIS_SPAN = 5


def coordinated_ellipsis(words: Sequence[WordFact]) -> tuple[SpeechEdit, ...]:
    """ "... verkauft werden und gezündet werden" -> "... verkauft und gezündet werden": the first of
    two equal auxiliary verbs around an "und"/"oder" in one sentence is dead weight (German allows
    one verb for both halves). Language-specific, deterministic, and only a local repair."""
    out: list[SpeechEdit] = []
    token = [_norm_token(w) for w in words]
    for i, tok in enumerate(token):
        if tok not in _ELLIDED:
            continue
        for j in range(i + 3, min(len(words), i + _ELLIPSIS_SPAN + 2)):
            if any(
                (w.raw or w.text or "").rstrip().endswith((".", "?", "!")) for w in words[i + 1 : j]
            ):
                break
            if token[j] == tok and any(token[k] in {"und", "oder"} for k in range(i + 1, j)):
                out.append(
                    SpeechEdit(
                        first_word_id=str(words[i].index),
                        last_word_id=str(words[i].index),
                        classification=SpeechClassification.UNINTENTIONAL_REPETITION,
                        confidence=0.9,
                        reason=f"'{tok}' is said again after 'und': one verb serves both halves",
                        replacement_word_ids=(str(words[j].index),),
                    )
                )
                break
    return tuple(out)


def span_cuts(
    words: Sequence[WordFact], spans: Sequence[tuple[float, float, str]]
) -> tuple[SpeechEdit, ...]:
    """The words said inside ``spans`` ((start, end, reason), seconds of the recording) as removals
    the owner asked for: a run of neighbouring words is one removal. Whole sentences are not
    meant (those are cut by ``ExcludedSpeech``); this takes the price off a name, the lead-in off a
    list entry. The editor still places each cut in the measured gap beside the words."""
    out: list[SpeechEdit] = []
    for start, end, reason in spans:
        run: list[WordFact] = []
        for w in [*words, None]:
            inside = w is not None and start <= (w.start + w.end) / 2 < end
            if inside and w is not None:
                run.append(w)
            elif run:
                out.append(
                    SpeechEdit(
                        first_word_id=str(run[0].index),
                        last_word_id=str(run[-1].index),
                        classification=SpeechClassification.FILLER_WORD,
                        confidence=1.0,
                        reason=reason,
                    )
                )
                run = []
    return tuple(out)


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


def removal_boundary_problem(words: Sequence[WordFact], first: int, last: int) -> str | None:
    """Why the cut around ``words[first:last + 1]`` cannot be placed safely, else ``None``.

    The cut lands in the gaps next to the removed words, so the words beside the span must have
    trustworthy edges. The removed words themselves are judged by ``validate_speech_edits``.
    """
    before = words[first - 1] if first else None
    after = words[last + 1] if last + 1 < len(words) else None
    if before is not None and (before.end > words[first].start or not reliable_words([before])):
        return "unsafe preceding word boundary"
    if after is None:
        return "the removal would leave no retained speech after it"
    if words[last].end > after.start or not reliable_words([after]):
        return "unsafe following word boundary"
    return None


def executable_removal_positions(
    words: Sequence[WordFact], proposals: Sequence[SpeechEdit], minimum: float
) -> frozenset[int]:
    """Word positions an edit would really cut from ``words``: validated and safely bounded."""
    gone: set[int] = set()
    for checked in validate_speech_edits(words, proposals, minimum):
        if (
            checked.executable
            and checked.proposal.classification in REMOVE_CLASSIFICATIONS
            and removal_boundary_problem(words, checked.first, checked.last) is None
        ):
            gone.update(range(checked.first, checked.last + 1))
    return frozenset(gone)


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
            elif (
                category not in _LOCAL_REPAIR
                and not proposal.explicit_rejection
                and not (
                    category in _RESTART_CLASSIFICATIONS and is_structural_restart(span, referenced)
                )
            ):
                reason = "no explicit rejection of the earlier take"
            elif not (
                reliable_words(span, REMOVED_WORD_CONFIDENCE)
                and (not referenced or reliable_words(referenced, REPLACEMENT_WORD_CONFIDENCE))
            ):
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
