"""LLM-backed coverage, continuity and narrative advisors."""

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
from media_house.modules.editing_intelligence.domain.narrative import (
    NarrativeAnswer,
    NarrativeQuery,
    NarrativeStep,
    ReviewAnswer,
    ReviewItem,
    ReviewQuery,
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


_NARRATIVE_VERSION = "10"
_NARRATIVE_SYSTEM = (
    "You are the editor of a YouTube Short that is cut from a long video. You get the spoken "
    "SENTENCES of the long video, numbered in the order they were said, each with its length and "
    "its position ('at', 0 = start of the video, 1 = end). Plan the Short so that it plays as "
    "ONE continuous story that a viewer who never saw the long video understands.\n"
    "You choose RANGES of consecutive sentences, written 's012-s015' (or 's012' for one "
    "sentence): a range keeps the speaker's own words together, so a product is told as the "
    "speaker told it: its name, what is special about it, what it costs. A lone price ('Die "
    "kosten 4,50 Euro.', '19,95 Euro.') or a lone pointing sentence is useless: take the "
    "sentences before it that name the thing. Ranges are at most 8 sentences.\n"
    "You do NOT list the ranges in the order of the video. You fill the slots of a plan; the "
    "editor then fits as many as the length allows (between LOW and HIGH seconds, most important "
    "first) and plays them in their original order, so never add up seconds.\n"
    "Slots:\n"
    '- "hook": ONE range that makes a stranger want to keep watching and that the Short pays '
    "off (a question, a bold claim, a stake). Short: a sentence or two.\n"
    '- "payoff": ONE range that answers the hook (the total, the verdict, the result).\n'
    '- "cta": ONE range with the call to action (the discount code), or null. Take the sentence '
    "that says the code itself.\n"
    '- "context": 0 or 1 range a stranger needs before the highlights (what this is, where it '
    "is bought). Short.\n"
    '- "highlights": 10 to 16 ranges, best first, taken from ACROSS the whole video (spread them '
    "over all values of 'at'; do not stay in the first half). This Short is a RAPID FIRE of "
    "articles: every range is ONE DIFFERENT article, as short as it can be told (its name and "
    "its price: one or two sentences, 2-4 seconds), so that as many different articles as the "
    "length allows are seen, each cut in as fast as the next. Never two ranges about the same "
    "article. Always include the most expensive/finale one and a few cheap or odd ones; "
    "Each must follow from what the Short has told so far; do not choose a range that only "
    "announces something ('Weiter geht's. Wir haben auch ein Raketenset dabei.').\n"
    "A Short must carry the IMPORTANCES of the long video, not just pleasant lines: (1) the "
    "stake or question that opens it, (2) WHERE it happens or is bought (the shop's name said "
    "aloud), (3) the single biggest, most expensive or finale item, (4) one or two cheap or "
    "surprising items, (5) the total or verdict, (6) the code. Check your list against these "
    "six before you answer; a list with the code but without the shop's name, or without the "
    "biggest item, is incomplete.\n"
    "Do not pick by excitement alone: a plainer range that connects two others is worth more "
    "than a striking line that stands alone. Pick the narrative structure that fits THIS video "
    "(claim-evidence-payoff, question-exploration-answer, problem-solution ...) and say how the "
    "Short flows in one sentence.\n"
    'Return JSON only: {"structure": "<name>", "hook": "<range>", "payoff": "<range>", "cta": '
    '"<range or null>", "context": ["<range>"], "highlights": ["<range>"], '
    '"flow": "<one sentence>"}. Only use sentence numbers that appear in the input.'
)


class LlmNarrativeAdvisor:
    """Chooses the thoughts of a Short with Content Intelligence's reasoning tier."""

    def __init__(self, generator: TaskTextGenerator) -> None:
        self._generator = generator

    def identity(self) -> str:
        if (
            not self._generator.is_enabled(TaskProfile.REASONING_EDITORIAL)
            or self._generator.unavailable(TaskProfile.REASONING_EDITORIAL) is not None
        ):
            return "llm-narrative/disabled"
        return (
            f"llm-narrative/{self._generator.identity(TaskProfile.REASONING_EDITORIAL)}"
            f"/v{_NARRATIVE_VERSION}"
        )

    def review(self, query: ReviewQuery) -> ReviewAnswer | None:
        if (
            not self._generator.is_enabled(TaskProfile.REASONING_EDITORIAL)
            or self._generator.unavailable(TaskProfile.REASONING_EDITORIAL) is not None
        ):
            return None
        return _llm_review(self._generator, query)

    def compose(self, query: NarrativeQuery) -> NarrativeAnswer | None:
        if (
            not self._generator.is_enabled(TaskProfile.REASONING_EDITORIAL)
            or self._generator.unavailable(TaskProfile.REASONING_EDITORIAL) is not None
        ):
            return None
        lines = [
            f"{t.thought_id} | {t.seconds}s | at {t.position:.2f} | {t.text}"
            for t in query.thoughts
        ]
        prompt = [
            f"LOW={query.low:.0f}s HIGH={query.high:.0f}s (about {query.count} sentences fit)",
            *lines,
        ]
        if query.brand:
            prompt.insert(
                1,
                f"The Short is about the shop {query.brand}: a viewer must hear its name (a "
                "sentence that says it, e.g. where the order is placed or the shop's web address) "
                "and the Short must make clear that this is what the video is about.",
            )
        if query.codes:
            prompt.insert(
                1,
                "Official code(s): " + ", ".join(query.codes) + ". A sentence that says any other "
                "code is a slip of the tongue and has been left out of the list.",
            )
        if query.feedback:
            prompt += [
                "",
                f"The Short made from your previous list ({', '.join(query.previous)}) had these "
                "problems; list again, fixing them:",
                *query.feedback,
            ]
        try:
            outcome = self._generator.generate_for_task(
                TaskProfile.REASONING_EDITORIAL,
                _NARRATIVE_SYSTEM,
                "\n".join(prompt),
                CancellationToken(),
                validator=json_object_validator(required_keys=("hook", "highlights")),
                prompt_version=_NARRATIVE_VERSION,
                schema_version="1",
            )
            parsed = json.loads(outcome.text)
        except (MediaHouseError, ValueError, TypeError) as exc:
            _log.warning("Narrative LLM advisor fell back to the rules", error=str(exc))
            return None
        if not isinstance(parsed, dict):
            return None
        steps = _plan_steps(parsed)
        if not steps:
            return None
        structure = parsed.get("structure")
        rationale = parsed.get("flow")
        return NarrativeAnswer(
            structure=structure if isinstance(structure, str) else "",
            steps=steps,
            rationale=rationale if isinstance(rationale, str) else "",
        )


def _plan_steps(plan: dict[str, object]) -> tuple[NarrativeStep, ...]:
    """The plan's slots as a priority list: hook, payoff, call to action, context, highlights."""
    out: list[NarrativeStep] = []

    def add(role: str, value: object) -> None:
        items = value if isinstance(value, list) else [value]
        for item in items:
            if isinstance(item, str) and item.strip() and item.strip().lower() != "null":
                out.append(NarrativeStep(item.strip(), role))

    for role, key in (
        ("hook", "hook"),
        ("payoff", "payoff"),
        ("cta", "cta"),
        ("context", "context"),
        ("item", "highlights"),
    ):
        add(role, plan.get(key))
    return tuple(out)


_REVIEW_SYSTEM = (
    "You are a strict viewer and editor reviewing a finished YouTube Short, given as a script. "
    "The ranges R1..Rn play in this order, one right after the other, as one video. Under each "
    "range you may see the sentences that came right before it in the long video (they are NOT "
    "in the Short). Listen to the Short as a stranger who never saw the long video.\n"
    "For every range decide:\n"
    '- "ok": it makes sense where it is and follows from the range before it.\n'
    '- "extend_back": it starts on something that needs the sentences before it (a price or '
    "figure without the thing it belongs to, a 'she/they/the' without its noun, a half "
    'thought); say how many of the "before" sentences to add (1 to 3).\n'
    '- "drop": it adds nothing for the viewer, repeats another range, only announces '
    "something, or breaks the flow. Never drop a hook, a payoff or a call to action.\n"
    "Be sparing: the Short cannot get longer, every sentence you add costs room. Use "
    '"extend_back" only where a range is unintelligible without the sentences before it, and '
    'prefer "drop" for a weak or lone fragment: the editor fills the room with the next best '
    "range.\n"
    "Also score the whole Short from 1 to 10 for: hook, relevance, coherence (does it tell one "
    "story), relationships (does each range follow from the previous one), transitions, context "
    "(is enough context kept), speech (does the speech sound natural), progression, pacing. A "
    "Short whose ranges do not follow each other must not get a high coherence or relationships "
    "score.\n"
    'Return JSON only: {"ranges": [{"id": "R1", "action": "ok|extend_back|drop", "sentences": '
    '0, "why": "<short>"}], "scores": {"hook": 0, "relevance": 0, "coherence": 0, '
    '"relationships": 0, "transitions": 0, "context": 0, "speech": 0, "progression": 0, '
    '"pacing": 0}, "comment": "<the single biggest weakness>"}.'
)


def _review_prompt(query: ReviewQuery) -> tuple[str, dict[str, str]]:
    """The short as a script (R1 ...) and the map from R-numbers back to range ids."""
    lines: list[str] = []
    ids: dict[str, str] = {}
    for n, r in enumerate(query.ranges, start=1):
        key = f"R{n}"
        ids[key] = r.range_id
        lines.append(f"{key} [{r.role}]: {r.text}")
        lines += [f"    (before, not in the Short) {b}" for b in r.before]
    return "\n".join(lines), ids


def _review_answer(parsed: object, ids: dict[str, str]) -> ReviewAnswer | None:
    if not isinstance(parsed, dict):
        return None
    items: list[ReviewItem] = []
    for raw in parsed.get("ranges") or []:
        if not isinstance(raw, dict) or str(raw.get("id")) not in ids:
            continue
        n = raw.get("sentences")
        items.append(
            ReviewItem(
                ids[str(raw["id"])],
                str(raw.get("action", "ok")),
                int(n) if isinstance(n, (int, float)) and not isinstance(n, bool) else 0,
                str(raw.get("why", "")),
            )
        )
    scores = tuple(
        (str(k), float(v))
        for k, v in (parsed.get("scores") or {}).items()
        if isinstance(v, (int, float)) and not isinstance(v, bool)
    )
    comment = parsed.get("comment")
    return ReviewAnswer(tuple(items), scores, comment if isinstance(comment, str) else "")


def _llm_review(generator: TaskTextGenerator, query: ReviewQuery) -> ReviewAnswer | None:
    prompt, ids = _review_prompt(query)
    try:
        outcome = generator.generate_for_task(
            TaskProfile.REASONING_EDITORIAL,
            _REVIEW_SYSTEM,
            prompt,
            CancellationToken(),
            validator=json_object_validator(required_keys=("ranges",)),
            prompt_version=_NARRATIVE_VERSION,
            schema_version="1",
        )
        return _review_answer(json.loads(outcome.text), ids)
    except (MediaHouseError, ValueError, TypeError) as exc:
        _log.warning("Narrative review fell back to no review", error=str(exc))
        return None
