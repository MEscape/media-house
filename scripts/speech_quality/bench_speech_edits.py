"""Score spoken-edit decisions (which words go) on the labelled corpus.

Deciders, all scored through the SAME production validation (``executable_removal_positions``):

* ``oracle``   the labels as proposals: the ceiling of validation, no model involved;
* ``rules``    ``corrections.find_repair`` (the deterministic marker-word rule) alone;
* ``llm:<openrouter-model>[@effort]``  the production ``LlmSpeechAdvisor`` against OpenRouter
  (needs ``MEDIA_HOUSE_SECRET_OPENROUTER_API_KEY`` in the environment or ``.env``); every answer
  is recorded under ``--record`` so a later run can ``replay:<file>`` it without network;
* ``replay:<file>`` a recorded run.

Metrics (word level, micro-averaged; guards are cases with nothing to remove):

* ``recall``       share of must-remove words that really leave;
* ``precision``    share of removed words that were removable (must or may);
* ``harm``         valid words removed (the number that must stay at 0);
* ``exact``        cases whose removal equals the labels (may-words free);
* ``safe``         cases with no valid word removed.

    python -m scripts.speech_quality.bench_speech_edits oracle rules --json out.json
    python -m scripts.speech_quality.bench_speech_edits llm:anthropic/claude-haiku-5.5@low
"""

import argparse
import json
import os
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field
from itertools import groupby
from pathlib import Path
from typing import Any

from scripts.speech_quality.speech_edit_corpus import Kind, Labelled, labelled_cases

from media_house.modules.editing_intelligence.domain import semantic
from media_house.modules.editing_intelligence.domain.corrections import find_repair
from media_house.modules.editing_intelligence.domain.profile import EditingProfile
from media_house.modules.editing_intelligence.domain.semantic import (
    SpeechClassification,
    SpeechEdit,
    executable_removal_positions,
    speech_windows,
)
from media_house.shared.concurrency import CancellationToken

REPOSITORY = Path(__file__).resolve().parents[2]
#: The confidence the production profile asks of a semantic proposal.
SEMANTIC_CONFIDENCE = EditingProfile(name="bench").semantic_confidence

type Decider = Callable[[Labelled], Sequence[SpeechEdit] | None]


def _runs(positions: Sequence[int]) -> list[list[int]]:
    return [
        [p for _, p in group]
        for _, group in groupby(enumerate(sorted(positions)), key=lambda t: t[1] - t[0])
    ]


_CLASS = {
    Kind.CORRECTION: SpeechClassification.INCORRECT_STATEMENT,
    Kind.NUMBER: SpeechClassification.INCORRECT_STATEMENT,
    Kind.ABANDONED: SpeechClassification.ABANDONED_SENTENCE,
    Kind.FAILED_TAKE: SpeechClassification.FAILED_TAKE,
    Kind.RETAKES: SpeechClassification.FAILED_TAKE,
    Kind.STUMBLE: SpeechClassification.VERBAL_STUMBLE,
    Kind.FILLER: SpeechClassification.FILLER_WORD,
    Kind.GUARD: SpeechClassification.VALID_SPEECH,
}


def oracle(case: Labelled) -> list[SpeechEdit]:
    out: list[SpeechEdit] = []
    for run in _runs(sorted(case.must)):
        later = [w.index for w in case.words if w.index > run[-1] and w.index not in case.must][:2]
        kind = _CLASS[case.case.kind]
        out.append(
            SpeechEdit(
                first_word_id=str(run[0]),
                last_word_id=str(run[-1]),
                classification=kind,
                confidence=0.97,
                reason="labelled removal",
                replacement_word_ids=()
                if kind is SpeechClassification.FILLER_WORD
                else tuple(str(i) for i in later),
                explicit_rejection=True,
            )
        )
    return out


def rules(case: Labelled) -> list[SpeechEdit]:
    spoken = [(w.raw or w.text, w.start, w.end) for w in case.words]
    out: list[SpeechEdit] = []
    for i, word in enumerate(case.words):
        gap = word.start - case.words[i - 1].end if i else 0.0
        repair = find_repair(spoken, i, pause_before=gap)
        if repair is None:
            continue
        out.append(
            SpeechEdit(
                first_word_id=str(repair.first),
                last_word_id=str(repair.resume - 1),
                classification=SpeechClassification.INCORRECT_STATEMENT,
                confidence=0.97,
                reason="marker word and restatement",
                replacement_word_ids=(str(repair.resume), str(repair.resume + 1)),
                explicit_rejection=True,
            )
        )
    return out


def _load_dotenv() -> None:
    env = REPOSITORY / ".env"
    if not env.exists():
        env = Path.cwd().parents[1] / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        key, sep, value = line.partition("=")
        if sep and key.strip() and not key.startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


@dataclass(slots=True)
class _Outcome:
    text: str


