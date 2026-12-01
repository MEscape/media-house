"""Does Jev (``typesafe/jev-1.14``, OpenRouter decisions API) help find spoken mistakes?

Two questions are put to the decision model for every corpus case, then scored against the labels:

* ``screen``  "does this passage contain something an editor would cut?" - the cheap local-or-
  decision-model gate that would decide which windows reach the (dearer) language model;
* ``verify``  for every removal the language model proposed (a recorded run): "does the speaker
  themselves reject this passage and say it again, correctly, afterwards?" - a second opinion on
  each cut.

    python -m scripts.speech_quality.bench_jev screen
    python -m scripts.speech_quality.bench_jev verify <recorded.json>

Needs ``MEDIA_HOUSE_SECRET_OPENROUTER_API_KEY`` (environment or ``.env``). Raw answers go to
``--out`` so a run can be inspected.
"""

import argparse
import http.client
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

from scripts.speech_quality.bench_speech_edits import _load_dotenv
from scripts.speech_quality.speech_edit_corpus import Kind, Labelled, labelled_cases

MODEL = "typesafe/jev-1.14"
_SCREEN = {
    "type": "noul",
    "instructions": (
        "Is there a passage in this spoken recording that the speaker themselves wants gone, so "
        "that a video editor would cut it? That means: a statement the speaker rejects and then "
        "says again differently or correctly, a failed take that is started again, a sentence "
        "that is abandoned and restarted, or a stumble or filler."
    ),
    "criteria": {
        "true": "The speaker rejects, abandons, restarts or stumbles over their own words.",
        "false": (
            "Everything is said once and meant: opinions that change, different sources that "
            "contradict each other, quotes of a mistake, answers like 'no', deliberate "
            "repetition for effect, and another speaker disagreeing are NOT mistakes."
        ),
    },
}


def _post(key: str, payload: dict[str, Any]) -> dict[str, Any]:
    connection = http.client.HTTPSConnection("openrouter.ai", timeout=60)
    try:
        connection.request(
            "POST",
            "/api/alpha/decisions",
            body=json.dumps(payload, ensure_ascii=False).encode(),
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        )
        response = connection.getresponse()
        body = response.read().decode()
        if response.status != 200:
            raise RuntimeError(f"HTTP {response.status}: {body[:300]}")
        return json.loads(body)  # type: ignore[no-any-return]
    finally:
        connection.close()


def probability(answer: dict[str, Any]) -> float:
    """P(true) of a ``noul`` answer, whichever of the documented shapes comes back."""
    if isinstance(answer.get("noul"), int | float):
        return float(answer["noul"])
    probs = answer.get("probabilities")
    if isinstance(probs, dict) and "true" in probs:
        return float(probs["true"])
    for name in ("probability", "p", "score"):
        if isinstance(answer.get(name), int | float):
            return float(answer[name])
    value = answer.get("value", answer.get("answer"))
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    raise ValueError(f"no probability in {answer!r}")


def transcript(case: Labelled) -> str:
    return " ".join(
        (
            f"[{w.speaker}] "
            if w.speaker and (i == 0 or case.words[i - 1].speaker != w.speaker)
            else ""
        )
        + (w.raw or w.text)
        + (" (pause)" if i + 1 < len(case.words) and case.words[i + 1].start - w.end > 0.6 else "")
        for i, w in enumerate(case.words)
    )


def auc(scored: list[tuple[float, bool]]) -> float:
    positives = [s for s, y in scored if y]
    negatives = [s for s, y in scored if not y]
    if not positives or not negatives:
        return float("nan")
    wins = sum((p > n) + 0.5 * (p == n) for p in positives for n in negatives)
    return wins / (len(positives) * len(negatives))


