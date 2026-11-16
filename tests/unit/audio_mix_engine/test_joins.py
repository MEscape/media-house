"""A08: speech-safe dialogue joins, room tone, and the check of a rendered join (synthetic only)."""

import math
import random
from dataclasses import replace

import pytest

from media_house.core.domain import Rational
from media_house.modules.audio_mix_engine.domain.joins import (
    ROOM_TONE_PREFIX,
    QuietRegion,
    measure_join,
    plan_joins,
)
from media_house.modules.audio_mix_engine.domain.profile import JoinPolicy
from media_house.modules.audio_mix_engine.domain.spec import MixClip, MixJoin
from media_house.modules.audio_mix_engine.domain.validate import validate_spec
from media_house.modules.audio_mix_engine.domain.values import JoinKind, Provenance, RoomTone
from tests.unit.audio_mix_engine import fixtures as f
from tests.unit.audio_mix_engine.audio_support import RATE, clip

POLICY = JoinPolicy()
TEN_S = 10 * RATE


def plan(
    *clips: MixClip,
    policy: JoinPolicy = POLICY,
    quiet: dict[str, list[QuietRegion]] | None = None,
) -> tuple[dict[str, MixClip], list[MixJoin]]:
    placed, joins = plan_joins(list(clips), {"T"}, policy, RATE, TEN_S, quiet)
    return {c.clip_id: c for c in placed}, joins


class TestJoinKind:
    def test_removed_source_on_both_sides_becomes_a_real_overlapping_crossfade(self) -> None:
        a, b = clip("a", "s", 0.0, 1.0, src_in=0.0), clip("b", "s", 1.0, 1.0, src_in=2.0)

        placed, [join] = plan(a, b)

        assert join.kind is JoinKind.CROSSFADE and join.overlap_samples == 480  # 10 ms
        out, inc = placed["a"], placed["b"]
        assert out.end_sample - inc.start_sample == join.overlap_samples  # they truly overlap
        assert (out.end_sample, inc.start_sample) == (RATE + 240, RATE - 240)
        # each side reads 5 ms of the removed source, never kept speech
        assert out.source_out == Rational(201, 200) and inc.source_in == Rational(399, 200)
        assert out.fade_out_curve == inc.fade_in_curve == "equal_power"
        assert out.fade_in_curve == inc.fade_out_curve == "linear"
        assert out.fade_out == inc.fade_in == Rational(1, 100)

    @pytest.mark.parametrize(
        ("b", "why"),
        [
            (clip("b", "t", 1.0, 1.0, src_in=2.0), "different files"),
            (clip("b", "s", 1.0, 1.0, src_in=1.005), "5.0 ms of removed source"),
            (clip("b", "s", 1.0, 1.0, src_in=0.2), "earlier source"),
        ],
    )
    def test_without_handles_each_side_fades_and_nothing_overlaps(
        self, b: MixClip, why: str
    ) -> None:
        a = clip("a", "s", 0.0, 1.0, src_in=0.0)

        placed, [join] = plan(a, b)

        assert join.kind is JoinKind.FADES and join.overlap_samples == 0 and why in join.detail
        assert placed["a"].end_sample == placed["b"].start_sample == RATE  # untouched places
        assert placed["a"].fade_out == placed["b"].fade_in == Rational(3, 250)  # 12 ms
        assert placed["a"].source_out == a.source_out and placed["b"].source_in == b.source_in

    def test_a_source_that_runs_on_is_left_alone(self) -> None:
        a = clip("a", "s", 0.0, 1.0, src_in=0.0, fade_out=0.012)
        b = clip("b", "s", 1.0, 1.0, src_in=1.0, fade_in=0.012)

        placed, [join] = plan(a, b)

        assert join.kind is JoinKind.CONTINUOUS and join.room_tone is RoomTone.NOT_NEEDED
        assert placed["a"].fade_out == placed["b"].fade_in == Rational(0, 1)  # no level hole

    def test_without_any_fade_the_join_says_hard_cut(self) -> None:
        a, b = clip("a", "s", 0.0, 1.0), clip("b", "t", 1.0, 1.0)

        _, [join] = plan(a, b, policy=replace(POLICY, fade_seconds=0.0))

        assert join.kind is JoinKind.HARD_CUT

    def test_clips_with_a_pause_between_are_not_a_join(self) -> None:
        _, joins = plan(clip("a", "s", 0.0, 1.0), clip("b", "s", 1.5, 1.0, src_in=3.0))

        assert joins == []

    def test_a_middle_clip_is_extended_at_both_ends(self) -> None:
        a = clip("a", "s", 0.0, 1.0, src_in=0.0)
        b = clip("b", "s", 1.0, 1.0, src_in=2.0)
        c = clip("c", "s", 2.0, 1.0, src_in=4.0)

        placed, joins = plan(a, b, c)

        assert [j.kind for j in joins] == [JoinKind.CROSSFADE, JoinKind.CROSSFADE]
        assert (placed["b"].start_sample, placed["b"].end_sample) == (RATE - 240, 2 * RATE + 240)
        assert placed["b"].source_in == Rational(399, 200)
        assert placed["b"].source_out == Rational(601, 200)

    def test_a_crossfade_is_never_claimed_without_an_overlap(self) -> None:
        rng = random.Random(7)  # noqa: S311 - seeded test data, not security
        for _ in range(200):
            gap = rng.choice([0.0, 0.002, 0.009, 0.01, 0.05, 1.0])
            src = rng.choice(["s", "t"])
            a = clip("a", "s", 0.0, 1.0, src_in=0.0)
            b = clip("b", src, 1.0, 1.0, src_in=1.0 + gap)
            placed, [join] = plan(a, b)
            overlap = placed["a"].end_sample - placed["b"].start_sample
            assert (join.kind is JoinKind.CROSSFADE) == (overlap > 0) == (join.overlap_samples > 0)
            assert overlap == join.overlap_samples

    def test_the_same_clips_give_the_same_joins(self) -> None:
        clips = (clip("a", "s", 0.0, 1.0), clip("b", "s", 1.0, 1.0, src_in=2.0))

        assert plan(*clips) == plan(*clips)