class _Generator:
    """The two members ``LlmSpeechAdvisor`` uses, over one OpenRouter model (no router/cache)."""

    def __init__(self, model_id: str, effort: str | None) -> None:
        from dataclasses import replace

        from media_house.modules.content_intelligence.application.generation import (
            ConfiguredTextGenerator,
        )
        from media_house.modules.content_intelligence.domain.config import provider_llm_settings
        from media_house.modules.content_intelligence.infrastructure.loopback_llm import (
            LoopbackChatModel,
        )

        settings = replace(
            provider_llm_settings("openrouter", model_id, max_attempts=2), reasoning=effort
        )
        model = LoopbackChatModel(
            secret=lambda name: os.environ.get(f"MEDIA_HOUSE_SECRET_{name.upper()}")
        )
        self._inner = ConfiguredTextGenerator(model, settings)
        self.model_id, self.calls, self.seconds = model_id, 0, 0.0

    def is_enabled(self, profile: object = None) -> bool:
        return True

    def unavailable(self, profile: object = None) -> str | None:
        return self._inner.unavailable()

    def identity(self, profile: object = None) -> str:
        return self.model_id

    def generate_for_task(
        self,
        profile: object,
        system: str,
        user: str,
        cancellation: CancellationToken,
        *,
        validator: Callable[[str], str | None] | None = None,
        **_: Any,
    ) -> _Outcome:
        from media_house.shared.errors import ExternalSystemError

        problem = ""
        for _attempt in range(2):
            started = time.monotonic()
            text = self._inner.generate(
                system,
                user + (f"\n\nYour previous answer was invalid: {problem}" if problem else ""),
                cancellation,
            )
            self.calls += 1
            self.seconds += time.monotonic() - started
            found = validator(text) if validator else None
            if found is None:
                return _Outcome(text)
            problem = found
        raise ExternalSystemError(f"model answer rejected: {problem}")


def llm(spec: str, *, use_jev: bool = False) -> tuple[Decider, _Generator]:
    from media_house.modules.content_intelligence.infrastructure.openrouter_decisions import (
        OpenRouterDecisionService,
    )
    from media_house.modules.editing_intelligence.infrastructure.speech_advisor import (
        LlmSpeechAdvisor,
    )

    model_id, _, effort = spec.partition("@")
    generator = _Generator(model_id, effort or None)
    decision = (
        OpenRouterDecisionService(
            secret=lambda name: os.environ.get(f"MEDIA_HOUSE_SECRET_{name.upper()}")
        )
        if use_jev
        else None
    )
    advisor = LlmSpeechAdvisor(generator, decision=decision)  # type: ignore[arg-type]

    def decide(case: Labelled) -> Sequence[SpeechEdit] | None:
        found: list[SpeechEdit] = []
        for query in speech_windows("bench", case.words):
            answer = advisor.assess(query, CancellationToken())
            if answer is None:
                return None
            found.extend(answer)
        return found

    return decide, generator


def _edit_to_json(edit: SpeechEdit) -> dict[str, object]:
    return {
        "first_word_id": edit.first_word_id,
        "last_word_id": edit.last_word_id,
        "classification": edit.classification.value,
        "confidence": edit.confidence,
        "reason": edit.reason,
        "replacement_word_ids": list(edit.replacement_word_ids),
        "explicit_rejection": edit.explicit_rejection,
    }


def _edit_from_json(raw: dict[str, Any]) -> SpeechEdit:
    return SpeechEdit(
        first_word_id=raw["first_word_id"],
        last_word_id=raw["last_word_id"],
        classification=SpeechClassification(raw["classification"]),
        confidence=raw["confidence"],
        reason=raw["reason"],
        replacement_word_ids=tuple(raw["replacement_word_ids"]),
        explicit_rejection=raw["explicit_rejection"],
    )


def replay(path: Path) -> Decider:
    recorded = json.loads(path.read_text(encoding="utf-8"))["answers"]

    def decide(case: Labelled) -> Sequence[SpeechEdit] | None:
        raw = recorded.get(case.case.id)
        return None if raw is None else [_edit_from_json(e) for e in raw]

    return decide


@dataclass(slots=True)
class CaseResult:
    id: str
    kind: str
    must: int
    removed: list[int]
    missed: list[int]
    harmed: list[int]
    proposed: int
    unavailable: bool = False

    @property
    def exact(self) -> bool:
        return not self.missed and not self.harmed


