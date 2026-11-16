"""Cut review (A09): preview-window math, the kept beat, boundary checks, the preview of the
original recording and the verdict commands sent to the editor."""

from dataclasses import replace
from pathlib import Path

import pytest

from media_house.core.domain import Rational
from media_house.modules.control_center.application.cut_review import (
    adjust_problem,
    kept_beats,
    preview_window,
)
from media_house.modules.editing_intelligence.application.contracts import (
    ReviewVerdict,
    WordSpan,
)
from media_house.shared.concurrency import JobContext
from media_house.shared.errors import Err, Ok
from tests.unit.control_center.cut_review_fakes import Clips, Reviewer, build, item, queue

CTX = JobContext.detached()


# --- the preview window -----------------------------------------------------------------------
def test_the_window_is_the_cut_with_three_seconds_each_side() -> None:
    w = preview_window(10.0, 11.0, 60.0)
    assert (w.start, w.end, w.cut_start, w.cut_end) == (7.0, 14.0, 10.0, 11.0)


def test_the_window_is_clamped_at_the_start_and_the_end_of_the_recording() -> None:
    assert preview_window(1.0, 2.0, 60.0).start == 0.0
    assert preview_window(58.5, 59.5, 60.0).end == 60.0
    assert preview_window(58.5, 59.5, None).end == 62.5  # unknown length: the decoder decides


# --- kept beat and boundary checks --------------------------------------------------------------
def test_the_kept_beat_is_the_rest_of_the_pause_around_the_trim() -> None:
    assert kept_beats(item()) == ((9.6, 10.0), (11.0, 11.3))
    assert kept_beats(item(kind="filler")) == ()
    assert kept_beats(item(words_known=False, words=())) == ()


def test_adjusted_boundaries_must_sit_between_words() -> None:
    pause = item()
    assert adjust_problem(pause, 9.7, 11.2) is None
    assert "inside a word" in (adjust_problem(pause, 9.3, 11.0) or "")
    assert "inside a word" in (adjust_problem(pause, 10.0, 11.5) or "")
    assert "must not remove a word" in (adjust_problem(pause, 8.0, 9.8) or "")
    assert "before the end" in (adjust_problem(pause, 11.0, 10.0) or "")
    assert "whole sentence" in (adjust_problem(item(kind="sentence"), 10.0, 11.0) or "")
    unknown = item(words=(), words_known=False)
    assert adjust_problem(unknown, 9.3, 11.0) is None  # nothing to check against
    filler = item(kind="filler", words=(WordSpan(10.0, 10.4),))
    assert adjust_problem(filler, 10.0, 10.4) is None  # a filler trim removes its word


# --- the facade -------------------------------------------------------------------------------
def test_a_preview_renders_the_window_of_the_original_recording(tmp_path: Path) -> None:
    review, _, _, clips = build(tmp_path)

    result = review.preview(item(), CTX)

    assert isinstance(result, Ok)
    preview = result.value
    ((window, original, proposed),) = clips.rendered
    assert (window.start, window.end, window.cut_start, window.cut_end) == (7.0, 14.0, 10.0, 11.0)
    assert (preview.original, preview.proposed) == (original, proposed)
    assert original.parent == tmp_path and original != proposed
    assert preview.kept == ((9.6, 10.0), (11.0, 11.3)) and len(preview.peaks) == 10


def test_a_preview_near_the_end_uses_what_the_file_really_holds(tmp_path: Path) -> None:
    review, *_ = build(tmp_path, clips=Clips(duration=12.0))

    result = review.preview(item(source_duration=None), CTX)

    assert isinstance(result, Ok) and result.value.window.end == pytest.approx(12.0)


def test_a_missing_decoder_is_an_explicit_unavailable_preview(tmp_path: Path) -> None:
    review, *_ = build(tmp_path, clips=Clips(fail="The sound cannot be decoded: no FFmpeg"))

    assert review.preview(item(), CTX) == Err("The sound cannot be decoded: no FFmpeg")


def test_a_verdict_is_sent_as_the_editor_s_command(tmp_path: Path) -> None:
    review, _, reviewer, _ = build(tmp_path)
    q = queue()

    approved = review.decide(q, item(), ReviewVerdict.APPROVE, CTX)
    adjusted = review.decide(q, item(), ReviewVerdict.ADJUST, CTX, start=9.7, end=11.2)
    restored = review.decide(q, item(), None, CTX)

    assert approved == Ok(3) and adjusted == Ok(3) and restored == Ok(3)
    first, second, third = reviewer.commands
    assert first.plan is q.command and first.key == item().key
    assert first.verdict is ReviewVerdict.APPROVE and first.start is None
    assert second.verdict is ReviewVerdict.ADJUST
    assert (second.start, second.end) == (Rational(97, 10), Rational(56, 5))
    assert third.verdict is None


def test_a_bad_adjustment_or_a_refusal_comes_back_as_a_message(tmp_path: Path) -> None:
    review, _, reviewer, _ = build(tmp_path, reviewer=Reviewer(refuse="not in this plan"))

    inside = review.decide(queue(), item(), ReviewVerdict.ADJUST, CTX, start=9.3, end=11.0)
    refused = review.decide(queue(), item(), ReviewVerdict.REJECT, CTX)

    assert isinstance(inside, Err) and reviewer.commands[0].verdict is ReviewVerdict.REJECT
    assert refused == Err("not in this plan")


def test_recordings_and_queue_come_from_the_contracts(tmp_path: Path) -> None:
    review, queues, _, _ = build(tmp_path)

    assert [r.name for r in review.recordings()] == ["interview"]
    assert review.queue("a1") == Ok(queues.found) and queues.asked == ["a1"]
    assert isinstance(review.preview(replace(item(), asset_id="missing"), CTX), Err)
