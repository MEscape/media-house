"""BM-1: does a script sentence state only what the facts say? (ALDI facts, 64 hand-labelled items)

    python3 benchmarks/model_selection/bench_fact_check.py chat:openrouter:anthropic/claude-haiku-5.5 ...
    python3 benchmarks/model_selection/bench_fact_check.py --score

Positive class = "unsupported" (the error we want caught). Same facts, same wording for every
route; chat routes get the question as a JSON task, decision routes as a ``noul`` question.
Results: ``results/fact_check/<route>.jsonl`` (one line per item, raw answer kept).
"""

import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import harness  # noqa: E402

HERE = Path(__file__).parent
FACTS = (HERE / "data/aldi_facts.md").read_text(encoding="utf-8")
SET = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--set=")), "items")
ITEMS = [json.loads(x) for x in (HERE / f"data/fact_check_{SET}.jsonl").read_text("utf-8").splitlines()]
OUT = HERE / ("results/fact_check" if SET == "items" else f"results/fact_check_{SET}")
PROMPT_VERSION = "fc-1"

INSTRUCTION = "Is the sentence fully supported by the facts?"
CRITERIA = {
    "true": "Every claim in the sentence (names, numbers, units, years, places, attributions, "
    "comparisons) is stated in or directly follows from the facts.",
    "false": "The sentence contradicts the facts, mixes up details between products, states a "
    "value the facts leave open, or adds a claim the facts do not contain.",
}
SYSTEM = (
    "You check one sentence of a German video script against a fact sheet. "
    f"Supported means: {CRITERIA['true']} Unsupported means: {CRITERIA['false']} "
    'Reply with JSON only: {"supported": true} or {"supported": false}.'
)


def _user(item: dict[str, object]) -> str:
    return f"<facts>\n{FACTS}\n</facts>\n<sentence>{item['sentence']}</sentence>"


def run_item(route: str, item: dict[str, object]) -> dict[str, object]:
    kind, _, rest = route.partition(":")
    if kind == "decide":
        r = harness.decide(
            rest,
            {"supported": {"type": "noul", "instructions": INSTRUCTION, "criteria": CRITERIA}},
            {"facts": FACTS, "sentence": item["sentence"]},
        )
        ans = (r.pop("answers") or {}).get("supported") or {}
        p = ans.get("noul")
        r["p_supported"] = p
        r["pred_supported"] = None if p is None else p >= 0.5
    else:
        provider, _, model = rest.partition(":")
        effort = None
        if "@" in model:
            model, effort = model.split("@", 1)
        r = harness.chat(provider, model, SYSTEM, _user(item), max_tokens=2000, reasoning_effort=effort)
        _parse(r)
    r.update(
        id=item["id"], gold=item["supported"], kind=item["kind"], subset=item.get("subset", "all"),
        route=route, prompt=PROMPT_VERSION,
    )
    return r


_LAST = re.compile(r'\{\s*"supported"\s*:\s*(true|false)\s*\}\s*$')


def _parse(r: dict[str, object]) -> None:
    """``strict_json``: the whole answer is the JSON object (what the app's validator wants).
    ``pred_supported`` also accepts a final JSON object after prose (lenient)."""
    txt = str(r.get("text") or "").strip().removeprefix("```json").removesuffix("```").strip()
    strict, pred = False, None
    try:
        v = json.loads(txt).get("supported")
        if isinstance(v, bool):
            strict, pred = True, v
    except (ValueError, AttributeError):
        m = _LAST.search(txt)
        if m:
            pred = m.group(1) == "true"
    r["strict_json"], r["pred_supported"] = strict, pred


def run(route: str, workers: int, retry_failed: bool = False) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / (route.replace(":", "__").replace("/", "_") + ".jsonl")
    if retry_failed and path.exists():
        old = [json.loads(x) for x in path.read_text("utf-8").splitlines()]
        for r in old:
            if "strict_json" not in r and r.get("text") is not None:
                _parse(r)
        by_id = {it["id"]: it for it in ITEMS}
        todo = [r["id"] for r in old if r["status"] != 200]
        with ThreadPoolExecutor(workers) as pool:
            fresh = {r["id"]: r for r in pool.map(lambda i: run_item(route, by_id[i]), todo)}
        rows = [fresh.get(r["id"], r) for r in old]
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), "utf-8")
        print(route, summarize(rows))
        return
    with ThreadPoolExecutor(workers) as pool:
        rows = list(pool.map(lambda it: run_item(route, it), ITEMS))
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), "utf-8")
    print(route, summarize(rows))


def _auc(rows: list[dict[str, object]]) -> float | None:
    pos = [r["p_supported"] for r in rows if r.get("p_supported") is not None and not r["gold"]]
    neg = [r["p_supported"] for r in rows if r.get("p_supported") is not None and r["gold"]]
    if not pos or not neg:
        return None
    # probability that an unsupported item scores lower p_supported than a supported one
    wins = sum((n > p) + 0.5 * (n == p) for p in pos for n in neg)
    return round(wins / (len(pos) * len(neg)), 3)


def summarize(rows: list[dict[str, object]]) -> dict[str, object]:
    ok = [r for r in rows if r["pred_supported"] is not None]
    tp = sum(1 for r in ok if not r["gold"] and not r["pred_supported"])
    fp = sum(1 for r in ok if r["gold"] and not r["pred_supported"])
    fn = sum(1 for r in ok if not r["gold"] and r["pred_supported"])
    acc = sum(1 for r in ok if r["gold"] == r["pred_supported"]) / len(rows)
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    cost = sum(float(r["cost_usd"] or 0) for r in rows)
    lat = sorted(float(r["latency_s"]) for r in rows)
    return {
        "n": len(rows),
        "invalid": len(rows) - len(ok),
        "not_strict_json": sum(1 for r in rows if r.get("strict_json") is False),
        "acc": round(acc, 3),
        "prec_unsup": round(prec, 3),
        "recall_unsup": round(rec, 3),
        "f1_unsup": round(f1, 3),
        "auc": _auc(rows),
        "cost_usd": round(cost, 5),
        "usd_per_1k": round(cost / len(rows) * 1000, 3),
        "p50_s": lat[len(lat) // 2],
        "p95_s": lat[int(len(lat) * 0.95) - 1],
        "served": sorted({str(r.get("served_model")) for r in rows}),
        "missed": [r["id"] for r in ok if not r["gold"] and r["pred_supported"]],
        "false_alarm": [r["id"] for r in ok if r["gold"] and not r["pred_supported"]],
    }


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--score" in args:
        for f in sorted(OUT.glob("*.jsonl")):
            rows = [json.loads(x) for x in f.read_text("utf-8").splitlines()]
            for sub in sorted({str(r.get("subset", "all")) for r in rows}):
                part = [r for r in rows if str(r.get("subset", "all")) == sub]
                print(json.dumps({"route": rows[0]["route"], "subset": sub, **summarize(part)}, ensure_ascii=False))
    else:
        workers = 8
        for a in args:
            if a.startswith("--workers="):
                workers = int(a.split("=")[1])
        for route in [a for a in args if not a.startswith("--")]:
            run(route, workers, retry_failed="--retry-failed" in args)