def screen(key: str, cases: tuple[Labelled, ...], out: Path) -> None:
    rows: list[tuple[Labelled, float, float]] = []
    for case in cases:
        started = time.monotonic()
        raw = _post(
            key,
            {
                "model": MODEL,
                "state": {"transcript": transcript(case)},
                "questions": {"cut": _SCREEN},
            },
        )
        seconds = time.monotonic() - started
        (out / f"screen_{case.case.id}.json").write_text(
            json.dumps(raw, ensure_ascii=False, indent=1)
        )
        rows.append((case, probability(raw["answers"]["cut"]), seconds))
    scored = [(p, bool(c.must)) for c, p, _ in rows]
    print(
        f"screen: {len(rows)} cases, AUC {auc(scored):.3f}, p50 latency "
        f"{sorted(s for *_, s in rows)[len(rows) // 2]:.2f} s"
    )
    for threshold in (0.3, 0.5, 0.7):
        missed = [c.case.id for c, p, _ in rows if c.must and p < threshold]
        flagged = [c.case.id for c, p, _ in rows if not c.must and p >= threshold]
        guards = sum(1 for c, *_ in rows if not c.must)
        print(
            f"  tau {threshold}: recall {1 - len(missed) / sum(1 for c, *_ in rows if c.must):.3f}"
            f" (missed {missed}); guards flagged {len(flagged)}/{guards} {flagged}"
        )
    for case, p, _ in rows:
        print(f"  {case.case.kind.value:17} {case.case.id:38} p={p:.2f}")


def verify(key: str, cases: tuple[Labelled, ...], recorded: Path, out: Path) -> None:
    from scripts.speech_quality.bench_speech_edits import _edit_from_json

    answers = json.loads(recorded.read_text(encoding="utf-8"))["answers"]
    by_id = {c.case.id: c for c in cases}
    rows: list[tuple[str, bool, float]] = []
    for case_id, edits in answers.items():
        case = by_id[case_id]
        for raw in edits or []:
            edit = _edit_from_json(raw)
            if edit.classification.value in {
                "VALID_SPEECH",
                "NATURAL_PAUSE",
                "THINKING_PAUSE",
                "INTENTIONAL_PAUSE",
                "SELF_CORRECTION",
                "RETAKE",
            }:
                continue
            first, last = int(edit.first_word_id), int(edit.last_word_id)
            gone = " ".join((w.raw or w.text) for w in case.words[first : last + 1])
            after = " ".join((w.raw or w.text) for w in case.words[last + 1 : last + 9])
            truth = set(range(first, last + 1)) <= case.must | case.may
            state = {
                "transcript": transcript(case),
                "passage_to_cut": gone,
                "what_follows": after,
            }
            question = {
                "type": "noul",
                "instructions": (
                    "An editor wants to cut `passage_to_cut` from the recording. Is that right: "
                    "does the speaker themselves abandon, reject or redo exactly this passage "
                    "(a failed take, a rejected statement, a stumble or filler), with what "
                    "follows replacing it?"
                ),
                "criteria": {
                    "true": (
                        "The speaker drops this passage and says it again or says something "
                        "that replaces it."
                    ),
                    "false": (
                        "The passage is something the speaker means: a fact, an opinion, a "
                        "quote, a contrast or another speaker."
                    ),
                },
            }
            raw = _post(key, {"model": MODEL, "state": state, "questions": {"ok": question}})
            (out / f"verify_{case_id}_{first}.json").write_text(
                json.dumps(raw, ensure_ascii=False, indent=1)
            )
            rows.append((case_id, truth, probability(raw["answers"]["ok"])))
    print(f"verify: {len(rows)} proposed removals, AUC {auc([(p, t) for _, t, p in rows]):.3f}")
    for threshold in (0.3, 0.5, 0.7):
        wrong = [i for i, t, p in rows if not t and p >= threshold]
        lost = [i for i, t, p in rows if t and p < threshold]
        print(
            f"  tau {threshold}: wrong cuts still passing {len(wrong)} {wrong}; "
            f"right cuts blocked {len(lost)} {lost}"
        )
    for case_id, truth, p in rows:
        print(f"  {'right' if truth else 'WRONG'} {case_id:38} p={p:.2f}")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("mode", choices=("screen", "verify"))
    parser.add_argument("recorded", nargs="?", type=Path)
    parser.add_argument("--out", type=Path, default=Path("scratch/jev_bench"))
    args = parser.parse_args()
    _load_dotenv()
    key = os.environ.get("MEDIA_HOUSE_SECRET_OPENROUTER_API_KEY", "")
    if not key:
        parser.error("MEDIA_HOUSE_SECRET_OPENROUTER_API_KEY is not set")
    args.out.mkdir(parents=True, exist_ok=True)
    cases = labelled_cases()
    if args.mode == "screen":
        screen(key, cases, args.out)
    else:
        if args.recorded is None:
            parser.error("verify needs a recorded run")
        verify(key, cases, args.recorded, args.out)
    _ = Kind
    return 0


if __name__ == "__main__":
    sys.exit(main())
