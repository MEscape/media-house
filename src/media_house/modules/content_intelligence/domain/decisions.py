"""Typed decision-model value objects and parsing (OpenRouter ``/api/alpha/decisions``).

Pure Python: no I/O, no network. Used by the OpenRouter decision adapter (default model
``typesafe/jev-1.14``) to ask fast calibrated yes/no (``noul``) and categorical (``choice``)
questions and validate their responses deterministically.
"""

import json
import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from hashlib import sha256
from typing import Final

from media_house.shared.errors import InvariantViolation

DEFAULT_DECISION_MODEL: Final = "typesafe/jev-1.14"
OPENROUTER_DECISIONS_ENDPOINT: Final = "https://openrouter.ai/api/alpha/decisions"
DECISION_CLIENT_VERSION: Final = "1"
#: Approximate cost cap check per request (400-1500 tokens at $0.042/1M is ~$0.00005).
ESTIMATED_DECISION_COST_USD: Final = 0.0002


@dataclass(frozen=True, slots=True)
class NoulQuestion:
    """Binary decision question returning calibrated ``P(true)`` in ``[0, 1]``."""

    instructions: str
    criteria: Mapping[str, str] | None = None

    def __post_init__(self) -> None:
        if not self.instructions.strip():
            raise InvariantViolation("NoulQuestion instructions must not be empty")

    def to_payload(self) -> dict[str, object]:
        out: dict[str, object] = {"type": "noul", "instructions": self.instructions}
        if self.criteria:
            out["criteria"] = dict(self.criteria)
        return out


@dataclass(frozen=True, slots=True)
class ChoiceQuestion:
    """Categorical decision question selecting one labelled option with probabilities."""

    instructions: str
    criteria: Mapping[str, str]

    def __post_init__(self) -> None:
        if not self.instructions.strip():
            raise InvariantViolation("ChoiceQuestion instructions must not be empty")
        if len(self.criteria) < 2:
            raise InvariantViolation("ChoiceQuestion needs at least two labelled criteria")

    def to_payload(self) -> dict[str, object]:
        return {
            "type": "choice",
            "instructions": self.instructions,
            "criteria": dict(self.criteria),
        }


type DecisionQuestion = NoulQuestion | ChoiceQuestion
type DecisionQuestions = Mapping[str, DecisionQuestion]


@dataclass(frozen=True, slots=True)
class DecisionAnswer:
    """One parsed answer returned by a decision model."""

    kind: str
    probability: float | None = None
    choice: str | None = None
    probabilities: Mapping[str, float] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class DecisionOutcome:
    """Validated answers and provenance from one decision call."""

    answers: Mapping[str, DecisionAnswer]
    model: str
    provider: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    cached: bool = False


def build_decision_payload(
    model: str,
    state: object,
    questions: Mapping[str, DecisionQuestion],
    *,
    zero_data_retention: bool = False,
) -> dict[str, object]:
    """Serialize one ``/api/alpha/decisions`` request body."""
    if not model.strip():
        raise InvariantViolation("Decision model id must not be empty")
    if not questions:
        raise InvariantViolation("At least one decision question is required")
    body: dict[str, object] = {
        "model": model,
        "state": state,
        "questions": {name: q.to_payload() for name, q in sorted(questions.items())},
    }
    if zero_data_retention:
        body["provider"] = {"zdr": True, "data_collection": "deny"}
    return body


def decision_cache_key(
    model: str,
    state: object,
    questions: Mapping[str, DecisionQuestion],
    *,
    prompt_version: str = "1",
    zero_data_retention: bool = False,
) -> str:
    """Deterministic SHA-256 key covering model, version, state, and questions."""
    canonical = json.dumps(
        {
            "v": DECISION_CLIENT_VERSION,
            "prompt_version": prompt_version,
            "model": model,
            "zdr": zero_data_retention,
            "state": state,
            "questions": {name: q.to_payload() for name, q in sorted(questions.items())},
        },
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    )
    return sha256(canonical.encode("utf-8")).hexdigest()


