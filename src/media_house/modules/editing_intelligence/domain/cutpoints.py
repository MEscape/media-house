"""Cut points: where a sentence may start and stop without clipping a word.

A boundary is chosen inside a SAFE WINDOW: after the previous word has finished, before the next
one begins, with a guard on both sides that depends on how well each edge word was timed: only a
forced-aligned word of a forced-aligned transcript counts as measured (40 ms guard, full
confidence); interpolated words and a recogniser's own word times are estimates (100 ms guard,
confidence below any automatic gate on its own). Inside
the window the preferred place is a little room around the speech (``lead_in`` / ``tail_out``), a
shot boundary when one falls inside the window (a picture cut and a sound cut that coincide hide
each other), and a frame boundary of the recording when its constant frame rate is known.

``CutPoint.confidence`` is evidence that the boundary is SAFE: alignment quality, whether the gap
is confirmed silence, how much room there is. It is not frame accuracy; ``precision`` says where
the time comes from. Where only a sentence time exists, the confidence is low and says so.
"""

import re
from bisect import bisect_right
from collections.abc import Mapping
from fractions import Fraction
from typing import TYPE_CHECKING

from media_house.modules.editing_intelligence.domain.facts import (
    PacingFacts,
    SourceFacts,
    VideoFacts,
    WordFact,
)
from media_house.modules.editing_intelligence.domain.model import CutAlternative, CutPoint
from media_house.modules.editing_intelligence.domain.profile import EditingProfile
from media_house.modules.editing_intelligence.domain.semantic import (
    KEEP_CLASSIFICATIONS,
    GapVerdict,
    SpeechEdit,
    validate_speech_edits,
)
from media_house.modules.editing_intelligence.domain.speech import AudioIndex, Extent
from media_house.modules.editing_intelligence.domain.timing import (
    exact,
    snap_into,
    to_rational,
)
from media_house.modules.editing_intelligence.domain.values import Precision
from media_house.shared.errors import InvariantViolation

if TYPE_CHECKING:
    from media_house.core.domain import Rational

_FALLBACK_CONFIDENCE = {
    Precision.SENTENCE_SPAN: 0.35,
    Precision.ESTIMATED: 0.2,
    Precision.SEGMENT_ALIGNED: 0.35,
    Precision.WORD_ALIGNED: 0.35,
    Precision.FRAME_EXACT: 0.35,
}
_BREATH = frozenset({"breath"})
_ZERO = Fraction(0)
_SHOT_SEARCH = Fraction(1, 2)
#: A cut stays within this distance of the speech it belongs to, however long the silence is.
_REACH = Fraction(1)
#: Speech the transcript missed right after a sentence that ends on a figure ("... 512 Euro" and,
#: after a breath, "65 Cent": aligners squeeze the words after a long silence into a fraction of
#: a second) belongs to it: the cut waits until that speech is over. The next run may start
#: ``_UNHEARD_FIGURE`` later; runs chain while the gap between them is within the same reach; at
#: most ``_UNHEARD_MAX`` in all. After any other sentence such speech starts the next sentence.
_UNHEARD_FIGURE = Fraction(2)
_UNHEARD_MAX = Fraction(8)
#: Looking away (at the script on a laptop) with nothing said is dead time on the picture: the
#: silence is cut to a stub, however short the usual breathing room (``lead_in`` / ``tail_out`` /
#: ``pause_keep``) is. Away when at least this share of the silence has the face turned away;
#: a silence this long (s) is worth cutting; this much (s) of it stays so the cut is not abrupt.
AWAY_SHARE = 0.6
AWAY_GAP = 0.35
AWAY_KEEP = 0.08
_AWAY_STUB = Fraction(3, 100)
_AWAY_LOOK = Fraction(6, 10)
_FIGURE_END = re.compile(r"\d|^(euro|eur|cent|prozent|mm|millimeter|schuss|sekunden?)\W*$", re.I)