@dataclass(slots=True)
class Report:
    name: str
    cases: list[CaseResult] = field(default_factory=list)
    seconds: float = 0.0
    llm_calls: int | None = None

    def totals(self) -> dict[str, object]:
        must = sum(c.must for c in self.cases)
        removed = sum(len(c.removed) for c in self.cases)
        missed = sum(len(c.missed) for c in self.cases)
        harm = sum(len(c.harmed) for c in self.cases)
        guards = [c for c in self.cases if c.kind == Kind.GUARD]
        editing = [c for c in self.cases if c.kind != Kind.GUARD]

        def ratio(a: float, b: float) -> float | None:
            return None if b == 0 else round(a / b, 4)

        return {
            "decider": self.name,
            "cases": len(self.cases),
            "must_words": must,
            "recall": ratio(must - missed, must),
            "precision": ratio(removed - harm, removed),
            "harm_words": harm,
            "exact_cases": f"{sum(c.exact for c in self.cases)}/{len(self.cases)}",
            "safe_cases": f"{sum(not c.harmed for c in self.cases)}/{len(self.cases)}",
            "guards_untouched": f"{sum(not c.removed for c in guards)}/{len(guards)}",
            "edits_fully_found": f"{sum(not c.missed for c in editing)}/{len(editing)}",
            "llm_calls": self.llm_calls if self.llm_calls is not None else "-",
            "unavailable": sum(c.unavailable for c in self.cases),
            "seconds": round(self.seconds, 1),
        }


def run(
    name: str,
    decide: Decider,
    cases: Sequence[Labelled],
    *,
    confidence: float = SEMANTIC_CONFIDENCE,
) -> Report:
    report = Report(name)
    started = time.monotonic()
    for case in cases:
        proposals = decide(case)
        removed = (
            executable_removal_positions(case.words, proposals, confidence)
            if proposals
            else frozenset[int]()
        )
        report.cases.append(
            CaseResult(
                id=case.case.id,
                kind=case.case.kind.value,
                must=len(case.must),
                removed=sorted(removed),
                missed=sorted(case.must - removed),
                harmed=sorted(removed & case.keep),
                proposed=len(proposals or ()),
                unavailable=proposals is None,
            )
        )
    report.seconds = time.monotonic() - started
    return report


def _markdown(reports: Sequence[Report]) -> str:
    keys = list(reports[0].totals())
    lines = ["| " + " | ".join(keys) + " |", "|" + "---|" * len(keys)]
    lines += ["| " + " | ".join(str(r.totals()[k]) for k in keys) + " |" for r in reports]
    for report in reports:
        bad = [c for c in report.cases if not c.exact]
        if bad:
            lines.append(f"\n{report.name}: not exact")
            lines += [
                f"- `{c.id}` ({c.kind}): missed {c.missed} harmed {c.harmed}"
                + (" [advisor unavailable]" if c.unavailable else "")
                for c in bad
            ]
    return "\n".join(lines)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("deciders", nargs="+")
    parser.add_argument("--json", type=Path)
    parser.add_argument("--record", type=Path, help="directory for recorded model answers")
    parser.add_argument(
        "--confidence",
        type=float,
        default=SEMANTIC_CONFIDENCE,
        help="semantic confidence threshold (default: current EditingProfile default)",
    )
    parser.add_argument(
        "--legacy-gate",
        action="store_true",
        help="ask 0.7 recognition confidence of every word, as before the removal-gate fix",
    )
    args = parser.parse_args()
    if args.legacy_gate:
        semantic.REMOVED_WORD_CONFIDENCE = semantic.REPLACEMENT_WORD_CONFIDENCE = 0.7
    cases = labelled_cases()
    reports: list[Report] = []
    for spec in args.deciders:
        generator: _Generator | None = None
        if spec == "oracle":
            decide: Decider = oracle
        elif spec == "rules":
            decide = rules
        elif spec.startswith("replay:"):
            decide = replay(Path(spec.removeprefix("replay:")))
        elif spec.startswith("jev+llm:"):
            _load_dotenv()
            decide, generator = llm(spec.removeprefix("jev+llm:"), use_jev=True)
        elif spec.startswith("llm:"):
            _load_dotenv()
            decide, generator = llm(spec.removeprefix("llm:"), use_jev=False)
        else:
            parser.error(f"unknown decider {spec!r}")
        answers: dict[str, list[dict[str, object]] | None] = {}

        def recording(
            case: Labelled,
            inner: Decider = decide,
            sink: dict[str, list[dict[str, object]] | None] = answers,
        ) -> Sequence[SpeechEdit] | None:
            got = inner(case)
            sink[case.case.id] = None if got is None else [_edit_to_json(e) for e in got]
            return got

        report = run(spec, recording, cases, confidence=args.confidence)
        if generator is not None:
            report.name = spec
            report.llm_calls = generator.calls
            print(f"{spec}: {generator.calls} LLM calls, {generator.seconds:.1f} s of LLM time")
        reports.append(report)
        if args.record and (spec.startswith("llm:") or spec.startswith("jev+llm:")):
            args.record.mkdir(parents=True, exist_ok=True)
            tag = spec.replace(":", "_").replace("/", "_").replace("@", "_").replace("+", "_")
            (args.record / f"{tag}.json").write_text(
                json.dumps({"decider": spec, "answers": answers}, ensure_ascii=False, indent=1),
                encoding="utf-8",
            )
    print(_markdown(reports))
    if args.json:
        args.json.write_text(
            json.dumps(
                [{"totals": r.totals(), "cases": [asdict(c) for c in r.cases]} for r in reports],
                ensure_ascii=False,
                indent=1,
            ),
            encoding="utf-8",
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
