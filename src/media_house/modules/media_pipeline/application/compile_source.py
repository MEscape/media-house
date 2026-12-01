"""The edit as the timeline compiler's own input: the one place that maps it for Layer 5.

Layer 5 modules never import the ``EditPlan`` (editing's allowlist); like every Layer 4 module
the compiler owns a narrow ``TimelineSource``. Placements keep everything a timeline needs that
the neutral Layer 4 view drops: the audio behaviour, fades, the picture/sound link, the declared
frame counts and the framing recommendations by id. Without an edit (no speech path) the
recording is one clip, timeline = source, speed 1.
"""

from media_house.modules.edit_plan_compiler.application.contracts import (
    EditRef,
    FramingRef,
    SourceBridge,
    SourceClip,
    SourceSection,
    TimelineSource,
)
from media_house.modules.editing_intelligence.application.contracts import (
    Action,
    EditPlan,
    Executability,
    Origin,
    TrackKind,
)
from media_house.modules.media_pipeline.application.edit_view import (
    EditView,
    fr,
    is_bookend,
    rat,
)


def timeline_source(view: EditView, plan: EditPlan | None) -> TimelineSource:
    if plan is None:
        clips = tuple(
            SourceClip(
                clip_id=c.clip_id,
                asset_id=c.asset_id,
                source_start=c.source_start,
                source_end=c.source_end,
                timeline_start=c.timeline_start,
                timeline_duration=rat(fr(c.source_end) - fr(c.source_start)),
                picture=c.picture,
                layer=c.layer,
                audio=c.audio,
                section_id=c.section_id,
                beat_id=c.beat_id,
                bookend=c.bookend,
            )
            for c in view.clips
        )
        edit = None
    else:
        clips = tuple(
            SourceClip(
                clip_id=p.placement_id,
                asset_id=p.source.asset_id,
                source_start=p.source.start,
                source_end=p.source.end,
                timeline_start=p.timeline_start,
                timeline_duration=p.timeline_duration,
                picture=p.track is TrackKind.VIDEO,
                layer=p.layer,
                audio=p.audio.value,
                section_id=p.section_id,
                beat_id=p.beat_id,
                start_frame=p.start_frame,
                duration_frames=p.duration_frames,
                fade_in=p.fade_in,
                fade_out=p.fade_out,
                linked=p.linked,
                reuse_of=p.reuse_of,
                bookend=is_bookend(p.decision_ids),
                framing=tuple(
                    FramingRef(
                        recommendation_id=f.recommendation_id,
                        analysis_id=f.analysis_id,
                        target=f.target,
                        strategy=f.strategy,
                        executable=f.executable,
                        source_start=f.start,
                        source_end=f.end,
                    )
                    for f in p.framing
                ),
            )
            for p in plan.placements
        )
        edit = EditRef(edit_plan_id=plan.edit_plan_id, plan_version=plan.plan_version)
    return TimelineSource(
        edit=edit,
        project_id=view.project_id,
        anchor_asset_id=view.anchor_asset_id,
        frame_rate=view.frame_rate,
        frame_rate_assumed=view.frame_rate_assumed,
        duration=view.duration,
        story_format=view.story_format,
        clips=clips,
        sections=tuple(
            SourceSection(
                section_id=s.section_id,
                order=s.order,
                label=s.label,
                timeline_start=s.timeline_start,
                timeline_end=s.timeline_end,
            )
            for s in view.sections
        ),
        bridges=tuple(
            SourceBridge(
                bridge_id=b.bridge_id, kind=b.kind, audio_at=b.audio_at, picture_at=b.picture_at
            )
            for b in view.bridges
        ),
        pending_proposals=0 if plan is None else _pending(plan),
        unapproved_edits=() if plan is None else _unapproved(plan),
    )


def _pending(plan: EditPlan) -> int:
    """Removals the plan only proposes: its placements still play their material."""
    return sum(
        (d.proposal is not None and not d.review)
        + sum(not t.applied and not t.review for t in d.trims)
        for d in plan.decisions
    )


def _unapproved(plan: EditPlan) -> tuple[str, ...]:
    """Removals the placements execute that needed review and that nobody settled (a person's
    verdict, a person's shorten or the run policy). A plan made before review existed applied
    every trim and cut: compiling it would run them unchecked."""
    out: list[str] = []
    for d in plan.decisions:
        if (
            d.action is Action.CUT
            and d.origin is Origin.AUTOMATIC
            and d.executability is Executability.NEEDS_REVIEW
            and not d.review
        ):
            out.append(f"{d.decision_id}: the cut was not approved")
        out.extend(
            f"{d.decision_id}: the trim {t.key} was not approved"
            for t in d.trims
            if t.applied and t.executability is not Executability.EXECUTABLE and not t.review
        )
    return tuple(out)


__all__ = ["timeline_source"]
