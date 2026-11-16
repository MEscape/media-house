"""Speech-safe dialogue joins: what each join of two abutting dialogue clips becomes, the room tone
under it, and the check of the rendered join.

A join is a CROSSFADE only when it is one: both clips play on at unit speed from the same file and
the source removed between them is at least the crossfade long, so each clip is extended into that
removed material (half the crossfade each side) and the two overlap with equal-power fades. Speech
the edit kept is never overlapped. Anywhere else each side fades on its own (FADES), or, when the
source simply runs on, nothing is done (CONTINUOUS). What was done is recorded per join.

Room tone: when the noise floor next to the join differs across it by more than the profile's
threshold, a low bed from the louder side's quietest confirmed-silent region is laid under the
join. The floors come from noise-floor facts given to the build (analysis); without them the
outcome is ``unknown``, never guessed.

``measure_join`` judges a RENDERED join from samples the application decoded: the largest sample
step against the steps around it, the high-frequency (first-difference) energy against the
surroundings, and the level jump across the join.
"""

import math
import statistics
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from fractions import Fraction
from itertools import pairwise

from media_house.core.domain import Rational
from media_house.modules.audio_mix_engine.domain.profile import JoinPolicy
from media_house.modules.audio_mix_engine.domain.spec import MixClip, MixJoin
from media_house.modules.audio_mix_engine.domain.timebase import fr, rat
from media_house.modules.audio_mix_engine.domain.values import JoinKind, Provenance, RoomTone
from media_house.shared.types.rounding import quantize

#: Clip id prefix of a room-tone bed (never levelled as dialogue).
ROOM_TONE_PREFIX = "roomtone:"

_ZERO = Rational(0, 1)
_ONE = Rational(1, 1)


def is_room_tone(clip: MixClip) -> bool:
    return clip.clip_id.startswith(ROOM_TONE_PREFIX)


@dataclass(frozen=True, slots=True)
class QuietRegion:
    """A confirmed-silent (no speech) stretch of one file, in the file's own seconds, and its
    level (RMS dB): the noise floor there."""

    start_seconds: float
    end_seconds: float
    level_db: float


def _exact(seconds: float) -> Fraction:
    return Fraction(seconds).limit_denominator(1_000_000)


def plan_joins(
    clips: Sequence[MixClip],
    dialogue_tracks: set[str],
    policy: JoinPolicy,
    rate: int,
    duration_samples: int,
    quiet: Mapping[str, Sequence[QuietRegion]] | None,
) -> tuple[list[MixClip], list[MixJoin]]:
    """The clips with every dialogue join carried out (extended, faded, room tone added) and the
    record of each join. ``rate``: the timebase's sample rate."""
    by_id = {c.clip_id: c for c in clips}
    original = dict(by_id)
    beds: list[MixClip] = []
    joins: list[MixJoin] = []
    for track in sorted(dialogue_tracks):
        ordered = sorted(
            (c for c in clips if c.track_id == track), key=lambda c: (c.start_sample, c.clip_id)
        )
        for a, b in pairwise(ordered):
            if abs(b.start_sample - a.end_sample) > 1:
                continue  # not abutting: a pause in the timeline, not a join
            out, inc = by_id[a.clip_id], by_id[b.clip_id]
            join_id = f"join:{a.clip_id}>{b.clip_id}"
            kind, overlap, detail, out, inc = _join(original[a.clip_id], original[b.clip_id],
                                                    out, inc, policy, rate)  # fmt: skip
            by_id[out.clip_id], by_id[inc.clip_id] = out, inc
            tone: RoomTone = RoomTone.NOT_NEEDED
            bed: MixClip | None = None
            floors: tuple[float | None, float | None] = (None, None)
            if kind is not JoinKind.CONTINUOUS:
                tone, bed, floors = _room_tone(
                    join_id, original[a.clip_id], original[b.clip_id], b.start_sample,
                    policy, rate, duration_samples, quiet,
                )  # fmt: skip
            if bed is not None:
                beds.append(bed)
            joins.append(
                MixJoin(
                    join_id, a.clip_id, b.clip_id, b.start_sample, kind, overlap, tone,
                    bed.clip_id if bed else None, floors[0], floors[1], detail,
                )
            )  # fmt: skip
    placed = sorted([*by_id.values(), *beds], key=lambda c: (c.start_sample, c.clip_id))
    return placed, joins


