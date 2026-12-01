"""Protected material and a person's review of proposed removals (backlog A01, A02).

Protected gaps (heard laughter, speech the transcript missed, a person's KEEP) stay whole unless a
person's SHORTEN authorizes shortening them. A removal that needs review is a proposal: the timeline
keeps playing it until a person approves (or adjusts) it, or the run policy accepts every proposal.
"""

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from media_house.core.domain import Rational
from media_house.modules.editing_intelligence.application.plan_edit import PlanEditCommand
from media_house.modules.editing_intelligence.application.review_edit import (
    ReviewEdit,
    ReviewEditCommand,
)
from media_house.modules.editing_intelligence.domain.facts import AssetEvidence, PauseFact
from media_house.modules.editing_intelligence.domain.model import (
    EditPlan,
    ManualOverride,
    ReviewApproval,
    Trim,
    approval_fingerprint,
)
from media_house.modules.editing_intelligence.domain.profile import CoverWish, EditConfig
from media_house.modules.editing_intelligence.domain.serialization import (
    plan_from_json,
    plan_to_json,
)
from media_house.modules.editing_intelligence.domain.values import (
    Action,
    Executability,
    IssueKind,
    PlacementRole,
    ReviewVerdict,
    TrackKind,
    TrimKind,
)
from media_house.shared.errors import Err, Ok
from tests.support.edit_fakes import Recording, S, Sec, decision, edit, story, talk
from tests.unit.editing_intelligence.test_pacing_input import facts as pacing_facts
from tests.unit.editing_intelligence.test_plan_edit import CTX, Rig

TALKING_HEAD = EditConfig(profile="talking_head")
EVIDENCE = "evidence-1"


def plan_of(
    rec: Recording,
    config: EditConfig = TALKING_HEAD,
    *,
    overrides: tuple[ManualOverride, ...] = (),
    approvals: tuple[ReviewApproval, ...] = (),
    inputs: str = EVIDENCE,
) -> EditPlan:
    sections = [Sec("all", tuple(range(len(rec.spans))), "essential")]
    return edit(
        story(rec, sections, fmt="talking_head"),
        rec,
        config,
        overrides=overrides,
        approvals=approvals,
        inputs_fingerprint=inputs,
    )


def plays(plan: EditPlan, t: float) -> bool:
    """The edit plays this moment of the recording (main sound track)."""
    return any(
        p.source.start.value <= t < p.source.end.value
        for p in plan.track(TrackKind.AUDIO)
        if p.role is PlacementRole.MAIN
    )


def verdict(
    trim_key: str,
    kind: ReviewVerdict,
    *,
    inputs: str = EVIDENCE,
    span: tuple[float, float] | None = None,
) -> ReviewApproval:
    return ReviewApproval(
        key=trim_key,
        verdict=kind,
        fingerprint=approval_fingerprint(trim_key, inputs),
        start=None if span is None else Rational(round(span[0] * 1000), 1000),
        end=None if span is None else Rational(round(span[1] * 1000), 1000),
    )


def unconfirmed() -> Recording:
    """A 2.5 s pause whose silence is not confirmed: its trim needs review."""
    return talk(
        [S("the screen is bright and sharp"), S("it also gets very hot", gap=2.5)], silence=0.4
    )


def only_trim(plan: EditPlan, decision_id: str = "dec:0:u001") -> Trim:
    (trim,) = decision(plan, decision_id).trims
    return trim


# --- A01: protected gaps stay whole ----------------------------------------------------------
def test_a_filler_next_to_laughter_never_cuts_the_laughter_away() -> None:
    rec = talk(
        [
            S("the screen is bright and sharp"),
            S("um it also gets very hot", gap=2.5, event="laughter"),
        ]
    )
    laugh = rec.spans[1][0] - 1.25

    plan = plan_of(rec)

    assert plays(plan, laugh)
    assert plan.decisions_for(Action.REACTION)


