"""Word edges snapped to measured speech activity.

Forced alignment often stretches the last word before a pause across the whole silence
("4." from 17.37 s to 29.64 s while the voice stops at 17.8 s). Every pause downstream (cuts,
pacing, dead air) is then invisible. Here a word keeps only the speech it is made of:

* its END moves back to the last speech frame before a trailing silent run of at least
  ``min_silence`` (plus a short ``hangover`` for soft endings: "s", "t", breath-out);
* its START moves forward past a leading silent run of at least ``min_silence``, or back onto
  speech that directly precedes it (up to ``max_lead``) when the earlier word no longer owns it.

A word without any speech frame is left as it is (nothing measured says where it is), and a word
is only changed when at least ``min_change`` seconds go. Words never overlap or reorder; segment
bounds follow their words. Pure and deterministic.

A moved word keeps its timing label (it says where the times came from) and records the times it
had before (``raw_start``/``raw_end``), so the refinement is never mistaken for the measurement.
"""

from dataclasses import replace

from media_house.modules.audio_intelligence.domain.analysis.acoustic import AcousticTrack
from media_house.modules.audio_intelligence.domain.transcript import (
    Transcript,
    TranscriptSegment,
    TranscriptWord,
)


def snap_to_speech(
    transcript: Transcript,
    track: AcousticTrack,
    *,
    min_silence: float = 0.3,
    hangover: float = 0.06,
    max_lead: float = 0.3,
    min_change: float = 0.15,
) -> Transcript:
    if not transcript.words or not len(track):
        return transcript
    speech_level = _speech_level(track)
    silent_run = max(1, round(min_silence / track.hop))
    lead_frames = max(0, round(max_lead / track.hop))
    onset_frames = max(lead_frames, round(_ONSET_LEAD / track.hop))
    snapped: dict[int, TranscriptWord] = {}
    floor = 0.0  # where the previous (snapped) word ends
    ordered = transcript.words
    for position, word in enumerate(ordered):
        frames = track.span(word.start, word.end)
        active = [f for f in frames if track.speech[f]]
        if not active:
            if word.end - word.start > _LONG_WORD:
                # nothing measured says where it is, but a word cannot be seconds of silence long
                end = word.start + _SILENT_WORD
                snapped[word.index] = _refined(word, word.start, end)
                floor = max(floor, end)
                continue
            snapped[word.index] = word
            floor = max(floor, word.end)
            continue
        # A leading silence long enough to be a pause is not part of the word.
        first = active[0] if active[0] - frames.start >= silent_run else frames.start
        start = track.frame_start(first) if first > frames.start else word.start
        # Speech running straight into the word belongs to it once the earlier word lets go.
        lead = first
        while (
            first == frames.start
            and lead > 0
            and first - lead < lead_frames
            and track.speech[lead - 1]
            and track.frame_start(lead - 1) >= floor
        ):
            lead -= 1
        if lead < first:
            start = track.frame_start(lead)
        last = _speech_end(track, range(first, frames.stop), silent_run, onset_frames)
        end = min(word.end, track.frame_start(last) + track.hop + hangover)
        if last >= frames.stop - 2 and position + 1 < len(ordered):
            # Speech runs on straight past the word's end (recogniser ended early): keep its tail,
            # only before a substantial gap so short natural pauses (< 0.5 s) are never swallowed.
            nxt = ordered[position + 1].start
            if nxt - word.end >= _TAIL_EXTEND_MIN_GAP:
                following = track.span(nxt, nxt + track.hop)
                reach = _extend_tail(track, last, following.start - 1)
                if reach - last >= _TAIL_EXTEND_MIN_FRAMES:
                    end = max(end, min(track.frame_start(reach) + track.hop + hangover, nxt))
        if end - start > _LONG_WORD:  # a long word ends where its own energy gives out
            end = min(end, _energy_end(track, start, end, hangover, speech_level))
        start = max(start, min(floor, word.start))  # never into the earlier word
        if end <= start or abs(word.end - end) + abs(word.start - start) < min_change:
            start, end = word.start, word.end
        moved = (start, end) != (word.start, word.end)
        snapped[word.index] = _refined(word, start, end) if moved else word
        floor = max(floor, end)
    if all(snapped[w.index] is w for w in transcript.words):
        return transcript
    return Transcript(transcript.metadata, tuple(_segment(s, snapped) for s in transcript.segments))


#: A word longer than this (s) is checked against its own energy: a recogniser stretches the last
#: word before a pause over it, and room noise inside the stretch counts as "speech" to the gate.
_LONG_WORD = 1.2
#: The word's voice ends where its energy is this far (dB) below its own loudest frame.
_ENERGY_DROP = 30.0
#: A silent run this long (s) ends a long word.
_SILENT_RUN = 0.4
#: A burst of speech at a long word's far end shorter than this (s) is the next word's onset.
_ONSET_BURST = 0.36
#: A long word without any speech frame keeps this much (s).
_SILENT_WORD = 0.5