def _join(
    a: MixClip, b: MixClip, out: MixClip, inc: MixClip, policy: JoinPolicy, rate: int
) -> tuple[JoinKind, int, str, MixClip, MixClip]:
    """``a``/``b``: the clips as compiled (their source ranges decide); ``out``/``inc``: as they
    stand now (an earlier join may already have changed the other end)."""
    unit = a.speed == _ONE and b.speed == _ONE
    same = a.source_id == b.source_id
    removed = fr(b.source_in) - fr(a.source_out)  # source cut away between them
    half = max(1, quantize(_exact(policy.crossfade_seconds) / 2, rate))
    overlap_seconds = Fraction(2 * half, rate)
    if unit and same and removed == 0:
        out, inc = replace(out, fade_out=_ZERO), replace(inc, fade_in=_ZERO)
        return JoinKind.CONTINUOUS, 0, "the source runs on unbroken: no fade", out, inc
    long_enough = min(a.end_sample - a.start_sample, b.end_sample - b.start_sample) > 2 * half
    if unit and same and removed >= overlap_seconds and long_enough:
        edge = Fraction(half, rate)
        out = replace(
            out,
            source_out=rat(fr(out.source_out) + edge),
            end_sample=out.end_sample + half,
            fade_out=_longer(out.fade_out, overlap_seconds),
            fade_out_curve="equal_power",
        )
        inc = replace(
            inc,
            source_in=rat(fr(inc.source_in) - edge),
            start_sample=inc.start_sample - half,
            fade_in=_longer(inc.fade_in, overlap_seconds),
            fade_in_curve="equal_power",
        )
        detail = (
            f"equal-power overlap of {2 * half} samples into "
            f"{float(removed) * 1000:.1f} ms of removed source"
        )
        return JoinKind.CROSSFADE, 2 * half, detail, out, inc
    if not unit:
        why = "a speed change"
    elif not same:
        why = "different files"
    elif removed < 0:
        why = "the incoming clip plays earlier source"
    elif not long_enough:
        why = "a clip shorter than the overlap"
    else:
        why = f"only {float(removed) * 1000:.1f} ms of removed source to overlap"
    fade = _exact(policy.fade_seconds)
    out = replace(out, fade_out=_longer(out.fade_out, fade))
    inc = replace(inc, fade_in=_longer(inc.fade_in, fade))
    if out.fade_out == _ZERO or inc.fade_in == _ZERO:
        return JoinKind.HARD_CUT, 0, f"no overlap ({why}) and no fade", out, inc
    return JoinKind.FADES, 0, f"no overlap ({why}): each side fades on its own", out, inc


def _longer(a: Rational, b: Fraction) -> Rational:
    return rat(max(fr(a), b))


def _floor(regions: Sequence[QuietRegion], low: Fraction, high: Fraction) -> float | None:
    found = [
        r.level_db
        for r in regions
        if _exact(r.start_seconds) < high and low < _exact(r.end_seconds)
    ]
    return min(found) if found else None


