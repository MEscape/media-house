"""Context-aware pause & non-speech gap classification via OpenRouter Jev (``DecisionService``).

Evaluates batches of inter-word gaps using surrounding spoken context plus measured acoustic facts
(silence ratio, voicing share, packaging crinkle / object handling duration, impulses, gaze) to
separate:

* unnecessary silences / micro-pauses -> tighten aggressively;
* incidental unboxing sounds (plastic crinkling, cardboard, putting items away, table handling) ->
  remove or tighten aggressively when acoustically unvoiced;
* intentional dramatic/reveal/inspection pauses -> preserve;
* meaningful product demonstrations & intentional product sound tests -> preserve;
* uncertain cases -> preserve safely (conservative bias toward protecting meaningful content).
"""

from collections.abc import Mapping, Sequence

from media_house.modules.content_intelligence.application.contracts import (
    ChoiceQuestion,
    DecisionAnswer,
    DecisionQuestion,
    DecisionService,
)
from media_house.modules.editing_intelligence.domain.semantic import (
    GapContext,
    GapVerdict,
    SpeechClassification,
)
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import MediaHouseError, OperationCancelledError
from media_house.shared.logging import get_logger

_log = get_logger(__name__)
_PROMPT_VERSION = "2"  # 2: a Short cuts mostly silent gaps itself (dead air guard)
#: Gaps batched into one ``DecisionService.decide`` call (keeps latency ~0.35 s and cost tiny).
DEFAULT_BATCH_SIZE = 8
#: If combined probability of protective classes reaches this threshold, fail safe and KEEP.
DEFAULT_KEEP_BIAS_THRESHOLD = 0.35
#: Minimum top-class probability required to authorize an aggressive cut classification.
DEFAULT_MIN_CUT_CONFIDENCE = 0.60
#: A Short has no dead air: a mostly silent gap past this length is cut whatever the model fears
#: (it called 5-8 s of a silent speaker "intentional product sound" and kept them).
SHORT_DEAD_AIR_SECONDS = 1.0
SHORT_DEAD_AIR_SILENCE = 0.8

_SILENCE_CRITERIA: dict[str, str] = {
    "unnecessary_silence": (
        "Dead air, hesitation, waiting, preparation, or an ordinary gap between sentences or "
        "thoughts that a fast-paced YouTube editor should cut or tighten aggressively."
    ),
    "natural_pause": (
        "A brief natural phrasing or breathing transition between thoughts that keeps spoken "
        "delivery smooth without needing a long hold."
    ),
    "intentional_pause": (
        "A deliberate dramatic beat, suspense before a reveal, price or punchline, comedic "
        "timing, or an intentional visual unboxing/inspection pause where the speaker lets "
        "the viewer look or wait — MUST be preserved."
    ),
    "uncertain": (
        "Unclear from the spoken context whether this pause is intentional — keep safely."
    ),
}

_NONSPEECH_CRITERIA: dict[str, str] = {
    "packaging_noise": (
        "Incidental plastic bag, foil, tape, cardboard or wrapping noise between sentences "
        "while opening or preparing the next item — not a deliberate sound showcase; remove."
    ),
    "object_handling": (
        "Incidental putting a product away, moving items on a table, picking up or setting "
        "down objects, tapping or scraping between thoughts — remove unnecessary handling."
    ),
    "unnecessary_activity": (
        "Unnecessary off-speech preparation or waiting activity between spoken topics with "
        "no presentation value — remove."
    ),
    "intentional_product_sound": (
        "The speaker deliberately demonstrates a product's sound (a click, bang, snap, switch, "
        "button press, fizz, or intentional packaging/ASMR sound they refer to or showcase) — "
        "MUST be preserved."
    ),
    "meaningful_demonstration": (
        "A deliberate visual or physical product demonstration, unboxing reveal moment, or "
        "feature test that the speaker sets up or invites the viewer to watch — MUST be preserved."
    ),
    "uncertain": (
        "Unclear whether this non-speech activity is an intentional demonstration or incidental "
        "handling — keep footage safely."
    ),
}

_PROTECTIVE_LABELS = frozenset(
    {
        "intentional_pause",
        "intentional_product_sound",
        "meaningful_demonstration",
        "uncertain",
    }
)
_LABEL_TO_CLASS: dict[str, SpeechClassification] = {
    "unnecessary_silence": SpeechClassification.UNNECESSARY_SILENCE,
    "natural_pause": SpeechClassification.NATURAL_PAUSE,
    "intentional_pause": SpeechClassification.INTENTIONAL_PAUSE,
    "packaging_noise": SpeechClassification.PACKAGING_NOISE,
    "object_handling": SpeechClassification.OBJECT_HANDLING,
    "unnecessary_activity": SpeechClassification.UNNECESSARY_ACTIVITY,
    "intentional_product_sound": SpeechClassification.INTENTIONAL_PRODUCT_SOUND,
    "meaningful_demonstration": SpeechClassification.MEANINGFUL_DEMONSTRATION,
}


