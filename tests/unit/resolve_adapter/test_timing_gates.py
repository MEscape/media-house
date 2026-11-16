"""Timing truth in Resolve: a variable-rate trim is flagged (needs conform), raw audio joins are
reported as hard cuts the baked mix must carry, and frames follow the shared half-up rule."""

from pathlib import Path

from media_house.modules.resolve_adapter.application.views import to_facts
from media_house.modules.resolve_adapter.domain.capabilities import detect
from media_house.modules.resolve_adapter.domain.config import ResolveAdapterConfig
from media_house.modules.resolve_adapter.domain.translate import Expected, translate
from media_house.modules.resolve_adapter.domain.values import Area, OperationStatus, Strategy
from tests.unit.resolve_adapter import fixtures as f
from tests.unit.timeline_builder import fixtures as bf


def _vfr_facts():  # type: ignore[no-untyped-def]
    built = bf.built(bf.change_asset(bf.facts_of(), "rec1", frame_rate_variable=True))
    return to_facts(built, name=f.NAME)


def go(facts=None) -> Expected:  # type: ignore[no-untyped-def]
    return translate(facts or f.facts_of(), ResolveAdapterConfig(), detect(None))


class TestVariableFrameRate:
    def test_the_inspection_flag_reaches_the_media_fact(self) -> None:
        media = {m.asset_id: m for m in _vfr_facts().media}

        assert media["rec1"].frame_rate_variable
        assert not media["broll1"].frame_rate_variable

    def test_a_trim_of_a_variable_rate_picture_is_flagged_as_needing_conform(self) -> None:
        expected = go(_vfr_facts())

        flagged = {g.element_id: g for g in expected.gaps if g.operation == "sync.vfr_trim"}
        assert set(flagged) == {"v:pA", "v:pB"}  # the picture of the variable-rate recording
        gap = flagged["v:pA"]
        assert gap.strategy is Strategy.NOT_APPLIED and "needs conform" in gap.detail
        assert gap.placed and gap.alternatives

    def test_a_constant_rate_timeline_has_no_conform_warning(self) -> None:
        assert not any(g.operation == "sync.vfr_trim" for g in go().gaps)

    def test_the_warning_is_in_the_execution_result(self, tmp_path: Path) -> None:
        ex, _ = f.execution(tmp_path, facts=_vfr_facts())
        f.run(ex)

        ops = [o for o in ex.ledger.operations if o.action == "sync.vfr_trim"]
        assert {o.element_id for o in ops} == {"v:pA", "v:pB"}
        assert all(o.status is OperationStatus.UNSUPPORTED and o.area is Area.SYNC for o in ops)


class TestSpeechJoins:
    def test_a_raw_dialogue_join_is_a_hard_cut_the_baked_mix_must_carry(self) -> None:
        joins = [g for g in go().gaps if g.operation == "audio.speech_join"]

        assert [g.element_id for g in joins] == ["join:a:aV>a:aW"]
        gap = joins[0]
        assert gap.strategy is Strategy.NOT_APPLIED and gap.owner == "audio_mix_engine"
        assert "hard cut at frame 100" in gap.detail and "baked mix" in gap.detail

    def test_music_and_effects_are_not_dialogue_joins(self) -> None:
        joins = {g.element_id for g in go().gaps if g.operation == "audio.speech_join"}

        assert not any("music" in j or "sfx" in j for j in joins)
