"""Collect contextual gap verdicts (pauses and unboxing non-speech sounds)."""

from collections.abc import Mapping, Sequence
from itertools import pairwise
from typing import Protocol

from media_house.modules.editing_intelligence.domain.facts import AssetEvidence
from media_house.modules.editing_intelligence.domain.model import StageReport
from media_house.modules.editing_intelligence.domain.profile import EditingProfile
from media_house.modules.editing_intelligence.domain.semantic import GapContext, GapVerdict
from media_house.modules.editing_intelligence.domain.speech import AudioIndex
from media_house.modules.editing_intelligence.domain.values import StageState
from media_house.shared.concurrency import CancellationToken, JobContext
from media_house.shared.errors import MediaHouseError, OperationCancelledError

#: Surrounding word window passed to the contextual gap advisor on each side of a gap.
_CONTEXT_WORDS = 25
#: Minimum gap duration (s) considered for contextual silence judgment.
_MIN_SILENCE_QUERY_S = 0.22
#: Minimum gap duration (s) considered when non-speech activity (packaging/handling/impulse) occurs.
_MIN_NONSPEECH_QUERY_S = 0.20
_IMPULSE_KINDS = frozenset({"impulse"})
_BREATH_KINDS = frozenset({"breath"})


class GapAdvisor(Protocol):
    """Contextual AI classifier for inter-word silences and non-speech sounds."""

    def identity(self) -> str: ...

    def assess(
        self, queries: Sequence[GapContext], cancellation: CancellationToken
    ) -> Mapping[str, GapVerdict] | None: ...


def collect_gap_contexts(
    asset_id: str,
    asset: AssetEvidence,
    profile: EditingProfile,
) -> tuple[GapContext, ...]:
    """Select candidate inter-word gaps that benefit from contextual intent classification."""
    audio = asset.audio
    if audio is None or len(audio.words) < 2:
        return ()
    index = AudioIndex(audio, asset.video.away if asset.video is not None else ())
    words = audio.words
    silence_floor = max(_MIN_SILENCE_QUERY_S, profile.pause_max)
    out: list[GapContext] = []
    for pos, (left, right) in enumerate(pairwise(words)):
        duration = right.start - left.end
        if duration < _MIN_NONSPEECH_QUERY_S:
            continue
        pause = index.pause_between(left.end, right.start)
        # Never ask an advisor to override measured human speech inside a gap.
        if pause is not None and pause.speech:
            continue
        handling_s = sum(b - a for a, b in pause.handling) if pause is not None else 0.0
        packaging_s = sum(b - a for a, b in pause.packaging) if pause is not None else 0.0
        has_impulse = bool(index.events_between(left.end, right.start, _IMPULSE_KINDS))
        has_breath = bool(index.events_between(left.end, right.start, _BREATH_KINDS))
        has_non_speech = (
            profile.cut_handling_noise and (handling_s > 0.0 or packaging_s > 0.0 or has_impulse)
        )
        if not has_non_speech and duration < silence_floor:
            continue
        before = " ".join(
            (w.raw or w.text) for w in words[max(0, pos + 1 - _CONTEXT_WORDS) : pos + 1]
        )
        after = " ".join(
            (w.raw or w.text) for w in words[pos + 1 : min(len(words), pos + 1 + _CONTEXT_WORDS)]
        )
        away = asset.video.away_share(left.end, right.start) if asset.video is not None else 0.0
        out.append(
            GapContext(
                asset_id=asset_id,
                gap_id=f"{asset_id}:{left.index}-{right.index}",
                left_word_index=left.index,
                right_word_index=right.index,
                start=left.end,
                end=right.start,
                duration=round(duration, 3),
                silence_ratio=None if pause is None else pause.silence_ratio,
                voiced_share=None if pause is None else pause.voiced_share,
                handling_seconds=round(handling_s, 3),
                packaging_seconds=round(packaging_s, 3),
                peak_relative_db=None if pause is None else pause.peak_relative_db,
                has_impulse=has_impulse,
                has_breath=has_breath,
                looking_away=round(away, 3),
                before_text=before,
                after_text=after,
                profile_name=profile.name,
                profile_description=profile.description,
            )
        )
    return tuple(out)


def analyze_gaps(
    evidence: Mapping[str, AssetEvidence],
    advisor: GapAdvisor | None,
    profile: EditingProfile,
    ctx: JobContext,
) -> tuple[dict[str, dict[tuple[int, int], GapVerdict]], tuple[StageReport, ...]]:
    """Classify candidate silences and non-speech gaps with surrounding transcript context."""
    ctx.raise_if_cancelled()
    if not profile.gap_ai_analysis:
        return {}, (
            StageReport(
                stage="gap_semantics",
                state=StageState.SKIPPED,
                detail="contextual gap analysis is disabled by the editing profile",
            ),
        )
    if advisor is None:
        return {}, (
            StageReport(
                stage="gap_semantics",
                state=StageState.NOT_AVAILABLE,
                detail="contextual gap advisor unavailable; deterministic rules apply",
            ),
        )

    verdicts: dict[str, dict[tuple[int, int], GapVerdict]] = {}
    queried = classified = failed = 0
    for asset_id, asset in evidence.items():
        ctx.raise_if_cancelled()
        queries = collect_gap_contexts(asset_id, asset, profile)
        if not queries:
            continue
        queried += len(queries)
        try:
            answer = advisor.assess(queries, ctx.cancellation)
        except OperationCancelledError:
            raise
        except MediaHouseError:
            answer = None
        ctx.raise_if_cancelled()
        if answer is None:
            failed += 1
            continue
        asset_map: dict[tuple[int, int], GapVerdict] = {}
        for query in queries:
            verdict = answer.get(query.gap_id)
            if verdict is not None:
                asset_map[(query.left_word_index, query.right_word_index)] = verdict
        if asset_map:
            verdicts[asset_id] = asset_map
            classified += len(asset_map)

    if failed:
        state = StageState.NOT_AVAILABLE
    elif not queried:
        state = StageState.SKIPPED
    else:
        state = StageState.OK
    detail = f"{queried} candidate gap(s), {classified} classified"
    if failed:
        detail += f"; advisor unavailable for {failed} asset(s), fell back to acoustic rules"
    return verdicts, (StageReport(stage="gap_semantics", state=state, detail=detail),)