def test_only_a_long_protected_pause_is_noted_as_kept_in_full() -> None:
    def notes(gap: float) -> list[str]:
        rec = talk(
            [S("the screen is bright and sharp"), S("it gets hot", gap=gap, event="laughter")]
        )
        st = story(rec, [Sec("all", (0, 1), "essential")], fmt="talking_head")
        plan = edit(st, rec, TALKING_HEAD, pacing=pacing_facts())
        return [n.detail for n in plan.pacing_notes if "kept the full" in n.detail]

    assert notes(2.5) and "laughter" in notes(2.5)[0]
    assert not notes(0.3)  # a tiny gap is not worth a note


def test_speech_the_transcript_missed_stays_in_the_edit() -> None:
    rec = with_missed_speech(talk([S("the screen is bright and sharp"), S("it gets hot", gap=2.5)]))
    a, b = rec.spans[0][1], rec.spans[1][0]

    plan = plan_of(rec)

    assert plays(plan, (a + b) / 2)  # the missed words in the middle of the gap


def test_a_person_s_keep_keeps_the_sentence_and_its_pauses_whole() -> None:
    rec = talk(
        [
            S("the screen is bright and sharp"),
            S("um it also gets very hot", gap=2.5, inner=((2, 2.0),)),
        ]
    )
    keep = ManualOverride(decision_id="dec:0:u001", action=Action.KEEP)

    automatic, kept = plan_of(rec), plan_of(rec, overrides=(keep,))

    assert decision(automatic, "dec:0:u001").trims  # the editor alone would trim it
    assert not decision(kept, "dec:0:u001").trims
    assert len(kept.track(TrackKind.AUDIO)) == 1
    start, end = rec.spans[0][1], rec.spans[1][1]
    assert all(plays(kept, start + k * 0.1) for k in range(int((end - start) / 0.1)))


def test_a_person_s_shorten_authorizes_shortening_a_protected_gap() -> None:
    rec = talk(
        [S("the screen is bright and sharp"), S("it also gets very hot", gap=2.5, event="laughter")]
    )
    laugh = rec.spans[1][0] - 1.25
    shorten = ManualOverride(decision_id="dec:0:u001", action=Action.SHORTEN, note="tighter")

    plan = plan_of(rec, overrides=(shorten,))

    assert not plays(plan, laugh)
    trim = only_trim(plan)
    assert trim.applied and trim.review == "authorized by a person's shorten"
    assert decision(plan, "dec:0:u001").action is Action.SHORTEN


def test_a_person_s_shorten_also_authorizes_cutting_missed_speech() -> None:
    rec = with_missed_speech(talk([S("the screen is bright and sharp"), S("it gets hot", gap=2.5)]))
    a, b = rec.spans[0][1], rec.spans[1][0]
    shorten = ManualOverride(decision_id="dec:0:u001", action=Action.SHORTEN)

    assert not plays(plan_of(rec, overrides=(shorten,)), (a + b) / 2)


def test_a_pause_before_a_payoff_keeps_the_authorized_short_beat() -> None:
    rec = talk(
        [S("the screen is bright and sharp"), S("it also gets very hot", gap=2.5, emphasis=0.9)]
    )

    plan = plan_of(rec)

    trim = only_trim(plan)  # the owner's style: a short beat, not the full pause
    assert trim.applied and trim.executability is Executability.EXECUTABLE
    assert len(plan.track(TrackKind.AUDIO)) == 2


# --- A02: review-only trims are proposals ------------------------------------------------------
def test_an_unconfirmed_trim_is_only_a_proposal_and_the_timeline_keeps_the_pause() -> None:
    rec = unconfirmed()
    gap = (rec.spans[0][1] + rec.spans[1][0]) / 2

    plan = plan_of(rec)

    trim = only_trim(plan)
    assert trim.executability is Executability.NEEDS_REVIEW
    assert not trim.applied and trim.review == ""
    assert decision(plan, "dec:0:u001").action is Action.KEEP
    assert len(plan.track(TrackKind.AUDIO)) == 1 and plays(plan, gap)
    assert any("proposals" in i.detail for i in plan.issues if i.kind is IssueKind.PACING)


