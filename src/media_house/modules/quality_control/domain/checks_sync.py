"""Local sync and integrity of an edited timeline and its render.

Global stream offsets and durations (``checks_render``) cannot see one join whose sound slid
against its picture, a caption left over removed speech, a stale subtitle file or a soundtrack
laid out for an earlier cut. These checks look locally:

* every speech join of the render (bounded, always the first and the last): the render's sound
  envelope around the join is matched with the source dialogue the timeline places there
  (normalised cross-correlation within ``join_max_lag_seconds``). Only DIALOGUE clips are
  correlated, so a graphics whoosh or a sound effect is never scored as lip sync. A J/L cut the
  timeline declares may hold its sound off its picture; any other offset between a sound and its
  linked picture counts against sync;
* the offset of the last joins against the first ones (late-timeline drift);
* every caption word maps to retained dialogue at its own place, once per retained use;
* the subtitle sidecar is the one of the caption plan of the current edit;
* the soundtrack plan was laid out for the current edit and duration, and ducking covers the
  speech under music.

Pure: the envelopes are decoded by the application through the shared analyzer and handed in.
Each check returns its findings and a verdict line (``pass`` / ``warn`` / ``fail`` with evidence).
"""

import math
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from itertools import pairwise
from operator import mul
from statistics import median

from media_house.modules.quality_control.domain.classify import make_issue
from media_house.modules.quality_control.domain.facts import (
    CaptionPlanFacts,
    CaptionWordFacts,
    ClipFacts,
    SoundFacts,
    SoundtrackFacts,
    TimelineFacts,
)
from media_house.modules.quality_control.domain.model import QualityIssue
from media_house.modules.quality_control.domain.profile import QualityProfile
from media_house.modules.quality_control.domain.values import Severity

#: Kinds a timeline uses to declare that a sound is meant to run off its picture.
SPLIT_EDITS = frozenset({"j_cut", "l_cut"})
_SPEECH = "dialogue"
_CAPTIONED = frozenset({"dialogue", "production"})

type Interval = tuple[Fraction, Fraction]


def _exact(value: float) -> Fraction:
    return Fraction(value).limit_denominator(1000)


def _verdict(issues: Sequence[QualityIssue], detail: str) -> str:
    if any(i.severity in (Severity.CRITICAL, Severity.HIGH) for i in issues):
        return f"fail: {detail}"
    return f"warn: {detail}" if issues else f"pass: {detail}"


def _s(value: Fraction) -> str:
    return f"{float(value):.3f} s"


# --- join-level sync -------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Piece:
    """A stretch of the expected dialogue: ``source_id`` played from ``source_start`` at
    ``speed`` (``source_id`` ``None``: no dialogue there, silence is expected)."""

    timeline_start: Fraction
    timeline_end: Fraction
    source_id: str | None
    source_start: Fraction
    speed: Fraction = Fraction(1)

    @property
    def source_end(self) -> Fraction:
        return self.source_start + (self.timeline_end - self.timeline_start) * self.speed


@dataclass(frozen=True, slots=True)
class SyncPoint:
    """One place of the render to measure: a speech join (or the late end of the speech)."""

    at: Fraction
    #: The window of the timeline compared with the source.
    start: Fraction
    end: Fraction
    pieces: tuple[Piece, ...]
    clip_ids: tuple[str, ...]
    #: How much later (+) the sound is placed than its linked picture for the same moment of
    #: the recording (0 for an ordinary linked cut).
    linked_offset: Fraction
    #: A J/L cut the timeline declares here: the linked offset is meant.
    declared: bool
    picture_ids: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class SyncMeasurement:
    point: SyncPoint
    #: The render's envelope over ``[start - max lag, end + max lag)``.
    render: tuple[float, ...]
    #: The source envelope of each piece (empty for a silent piece).
    pieces: tuple[tuple[float, ...], ...]


def speech_sounds(timeline: TimelineFacts) -> tuple[SoundFacts, ...]:
    return tuple(
        sorted(
            (
                s
                for s in timeline.sounds
                if s.enabled and s.role == _SPEECH and s.source_id and s.source_in is not None
            ),
            key=lambda s: (s.start, s.clip_id),
        )
    )


def _spread[T](items: Sequence[T], limit: int) -> list[T]:
    """At most ``limit`` items, evenly spread, always the first and the last."""
    if len(items) <= limit:
        return list(items)
    if limit < 2:
        return list(items[-1:])
    picks = sorted({round(i * (len(items) - 1) / (limit - 1)) for i in range(limit)})
    return [items[i] for i in picks]