def _finite_prob(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    f = float(value)
    if not math.isfinite(f) or not 0.0 <= f <= 1.0:
        return None
    return f


def _parse_answer(raw: object) -> DecisionAnswer:
    if not isinstance(raw, Mapping):
        raise ValueError(f"decision answer must be an object, got {type(raw).__name__}")
    kind = str(raw.get("type", "")).strip()
    if kind == "noul":
        prob = _finite_prob(raw.get("noul"))
        if prob is None:
            probs = raw.get("probabilities")
            if isinstance(probs, Mapping):
                prob = _finite_prob(probs.get("true"))
        if prob is None:
            for key in ("probability", "p", "score"):
                prob = _finite_prob(raw.get(key))
                if prob is not None:
                    break
        if prob is None:
            raise ValueError(f"noul answer missing valid probability: {raw!r}")
        return DecisionAnswer(kind="noul", probability=prob)
    if kind == "choice":
        choice = raw.get("choice")
        if not isinstance(choice, str) or not choice.strip():
            raise ValueError(f"choice answer missing choice label: {raw!r}")
        raw_probs = raw.get("probabilities")
        probs_map: dict[str, float] = {}
        if isinstance(raw_probs, Mapping):
            for label, val in raw_probs.items():
                parsed = _finite_prob(val)
                if parsed is not None:
                    probs_map[str(label)] = parsed
        top = probs_map.get(choice)
        return DecisionAnswer(
            kind="choice",
            probability=top,
            choice=choice,
            probabilities=probs_map,
        )
    raise ValueError(f"unsupported decision answer type {kind!r}")


def parse_decision_response(
    payload: Mapping[str, object],
    expected_questions: Mapping[str, DecisionQuestion],
    *,
    requested_model: str = DEFAULT_DECISION_MODEL,
) -> DecisionOutcome:
    """Parse and validate a raw JSON object from OpenRouter ``/api/alpha/decisions``."""
    raw_answers = payload.get("answers")
    if not isinstance(raw_answers, Mapping):
        raise ValueError("decision response missing 'answers' object")
    answers: dict[str, DecisionAnswer] = {}
    for name in expected_questions:
        if name not in raw_answers:
            raise ValueError(f"decision response missing answer for {name!r}")
        answers[name] = _parse_answer(raw_answers[name])
    usage = payload.get("usage")
    in_tok = out_tok = 0
    cost = 0.0
    if isinstance(usage, Mapping):
        raw_in = usage.get("input_tokens")
        raw_out = usage.get("output_tokens")
        raw_cost = usage.get("cost")
        if isinstance(raw_in, int) and not isinstance(raw_in, bool) and raw_in >= 0:
            in_tok = raw_in
        if isinstance(raw_out, int) and not isinstance(raw_out, bool) and raw_out >= 0:
            out_tok = raw_out
        if (
            isinstance(raw_cost, int | float)
            and not isinstance(raw_cost, bool)
            and math.isfinite(raw_cost)
            and raw_cost >= 0.0
        ):
            cost = float(raw_cost)
    served_model = payload.get("model")
    provider = payload.get("provider")
    return DecisionOutcome(
        answers=answers,
        model=served_model.strip()
        if isinstance(served_model, str) and served_model.strip()
        else requested_model,
        provider=provider.strip() if isinstance(provider, str) and provider.strip() else None,
        input_tokens=in_tok,
        output_tokens=out_tok,
        cost_usd=cost,
        cached=False,
    )


def outcome_to_json(outcome: DecisionOutcome) -> str:
    """Serialize a :class:`DecisionOutcome` for MediaLibrary cache storage."""
    return json.dumps(
        {
            "model": outcome.model,
            "provider": outcome.provider,
            "input_tokens": outcome.input_tokens,
            "output_tokens": outcome.output_tokens,
            "cost_usd": outcome.cost_usd,
            "answers": {
                name: {
                    "kind": ans.kind,
                    "probability": ans.probability,
                    "choice": ans.choice,
                    "probabilities": dict(ans.probabilities),
                }
                for name, ans in sorted(outcome.answers.items())
            },
        },
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
    )


def outcome_from_json(
    raw: str, expected_questions: Mapping[str, DecisionQuestion]
) -> DecisionOutcome:
    """Deserialize a cached :class:`DecisionOutcome`, validating expected keys."""
    doc = json.loads(raw)
    if not isinstance(doc, Mapping) or not isinstance(doc.get("answers"), Mapping):
        raise ValueError("invalid cached decision outcome")
    answers: dict[str, DecisionAnswer] = {}
    raw_answers = doc["answers"]
    for name in expected_questions:
        entry = raw_answers.get(name)
        if not isinstance(entry, Mapping):
            raise ValueError(f"cached decision outcome missing {name!r}")
        kind = str(entry.get("kind", ""))
        prob = (
            _finite_prob(entry.get("probability")) if entry.get("probability") is not None else None
        )
        choice = entry.get("choice")
        raw_probs = entry.get("probabilities")
        probs: dict[str, float] = {}
        if isinstance(raw_probs, Mapping):
            for k, v in raw_probs.items():
                parsed = _finite_prob(v)
                if parsed is not None:
                    probs[str(k)] = parsed
        if kind == "noul" and prob is None:
            raise ValueError(f"cached noul answer missing probability for {name!r}")
        answers[name] = DecisionAnswer(
            kind=kind,
            probability=prob,
            choice=choice if isinstance(choice, str) else None,
            probabilities=probs,
        )
    return DecisionOutcome(
        answers=answers,
        model=str(doc.get("model") or DEFAULT_DECISION_MODEL),
        provider=str(doc["provider"]) if isinstance(doc.get("provider"), str) else None,
        input_tokens=int(doc.get("input_tokens") or 0),
        output_tokens=int(doc.get("output_tokens") or 0),
        cost_usd=float(doc.get("cost_usd") or 0.0),
        cached=True,
    )
