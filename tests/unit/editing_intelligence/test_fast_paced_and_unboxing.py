"""Fast-paced editing, unboxing non-speech removal, and Jev contextual gap intelligence."""

from collections.abc import Mapping
from dataclasses import dataclass, field, replace

import pytest

from media_house.modules.content_intelligence.application.contracts import (
    ChoiceQuestion,
    DecisionAnswer,
    DecisionOutcome,
    DecisionQuestion,
    RemotePolicy,
)
from media_house.modules.editing_intelligence.application.gap_analysis import (
    analyze_gaps,
    collect_gap_contexts,
)
from media_house.modules.editing_intelligence.domain.engine import plan_edit
from media_house.modules.editing_intelligence.domain.facts import EventFact, PauseFact
from media_house.modules.editing_intelligence.domain.model import EditPlan, Trim
from media_house.modules.editing_intelligence.domain.profile import PROFILES, EditConfig
from media_house.modules.editing_intelligence.domain.semantic import (
    GapVerdict,
    SpeechClassification,
)
from media_house.modules.editing_intelligence.domain.values import (
    Executability,
    StageState,
    TrimKind,
)
from media_house.modules.editing_intelligence.infrastructure.gap_advisor import JevGapAdvisor
from media_house.shared.concurrency import CancellationToken, JobContext
from media_house.shared.errors import ExternalSystemError
from tests.support.edit_fakes import Recording, S, Sec, decision, edit, meta, story, talk

UNBOXING = EditConfig(profile="unboxing")
FAST_PACED = EditConfig(profile="fast_paced")
TALKING_HEAD = EditConfig(profile="talking_head")


def plan_of(
    rec: Recording,
    config: EditConfig,
    *,
    gap_verdicts: Mapping[str, Mapping[tuple[int, int], GapVerdict]] | None = None,
) -> EditPlan:
    st = story(rec, [Sec("all", tuple(range(len(rec.spans))), "essential")])
    if gap_verdicts is None:
        return edit(st, rec, config)
    return plan_edit(
        st,
        {rec.evidence.source.asset_id: rec.evidence},
        config,
        meta(),
        gap_verdicts=gap_verdicts,
    )


def with_gap(rec: Recording, sentence_idx: int = 1, **changes: object) -> Recording:
    a, b = rec.spans[sentence_idx - 1][1], rec.spans[sentence_idx][0]
    gap = PauseFact(start=a, end=b, **changes)  # type: ignore[arg-type]
    pauses = (*(p for p in rec.audio.pauses if p.start != a), gap)
    audio = replace(rec.audio, pauses=pauses)
    return Recording(replace(rec.evidence, audio=audio), rec.spans)


def pause_trim(plan: EditPlan, decision_id: str = "dec:0:u001") -> Trim | None:
    trims = [t for t in decision(plan, decision_id).trims if t.kind is TrimKind.PAUSE]
    return trims[0] if trims else None


def removed(plan: EditPlan, decision_id: str = "dec:0:u001") -> float:
    t = pause_trim(plan, decision_id)
    return 0.0 if t is None else t.range.end.value - t.range.start.value


def box(gap: float = 4.0) -> Recording:
    return talk([S("the box is open"), S("and this is the next product", gap=gap)], fps=None)


def noisy(
    rec: Recording,
    *,
    voiced: float = 0.0,
    speech: bool = False,
    packaging: bool = False,
) -> Recording:
    a, b = rec.spans[0][1], rec.spans[1][0]
    span = ((a + 0.5, b - 0.5),) if b - a > 1.2 else ((a + 0.1, b - 0.1),)
    return with_gap(
        rec,
        silence_ratio=0.2,
        speech=span if speech else (),
        packaging=span if (packaging and not speech) else (),
        handling=span if (not packaging and not speech) else (),
        voiced_share=voiced,
    )


# --- 1. Fast-paced & unboxing profiles and micro-pause removal -------------------------------