def test_an_approved_trim_runs() -> None:
    rec = unconfirmed()
    key = only_trim(plan_of(rec)).key

    plan = plan_of(rec, approvals=(verdict(key, ReviewVerdict.APPROVE),))

    trim = only_trim(plan)
    assert trim.applied and trim.review == "approved by a person" and trim.key == key
    assert decision(plan, "dec:0:u001").action is Action.SHORTEN
    assert decision(plan, "dec:0:u001").executability is Executability.EXECUTABLE
    assert len(plan.track(TrackKind.AUDIO)) == 2


def test_a_rejected_trim_keeps_the_material_and_is_no_longer_pending() -> None:
    rec = unconfirmed()
    key = only_trim(plan_of(rec)).key

    plan = plan_of(rec, approvals=(verdict(key, ReviewVerdict.REJECT),))

    trim = only_trim(plan)
    assert not trim.applied and trim.review == "rejected by a person"
    assert len(plan.track(TrackKind.AUDIO)) == 1
    assert not any("proposals" in i.detail for i in plan.issues)


def test_an_adjusted_trim_runs_with_the_person_s_boundaries() -> None:
    rec = unconfirmed()
    key = only_trim(plan_of(rec)).key
    a = rec.spans[0][1] + 0.5
    b = rec.spans[1][0] - 0.4

    plan = plan_of(rec, approvals=(verdict(key, ReviewVerdict.ADJUST, span=(a, b)),))

    trim = only_trim(plan)
    assert trim.applied and trim.review == "boundaries adjusted by a person"
    assert trim.key == key and trim.proposed is not None
    assert trim.range.start.value == pytest.approx(a) and trim.range.end.value == pytest.approx(b)
    first, second = plan.track(TrackKind.AUDIO)
    assert first.source.end.value == pytest.approx(a)
    assert second.source.start.value == pytest.approx(b)


def test_a_stale_approval_is_ignored_and_reported() -> None:
    rec = unconfirmed()
    key = only_trim(plan_of(rec)).key
    stale = verdict(key, ReviewVerdict.APPROVE, inputs="older-evidence")
    nowhere = verdict("a1:1/1-2/1:pause", ReviewVerdict.APPROVE)

    plan = plan_of(rec, approvals=(stale, nowhere))

    assert not only_trim(plan).applied
    reported = {
        i.subject: i.detail for i in plan.issues if i.kind is IssueKind.MANUAL_OVERRIDE_RISK
    }
    assert "the evidence changed" in reported[key]
    assert "no proposed removal" in reported["a1:1/1-2/1:pause"]


def test_the_run_policy_reproduces_the_old_behaviour_with_provenance() -> None:
    rec = unconfirmed()
    key = only_trim(plan_of(rec)).key
    approved = plan_of(rec, approvals=(verdict(key, ReviewVerdict.APPROVE),))

    plan = plan_of(rec, replace(TALKING_HEAD, accept_review_trims=True))

    trim = only_trim(plan)
    assert trim.applied and trim.review == "accepted by run policy"
    assert decision(plan, "dec:0:u001").executability is Executability.NEEDS_REVIEW
    assert [p.source for p in plan.placements] == [p.source for p in approved.placements]
    profile = TALKING_HEAD.resolve("talking_head")
    assert TALKING_HEAD.fingerprint(profile) != replace(
        TALKING_HEAD, accept_review_trims=True
    ).fingerprint(profile)