def _pieces(sounds: Sequence[SoundFacts], start: Fraction, end: Fraction) -> tuple[Piece, ...]:
    out: list[Piece] = []
    t = start
    while t < end:
        here = next((s for s in sounds if s.start <= t < s.end), None)
        if here is None or here.source_in is None:
            following = [s.start for s in sounds if s.start > t]
            stop = min([*following, end])
            out.append(Piece(t, stop, None, Fraction(0)))
        else:
            stop = min(here.end, end)
            source = here.source_in + (t - here.start) * here.speed
            out.append(Piece(t, stop, here.source_id, source, here.speed))
        t = stop
    return tuple(out)


def _linked(timeline: TimelineFacts, sound: SoundFacts) -> tuple[Fraction, ClipFacts | None]:
    picture = timeline.clip(sound.video_link) if sound.video_link else None
    if (
        picture is None
        or picture.original_in is None
        or sound.source_in is None
        or picture.original_asset_id not in (sound.original_asset_id, sound.source_id)
    ):
        return Fraction(0), picture
    offset = (sound.start - sound.source_in) - (
        timeline.seconds(picture.start_frame) - picture.original_in
    )
    # the picture sits on the frame grid, the sound on samples: half a frame is that rounding
    if abs(offset) * 2 <= 1 / timeline.settings.fps:
        return Fraction(0), picture
    return offset, picture


def _declared(timeline: TimelineFacts, ids: set[str]) -> bool:
    return any(
        t.kind in SPLIT_EDITS and {t.from_clip, t.to_clip} & ids for t in timeline.transitions
    ) or any(m.kind in SPLIT_EDITS and set(m.clip_ids) & ids for m in timeline.instructions)


def sync_points(timeline: TimelineFacts, profile: QualityProfile) -> tuple[SyncPoint, ...]:
    """Where to measure: every join between abutting dialogue clips and the last second of the
    speech (late drift), spread to at most ``max_join_measurements``."""
    sounds = speech_sounds(timeline)
    if not sounds:
        return ()
    frame = 1 / timeline.settings.fps
    window = _exact(profile.join_window_seconds)
    lag = _exact(profile.join_max_lag_seconds)
    duration = timeline.seconds(timeline.settings.duration_frames)
    anchors = [(b.start, b) for a, b in pairwise(sounds) if abs(b.start - a.end) <= frame]
    last = max(sounds, key=lambda s: (s.end, s.clip_id))
    late = max(last.start, last.end - window)
    if not anchors or late - anchors[-1][0] > window:
        anchors.append((late, last))
    points: list[SyncPoint] = []
    for at, sound in _spread(anchors, profile.max_join_measurements):
        start, end = max(at - window, lag), min(at + window, duration)
        if end - start < window / 2:
            continue
        pieces = _pieces(sounds, start, end)
        if all(p.source_id is None for p in pieces):
            continue
        offset, picture = _linked(timeline, sound)
        ids = {sound.clip_id, *((sound.video_link,) if sound.video_link else ())}
        points.append(
            SyncPoint(
                at=at,
                start=start,
                end=end,
                pieces=pieces,
                clip_ids=(sound.clip_id,),
                linked_offset=offset,
                declared=offset != 0 and _declared(timeline, ids),
                picture_ids=(picture.clip_id,) if picture else (),
            )
        )
    return tuple(points)