class CutContext:
    """What a boundary decision may consult for one recording."""

    def __init__(
        self,
        source: SourceFacts,
        index: AudioIndex | None,
        video: VideoFacts | None,
        profile: EditingProfile,
        pacing: PacingFacts | None = None,
        speech_edits: tuple[SpeechEdit, ...] = (),
        gap_verdicts: Mapping[tuple[int, int], GapVerdict] | None = None,
    ) -> None:
        self.pacing = pacing
        self.speech_edits = speech_edits if profile.semantic_analysis else ()
        self._gap_verdicts: Mapping[tuple[int, int], GapVerdict] = (
            gap_verdicts if gap_verdicts is not None and profile.gap_ai_analysis else {}
        )
        self.protected_word_ids: frozenset[int] = frozenset()
        words = {str(w.index): w for w in index.audio.words} if index else {}
        checked_speech = validate_speech_edits(
            index.audio.words if index else (), self.speech_edits, profile.semantic_confidence
        )
        self.retained_word_ids = frozenset(
            words[word_id].index
            for checked in checked_speech
            if checked.executable
            for word_id in checked.proposal.replacement_word_ids
            if word_id in words
        )
        self.kept_speech = tuple(
            checked.proposal
            for checked in checked_speech
            if checked.executable and checked.proposal.classification in KEEP_CLASSIFICATIONS
        )
        protected = sorted(
            (words[p.first_word_id].start, words[p.last_word_id].end) for p in self.kept_speech
        )
        self._protected_spans: list[tuple[float, float]] = []
        for start, end in protected:
            if self._protected_spans and start <= self._protected_spans[-1][1]:
                self._protected_spans[-1] = (
                    self._protected_spans[-1][0],
                    max(end, self._protected_spans[-1][1]),
                )
            else:
                self._protected_spans.append((start, end))
        self._protected_starts = [start for start, _ in self._protected_spans]
        self.source = source
        self.index = index
        self.video = video
        self.profile = profile
        self.rate: Rational | None = source.constant_frame_rate
        self.duration = exact(source.duration) if source.duration is not None else None

    @property
    def audio(self) -> AudioIndex:
        """The audio index; only called where words exist (callers check ``index``)."""
        if self.index is None:
            raise InvariantViolation("This boundary needs audio analysis")
        return self.index

    def away(self, start: float | Fraction, end: float | Fraction) -> float:
        """The share of ``[start, end]`` in which the person looks away from the camera."""
        if self.video is None:
            return 0.0
        return self.video.away_share(float(start), float(end))

    def keep_pause(self, start: float, end: float) -> bool:
        position = bisect_right(self._protected_starts, start) - 1
        return position >= 0 and self._protected_spans[position][1] >= end

    def gap_verdict(self, left_word_index: int, right_word_index: int) -> GapVerdict | None:
        return self._gap_verdicts.get((left_word_index, right_word_index))

    def shot_starts(self, low: Fraction, high: Fraction) -> list[Fraction]:
        if self.video is None:
            return []
        return [
            exact(s.start)
            for s in self.video.shots
            if s.index > 0 and low <= exact(s.start) <= high
        ]


def cut_in(ctx: CutContext, extent: Extent) -> CutPoint:
    """The start of a run beginning with this sentence."""
    if not extent.words or ctx.index is None:
        return _fallback(extent.start, extent.precision, "start")
    first = extent.words[0]
    previous_end = exact(ctx.audio.previous_end(first.start))
    gap = max(_ZERO, extent.start - previous_end)
    guard = _guard(ctx, first)
    low = max(previous_end + min(Fraction(3, 100), gap / 4), extent.start - _REACH)
    high = extent.start - min(guard, gap / 2)
    # speech the transcript missed just before the sentence is the end of another one ("... wie"):
    # the sentence starts after it
    pause = ctx.audio.pause_between(float(previous_end), float(extent.start))
    if pause is not None:
        before = [exact(b) for _, b in pause.speech if exact(b) <= extent.start]
        if before and max(before) + Fraction(5, 100) < high:
            low = max(low, max(before) + Fraction(5, 100))
    wanted = _clamp(extent.start - exact(ctx.profile.lead_in), low, high)
    looking_away = ctx.away(max(low, extent.start - _AWAY_LOOK), extent.start) >= AWAY_SHARE
    if looking_away:  # the silence before the first word is spent looking at the script
        wanted = _clamp(extent.start - _AWAY_STUB, low, high)
    breath = ctx.audio.events_between(float(low) - 0.3, float(extent.start), _BREATH)
    kept_breath = ""
    if breath and not looking_away and not ctx.profile.trim_pre_sentence_breath:
        wanted = _clamp(exact(breath[-1].start) - Fraction(1, 50), low, high)
        kept_breath = "; keeps the breath before the sentence"
    return _place(
        ctx,
        extent.precision,
        "start",
        low,
        high,
        wanted,
        previous_end,
        extent.start,
        first,
        kept_breath,
    )