def test_fast_paced_and_unboxing_profiles_are_tight_and_valid() -> None:
    for name in ("unboxing", "fast_paced", "short"):
        p = PROFILES[name]
        assert p.problems() == []
        assert p.pause_max <= 0.30
        assert p.cut_handling_noise
        assert p.trim_pre_sentence_breath
        assert p.reveal_keep is not None and p.reveal_keep >= 0.35


@pytest.mark.parametrize("gap", [0.35, 0.50, 0.80, 3.0])
def test_fast_paced_profile_shortens_micro_pauses_and_long_silences(gap: float) -> None:
    rec = talk([S("the box is open"), S("and this is the speaker", gap=gap)], fps=None)

    plan = plan_of(rec, FAST_PACED)
    trim = pause_trim(plan)

    assert trim is not None
    assert trim.executability is Executability.EXECUTABLE
    assert trim.classification == SpeechClassification.UNNECESSARY_SILENCE.value
    kept = gap - removed(plan)
    assert 0.10 <= kept <= 0.16


def test_moderate_edge_word_confidence_still_executes_pause_cut_when_forced_aligned() -> None:
    # Unboxing product names often have 0.50 ASR confidence while forced alignment is exact.
    rec = talk([S("this is the ballerino"), S("now look at the specs", gap=1.2)], fps=None)
    words = tuple(
        replace(w, confidence=0.52) if w.text == "ballerino" else w for w in rec.audio.words
    )
    rec = Recording(replace(rec.evidence, audio=replace(rec.audio, words=words)), rec.spans)

    trim = pause_trim(plan_of(rec, UNBOXING))

    assert trim is not None and trim.executability is Executability.EXECUTABLE


def test_reveal_pause_before_figure_keeps_dramatic_beat() -> None:
    rec = talk([S("the box is open"), S("84 euro for this set", gap=1.8)], fps=None)

    kept = 1.8 - removed(plan_of(rec, UNBOXING))

    assert kept == pytest.approx(PROFILES["unboxing"].reveal_keep, abs=0.05)


# --- 2. Unboxing Examples A, B, C, D & meaningful product demonstrations ---------------------


def test_example_a_putting_product_away_4s_handling_noise_is_trimmed_tightly() -> None:
    rec = noisy(box(gap=4.0), voiced=0.0, packaging=False)

    plan = plan_of(rec, UNBOXING)
    trim = pause_trim(plan)

    assert trim is not None
    assert trim.executability is Executability.EXECUTABLE
    assert trim.classification == SpeechClassification.OBJECT_HANDLING.value
    assert 4.0 - removed(plan) == pytest.approx(PROFILES["unboxing"].action_keep, abs=0.05)


def test_example_b_plastic_packaging_between_sentences_is_classified_and_removed() -> None:
    rec = noisy(box(gap=3.5), voiced=0.01, packaging=True)

    plan = plan_of(rec, UNBOXING)
    trim = pause_trim(plan)

    assert trim is not None
    assert trim.executability is Executability.EXECUTABLE
    assert trim.classification == SpeechClassification.PACKAGING_NOISE.value
    assert 3.5 - removed(plan) == pytest.approx(PROFILES["unboxing"].action_keep, abs=0.05)
    # PauseAssessment also reports PACKAGING_NOISE
    assert any(
        p.classification == SpeechClassification.PACKAGING_NOISE.value
        for p in plan.pause_assessments
    )


def test_example_c_short_object_handling_between_sentences_is_tightened() -> None:
    rec = noisy(box(gap=0.65), voiced=0.0, packaging=False)

    plan = plan_of(rec, FAST_PACED)
    trim = pause_trim(plan)

    assert trim is not None
    assert trim.executability is Executability.EXECUTABLE
    assert trim.classification == SpeechClassification.OBJECT_HANDLING.value
    kept = 0.65 - removed(plan)
    assert kept <= 0.16