def _fit(values: Sequence[float], count: int) -> list[float]:
    """``count`` values: resampled to that length (a piece at another speed), zeros if none."""
    if not values:
        return [0.0] * count
    if len(values) == count:
        return list(values)
    return [values[min(len(values) - 1, i * len(values) // count)] for i in range(count)]


def expected_envelope(measured: SyncMeasurement, rate: int) -> list[float]:
    out: list[float] = []
    for piece, values in zip(measured.point.pieces, measured.pieces, strict=True):
        count = round(piece.timeline_end * rate) - round(piece.timeline_start * rate)
        out.extend(_fit(values if piece.source_id else (), count))
    return out


def correlate(
    render: Sequence[float], expected: Sequence[float], max_lag: int
) -> tuple[int, float] | None:
    """The lag (render samples late, + ) at which the render best matches ``expected``, and the
    normalised correlation there. ``render`` covers ``expected`` plus ``max_lag`` on each side.
    ``None`` when ``expected`` is flat (silence: nothing to match). Ties go to the smaller lag."""
    n = len(expected)
    if n < 2:
        return None
    mean = sum(expected) / n
    centred = [x - mean for x in expected]
    norm = math.sqrt(sum(x * x for x in centred))
    if norm <= 1e-12:
        return None
    padded = [*render, *([0.0] * max(0, n + 2 * max_lag - len(render)))]
    best: tuple[int, float] | None = None
    for k in sorted(range(-max_lag, max_lag + 1), key=lambda k: (abs(k), k)):
        segment = padded[max_lag + k : max_lag + k + n]
        total = sum(segment)
        spread = sum(x * x for x in segment) - total * total / n
        if spread <= 1e-18:
            continue
        score = sum(map(mul, centred, segment)) / (norm * math.sqrt(spread))
        if best is None or score > best[1] + 1e-12:
            best = (k, score)
    return best


@dataclass(frozen=True, slots=True)
class _Scored:
    point: SyncPoint
    #: Sound against picture as seen in the render, the declared J/L offset taken out.
    error: Fraction
    render_lag: Fraction
    correlation: float


def check_sync(
    timeline: TimelineFacts, profile: QualityProfile, measured: Sequence[SyncMeasurement]
) -> tuple[list[QualityIssue], str]:
    rate = profile.envelope_rate
    max_lag = round(profile.join_max_lag_seconds * rate)
    fail = max(1 / float(timeline.settings.fps), profile.join_sync_fail_seconds)
    warn = profile.join_sync_warn_seconds
    scored: list[_Scored] = []
    for m in measured:
        found = correlate(m.render, expected_envelope(m, rate), max_lag)
        if found is None or found[1] < profile.join_min_correlation:
            continue
        lag = Fraction(found[0], rate)
        held = Fraction(0) if m.point.declared else m.point.linked_offset
        scored.append(_Scored(m.point, lag + held, lag, found[1]))
    issues: list[QualityIssue] = []
    for s in scored:
        off = abs(float(s.error))
        if off <= warn:
            continue
        p = s.point
        issues.append(
            make_issue(
                timeline,
                "audio.join_offset",
                f"At {_s(p.at)} the speech is heard {off * 1000:.0f} ms "
                f"{'late' if s.error > 0 else 'early'} against its picture.",
                severity=None if off > fail else Severity.MEDIUM,
                confidence=min(0.95, s.correlation),
                start_frame=timeline.frame_at(p.start),
                end_frame=timeline.frame_at(p.end),
                clips=tuple(c for c in (timeline.clip(i) for i in p.picture_ids) if c),
                key=f"{float(p.at):.3f}",
                evidence=(
                    f"render sound {float(s.render_lag) * 1000:+.0f} ms against the source "
                    f"dialogue placed there (correlation {s.correlation:.2f})",
                    f"sound placed {float(p.linked_offset) * 1000:+.0f} ms against its picture"
                    + (" (declared J/L cut)" if p.declared else ""),
                ),
                measurements=(
                    ("join_seconds", f"{float(p.at):.3f}"),
                    ("offset_ms", f"{float(s.error) * 1000:.0f}"),
                    ("render_lag_ms", f"{float(s.render_lag) * 1000:.0f}"),
                    ("linked_offset_ms", f"{float(p.linked_offset) * 1000:.0f}"),
                    ("correlation", f"{s.correlation:.2f}"),
                    ("sound_clips", ",".join(p.clip_ids)),
                ),
            )
        )
    late = min(profile.late_joins, len(scored) // 2)
    drift = 0.0
    if late:
        drift = float(
            median(s.error for s in scored[-late:]) - median(s.error for s in scored[:late])
        )
        if abs(drift) > warn:
            first, last = scored[0].point, scored[-1].point
            issues.append(
                make_issue(
                    timeline,
                    "audio.sync_late_drift",
                    f"The sound drifts {drift * 1000:+.0f} ms against the picture between "
                    f"{_s(first.at)} and {_s(last.at)}.",
                    severity=None if abs(drift) > fail else Severity.MEDIUM,
                    confidence=min(0.95, min(s.correlation for s in scored)),
                    start_frame=timeline.frame_at(first.at),
                    end_frame=timeline.frame_at(last.at),
                    key="drift",
                    measurements=(
                        ("drift_ms", f"{drift * 1000:.0f}"),
                        ("late_joins", str(late)),
                    ),
                )
            )
    worst = max(scored, key=lambda s: abs(s.error), default=None)
    detail = f"{len(scored)} of {len(measured)} joins matched"
    if worst is not None:
        detail += f", largest offset {float(worst.error) * 1000:+.0f} ms at {_s(worst.point.at)}"
    if late:
        detail += f", late drift {drift * 1000:+.0f} ms"
    if len(scored) < len(measured):
        detail += f"; {len(measured) - len(scored)} not scored (silence or no clear match)"
    if not scored:  # nothing matched the dialogue: no sync was shown, none is claimed
        return issues, f"inconclusive: {detail}"
    return issues, _verdict(issues, detail)


# --- captions --------------------------------------------------------------------------------


def _homes(
    word: CaptionWordFacts, sounds: Sequence[SoundFacts], frame: Fraction
) -> list[SoundFacts]:
    found = []
    for s in sounds:
        out = s.source_out()
        if (
            s.source_in is not None
            and out is not None
            and word.asset_id in (s.source_id, s.original_asset_id)
            and s.source_in - frame <= word.source_start
            and word.source_end <= out + frame
        ):
            found.append(s)
    return found


def check_caption_words(
    timeline: TimelineFacts, plan: CaptionPlanFacts
) -> tuple[list[QualityIssue], str]:
    """Each caption word is shown where its retained dialogue is heard, and a spoken word is
    captioned no more often than the edit plays it."""
    frame = 1 / timeline.settings.fps
    sounds = [
        s for s in timeline.sounds if s.enabled and s.role in _CAPTIONED and s.source_in is not None
    ]
    misplaced: dict[str, list[CaptionWordFacts]] = defaultdict(list)
    uses: Counter[tuple[str, int]] = Counter()
    allowed: dict[tuple[str, int], int] = {}
    for w in plan.words:
        homes = _homes(w, sounds, frame)
        key = (w.asset_id, w.transcript_index)
        uses[key] += 1
        # a picture's sound and its dialogue copy at one place are one use
        places = {
            timeline.frame_at(t) for s in homes if (t := s.to_timeline(w.source_start)) is not None
        }
        allowed[key] = len(places)
        if not any(abs(timeline.frame_at(w.timeline_start) - p) <= 1 for p in places):
            misplaced[w.segment_id].append(w)
    issues: list[QualityIssue] = []
    for segment_id, words in misplaced.items():
        start = min(w.timeline_start for w in words)
        end = max(w.timeline_end for w in words)
        issues.append(
            make_issue(
                timeline,
                "captions.over_removed_audio",
                f"Caption {segment_id} shows {len(words)} word(s) at {_s(start)}-{_s(end)} "
                "where the edit does not play that speech.",
                start_frame=timeline.frame_at(start),
                end_frame=timeline.frame_at(end),
                key=segment_id,
                evidence=tuple(
                    f"word {w.asset_id}:{w.transcript_index} said at {_s(w.source_start)} "
                    f"of the source, shown at {_s(w.timeline_start)}"
                    for w in words[:5]
                ),
                measurements=(("segment_id", segment_id), ("words", str(len(words)))),
            )
        )
    seen: set[tuple[str, int]] = set()
    flagged: set[str] = set()
    for w in plan.words:
        key = (w.asset_id, w.transcript_index)
        if uses[key] > max(1, allowed[key]) and key in seen and w.segment_id not in flagged:
            flagged.add(w.segment_id)
            issues.append(
                make_issue(
                    timeline,
                    "captions.duplicated",
                    f"Caption {w.segment_id} at {_s(w.timeline_start)} repeats a word that is "
                    f"captioned {uses[key]} times but played {allowed[key]} time(s).",
                    start_frame=timeline.frame_at(w.timeline_start),
                    end_frame=timeline.frame_at(w.timeline_end),
                    key=w.segment_id,
                    measurements=(
                        ("segment_id", w.segment_id),
                        ("word", f"{w.asset_id}:{w.transcript_index}"),
                        ("captioned", str(uses[key])),
                        ("played", str(allowed[key])),
                    ),
                )
            )
        seen.add(key)
    detail = f"{len(plan.words)} caption words of plan {plan.plan_id} v{plan.plan_version}"
    return issues, _verdict(issues, detail)


def _edit_name(edit: tuple[str, int] | None) -> str:
    return f"edit {edit[0]} v{edit[1]}" if edit else "no edit"


def check_sidecar(
    timeline: TimelineFacts, plan: CaptionPlanFacts
) -> tuple[list[QualityIssue], str]:
    """The subtitle files are those of the caption plan of the edit this timeline is for."""
    reasons: list[str] = []
    if plan.edit != timeline.edit:
        reasons.append(
            f"the caption plan v{plan.plan_version} was made for {_edit_name(plan.edit)}, "
            f"the timeline is for {_edit_name(timeline.edit)}"
        )
    side = timeline.sidecar
    if side is None:
        if plan.srt or plan.vtt:
            reasons.append("the timeline carries no subtitle file, the caption plan has one")
    else:
        if side.source_plan_id != plan.plan_id:
            reasons.append(
                f"the subtitle file comes from caption plan {side.source_plan_id}, "
                f"the current one is {plan.plan_id}"
            )
        for name, carried, planned in (("SRT", side.srt, plan.srt), ("VTT", side.vtt, plan.vtt)):
            if carried != planned:
                reasons.append(f"the {name} text differs from the caption plan's")
    issues = []
    if reasons:
        issues.append(
            make_issue(
                timeline,
                "captions.sidecar_stale",
                "The subtitles do not belong to the current edit: " + "; ".join(reasons) + ".",
                evidence=tuple(reasons),
                measurements=(
                    ("caption_plan", plan.plan_id),
                    ("sidecar_plan", side.source_plan_id if side else ""),
                ),
            )
        )
    what = "subtitle file" if side else "no subtitle file"
    return issues, _verdict(issues, f"{what} against caption plan {plan.plan_id}")


# --- music and effects -------------------------------------------------------------------------


def check_soundtrack(
    timeline: TimelineFacts, plan: SoundtrackFacts
) -> tuple[list[QualityIssue], str]:
    reasons: list[str] = []
    if plan.edit != timeline.edit:
        reasons.append(
            f"the soundtrack plan v{plan.plan_version} was made for {_edit_name(plan.edit)}, "
            f"the timeline is for {_edit_name(timeline.edit)}"
        )
    duration = timeline.seconds(timeline.settings.duration_frames)
    if abs(plan.timeline_duration - duration) > 1 / timeline.settings.fps:
        reasons.append(
            f"it was laid out for {_s(plan.timeline_duration)}, the timeline runs {_s(duration)}"
        )
    issues = []
    if reasons:
        issues.append(
            make_issue(
                timeline,
                "audio.soundtrack_stale",
                "The music and effects were planned for another version of the edit: "
                + "; ".join(reasons)
                + ".",
                evidence=tuple(reasons),
                measurements=(
                    ("soundtrack_plan", plan.plan_id),
                    ("plan_version", str(plan.plan_version)),
                ),
            )
        )
    return issues, _verdict(issues, f"soundtrack plan {plan.plan_id} v{plan.plan_version}")


def _merge(spans: Sequence[Interval]) -> list[Interval]:
    out: list[Interval] = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        elif b > a:
            out.append((a, b))
    return out


def _minus(span: Interval, cover: Sequence[Interval]) -> list[Interval]:
    out: list[Interval] = []
    start, end = span
    for a, b in cover:
        if b <= start or a >= end:
            continue
        if a > start:
            out.append((start, a))
        start = max(start, b)
    if start < end:
        out.append((start, end))
    return out


def check_ducking(
    timeline: TimelineFacts, profile: QualityProfile, captions: CaptionPlanFacts
) -> tuple[list[QualityIssue], str]:
    """Speech of the EDITED timeline under music is covered by a ducking region of that music.
    Speech is where the caption plan's words are heard (a dialogue clip may hold no speech)."""
    speech = _merge([(w.timeline_start, w.timeline_end) for w in captions.words])
    ducks = [m for m in timeline.instructions if m.kind == "duck"]
    music = sorted(
        (s for s in timeline.sounds if s.enabled and s.role == "music"), key=lambda s: s.start
    )
    limit = _exact(profile.ducking_gap_seconds)
    issues: list[QualityIssue] = []
    for m in music:
        cover = _merge(
            [(d.start, d.end) for d in ducks if not d.clip_ids or m.clip_id in d.clip_ids]
        )
        for a, b in speech:
            under = (max(a, m.start), min(b, m.end))
            if under[1] <= under[0]:
                continue
            for gap in _minus(under, cover):
                if gap[1] - gap[0] <= limit:
                    continue
                issues.append(
                    make_issue(
                        timeline,
                        "audio.ducking_gap",
                        f"Music {m.clip_id} is not lowered under the speech at "
                        f"{_s(gap[0])}-{_s(gap[1])}.",
                        start_frame=timeline.frame_at(gap[0]),
                        end_frame=timeline.frame_at(gap[1]),
                        tracks=(m.track_id,),
                        key=f"{m.clip_id}@{float(gap[0]):.2f}",
                        measurements=(
                            ("music_clip", m.clip_id),
                            ("gap_seconds", f"{float(gap[1] - gap[0]):.2f}"),
                        ),
                    )
                )
    detail = f"{len(music)} music clip(s) against {len(speech)} speech region(s)"
    return issues, _verdict(issues, detail)