def test_a_rejected_cut_does_not_stop_a_later_overlapping_cut_from_running() -> None:
    # the filler cut (from before the pause to after "um") overlaps the pause cut and wins
    rec = talk(
        [
            S("the screen is bright and sharp"),
            S("um it also gets very hot", gap=2.5, inner=((0, 0.5),)),
        ]
    )
    pause_middle = rec.spans[0][1] + 1.25
    automatic = decision(plan_of(rec), "dec:0:u001").trims
    filler = next(t for t in automatic if t.kind is TrimKind.FILLER)
    assert filler.applied and not any(t.kind is TrimKind.PAUSE for t in automatic)

    plan = plan_of(rec, approvals=(verdict(filler.key, ReviewVerdict.REJECT),))

    trims = decision(plan, "dec:0:u001").trims
    assert any(t.kind is TrimKind.FILLER and not t.applied for t in trims)
    assert any(t.kind is TrimKind.PAUSE and t.applied for t in trims)  # the long pause still goes
    assert not plays(plan, pause_middle)


# --- A02: whole-sentence cuts -----------------------------------------------------------------
def review_cut() -> Recording:
    return talk(
        [
            S("the screen is bright and sharp"),
            S("as I said the screen is bright", repeats="nothing_new"),
            S("the speaker is loud"),
        ]
    )


def cut_plan(rec: Recording, **kw: Any) -> EditPlan:
    sections = [
        Sec("a", (0,), "essential"),
        Sec("b", (1,), "optional"),
        Sec("c", (2,), "essential"),
    ]
    return edit(story(rec, sections, fmt="talking_head"), rec, TALKING_HEAD, **kw)


def test_an_approved_cut_runs_and_a_pending_one_keeps_playing() -> None:
    rec = review_cut()
    pending = cut_plan(rec, inputs_fingerprint=EVIDENCE)
    proposal = decision(pending, "dec:0:u001")
    assert proposal.proposal is Action.CUT and proposal.review_key is not None
    middle = sum(rec.spans[1]) / 2
    assert plays(pending, middle)

    approved = cut_plan(
        rec,
        inputs_fingerprint=EVIDENCE,
        approvals=(verdict(proposal.review_key, ReviewVerdict.APPROVE),),
    )

    cut = decision(approved, "dec:0:u001")
    assert cut.action is Action.CUT and cut.review == "approved by a person"
    assert not plays(approved, middle)


# --- storage -----------------------------------------------------------------------------------
def test_a_plan_stored_before_review_existed_still_reads_with_every_trim_applied() -> None:
    plan = plan_of(talk([S("the screen is bright and sharp"), S("it gets hot", gap=2.5)]))
    document = json.loads(plan_to_json(plan))
    for d in document["decisions"]:
        del d["proposal"], d["review"]
        for t in d["trims"]:
            del t["applied"], t["review"], t["proposed"]
    del document["approvals"], document["provenance"]["inputs_fingerprint"]

    old = plan_from_json(json.dumps(document))

    assert old.decisions and all(t.applied for d in old.decisions for t in d.trims)
    assert any(d.trims for d in old.decisions)
    assert old.provenance.inputs_fingerprint == "" and old.approvals == ()


def test_verdicts_survive_storage() -> None:
    rec = unconfirmed()
    key = only_trim(plan_of(rec)).key
    plan = plan_of(rec, approvals=(verdict(key, ReviewVerdict.ADJUST, span=(5.0, 6.0)),))

    assert plan_from_json(plan_to_json(plan)) == plan


