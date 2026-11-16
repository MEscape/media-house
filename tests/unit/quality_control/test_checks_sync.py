"""Local sync and integrity after edits, on synthetic envelopes and plans.

The builder fixture: two dialogue clips of ``rec1`` (source 10-14 s and 20-24 s) joined at 4 s,
their pictures ``v:pA`` / ``v:pB``, music ducked over the whole 8 s, a whoosh effect at the join.
"""

import math
from collections.abc import Callable
from dataclasses import replace
from fractions import Fraction
from pathlib import Path

from media_house.modules.quality_control.application.measure import PreviewMeasurer
from media_house.modules.quality_control.domain import facts as f
from media_house.modules.quality_control.domain.checks_sync import (
    SyncMeasurement,
    check_caption_words,
    check_ducking,
    check_sidecar,
    check_soundtrack,
    check_sync,
    sync_points,
)
from media_house.modules.quality_control.domain.values import Severity
from media_house.shared.concurrency import JobContext
from tests.support.layer6_fakes import FakeAnalyzer
from tests.unit.quality_control.fixtures import GENERIC, clean, codes, one, with_sound

RATE = GENERIC.envelope_rate
LAG = Fraction(GENERIC.join_max_lag_seconds).limit_denominator(1000)
type Level = Callable[[Fraction], float]


def speech(t: Fraction) -> float:
    """A speech-like envelope of the recording: a new level every millisecond."""
    x = math.sin(math.floor(t * RATE) * 12.9898) * 43758.5453
    return 0.05 + (x - math.floor(x))


def heard(
    facts: f.TimelineFacts, *, late: Fraction = Fraction(0), after: Fraction = Fraction(0)
) -> Level:
    """The render's sound: the dialogue where the timeline places it, ``late`` from ``after`` on."""
    sounds = [s for s in facts.sounds if s.role == "dialogue"]

    def level(t: Fraction) -> float:
        if t >= after:
            t -= late
        for s in sounds:
            if s.start <= t < s.end and s.source_in is not None:
                return speech(s.source_in + (t - s.start))
        return 0.0

    return level


def measure(facts: f.TimelineFacts, render: Level) -> list[SyncMeasurement]:
    found = []
    for p in sync_points(facts, GENERIC):
        start = p.start - LAG
        count = round((p.end + LAG - start) * RATE)
        pieces = tuple(
            tuple(
                speech(x.source_start + Fraction(i, RATE))
                for i in range(round((x.source_end - x.source_start) * RATE))
            )
            if x.source_id
            else ()
            for x in p.pieces
        )
        found.append(
            SyncMeasurement(
                p, tuple(render(start + Fraction(i, RATE)) for i in range(count)), pieces
            )
        )
    return found


# --- join-level sync -------------------------------------------------------------------------


def test_the_joins_and_the_late_speech_are_measured_only_on_dialogue() -> None:
    points = sync_points(clean(), GENERIC)

    assert [p.at for p in points] == [Fraction(4), Fraction(15, 2)]
    assert {c for p in points for c in p.clip_ids} <= {"a:aV", "a:aW"}
    assert {x.source_id for p in points for x in p.pieces} == {"rec1"}  # never the whoosh


def test_a_render_in_sync_passes() -> None:
    facts = clean()

    issues, verdict = check_sync(facts, GENERIC, measure(facts, heard(facts)))

    assert issues == []
    assert verdict.startswith("pass: 2 of 2 joins matched")


def test_a_known_offset_is_measured_and_judged() -> None:
    facts = clean()

    late, _ = check_sync(facts, GENERIC, measure(facts, heard(facts, late=Fraction(60, 1000))))
    slight, _ = check_sync(facts, GENERIC, measure(facts, heard(facts, late=Fraction(30, 1000))))
    fine, _ = check_sync(facts, GENERIC, measure(facts, heard(facts, late=Fraction(10, 1000))))

    assert codes(late) == ["audio.join_offset", "audio.join_offset"]
    assert all(i.severity is Severity.CRITICAL and i.blocks_export for i in late)
    assert dict(late[0].measurements)["offset_ms"] == "60"
    assert dict(late[0].measurements)["join_seconds"] == "4.000"
    assert {i.severity for i in slight} == {Severity.MEDIUM}
    assert fine == []