def _short_dead_air(gap: GapContext) -> bool:
    """A long, mostly silent gap in a Short: cut (a click beside the next word is not a sound the
    viewer needs; a sound worth showing is a clip of its own)."""
    return (
        gap.profile_name == "short"
        and gap.duration > SHORT_DEAD_AIR_SECONDS
        and (gap.silence_ratio or 0.0) >= SHORT_DEAD_AIR_SILENCE
    )


def _acoustic_profile(gap: GapContext) -> str:
    if gap.packaging_seconds > 0.0 and gap.packaging_seconds >= gap.handling_seconds:
        return "packaging_crinkle_and_impulse" if gap.has_impulse else "packaging_crinkle"
    if gap.handling_seconds > 0.0:
        return "object_handling_and_impulse" if gap.has_impulse else "object_handling"
    if gap.has_impulse:
        return "impulse_transient"
    if gap.has_breath:
        return "silence_with_breath"
    return "silence"


def _gap_state(gap: GapContext) -> dict[str, object]:
    return {
        "before_speech": gap.before_text,
        "after_speech": gap.after_text,
        "duration_s": gap.duration,
        "acoustic_profile": _acoustic_profile(gap),
        "silence_ratio": gap.silence_ratio,
        "voiced_share": gap.voiced_share,
        "packaging_s": gap.packaging_seconds,
        "handling_s": gap.handling_seconds,
        "has_impulse": gap.has_impulse,
        "has_breath": gap.has_breath,
        "speaker_looking_away": gap.looking_away,
    }


def _question_for(slot: str, gap: GapContext) -> ChoiceQuestion:
    if gap.has_non_speech_activity:
        return ChoiceQuestion(
            instructions=(
                f"Evaluate gap '{slot}' ({gap.duration:.2f}s of {_acoustic_profile(gap)}) in a "
                f"video edited in style '{gap.profile_name}' ({gap.profile_description}). "
                "Using `before_speech`, `after_speech` and the acoustic facts in `gaps[slot]`, "
                "classify whether this non-speech activity is incidental packaging/object "
                "handling to cut or an intentional product sound/demonstration to preserve."
            ),
            criteria=_NONSPEECH_CRITERIA,
        )
    return ChoiceQuestion(
        instructions=(
            f"Evaluate silent gap '{slot}' ({gap.duration:.2f}s) in a video edited in style "
            f"'{gap.profile_name}' ({gap.profile_description}). Using `before_speech`, "
            "`after_speech` and the acoustic facts in `gaps[slot]`, classify whether this pause "
            "is unnecessary dead air to shorten aggressively, a natural phrasing beat, or an "
            "intentional dramatic/reveal/inspection pause to preserve."
        ),
        criteria=_SILENCE_CRITERIA,
    )


def _interpret_answer(
    gap: GapContext,
    answer: DecisionAnswer,
    *,
    keep_bias_threshold: float,
    min_cut_confidence: float,
) -> GapVerdict:
    probs = dict(answer.probabilities)
    if _short_dead_air(gap):
        return GapVerdict(
            gap_id=gap.gap_id,
            left_word_index=gap.left_word_index,
            right_word_index=gap.right_word_index,
            classification=SpeechClassification.UNNECESSARY_SILENCE,
            confidence=1.0,
            keep=False,
            reason=(
                f"dead air in a Short ({gap.duration:.1f} s, silent for "
                f"{(gap.silence_ratio or 0.0):.0%}): cut, whatever the model says"
            ),
            probabilities=tuple(sorted((k, round(v, 4)) for k, v in probs.items())),
        )
    choice = (answer.choice or "uncertain").strip()
    top_prob = (
        answer.probability
        if answer.probability is not None
        else probs.get(choice, 0.5)
    )
    protect_prob = sum(probs.get(label, 0.0) for label in _PROTECTIVE_LABELS)
    sorted_probs = tuple(sorted((k, round(v, 4)) for k, v in probs.items()))

    if choice in _PROTECTIVE_LABELS:
        if choice == "uncertain":
            fallback_cls = (
                SpeechClassification.MEANINGFUL_DEMONSTRATION
                if gap.has_non_speech_activity
                else SpeechClassification.INTENTIONAL_PAUSE
            )
            return GapVerdict(
                gap_id=gap.gap_id,
                left_word_index=gap.left_word_index,
                right_word_index=gap.right_word_index,
                classification=fallback_cls,
                confidence=round(top_prob, 4),
                keep=True,
                reason=f"contextual AI uncertain (p={top_prob:.2f}); preserving footage safely",
                probabilities=sorted_probs,
            )
        return GapVerdict(
            gap_id=gap.gap_id,
            left_word_index=gap.left_word_index,
            right_word_index=gap.right_word_index,
            classification=_LABEL_TO_CLASS[choice],
            confidence=round(top_prob, 4),
            keep=True,
            reason=f"contextual AI classified gap as {choice} (p={top_prob:.2f})",
            probabilities=sorted_probs,
        )

    if choice == "natural_pause":
        p_intent = probs.get("intentional_pause", 0.0)
        if p_intent >= keep_bias_threshold:
            return GapVerdict(
                gap_id=gap.gap_id,
                left_word_index=gap.left_word_index,
                right_word_index=gap.right_word_index,
                classification=SpeechClassification.INTENTIONAL_PAUSE,
                confidence=round(p_intent, 4),
                keep=True,
                reason=(
                    f"contextual AI saw significant intentional pause probability "
                    f"(p={p_intent:.2f}); preserving safely"
                ),
                probabilities=sorted_probs,
            )
        return GapVerdict(
            gap_id=gap.gap_id,
            left_word_index=gap.left_word_index,
            right_word_index=gap.right_word_index,
            classification=SpeechClassification.NATURAL_PAUSE,
            confidence=round(top_prob, 4),
            keep=False,
            reason=f"contextual AI classified gap as natural pause (p={top_prob:.2f})",
            probabilities=sorted_probs,
        )

    # Cuttable class (unnecessary_silence, packaging_noise, object_handling, unnecessary_activity)
    # Apply conservative safety bias: if protective probability mass is material or confidence is
    # weak, prefer keeping the original footage over an aggressive cut.
    if protect_prob >= keep_bias_threshold or top_prob < min_cut_confidence:
        protective_candidates = (
            ("intentional_product_sound", "meaningful_demonstration")
            if gap.has_non_speech_activity
            else ("intentional_pause",)
        )
        best_protect = max(protective_candidates, key=lambda k: probs.get(k, 0.0))
        return GapVerdict(
            gap_id=gap.gap_id,
            left_word_index=gap.left_word_index,
            right_word_index=gap.right_word_index,
            classification=_LABEL_TO_CLASS[best_protect],
            confidence=round(max(protect_prob, 1.0 - top_prob), 4),
            keep=True,
            reason=(
                f"contextual AI favored {choice} (p={top_prob:.2f}) but protective probability "
                f"was {protect_prob:.2f}; keeping footage conservatively"
            ),
            probabilities=sorted_probs,
        )

    classification = _LABEL_TO_CLASS.get(choice, SpeechClassification.NON_SPEECH)
    return GapVerdict(
        gap_id=gap.gap_id,
        left_word_index=gap.left_word_index,
        right_word_index=gap.right_word_index,
        classification=classification,
        confidence=round(top_prob, 4),
        keep=False,
        reason=f"contextual AI confirmed {choice} (p={top_prob:.2f})",
        probabilities=sorted_probs,
    )


