"""Collect contextual speech proposals without retranscription or new storage."""

from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from typing import Protocol

from media_house.modules.editing_intelligence.domain.facts import AssetEvidence
from media_house.modules.editing_intelligence.domain.model import StageReport
from media_house.modules.editing_intelligence.domain.profile import EditingProfile
from media_house.modules.editing_intelligence.domain.semantic import (
    KEEP_CLASSIFICATIONS,
    SpeechClassification,
    SpeechEdit,
    SpeechQuery,
    speech_windows,
)
from media_house.modules.editing_intelligence.domain.values import StageState
from media_house.shared.concurrency import CancellationToken, JobContext
from media_house.shared.errors import MediaHouseError, OperationCancelledError

#: Bounded concurrency for long recordings (>= 4 windows) without saturating rate limits.
_MAX_WINDOW_WORKERS = 4
_PARALLEL_MIN_WINDOWS = 4


class SpeechAdvisor(Protocol):
    """An optional contextual classification service; ``None`` means unavailable."""

    def identity(self) -> str: ...

    def assess(
        self, query: SpeechQuery, cancellation: CancellationToken
    ) -> tuple[SpeechEdit, ...] | None: ...


def _enabled(proposal: SpeechEdit, profile: EditingProfile) -> bool:
    category = proposal.classification
    if category in KEEP_CLASSIFICATIONS:
        return True
    if category is SpeechClassification.FILLER_WORD:
        return profile.cut_fillers
    if category in {
        SpeechClassification.VERBAL_STUMBLE,
        SpeechClassification.UNINTENTIONAL_REPETITION,
    }:
        return profile.remove_repetitions
    if category in {
        SpeechClassification.INCORRECT_STATEMENT,
        SpeechClassification.ABANDONED_SENTENCE,
    }:
        return profile.detect_self_corrections
    if category in {
        SpeechClassification.FAILED_TAKE,
        SpeechClassification.RESTART,
        SpeechClassification.UNINTENDED_SPEECH,
    }:
        return profile.detect_failed_takes
    return False


def analyze_speech(
    evidence: Mapping[str, AssetEvidence],
    advisor: SpeechAdvisor | None,
    profile: EditingProfile,
    ctx: JobContext,
) -> tuple[dict[str, tuple[SpeechEdit, ...]], tuple[StageReport, ...]]:
    """Analyze full transcripts with lookahead; discard an asset's incomplete proposals."""
    ctx.raise_if_cancelled()
    if not profile.semantic_analysis:
        return {}, (
            StageReport(
                stage="speech_semantics",
                state=StageState.SKIPPED,
                detail="semantic speech analysis is disabled by the editing profile",
            ),
        )
    if advisor is None:
        return {}, (
            StageReport(
                stage="speech_semantics",
                state=StageState.NOT_AVAILABLE,
                detail="semantic speech advisor unavailable; original speech is kept",
            ),
        )

    proposals: dict[str, tuple[SpeechEdit, ...]] = {}
    windows = retained = failed = skipped = 0
    for asset_id, asset in evidence.items():
        ctx.raise_if_cancelled()
        audio = asset.audio
        if audio is None or not audio.word_level or len(audio.words) < 2:
            skipped += 1
            continue
        queries = speech_windows(asset_id, audio.words)
        if not queries:
            continue
        found: list[SpeechEdit] = []
        incomplete = False

        def _assess_one(query: SpeechQuery) -> tuple[SpeechEdit, ...] | None:
            ctx.raise_if_cancelled()
            try:
                return advisor.assess(query, ctx.cancellation)
            except OperationCancelledError:
                raise
            except MediaHouseError:
                return None

        if len(queries) < _PARALLEL_MIN_WINDOWS:
            for query in queries:
                ctx.raise_if_cancelled()
                windows += 1
                answer = _assess_one(query)
                ctx.raise_if_cancelled()
                if answer is None:
                    incomplete = True
                    failed += 1
                    break
                found.extend(proposal for proposal in answer if _enabled(proposal, profile))
        else:
            with ThreadPoolExecutor(
                max_workers=_MAX_WINDOW_WORKERS,
                thread_name_prefix="speech-sem",
            ) as pool:
                for offset in range(0, len(queries), _MAX_WINDOW_WORKERS):
                    ctx.raise_if_cancelled()
                    batch = queries[offset : offset + _MAX_WINDOW_WORKERS]
                    windows += len(batch)
                    futures = [pool.submit(_assess_one, query) for query in batch]
                    batch_answers = [future.result() for future in futures]
                    ctx.raise_if_cancelled()
                    for answer in batch_answers:
                        if answer is None:
                            incomplete = True
                            failed += 1
                            break
                        found.extend(proposal for proposal in answer if _enabled(proposal, profile))
                    if incomplete:
                        break
        if not incomplete:
            proposals[asset_id] = tuple(dict.fromkeys(found))
            retained += len(proposals[asset_id])
    state = StageState.NOT_AVAILABLE if failed else StageState.OK
    if not windows:
        state = StageState.SKIPPED
    detail = (
        f"{windows} contextual window(s), {retained} proposal(s), "
        f"{skipped} asset(s) without aligned multiword speech"
    )
    if failed:
        detail += (
            f"; advisor unavailable for {failed} asset(s); "
            "incomplete proposals discarded and original speech kept"
        )
    return proposals, (StageReport(stage="speech_semantics", state=state, detail=detail),)