def _speech_level(track: AcousticTrack) -> float:
    """The loudness of the recording's own speech: the 90th percentile of its speech frames."""
    levels = sorted(track.rms_db[f] for f in range(len(track)) if track.speech[f])
    return levels[int(len(levels) * 0.9)] if levels else -30.0


def _energy_end(
    track: AcousticTrack, start: float, end: float, hangover: float, level: float
) -> float:
    """Where a long word's voice stops: the first silent run (this far below the recording's own
    speech level) after its first moment. What comes after it (the next sentence's onset at the
    far end of a stretched word) is not this word."""
    frames = track.span(start, end)
    floor = level - _ENERGY_DROP
    need = max(2, round(_SILENT_RUN / track.hop))
    run = 0
    for f in frames:
        if track.rms_db[f] < floor:
            run += 1
            if run >= need and f - run + 1 > frames.start:
                # speech that goes on afterwards for a while (or ends inside the word) means this was
                # a pause inside the word: it stays whole; a short burst touching the word's far end
                # is the next word's onset
                after = [g for g in range(f + 1, frames.stop) if track.rms_db[g] >= floor]
                burst_end = after[-1] if after else f
                onset = (
                    not after
                    or (burst_end >= frames.stop - 3 and len(after) < round(_ONSET_BURST / track.hop))
                )
                if onset:
                    return track.frame_start(f - run + 1) + hangover
                run = 0
        else:
            run = 0
    return end


def _refined(word: TranscriptWord, start: float, end: float) -> TranscriptWord:
    raw = (word.start, word.end) if word.raw_start is None else (word.raw_start, word.raw_end)
    return replace(word, start=start, end=end, raw_start=raw[0], raw_end=raw[1])


#: A run of speech frames after an internal pause inside a stretched word must reach this many
#: frames (160 ms at 20 ms hop) to count as more of that word: a click or breath is shorter.
_TAIL_RUN = 8
#: Speech starting this long (s) before the next word after a long silence is the next word's
#: onset (breath-in or initial consonant), not the end of the stretched word.
_ONSET_LEAD = 0.5
#: Silence duration (s) separating a stretched word from a following word's onset or noise burst.
_ONSET_SILENCE = 1.0
#: How far (s) an early-ended word may extend over its own continuous decaying speech tail.
_TAIL_EXTEND = 1.0
#: Only extend an early-ended word when the gap to the next word is at least this long (s)
#: and at least ``_TAIL_EXTEND_MIN_FRAMES`` continuous active frames follow ``word.end``.
_TAIL_EXTEND_MIN_GAP = 0.5
_TAIL_EXTEND_MIN_FRAMES = 3
#: Voicing threshold used to distinguish real continuation speech from post-silence handling noise.
_SNAP_VOICING = 0.45


def _speech_end(
    track: AcousticTrack, frames: range, silent_run: int, lead_frames: int = 0
) -> int:
    """Trim trailing inactivity and post-silence blips/handling noise from a stretched word.

    The word's own first active run always counts; later runs count only when sustained
    (``_TAIL_RUN``), outside the next word's onset zone after a long silence, and not purely
    unvoiced noise following a voiced word across a long silence.
    """
    runs: list[tuple[int, int]] = []
    for f in frames:
        if track.speech[f]:
            if runs and runs[-1][1] == f - 1:
                runs[-1] = (runs[-1][0], f)
            else:
                runs.append((f, f))
    if not runs:
        return frames.start
    own: list[tuple[int, int]] = runs[:1]
    first_voiced = any(track.is_voiced(f, _SNAP_VOICING) for f in range(own[0][0], own[0][1] + 1))
    long_gap = max(silent_run, round(_ONSET_SILENCE / track.hop))
    for start, end in runs[1:]:
        if end - start + 1 < _TAIL_RUN:
            continue
        gap = start - own[-1][1]
        if gap > long_gap:
            if lead_frames and start >= frames.stop - lead_frames:
                continue  # next word's onset reaching back into the stretched span
            if first_voiced and not any(
                track.is_voiced(f, _SNAP_VOICING) for f in range(start, end + 1)
            ):
                continue  # unvoiced handling/packaging noise inside a stretched word
        own.append((start, end))
    last = own[-1][1]
    return last if frames.stop - 1 - last >= silent_run else frames.stop - 1


def _extend_tail(track: AcousticTrack, last: int, limit: int) -> int:
    """Last frame of continuous speech immediately after ``last``, up to ``limit``."""
    cap = min(limit, last + round(_TAIL_EXTEND / track.hop), len(track) - 1)
    f, quiet, end = last, 0, last
    while f < cap:
        f += 1
        if track.speech[f]:
            end, quiet = f, 0
        else:
            quiet += 1
            if quiet > 2:
                break
    return end


def _segment(segment: TranscriptSegment, words: dict[int, TranscriptWord]) -> TranscriptSegment:
    if not segment.words:
        return segment
    moved = tuple(words[w.index] for w in segment.words)
    if all(a is b for a, b in zip(moved, segment.words, strict=True)):
        return segment
    return replace(segment, start=moved[0].start, end=moved[-1].end, words=moved)
