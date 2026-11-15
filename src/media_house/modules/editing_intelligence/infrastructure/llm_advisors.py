"""LLM-backed implementations of ``CoverageAdvisor`` and ``ContinuityAdvisor``."""

import json
from collections.abc import Sequence

from media_house.modules.content_intelligence.application.contracts import (
    TaskProfile,
    TaskTextGenerator,
    json_object_validator,
)
from media_house.modules.editing_intelligence.domain.facts import ShotChoice
from media_house.modules.editing_intelligence.domain.hooks import (
    ContinuityVerdict,
    CoverageQuery,
    CutQuery,
)
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import MediaHouseError
from media_house.shared.logging import get_logger

_log = get_logger(__name__)

_PROMPT_VERSION = "1"
_COVERAGE_SYSTEM = (
    "You rank candidate video shots to cover a spoken passage. "
    'Return JSON only: {"ordered_shot_ids": ["<shot_id>", ...]}. '
    "Only list shot_ids that appear in the input candidates; put the best visual match first."
)
_CONTINUITY_SYSTEM = (
    "You assess jump-cut continuity risk between two edit timestamps on the same recording. "
    'Return JSON only: {"risk": <float 0.0..1.0 or null>, "reason": "<short explanation>"}.'
)


class LlmCoverageAdvisor:
    """Re-ranks baseline B-roll/cover candidates using Content Intelligence's reasoning tier."""

    def __init__(self, generator: TaskTextGenerator) -> None:
        self._generator = generator

    def identity(self) -> str:
        if (
            not self._generator.is_enabled(TaskProfile.REASONING_EDITORIAL)
            or self._generator.unavailable(TaskProfile.REASONING_EDITORIAL) is not None
        ):
            return "llm-coverage/disabled"
        return f"llm-coverage/{self._generator.identity(TaskProfile.REASONING_EDITORIAL)}"

    def rank(self, query: CoverageQuery) -> Sequence[ShotChoice] | None:
        if len(query.baseline) <= 1:
            return None
        if (
            not self._generator.is_enabled(TaskProfile.REASONING_EDITORIAL)
            or self._generator.unavailable(TaskProfile.REASONING_EDITORIAL) is not None
        ):
            return None
        payload = {
            "section_id": query.section_id,
            "purpose": query.purpose,
            "concept": query.concept,
            "span": [round(query.start, 3), round(query.end, 3)],
            "candidates": [
                {
                    "shot_id": c.shot_id,
                    "asset_id": c.asset_id,
                    "grade": c.grade,
                    "rank": c.rank,
                    "warnings": list(c.warnings),
                }
                for c in query.baseline[:12]
            ],
        }
        try:
            outcome = self._generator.generate_for_task(
                TaskProfile.REASONING_EDITORIAL,
                _COVERAGE_SYSTEM,
                json.dumps(payload, sort_keys=True),
                CancellationToken(),
                validator=json_object_validator(required_keys=("ordered_shot_ids",)),
                source_asset_id=query.asset_id,
                prompt_version=_PROMPT_VERSION,
                schema_version="1",
            )
            parsed = json.loads(outcome.text)
        except (MediaHouseError, ValueError, TypeError) as exc:
            _log.debug("Coverage LLM advisor fell back to baseline", error=str(exc))
            return None
        raw_ids = parsed.get("ordered_shot_ids") if isinstance(parsed, dict) else None
        if not isinstance(raw_ids, list):
            return None

        by_id: dict[str, ShotChoice] = {c.shot_id: c for c in query.baseline}
        reordered: list[ShotChoice] = []
        seen: set[str] = set()
        for item in raw_ids:
            sid = str(item).strip()
            choice = by_id.get(sid)
            if choice is not None and sid not in seen:
                seen.add(sid)
                reordered.append(choice)
        if not reordered:
            return None
        for choice in query.baseline:
            if choice.shot_id not in seen:
                reordered.append(choice)
        return tuple(
            ShotChoice(
                asset_id=c.asset_id,
                shot_id=c.shot_id,
                grade=c.grade,
                rank=index,
                hint_start=c.hint_start,
                hint_end=c.hint_end,
                warnings=c.warnings,
            )
            for index, c in enumerate(reordered, start=1)
        )


class LlmContinuityAdvisor:
    """Assesses cut continuity using Content Intelligence's reasoning tier with safe fallback."""

    def __init__(self, generator: TaskTextGenerator) -> None:
        self._generator = generator

    def identity(self) -> str:
        if (
            not self._generator.is_enabled(TaskProfile.REASONING_EDITORIAL)
            or self._generator.unavailable(TaskProfile.REASONING_EDITORIAL) is not None
        ):
            return "llm-continuity/disabled"
        return f"llm-continuity/{self._generator.identity(TaskProfile.REASONING_EDITORIAL)}"

    def assess(self, query: CutQuery) -> ContinuityVerdict | None:
        if (
            not self._generator.is_enabled(TaskProfile.REASONING_EDITORIAL)
            or self._generator.unavailable(TaskProfile.REASONING_EDITORIAL) is not None
        ):
            return None
        payload = {
            "asset_id": query.asset_id,
            "leaves_at": round(query.leaves_at, 3),
            "resumes_at": round(query.resumes_at, 3),
            "gap_seconds": round(max(0.0, query.resumes_at - query.leaves_at), 3),
        }
        try:
            outcome = self._generator.generate_for_task(
                TaskProfile.REASONING_EDITORIAL,
                _CONTINUITY_SYSTEM,
                json.dumps(payload, sort_keys=True),
                CancellationToken(),
                validator=json_object_validator(required_keys=("risk", "reason")),
                source_asset_id=query.asset_id,
                prompt_version=_PROMPT_VERSION,
                schema_version="1",
            )
            parsed = json.loads(outcome.text)
        except (MediaHouseError, ValueError, TypeError) as exc:
            _log.debug("Continuity LLM advisor fell back to heuristics", error=str(exc))
            return None
        if not isinstance(parsed, dict):
            return None
        raw_risk = parsed.get("risk")
        reason = parsed.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            return None
        risk: float | None
        if raw_risk is None:
            risk = None
        elif isinstance(raw_risk, (int, float)) and not isinstance(raw_risk, bool):
            risk = max(0.0, min(1.0, float(raw_risk)))
        else:
            return None
        return ContinuityVerdict(risk=risk, reason=reason.strip())