def test_early_sound_and_late_timeline_drift_are_found() -> None:
    facts = clean()

    issues, verdict = check_sync(
        facts, GENERIC, measure(facts, heard(facts, late=Fraction(-50, 1000), after=Fraction(6)))
    )

    offset = one(issues, "audio.join_offset")
    assert "early" in offset.description
    assert dict(offset.measurements)["join_seconds"] == "7.500"
    assert dict(one(issues, "audio.sync_late_drift").measurements)["drift_ms"] == "-50"
    assert verdict.startswith("fail:")


def _slipped(facts: f.TimelineFacts) -> f.TimelineFacts:
    """The second sound placed 120 ms later than its picture for the same recorded moment."""
    return with_sound(facts, "a:aW", source_in=Fraction(20) - Fraction(120, 1000))


def test_an_undeclared_sound_slip_against_its_picture_fails() -> None:
    facts = _slipped(clean())

    issues, _ = check_sync(facts, GENERIC, measure(facts, heard(facts)))

    assert codes(issues) == ["audio.join_offset", "audio.join_offset"]
    assert dict(issues[0].measurements)["linked_offset_ms"] == "120"
    assert dict(issues[0].measurements)["render_lag_ms"] == "0"


def test_a_declared_j_or_l_cut_is_allowed() -> None:
    facts = _slipped(clean())
    declared = replace(
        facts, transitions=tuple(replace(t, kind="l_cut") for t in facts.transitions)
    )

    issues, verdict = check_sync(declared, GENERIC, measure(declared, heard(declared)))

    assert issues == []
    assert verdict.startswith("pass")
    # the declaration does not excuse the render moving the sound on top of it
    moved, _ = check_sync(
        declared, GENERIC, measure(declared, heard(declared, late=Fraction(80, 1000)))
    )
    assert codes(moved) == ["audio.join_offset", "audio.join_offset"]


def test_a_graphics_transient_is_never_scored_as_lip_sync() -> None:
    facts = clean()
    speech_render = heard(facts)

    def whoosh(t: Fraction) -> float:
        return 3.0 if Fraction(39, 10) <= t < Fraction(43, 10) else 0.0

    with_whoosh, _ = check_sync(
        facts, GENERIC, measure(facts, lambda t: speech_render(t) + whoosh(t))
    )
    only_whoosh, verdict = check_sync(facts, GENERIC, measure(facts, whoosh))

    assert with_whoosh == []
    assert only_whoosh == []
    assert verdict.startswith("inconclusive: 0 of 2 joins matched")


def test_the_measurer_reads_render_and_sources_through_the_analyzer() -> None:
    facts = clean()
    analyzer = FakeAnalyzer()
    preview, source = Path("preview.mp4"), Path("rec1.wav")
    analyzer.envelopes = {preview: heard(facts, late=Fraction(60, 1000)), source: speech}
    measurer = PreviewMeasurer(analyzer, None)  # type: ignore[arg-type]

    measured = measurer.sync_envelopes(
        preview,
        sync_points(facts, GENERIC),
        lambda asset: source if asset == "rec1" else None,
        GENERIC,
        JobContext.detached(),
    )
    issues, _ = check_sync(facts, GENERIC, measured)

    assert len(measured) == 2
    assert {dict(i.measurements)["offset_ms"] for i in issues} == {"60"}


# --- captions and subtitles ------------------------------------------------------------------


def _word(index: int, source: float, shown: float, segment: str) -> f.CaptionWordFacts:
    s, t = Fraction(source).limit_denominator(1000), Fraction(shown).limit_denominator(1000)
    return f.CaptionWordFacts(
        "rec1", index, s, s + Fraction(3, 10), t, t + Fraction(3, 10), segment
    )


def _plan(*words: f.CaptionWordFacts, **changes: object) -> f.CaptionPlanFacts:
    side = clean().sidecar
    assert side is not None
    base = f.CaptionPlanFacts("cp", 1, ("edit-1", 1), side.srt, side.vtt, words)
    return replace(base, **changes)  # type: ignore[arg-type]


