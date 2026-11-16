"""Cut review (backlog A09): judge one proposed removal of an edit plan by ear and by eye.

* the removals, their reasons and the verdict history: ``editing_intelligence``
  (``EditReviewQueue``)
* a verdict (approve, reject, adjust, restore): ``editing_intelligence`` (``EditReviewer``), which
  replans into a new plan version; earlier versions are never changed
* the recording itself: the ORIGINAL asset through ``media_library`` (never a derived copy, never
  modified); a short window around the removal is decoded through the ``AudioClips`` port

The preview is the removal with ``CONTEXT_SECONDS`` of the recording on each side (clamped to the
recording), as heard now ("original") and with the removal taken out and the two sides joined by a
short crossfade ("proposed"). The waveform is min/max peaks per bucket, computed with the decode
(``AudioClips``), so the widget only draws. Previews are temporary WAV files: nothing is added to
the library.

Every call is blocking: run them as jobs. Expected refusals come back as ``Err(user message)``.
"""

import hashlib
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Protocol

from media_house.core.domain import Rational
from media_house.modules.editing_intelligence.application.contracts import (
    CONTEXT_SECONDS,
    EditReviewer,
    EditReviewQueue,
    ReviewEditCommand,
    ReviewItem,
    ReviewQueue,
    ReviewVerdict,
    VerdictRecord,
    WordSpan,
)
from media_house.modules.media_library.application.contracts import (
    AssetRole,
    MediaLibrary,
    MediaQuery,
    MediaType,
)
from media_house.shared.concurrency import CancellationToken, JobContext
from media_house.shared.errors import Err, Ok, Result

__all__ = [
    "CONTEXT_SECONDS",
    "AudioClips",
    "CutPreview",
    "CutReview",
    "PreviewWindow",
    "Recording",
    "ReviewItem",
    "ReviewQueue",
    "ReviewVerdict",
    "VerdictRecord",
    "adjust_problem",
    "kept_beats",
    "preview_window",
]

#: Word times are tens of milliseconds at best: a boundary this close to a word edge is on it.
WORD_TOLERANCE = 0.010
_PAUSE = "pause"
_SENTENCE = "sentence"


@dataclass(frozen=True, slots=True)
class RenderedPreview:
    #: Seconds decoded from the window's start (fewer than asked at the end of the file).
    seconds: float
    #: (min, max) of the samples per bucket, in [-1, 1], spread evenly over those seconds.
    peaks: tuple[tuple[float, float], ...]


@dataclass(frozen=True, slots=True)
class Recording:
    asset_id: str
    name: str


@dataclass(frozen=True, slots=True)
class PreviewWindow:
    """Seconds on the recording: the context window and the removal inside it."""

    start: float
    end: float
    cut_start: float
    cut_end: float


class AudioClips(Protocol):
    def render(
        self,
        source: Path,
        window: PreviewWindow,
        *,
        original: Path,
        proposed: Path,
        cancellation: CancellationToken,
    ) -> Result[RenderedPreview, str]:
        """Decode ``window`` of the recording's first audio stream (mono); write it to
        ``original`` and, with ``[cut_start, cut_end)`` taken out and the sides crossfaded, to
        ``proposed``; return the decoded length and the waveform peaks."""
        ...


@dataclass(frozen=True, slots=True)
class CutPreview:
    key: str
    window: PreviewWindow
    #: Parts of the pause around the removal that stay (the kept beat), in recording seconds.
    kept: tuple[tuple[float, float], ...]
    #: (min, max) of the samples per bucket, in [-1, 1], spread evenly over ``window``.
    peaks: tuple[tuple[float, float], ...]
    words: tuple[WordSpan, ...]
    original: Path
    proposed: Path


def preview_window(
    cut_start: float,
    cut_end: float,
    duration: float | None,
    context: float = CONTEXT_SECONDS,
) -> PreviewWindow:
    """The removal with ``context`` seconds on each side, clamped to the recording."""
    start = max(0.0, cut_start - context)
    end = cut_end + context
    if duration is not None:
        end = min(end, duration)
    return PreviewWindow(start, max(end, cut_end), cut_start, cut_end)


def kept_beats(item: ReviewItem) -> tuple[tuple[float, float], ...]:
    """The part of a pause that stays: from the last word before the removal to it, and from it
    to the next word. Unknown without word timing."""
    if item.kind != _PAUSE or not item.words_known:
        return ()
    before = [w.end for w in item.words if w.end <= item.start + WORD_TOLERANCE]
    after = [w.start for w in item.words if w.start >= item.end - WORD_TOLERANCE]
    spans = (
        (max(before), item.start) if before else None,
        (item.end, min(after)) if after else None,
    )
    return tuple(s for s in spans if s is not None and s[1] - s[0] > WORD_TOLERANCE)