def _room_tone(
    join_id: str,
    a: MixClip,
    b: MixClip,
    at: int,
    policy: JoinPolicy,
    rate: int,
    duration_samples: int,
    quiet: Mapping[str, Sequence[QuietRegion]] | None,
) -> tuple[RoomTone, MixClip | None, tuple[float | None, float | None]]:
    if not policy.room_tone:
        return RoomTone.DISABLED, None, (None, None)
    if quiet is None or a.source_id not in quiet or b.source_id not in quiet:
        return RoomTone.UNKNOWN, None, (None, None)
    window = _exact(policy.floor_window_seconds)
    out_end, in_start = fr(a.source_out), fr(b.source_in)
    floor_out = _floor(quiet[a.source_id], out_end - window, out_end)
    floor_in = _floor(quiet[b.source_id], in_start, in_start + window)
    floors = (floor_out, floor_in)
    if floor_out is None or floor_in is None:
        return RoomTone.UNKNOWN, None, floors
    if abs(floor_out - floor_in) <= policy.room_tone_threshold_db:
        return RoomTone.NOT_NEEDED, None, floors
    louder = a if floor_out > floor_in else b
    length = quantize(_exact(policy.room_tone_seconds), rate)
    start = max(0, at - length // 2)
    end = min(duration_samples, start + length)
    needed = Fraction(end - start, rate)
    fits = [
        r
        for r in quiet[louder.source_id]
        if _exact(r.end_seconds) - _exact(r.start_seconds) >= needed
    ]
    if end <= start or not fits:
        return RoomTone.NO_QUIET_REGION, None, floors
    region = min(fits, key=lambda r: (r.level_db, r.start_seconds))
    source_in = _exact(region.start_seconds)
    fade = min(_exact(policy.room_tone_fade_seconds), needed / 2)
    bed = MixClip(
        clip_id=f"{ROOM_TONE_PREFIX}{join_id}",
        track_id=a.track_id,
        source_id=louder.source_id,
        source_in=rat(source_in),
        source_out=rat(source_in + needed),
        start_sample=start,
        end_sample=end,
        gain_db=policy.room_tone_gain_db,
        fade_in=rat(fade),
        fade_out=rat(fade),
        fade_in_curve="linear",
        fade_out_curve="linear",
        speed=_ONE,
        channels=louder.channels,
        pan=0.0,
        provenance=Provenance.AUTOMATIC,
        origin_ref=join_id,
    )
    return RoomTone.ADDED, bed, floors


# --- the rendered join ----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class JoinLimits:
    #: The largest step at the join against the largest step around it.
    step_ratio: float = 4.0
    #: High-frequency energy at the join against its surroundings.
    click_ratio: float = 8.0
    #: Level change across the join (dB): an ambience step.
    level_jump_db: float = 12.0


@dataclass(frozen=True, slots=True)
class JoinMeasure:
    passed: bool
    step_ratio: float
    click_ratio: float
    level_jump_db: float
    detail: str


#: About -120 dBFS: below this a signal counts as silence (no ratio of two silences fails).
_FLOOR = 1e-6


def _rms(values: Sequence[float]) -> float:
    return math.sqrt(sum(v * v for v in values) / len(values)) if values else 0.0


def floor_db(samples: Sequence[float], rate: int) -> float | None:
    """The noise floor of a confirmed-silent stretch, as the analysis states a region's floor: the
    median RMS level (dBFS) of its 20 ms frames, so a stray sound does not move it. ``None``:
    shorter than one frame."""
    n = max(1, rate // 50)
    levels = [
        20 * math.log10(max(_rms(samples[i : i + n]), _FLOOR * _FLOOR))
        for i in range(0, len(samples) - n + 1, n)
    ]
    return statistics.median(levels) if levels else None


def measure_join(
    samples: Sequence[float], at: int, rate: int, limits: JoinLimits | None = None
) -> JoinMeasure | None:
    """Judge the join at index ``at`` of a mono excerpt (``rate`` Hz) that holds at least 25 ms
    on each side; ``None`` when it does not. Deterministic: the same samples, the same verdict."""
    limits = limits or JoinLimits()
    search = max(1, rate // 500)  # the join is looked for within 2 ms (decoding alignment)
    near = max(1, rate // 4000)  # a click lives within 0.25 ms
    guard = max(near + 1, rate // 333)  # 3 ms around the join are not "surroundings"
    span = rate // 50  # 20 ms of surroundings each side
    level = rate // 100  # 10 ms level windows
    if at - search - span - 1 < 0 or at + search + span >= len(samples):
        return None
    steps = [0.0] + [abs(samples[i] - samples[i - 1]) for i in range(1, len(samples))]
    centre = max(range(at - search, at + search + 1), key=lambda i: (steps[i], -abs(i - at)))
    near_steps = steps[centre - near : centre + near + 1]
    around = steps[centre - span : centre - guard] + steps[centre + guard + 1 : centre + span + 1]
    step_ratio = max(near_steps) / max(max(around), _FLOOR)
    click_ratio = (sum(s * s for s in near_steps) / len(near_steps)) / max(
        sum(s * s for s in around) / len(around), _FLOOR * _FLOOR
    )
    before = _rms(samples[centre - guard - level : centre - guard])
    after = _rms(samples[centre + guard : centre + guard + level])
    jump = abs(20 * math.log10(max(after, _FLOOR) / max(before, _FLOOR)))
    if max(before, after) <= _FLOOR:
        jump = 0.0
    problems = [
        name
        for name, value, limit in (
            ("click", step_ratio, limits.step_ratio),
            ("click energy", click_ratio, limits.click_ratio),
            ("level step", jump, limits.level_jump_db),
        )
        if value > limit
    ]
    detail = (
        f"step x{step_ratio:.1f}, high-frequency energy x{click_ratio:.1f}, "
        f"level {jump:.1f} dB" + (f": {', '.join(problems)}" if problems else "")
    )
    return JoinMeasure(not problems, step_ratio, click_ratio, jump, detail)