class TestRoomTone:
    REGIONS = {
        "s": [
            QuietRegion(0.0, 0.9, -40.0),  # next to the out point (1.0 s)
            QuietRegion(5.0, 6.0, -48.0),  # the quietest long one
            QuietRegion(7.0, 7.1, -60.0),  # quieter, but too short for the bed
        ],
        "t": [QuietRegion(2.0, 3.0, -70.0)],  # next to the in point (2.0 s)
    }

    def pair(self) -> tuple[MixClip, MixClip]:
        return clip("a", "s", 0.0, 1.0, src_in=0.0), clip("b", "t", 1.0, 1.0, src_in=2.0)

    def test_without_noise_floor_facts_it_is_unknown(self) -> None:
        placed, [join] = plan(*self.pair())

        assert join.room_tone is RoomTone.UNKNOWN and join.room_tone_clip is None
        assert not any(c.startswith(ROOM_TONE_PREFIX) for c in placed)

    def test_a_floor_step_gets_a_bed_from_the_louder_sides_quietest_long_region(self) -> None:
        placed, [join] = plan(*self.pair(), quiet=self.REGIONS)

        assert join.room_tone is RoomTone.ADDED
        assert (join.floor_out_db, join.floor_in_db) == (-40.0, -70.0)
        bed = placed[join.room_tone_clip or ""]
        assert bed.source_id == "s" and bed.source_in == Rational(5, 1)
        assert (bed.start_sample, bed.end_sample) == (RATE - 9600, RATE + 9600)  # 0.4 s centred
        assert bed.gain_db == -3.0 and bed.provenance is Provenance.AUTOMATIC
        assert bed.source_out == Rational(27, 5)

    def test_close_floors_need_no_bed(self) -> None:
        quiet = {"s": self.REGIONS["s"], "t": [QuietRegion(2.0, 3.0, -43.0)]}

        _, [join] = plan(*self.pair(), quiet=quiet)

        assert join.room_tone is RoomTone.NOT_NEEDED

    def test_the_profile_can_turn_it_off(self) -> None:
        _, [join] = plan(*self.pair(), quiet=self.REGIONS, policy=replace(POLICY, room_tone=False))

        assert join.room_tone is RoomTone.DISABLED

    def test_no_long_enough_silence_is_said_so(self) -> None:
        quiet = {"s": [QuietRegion(0.6, 0.9, -40.0)], "t": self.REGIONS["t"]}

        _, [join] = plan(*self.pair(), quiet=quiet)

        assert join.room_tone is RoomTone.NO_QUIET_REGION and join.room_tone_clip is None