def cut_out(ctx: CutContext, extent: Extent, hold: float = 0.0) -> CutPoint:
    """The end of a run finishing with this sentence. ``hold`` asks for extra tail (a payoff)."""
    if not extent.words or ctx.index is None:
        return _fallback(extent.end, extent.precision, "end")
    last = extent.words[-1]
    next_start = exact(ctx.audio.next_start(last.end))
    end = heard_end(ctx, extent)
    gap = max(_ZERO, next_start - end)
    guard = _guard(ctx, last)
    low = end + min(guard, gap / 2)
    high = min(next_start - min(Fraction(3, 100), gap / 4), end + _REACH)
    pause = ctx.audio.pause_between(float(end), float(next_start))
    if pause is not None:  # missed speech that starts right after the sentence is not ours
        after = [exact(a) for a, _ in pause.speech if exact(a) >= end]
        if after and min(after) - Fraction(3, 100) > low:
            high = min(high, min(after) - Fraction(3, 100))
    wanted = _clamp(end + exact(ctx.profile.tail_out + hold), low, high)
    if ctx.away(end, min(next_start, end + _AWAY_LOOK)) >= AWAY_SHARE:
        wanted = _clamp(end + _AWAY_STUB, low, high)  # the speaker turns to the script: cut now
    return _place(ctx, extent.precision, "end", low, high, wanted, end, next_start, last, "")


def heard_end(ctx: CutContext, extent: Extent) -> Fraction:
    """Where the speech that belongs to a sentence really stops: its last word's end, or the end
    of measured speech right after it that the transcript has no words for."""
    if not extent.words or ctx.index is None:
        return extent.end
    last = extent.words[-1]
    end = extent.end
    next_start = exact(ctx.audio.next_start(last.end))
    if not _FIGURE_END.search(last.text):
        return end  # speech right after an ordinary sentence is the start of the next one
    pause = ctx.audio.pause_between(float(end), float(next_start))
    if pause is None or not pause.speech:
        return end
    reach = _UNHEARD_FIGURE
    heard = end
    for a, b in sorted(pause.speech):
        start, stop = exact(a), exact(b)
        if stop <= heard:
            continue
        if start - heard > reach:
            break
        heard = min(stop, next_start)
        if heard - end > _UNHEARD_MAX:
            break
    return heard


def cut_pair(
    ctx: CutContext,
    left: WordFact,
    right: WordFact,
    keep: float,
    precision: Precision,
    *,
    tail: float | None = None,
) -> tuple[CutPoint, CutPoint]:
    """Shorten the silence between two words to about ``keep`` seconds: where the left side stops
    and where the right side resumes. At least the profile's ``min_tail`` stays after the left
    word and ``min_lead`` before the right one, the rest is split evenly; ``tail`` fixes the left
    part instead (a breath kept after the word). The timing guard of each edge word is the floor.
    Each end has its own safe window and confidence."""
    left_end, right_start = exact(left.end), exact(right.start)
    gap = max(_ZERO, right_start - left_end)
    after, before = keep_split(ctx.profile, keep, tail)
    middle = left_end + gap / 2
    out_low = left_end + min(_guard(ctx, left), gap / 2)
    out_high = min(middle, left_end + _REACH)
    in_low, in_high = (
        max(middle, right_start - _REACH),
        right_start - min(_guard(ctx, right), gap / 2),
    )
    out = _place(
        ctx,
        precision,
        "end",
        out_low,
        out_high,
        _clamp(left_end + after, out_low, out_high),
        left_end,
        right_start,
        left,
        "",
    )
    resume = _place(
        ctx,
        precision,
        "start",
        in_low,
        in_high,
        _clamp(right_start - before, in_low, in_high),
        left_end,
        right_start,
        right,
        "",
    )
    return out, resume


def keep_split(
    profile: EditingProfile, keep: float, tail: float | None = None
) -> tuple[Fraction, Fraction]:
    """The kept silence after the left word and before the right one."""
    whole, least_tail, least_lead = exact(keep), exact(profile.min_tail), exact(profile.min_lead)
    if tail is not None:
        return exact(tail), max(least_lead, whole - exact(tail))
    spare = max(_ZERO, whole - least_tail - least_lead) / 2
    return least_tail + spare, least_lead + spare


def measured(ctx: CutContext, word: WordFact) -> bool:
    """The word's own times were measured (forced-aligned), not estimated or interpolated."""
    return ctx.audio.audio.word_level and word.measured


def _guard(ctx: CutContext, word: WordFact) -> Fraction:
    """How close to a word a cut may come: tighter when the word was measured, not estimated."""
    return Fraction(4, 100) if measured(ctx, word) else Fraction(10, 100)


def _clamp(value: Fraction, low: Fraction, high: Fraction) -> Fraction:
    return max(low, min(high, value))


