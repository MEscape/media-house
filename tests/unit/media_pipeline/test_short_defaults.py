"""What a Short gets without being asked: a story told in thoughts, the codes of its script."""

from media_house.modules.media_pipeline.application.executors import (
    StageSettings,
    _codes_of,
    _portrait,
)


def test_a_short_is_cut_as_a_narrative_by_default() -> None:
    assert StageSettings().edit_excerpt_mode == "narrative"


def test_the_codes_of_a_script_are_its_capital_and_digit_tokens() -> None:
    script = "Der Code 5MESCYT. Klasse F2 ab 18. Nochmal 5MESCYT, ALDI, 2026."
    assert _codes_of(script) == ("5MESCYT",)


def test_a_portrait_shape_is_a_short() -> None:
    assert _portrait("9:16") and not _portrait("16:9") and not _portrait(None)


def test_a_short_gets_overlay_effects_by_default() -> None:
    import inspect

    from media_house.modules.media_pipeline.application import executors

    source = inspect.getsource(executors)
    assert 'creator_fun" if _portrait(s.output_format)' in source


def test_a_haul_short_removes_confirmed_dead_air_without_waiting_for_a_person() -> None:
    from media_house.modules.media_pipeline.domain.auto_brief import FORMAT_DEFAULTS

    assert FORMAT_DEFAULTS["shorts_haul"].accept_review_trims is True