class TestSpecification:
    def test_the_fixture_join_is_recorded_and_its_overlap_is_not_a_warning(self) -> None:
        spec = f.spec_of()

        [join] = spec.joins
        assert (join.out_clip, join.in_clip, join.kind) == ("a:aV", "a:aW", JoinKind.CROSSFADE)
        assert "clip_overlap" not in {i.code for i in validate_spec(spec)}

    def test_room_tone_facts_change_the_specification(self) -> None:
        from media_house.modules.audio_mix_engine.domain.build import build_spec
        from media_house.modules.audio_mix_engine.domain.profile import (
            choose_delivery,
            choose_profile,
        )

        facts = f.facts_of()
        source = next(c.asset_id for c in facts.clips if c.clip_id == "a:aV")
        assert source is not None
        quiet = {
            source: [
                QuietRegion(13.0, 14.0, -40.0),
                QuietRegion(20.0, 21.0, -70.0),
                QuietRegion(30.0, 31.0, -55.0),
            ]
        }
        profile, delivery = choose_profile(None, ""), choose_delivery(None, "")
        plain = build_spec(facts, profile, delivery, created_at=f.NOW)
        toned = build_spec(facts, profile, delivery, created_at=f.NOW, quiet=quiet)

        assert plain.spec is not None and toned.spec is not None
        assert toned.spec.joins[0].room_tone is RoomTone.ADDED
        assert toned.spec.content_hash != plain.spec.content_hash
        assert not [i for i in toned.issues if i.code == "clip_overlap"]


# --- the rendered join ----------------------------------------------------------------------------


def sine(n: int, *, phase: float = 0.0, hz: float = 440.0, amp: float = 0.5) -> list[float]:
    return [amp * math.sin(2 * math.pi * hz * i / RATE + phase) for i in range(n)]


def with_noise(x: list[float], level: float = 1e-3) -> list[float]:
    rng = random.Random(3)  # noqa: S311 - seeded test data, not security
    return [v + rng.uniform(-level, level) for v in x]


N = RATE // 10  # 100 ms each side
AT = N


def hard_cut() -> list[float]:
    # the incoming piece starts a quarter period later: a step in the waveform at the join
    return with_noise(sine(N) + sine(N, phase=math.pi / 2 + 2 * math.pi * 440 * N / RATE))