def _fallback(moment: Fraction, precision: Precision, side: str) -> CutPoint:
    return CutPoint(
        time=to_rational(moment),
        precision=precision,
        confidence=_FALLBACK_CONFIDENCE[precision],
        reason=f"no word timing for this sentence: its {side} is the sentence time "
        f"({precision.value})",
    )


def _place(
    ctx: CutContext,
    precision: Precision,
    side: str,
    low: Fraction,
    high: Fraction,
    wanted: Fraction,
    gap_start: Fraction,
    gap_end: Fraction,
    edge_word: WordFact,
    extra: str,
) -> CutPoint:
    time = wanted
    reason = f"inside the gap next to the sentence {side}"
    shots = ctx.shot_starts(low, high)
    alternatives: list[CutAlternative] = []
    if shots:
        time = min(shots, key=lambda s: abs(s - wanted))
        precision = Precision.FRAME_EXACT
        reason = "on a shot boundary inside the gap (picture and sound change together)"
        alternatives.append(
            CutAlternative(
                time=to_rational(wanted),
                kind="speech_room",
                reason="room around the speech, without a picture cut",
            )
        )
    elif ctx.rate is not None:
        snapped = snap_into(low, high, wanted, ctx.rate)
        if snapped is not None:
            time = snapped[0]
    if gap_end > gap_start:
        middle = gap_start + (gap_end - gap_start) / 2
        if middle != time:
            alternatives.append(
                CutAlternative(
                    time=to_rational(middle),
                    kind="pause_midpoint",
                    reason="middle of the silence between the words",
                )
            )
    near = [
        s
        for s in ctx.shot_starts(low - _SHOT_SEARCH, high + _SHOT_SEARCH)
        if not low <= s <= high and s != time
    ]
    if near:
        nearest = min(near, key=lambda s: abs(s - wanted))
        alternatives.append(
            CutAlternative(
                time=to_rational(nearest),
                kind="shot_boundary",
                reason="nearest picture cut, outside the safe window (may clip speech)",
            )
        )
    confidence, why = _confidence(ctx, low, high, gap_start, gap_end, edge_word)
    return CutPoint(
        time=to_rational(time),
        precision=precision,
        confidence=confidence,
        reason=f"{reason}; {why}{extra}",
        alternatives=tuple(alternatives[:3]),
    )


def _confidence(
    ctx: CutContext,
    low: Fraction,
    high: Fraction,
    gap_start: Fraction,
    gap_end: Fraction,
    edge_word: WordFact,
) -> tuple[float, str]:
    word_level = ctx.audio.audio.word_level
    timed = measured(ctx, edge_word) and edge_word.timing == "aligned"
    base = 0.9 if timed else 0.5
    if timed:
        parts = ["words forced-aligned"]
    elif word_level:
        parts = ["edge word time not forced-aligned (interpolated)"]
    else:
        parts = ["word times estimated within segments"]
    pause = ctx.audio.pause_between(float(gap_start), float(gap_end))
    confirm = ctx.profile.pause_confirm
    ends = exact(ctx.audio.audio.duration)
    if gap_end - gap_start <= Fraction(1, 10) and (gap_start == 0 or gap_end >= ends):
        # Speech touches the very start or end of the recording: there is nothing beyond to clip.
        value = base * (
            0.7 + 0.3 * (edge_word.confidence if edge_word.confidence is not None else 1.0)
        )
        return round(value, 3), "speech at the edge of the recording; nothing beyond it to clip"
    if pause is None or pause.silence_ratio is None:
        silence = 0.8
        parts.append("silence in the gap not measured")
    elif (
        ctx.profile.cut_handling_noise
        and not pause.speech
        and (pause.handling or pause.packaging)
        and pause.voiced_share is not None
    ):
        nonvocal = max(0.0, 1.0 - pause.voiced_share)
        silence = 0.6 + 0.4 * min(1.0, nonvocal / confirm)
        parts.append(f"non-vocal handling gap ({pause.voiced_share:.0%} voiced)")
    else:
        silence = 0.6 + 0.4 * min(1.0, pause.silence_ratio / confirm)
        parts.append(f"gap silent for {pause.silence_ratio:.0%}")
    room_scale = Fraction(6, 100) if ctx.profile.pause_max <= 0.35 else Fraction(12, 100)
    width = float(min(Fraction(1), (high - low) / room_scale))
    parts.append(f"{float(high - low) * 1000:.0f} ms of room")
    value = base * silence * (0.5 + 0.5 * width)
    if edge_word.confidence is not None:
        value *= 0.7 + 0.3 * edge_word.confidence
        parts.append(f"edge word confidence {edge_word.confidence:.2f}")
    return round(value, 3), ", ".join(parts)