def test_example_d_voice_or_ambiguous_voicing_in_gap_is_never_auto_cut() -> None:
    # Clear speech inside gap -> never cut
    assert pause_trim(plan_of(noisy(box(), voiced=0.45, speech=True), UNBOXING)) is None

    # Ambiguous voicing (10% voiced) -> fail-safe: either kept or NEEDS_REVIEW, never auto-cut
    trim = pause_trim(plan_of(noisy(box(), voiced=0.10, packaging=True), UNBOXING))
    assert trim is None or trim.executability is Executability.NEEDS_REVIEW


def test_conservative_profile_keeps_loud_unvoiced_activity_as_missed_speech() -> None:
    assert pause_trim(plan_of(noisy(box(), voiced=0.0, packaging=True), TALKING_HEAD)) is None


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("hört ihr den knall", "und das ist die rakete"),
        ("listen to this click", "that feels super solid"),
    ],
)
def test_deterministic_guard_protects_pointed_at_product_sound_demo(
    before: str, after: str
) -> None:
    rec = talk([S(before), S(after, gap=3.0)], fps=None)
    a = rec.spans[0][1]
    bang = EventFact(kind="impulse", start=a + 0.8, end=a + 1.0, strength=0.9)
    rec = noisy(
        Recording(replace(rec.evidence, audio=replace(rec.audio, events=(bang,))), rec.spans),
        voiced=0.0,
    )

    assert pause_trim(plan_of(rec, UNBOXING)) is None


# --- 3. Jev Contextual Gap Advisor & Engine Integration --------------------------------------


@dataclass
class _FakeDecisionService:
    answers_by_slot: Mapping[str, DecisionAnswer] = field(default_factory=dict)
    enabled: bool = True
    unavailability: str | None = None
    error: Exception | None = None
    calls: list[tuple[object, Mapping[str, DecisionQuestion]]] = field(default_factory=list)

    def is_enabled(self) -> bool:
        return self.enabled

    def unavailable(self) -> str | None:
        return self.unavailability

    def identity(self) -> str:
        return "openrouter/typesafe/jev-1.14"

    def decide(
        self,
        state: object,
        questions: Mapping[str, DecisionQuestion],
        cancellation: CancellationToken,
        *,
        source_asset_id: str | None = None,
        prompt_version: str = "1",
        remote_policy: RemotePolicy = RemotePolicy.ALLOWED,
    ) -> DecisionOutcome:
        _ = (source_asset_id, prompt_version, remote_policy)
        cancellation.raise_if_cancelled()
        self.calls.append((state, questions))
        if self.error is not None:
            raise self.error
        return DecisionOutcome(
            answers={k: self.answers_by_slot[k] for k in questions},
            model="typesafe/jev-1.14",
        )