def crossfaded(overlap: int = 480) -> list[float]:
    out = sine(N + overlap // 2)
    inc_phase = math.pi / 2 + 2 * math.pi * 440 * (N - overlap // 2) / RATE
    inc = sine(N + overlap // 2, phase=inc_phase)
    mixed = out[: N - overlap // 2]
    for k in range(overlap):
        u = (k + 0.5) / overlap
        mixed.append(
            out[N - overlap // 2 + k] * math.cos(u * math.pi / 2)
            + inc[k] * math.sin(u * math.pi / 2)
        )
    mixed += inc[overlap:]
    return with_noise(mixed)


class TestRenderedJoin:
    def test_a_hard_cut_is_heard_as_a_click(self) -> None:
        found = measure_join(hard_cut(), AT, RATE)

        assert found is not None and not found.passed
        assert found.step_ratio > 4.0 and found.click_ratio > 8.0 and "click" in found.detail

    def test_the_same_join_crossfaded_has_no_click(self) -> None:
        found = measure_join(crossfaded(), AT, RATE)

        assert found is not None and found.passed, found
        assert found.step_ratio < 2.0 and found.level_jump_db < 1.0

    def test_the_join_is_found_even_when_decoding_is_a_little_off(self) -> None:
        found = measure_join(hard_cut(), AT + RATE // 1000, RATE)  # 1 ms off

        assert found is not None and not found.passed

    def test_an_ambience_step_is_a_level_failure(self) -> None:
        rng = random.Random(1)  # noqa: S311 - seeded test data, not security
        quiet = [rng.uniform(-0.001, 0.001) for _ in range(N)]
        loud = [rng.uniform(-0.05, 0.05) for _ in range(N)]

        found = measure_join(quiet + loud, AT, RATE)

        assert found is not None and not found.passed and "level step" in found.detail

    def test_silence_passes(self) -> None:
        found = measure_join([0.0] * (2 * N), AT, RATE)

        assert found is not None and found.passed

    def test_too_little_context_is_not_judged(self) -> None:
        assert measure_join(sine(RATE // 100), RATE // 200, RATE) is None

    def test_the_verdict_is_deterministic(self) -> None:
        samples = hard_cut()

        assert measure_join(samples, AT, RATE) == measure_join(samples, AT, RATE)


class TestMixUseCase:
    """The render use case judges every join of the final mix and records what it is."""

    def job(self, samples: tuple[float, ...] | None, *, check: bool = True):  # type: ignore[no-untyped-def]
        from pathlib import Path
        from types import SimpleNamespace

        from media_house.modules.audio_mix_engine.application.create_spec import MixConfig
        from media_house.modules.audio_mix_engine.application.render_mix import _Job
        from media_house.shared.concurrency import JobContext

        asked: list[tuple[int, int]] = []

        class Backend:
            def excerpt(self, path, start, count, rate, cancellation):  # type: ignore[no-untyped-def]
                asked.append((start, count))
                return samples

        owner = SimpleNamespace(_backend=Backend())
        job = _Job(
            owner,
            f.spec_of(),
            None,
            None,
            {},
            MixConfig(check_joins=check),
            "test",  # type: ignore[arg-type]
            JobContext.detached(),
        )
        job.mix_path = Path("mix.wav")
        job._check_joins()
        return job, asked

    def test_a_click_in_the_final_mix_is_a_likely_warning_on_that_join(self) -> None:
        job, asked = self.job(tuple(hard_cut()[AT - RATE // 20 : AT + RATE // 20]))

        [outcome] = job.joins
        assert asked == [(192000 - RATE // 20, RATE // 10)]  # 50 ms either side of 4 s
        assert outcome.kind is JoinKind.CROSSFADE and outcome.checked and outcome.passed is False
        [issue] = job.issues
        assert issue.code == "join_discontinuity" and issue.element_id == outcome.join_id
        assert any(r.stage == "joins" and "1 crossfade" in r.detail for r in job.log)

    def test_a_clean_join_passes(self) -> None:
        job, _ = self.job(tuple(crossfaded()[AT - RATE // 20 : AT + RATE // 20]))

        assert job.joins[0].passed is True and not job.issues

    def test_without_samples_the_join_is_recorded_unchecked(self) -> None:
        job, _ = self.job(None)

        assert not job.joins[0].checked and job.joins[0].passed is None and not job.issues

    def test_the_check_can_be_turned_off(self) -> None:
        job, asked = self.job((0.0,) * (RATE // 10), check=False)

        assert asked == [] and not job.joins[0].checked