class JevGapAdvisor:
    """Batch inter-word gap classifier powered by ``DecisionService`` (``typesafe/jev-1.14``)."""

    def __init__(
        self,
        decision: DecisionService,
        *,
        batch_size: int = DEFAULT_BATCH_SIZE,
        keep_bias_threshold: float = DEFAULT_KEEP_BIAS_THRESHOLD,
        min_cut_confidence: float = DEFAULT_MIN_CUT_CONFIDENCE,
    ) -> None:
        self._decision = decision
        self._batch_size = max(1, batch_size)
        self._keep_bias_threshold = keep_bias_threshold
        self._min_cut_confidence = min_cut_confidence

    def _available(self) -> bool:
        return self._decision.is_enabled() and self._decision.unavailable() is None

    def identity(self) -> str:
        if not self._available():
            return "jev-gap/disabled"
        return f"jev-gap/{self._decision.identity()}/v{_PROMPT_VERSION}"

    def assess(
        self, queries: Sequence[GapContext], cancellation: CancellationToken
    ) -> Mapping[str, GapVerdict] | None:
        cancellation.raise_if_cancelled()
        if not self._available():
            return None
        if not queries:
            return {}
        results: dict[str, GapVerdict] = {}
        for offset in range(0, len(queries), self._batch_size):
            cancellation.raise_if_cancelled()
            batch = queries[offset : offset + self._batch_size]
            gaps_state: dict[str, object] = {}
            questions: dict[str, DecisionQuestion] = {}
            slots: list[tuple[str, GapContext]] = []
            for idx, gap in enumerate(batch):
                slot = f"g{idx}"
                slots.append((slot, gap))
                gaps_state[slot] = _gap_state(gap)
                questions[slot] = _question_for(slot, gap)
            state: dict[str, object] = {
                "editing_style": f"{batch[0].profile_name}: {batch[0].profile_description}",
                "gaps": gaps_state,
            }
            try:
                outcome = self._decision.decide(
                    state,
                    questions,
                    cancellation,
                    source_asset_id=batch[0].asset_id,
                    prompt_version=_PROMPT_VERSION,
                )
            except OperationCancelledError:
                raise
            except (MediaHouseError, ValueError, TypeError) as exc:
                _log.warning(
                    "Contextual gap advisor unavailable; falling back to acoustic rules",
                    error=str(exc)[:300],
                )
                return None
            for slot, gap in slots:
                ans = outcome.answers.get(slot)
                if ans is not None:
                    results[gap.gap_id] = _interpret_answer(
                        gap,
                        ans,
                        keep_bias_threshold=self._keep_bias_threshold,
                        min_cut_confidence=self._min_cut_confidence,
                    )
        return results