def test_jev_gap_advisor_protects_intentional_unboxing_pause_and_product_demo() -> None:
    rec = talk(
        [
            S("und in dieser box wartet jetzt"),
            S("die streng limitierte sonderedition", gap=2.2),
            S("jetzt drücke ich mal diesen knopf", gap=0.4),
            S("das klingt richtig mechanisch", gap=2.5),
        ],
        fps=None,
    )
    # Mark second long gap (between sentence 2 and 3) as handling + impulse
    a2 = rec.spans[2][1]
    rec = with_gap(
        rec,
        sentence_idx=3,
        silence_ratio=0.25,
        handling=((a2 + 0.6, a2 + 1.2),),
        voiced_share=0.0,
    )
    rec = Recording(
        replace(
            rec.evidence,
            audio=replace(
                rec.audio,
                events=(EventFact(kind="impulse", start=a2 + 0.7, end=a2 + 0.9, strength=0.85),),
            ),
        ),
        rec.spans,
    )

    fake = _FakeDecisionService(
        answers_by_slot={
            "g0": DecisionAnswer(
                kind="choice",
                choice="intentional_pause",
                probability=0.86,
                probabilities={"intentional_pause": 0.86, "unnecessary_silence": 0.10},
            ),
            "g1": DecisionAnswer(
                kind="choice",
                choice="unnecessary_silence",
                probability=0.91,
                probabilities={"unnecessary_silence": 0.91, "intentional_pause": 0.04},
            ),
            "g2": DecisionAnswer(
                kind="choice",
                choice="intentional_product_sound",
                probability=0.93,
                probabilities={"intentional_product_sound": 0.93, "object_handling": 0.05},
            ),
        }
    )
    advisor = JevGapAdvisor(fake)
    verdicts, stages = analyze_gaps(
        {"a1": rec.evidence}, advisor, PROFILES["unboxing"], JobContext.detached()
    )

    assert stages[0].state is StageState.OK
    assert len(fake.calls) == 1  # all 3 gaps batched in one single Jev call!
    assert all(isinstance(q, ChoiceQuestion) for q in fake.calls[0][1].values())

    plan = plan_of(rec, UNBOXING, gap_verdicts=verdicts)

    # Gap 0 (intentional dramatic reveal pause): PROTECTED!
    assert pause_trim(plan, "dec:0:u001") is None
    # Gap 1 (0.4s unnecessary silence): SHORTENED!
    t1 = pause_trim(plan, "dec:0:u002")
    assert t1 is not None and t1.classification == SpeechClassification.UNNECESSARY_SILENCE.value
    # Gap 2 (intentional product sound button click): PROTECTED!
    assert pause_trim(plan, "dec:0:u003") is None
    # Pause assessments reflect the Jev classifications
    classes = {p.classification for p in plan.pause_assessments}
    assert SpeechClassification.INTENTIONAL_PAUSE.value in classes
    assert SpeechClassification.INTENTIONAL_PRODUCT_SOUND.value in classes


def test_jev_gap_advisor_conservative_bias_keeps_uncertain_gaps() -> None:
    rec = noisy(box(gap=3.0), voiced=0.0, packaging=True)
    queries = collect_gap_contexts("a1", rec.evidence, PROFILES["unboxing"])
    assert len(queries) == 1

    # Even though 'packaging_noise' won plurality (0.52), protective mass is 0.42 >= 0.35 -> KEEP!
    fake = _FakeDecisionService(
        answers_by_slot={
            "g0": DecisionAnswer(
                kind="choice",
                choice="packaging_noise",
                probability=0.52,
                probabilities={
                    "packaging_noise": 0.52,
                    "meaningful_demonstration": 0.27,
                    "intentional_product_sound": 0.15,
                    "uncertain": 0.06,
                },
            )
        }
    )
    verdicts = JevGapAdvisor(fake).assess(queries, CancellationToken())
    assert verdicts is not None
    verdict = verdicts[queries[0].gap_id]
    assert verdict.keep is True
    assert verdict.classification is SpeechClassification.MEANINGFUL_DEMONSTRATION

    plan = plan_of(
        rec,
        UNBOXING,
        gap_verdicts={"a1": {(verdict.left_word_index, verdict.right_word_index): verdict}},
    )
    assert pause_trim(plan) is None


def test_jev_gap_advisor_degrades_gracefully_on_transport_error() -> None:
    rec = noisy(box(gap=3.0), voiced=0.0, packaging=True)
    fake = _FakeDecisionService(error=ExternalSystemError("OpenRouter timeout"))
    verdicts, stages = analyze_gaps(
        {"a1": rec.evidence}, JevGapAdvisor(fake), PROFILES["unboxing"], JobContext.detached()
    )

    assert verdicts == {}
    assert stages[0].state is StageState.NOT_AVAILABLE
    # Deterministic fallback still cuts clearly unvoiced packaging noise cleanly!
    trim = pause_trim(plan_of(rec, UNBOXING))
    assert trim is not None and trim.classification == SpeechClassification.PACKAGING_NOISE.value


def test_jev_gap_advisor_skips_gaps_with_measured_speech() -> None:
    rec = noisy(box(gap=3.0), voiced=0.5, speech=True)
    queries = collect_gap_contexts("a1", rec.evidence, PROFILES["unboxing"])
    assert queries == ()