# --- the use case ------------------------------------------------------------------------------
def test_a_verdict_is_recorded_by_replanning_and_restoring_forgets_it(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    config = EditConfig(profile="talking_head")
    first = rig.plan(config=config)
    trim = next(t for d in first.plan.decisions for t in d.trims)
    reviewer = ReviewEdit(rig.edit)
    command = ReviewEditCommand(
        plan=rig_command(config), key=trim.key, verdict=ReviewVerdict.REJECT, note="keep it"
    )

    rejected = reviewer.execute(command, CTX)
    carried = rig.plan(config=config)
    restored = reviewer.execute(replace(command, verdict=None), CTX)

    assert isinstance(rejected, Ok) and rejected.value.created
    assert rejected.value.plan.plan_version == first.plan.plan_version + 1
    assert rejected.value.plan.supersedes == first.asset.id
    (stored,) = rejected.value.plan.approvals
    assert stored.key == trim.key and stored.note == "keep it"
    assert stored.fingerprint == approval_fingerprint(
        trim.key, first.plan.provenance.inputs_fingerprint
    )
    assert not next(t for d in rejected.value.plan.decisions for t in d.trims).applied
    assert not carried.created and carried.plan == rejected.value.plan  # carried forward
    assert isinstance(restored, Ok) and restored.value.plan.approvals == ()
    assert next(t for d in restored.value.plan.decisions for t in d.trims).applied


def test_a_verdict_on_an_unknown_removal_or_a_bad_adjustment_is_refused(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    config = EditConfig(profile="talking_head")
    first = rig.plan(config=config)
    trim = next(t for d in first.plan.decisions for t in d.trims)
    reviewer = ReviewEdit(rig.edit)
    base = ReviewEditCommand(plan=rig_command(config), key=trim.key, verdict=ReviewVerdict.ADJUST)

    unknown = reviewer.execute(replace(base, key="a1:1/1-2/1:pause"), CTX)
    backwards = reviewer.execute(replace(base, start=Rational(9, 1), end=Rational(8, 1)), CTX)
    nothing_to_restore = reviewer.execute(replace(base, verdict=None), CTX)

    assert isinstance(unknown, Err) and isinstance(backwards, Err)
    assert isinstance(nothing_to_restore, Err)


def rig_command(config: EditConfig) -> PlanEditCommand:
    return PlanEditCommand(("a1",), config=config)


# --- helpers -----------------------------------------------------------------------------------
def with_missed_speech(rec: Recording) -> Recording:
    """The gap before the second sentence holds 0.6 s of speech the transcript has no words for."""
    a, b = rec.spans[0][1], rec.spans[1][0]
    middle = (a + b) / 2
    audio = rec.audio
    pauses = tuple(
        replace(p, speech=((middle - 0.3, middle + 0.3),), silence_ratio=0.75)
        if p.start <= a + 0.01 and p.end >= b - 0.01
        else p
        for p in audio.pauses
    )
    if not any(p.speech for p in pauses):
        pauses = (
            *pauses,
            PauseFact(start=a, end=b, silence_ratio=0.75, speech=((middle - 0.3, middle + 0.3),)),
        )
    evidence: AssetEvidence = replace(rec.evidence, audio=replace(audio, pauses=pauses))
    return Recording(evidence, rec.spans)


def source_at(plan: EditPlan, t: float) -> float:
    """The recording's time the main picture shows at timeline time ``t``."""
    clip = next(
        m
        for m in plan.track(TrackKind.VIDEO)
        if m.timeline_start.value - 1e-6 <= t < m.timeline_end.value - 1e-6
    )
    return clip.source.start.value + (t - clip.timeline_start.value)


def test_covers_follow_only_the_pieces_that_run() -> None:
    rec = unconfirmed()
    a, b = rec.spans[0][1], rec.spans[1][0]
    wish = CoverWish(
        footage_asset_id="a1",
        over_asset_id="a1",
        over_start=a + 0.2,
        over_end=b - 0.2,
        footage_start=0.0,
        max_seconds=1.5,
    )
    config = replace(TALKING_HEAD, cover_wishes=(wish,))
    key = only_trim(plan_of(rec)).key

    pending = plan_of(rec, config)
    approved = plan_of(rec, config, approvals=(verdict(key, ReviewVerdict.APPROVE),))

    # the pause still plays: the cover sits where it was asked
    (cover,) = [p for p in pending.placements if p.role is PlacementRole.COVER]
    assert source_at(pending, cover.timeline_start.value) == pytest.approx(a + 0.2, abs=0.05)
    # the approved trim removed most of the pause: the cover follows the pieces that run
    removed = only_trim(approved).range
    covers = [p for p in approved.placements if p.role is PlacementRole.COVER]
    assert covers
    for c in covers:
        at = source_at(approved, c.timeline_start.value)
        assert not removed.start.value <= at < removed.end.value