def test_caption_words_on_retained_speech_pass() -> None:
    plan = _plan(_word(1, 10.5, 0.5, "cap:1"), _word(2, 20.2, 4.2, "cap:2"))

    issues, verdict = check_caption_words(clean(), plan)

    assert issues == []
    assert verdict.startswith("pass")


def test_a_cue_over_removed_audio_fails() -> None:
    # said at 15 s of the recording: the edit plays 10-14 s and 20-24 s
    plan = _plan(_word(1, 10.5, 0.5, "cap:1"), _word(2, 15.0, 4.2, "cap:2"))

    issues, verdict = check_caption_words(clean(), plan)

    issue = one(issues, "captions.over_removed_audio")
    assert issue.severity is Severity.CRITICAL
    assert dict(issue.measurements)["segment_id"] == "cap:2"
    assert issue.start_frame == 105
    assert verdict.startswith("fail")


def test_a_cue_left_at_its_old_place_after_a_cut_fails() -> None:
    plan = _plan(_word(1, 20.2, 5.2, "cap:2"))  # retained, but heard at 4.2 s now

    issues, _ = check_caption_words(clean(), plan)

    assert codes(issues) == ["captions.over_removed_audio"]


def test_a_duplicated_cue_fails() -> None:
    plan = _plan(_word(1, 10.5, 0.5, "cap:1"), _word(1, 10.5, 0.5, "cap:1b"))

    issues, _ = check_caption_words(clean(), plan)

    issue = one(issues, "captions.duplicated")
    assert dict(issue.measurements)["segment_id"] == "cap:1b"


def test_the_current_sidecar_passes_and_a_stale_one_fails() -> None:
    facts = clean()

    current, _ = check_sidecar(facts, _plan())
    older_edit, _ = check_sidecar(facts, _plan(edit=("edit-1", 2)))
    other_text, verdict = check_sidecar(facts, _plan(srt="1\n00:00:00,000 --> 00:00:01,000\nx\n"))
    other_plan, _ = check_sidecar(facts, _plan(plan_id="cp2"))

    assert current == []
    assert codes(older_edit) == ["captions.sidecar_stale"]
    assert "SRT" in other_text[0].description and verdict.startswith("fail")
    assert codes(other_plan) == ["captions.sidecar_stale"]
    assert one(older_edit, "captions.sidecar_stale").blocks_export


# --- music and effects -------------------------------------------------------------------------


def test_a_soundtrack_of_another_edit_or_length_is_stale() -> None:
    facts = clean()
    plan = f.SoundtrackFacts("sp", 3, ("edit-1", 1), Fraction(8))

    assert check_soundtrack(facts, plan)[0] == []
    assert codes(check_soundtrack(facts, replace(plan, edit=("edit-1", 0)))[0]) == [
        "audio.soundtrack_stale"
    ]
    shorter = check_soundtrack(facts, replace(plan, timeline_duration=Fraction(7)))[0]
    assert "7.000 s" in shorter[0].description


def test_speech_under_music_without_ducking_is_found() -> None:
    facts = clean()
    words = _plan(
        _word(1, 10.5, 0.5, "cap:1"), _word(2, 13.0, 3.0, "cap:1"), _word(3, 22.0, 6.0, "cap:2")
    )
    no_duck = replace(facts, instructions=tuple(m for m in facts.instructions if m.kind != "duck"))
    short_duck = replace(
        facts,
        instructions=(f.MixInstructionFacts("duck", Fraction(0), Fraction(5), ("a:music:seg1",)),),
    )

    assert check_ducking(facts, GENERIC, words)[0] == []
    assert check_ducking(facts, GENERIC, _plan())[0] == []  # a dialogue clip without speech
    assert codes(check_ducking(no_duck, GENERIC, words)[0]) == ["audio.ducking_gap"] * 3
    late = one(check_ducking(short_duck, GENERIC, words)[0], "audio.ducking_gap")
    assert late.start_frame == 150
    assert dict(late.measurements)["gap_seconds"] == "0.30"
