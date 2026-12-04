"""A Short has no dead air: the contextual advisor cannot keep a long silent gap."""

from media_house.modules.content_intelligence.application.contracts import DecisionAnswer
from media_house.modules.editing_intelligence.domain.semantic import (
    GapContext,
    SpeechClassification,
)
from media_house.modules.editing_intelligence.infrastructure.gap_advisor import _interpret_answer


def _gap(
    profile: str, duration: float, *, impulse: bool = False, peak: float | None = None
) -> GapContext:
    return GapContext(
        asset_id="a",
        gap_id="g",
        left_word_index=1,
        right_word_index=2,
        start=10.0,
        end=10.0 + duration,
        duration=duration,
        silence_ratio=0.97,
        voiced_share=0.0,
        handling_seconds=0.0,
        packaging_seconds=0.0,
        peak_relative_db=peak,
        has_impulse=impulse,
        has_breath=False,
        looking_away=0.0,
        before_text="werden.",
        after_text="Er ist",
        profile_name=profile,
        profile_description="",
    )


_PROTECT = DecisionAnswer(
    kind="choice",
    choice="intentional_product_sound",
    probability=0.5,
    probabilities={"intentional_product_sound": 0.5, "unnecessary_silence": 0.3},
)


def _verdict(gap: GapContext):
    return _interpret_answer(gap, _PROTECT, keep_bias_threshold=0.35, min_cut_confidence=0.6)


def test_short_cuts_a_long_silent_gap_the_model_wanted_to_keep() -> None:
    v = _verdict(_gap("short", 5.3, impulse=True, peak=-45.0))
    assert v.keep is False
    assert v.classification is SpeechClassification.UNNECESSARY_SILENCE


def test_short_cuts_it_even_with_a_click_in_it() -> None:
    assert _verdict(_gap("short", 5.3, impulse=True, peak=-6.0)).keep is False


def test_other_profiles_keep_the_models_protection() -> None:
    assert _verdict(_gap("unboxing", 5.3, impulse=True, peak=-45.0)).keep is True