def adjust_problem(item: ReviewItem, start: float, end: float) -> str | None:
    """Why these boundaries cannot replace the proposal's; ``None`` when they can."""
    if item.kind == _SENTENCE:
        return "Only a trim's boundaries can be adjusted; approve or reject a whole sentence."
    if end <= start:
        return "The start must be before the end."
    if item.source_duration is not None and end > item.source_duration + WORD_TOLERANCE:
        return "The end is past the end of the recording."
    if not item.words_known:
        return None  # nothing to check against; the editor still validates the range
    for edge, name in ((start, "start"), (end, "end")):
        inside = next(
            (w for w in item.words if w.start + WORD_TOLERANCE < edge < w.end - WORD_TOLERANCE),
            None,
        )
        if inside is not None:
            return (
                f"The {name} ({edge:.3f} s) falls inside a word ({inside.start:.3f} to "
                f"{inside.end:.3f} s). Move it to a word boundary."
            )
    if item.kind == _PAUSE and any(
        w.start >= start - WORD_TOLERANCE and w.end <= end + WORD_TOLERANCE for w in item.words
    ):
        return "A pause trim must not remove a word. Keep the boundaries between the words."
    return None


def _seconds(value: float) -> Rational:
    return Rational(round(max(0.0, value) * 1000), 1000)


class CutReview:
    def __init__(
        self,
        *,
        library: MediaLibrary,
        queue: EditReviewQueue,
        reviewer: EditReviewer,
        clips: AudioClips,
        out_dir: Path,
    ) -> None:
        self._library = library
        self._queue = queue
        self._reviewer = reviewer
        self._clips = clips
        self._out = out_dir

    def recordings(self) -> list[Recording]:
        """Original audio/video recordings: the assets an edit plan is anchored to."""
        page = self._library.search(
            MediaQuery(
                media_types=frozenset({MediaType.VIDEO, MediaType.AUDIO}),
                roles=frozenset({AssetRole.ORIGINAL}),
                page_size=MediaQuery.MAX_PAGE_SIZE,
            )
        )
        return [Recording(a.id, a.display_name) for a in page.items]

    def queue(self, asset_id: str) -> Result[ReviewQueue | None, str]:
        found = self._queue.execute(asset_id)
        if isinstance(found, Err):
            return Err(found.error.user_message)
        return Ok(found.value)

    def preview(self, item: ReviewItem, ctx: JobContext) -> Result[CutPreview, str]:
        source = self._library.local_path(item.asset_id)
        if isinstance(source, Err):
            return Err(source.error.user_message)
        window = preview_window(item.start, item.end, item.source_duration)
        stem = hashlib.sha256(f"{item.key}|{window.start}|{window.end}".encode()).hexdigest()[:16]
        rendered = self._clips.render(
            source.value,
            window,
            original=self._out / f"{stem}-original.wav",
            proposed=self._out / f"{stem}-proposed.wav",
            cancellation=ctx.cancellation,
        )
        if isinstance(rendered, Err):
            return rendered
        if rendered.value.seconds <= 0:
            return Err("The recording has no sound at this point.")
        return Ok(
            CutPreview(
                key=item.key,
                # The file may end earlier than inspection said: the decoded length is the truth.
                window=replace(window, end=window.start + rendered.value.seconds),
                kept=kept_beats(item),
                peaks=rendered.value.peaks,
                words=item.words,
                original=self._out / f"{stem}-original.wav",
                proposed=self._out / f"{stem}-proposed.wav",
            )
        )

    def decide(
        self,
        queue: ReviewQueue,
        item: ReviewItem,
        verdict: ReviewVerdict | None,
        ctx: JobContext,
        *,
        start: float | None = None,
        end: float | None = None,
        note: str = "",
    ) -> Result[int, str]:
        """Record the verdict (``None`` restores the proposal); returns the new plan version."""
        adjusted = verdict is ReviewVerdict.ADJUST
        if adjusted:
            if start is None or end is None:
                return Err("An adjusted trim needs a start and an end.")
            problem = adjust_problem(item, start, end)
            if problem is not None:
                return Err(problem)
        result = self._reviewer.execute(
            ReviewEditCommand(
                plan=queue.command,
                key=item.key,
                verdict=verdict,
                start=_seconds(start) if adjusted and start is not None else None,
                end=_seconds(end) if adjusted and end is not None else None,
                note=note,
            ),
            ctx,
        )
        if isinstance(result, Err):
            return Err(result.error.user_message)
        return Ok(result.value.plan.plan_version)
