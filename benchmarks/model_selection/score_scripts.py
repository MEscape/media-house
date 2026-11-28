"""BM-2 scoring: craft score, rework and cost from each run; unsupported sentences by an independent check.

    python3 benchmarks/model_selection/score_scripts.py            # all runs under results/script
    python3 benchmarks/model_selection/score_scripts.py --no-check # skip the model fact check

The fact check sends each spoken sentence with the FULL brief (cached prefix) to Claude Haiku 5.5
(prompt fc-2: non-claims count as supported). Writer and checker should differ in family: for the
Claude-written scripts the check is repeated with DeepSeek v4.1 Flash.
"""

import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import harness  # noqa: E402

HERE = Path(__file__).parent
RUNS = HERE / "results/script"
BRIEF = (harness.ROOT / "scratch/aldi-brief-extracted.txt").read_text(encoding="utf-8")
SYSTEM = (
    "You check one spoken sentence of a German video script against the video brief. "
    "Unsupported means: it contradicts the brief, moves a detail from one product to another, "
    "states a value the brief leaves open, drops a hedge the brief keeps (e.g. 'sehr wahrscheinlich'), "
    "or adds a factual claim the brief does not contain. Sentences without a factual claim "
    "(greetings, opinions, transitions, questions, calls to action, jokes) count as supported. "
    'Reply with JSON only: {"supported": true} or {"supported": false, "why": "<max 12 words>"}.'
)


def spoken(script: str) -> list[tuple[str, str, str]]:
    """(scene title, previous sentence, sentence) for every checkable spoken line."""
    out: list[tuple[str, str, str]] = []
    scene, prev, speaking = "", "", False
    for raw in script.splitlines():
        line = raw.strip()
        if line.startswith("## "):
            scene, prev, speaking = line.split("·")[-1].strip(), "", False
        elif line.startswith("SPRECHTEXT"):
            speaking = True
        elif speaking and line:
            if line.startswith("[") and line.endswith("]"):
                continue
            text = re.sub(r"\[(OPTIONAL|CONDITIONAL|VERIFY)\]\s*", "", line)
            if "{" in text or len(text.split()) < 3:
                prev = text
                continue
            out.append((scene, prev, text))
            prev = text
    return out


def check(model: str, item: tuple[str, str, str]) -> dict[str, object]:
    scene, prev, text = item
    body_user = [
        {"type": "text", "text": f"<brief>\n{BRIEF}\n</brief>", "cache_control": {"type": "ephemeral"}},
        {"type": "text", "text": f"Szene: {scene}\nVorheriger Satz: {prev}\n<sentence>{text}</sentence>"},
    ]
    body = {
        "model": model,
        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": body_user}],
        "temperature": 0,
        "max_tokens": 1500,
        "response_format": {"type": "json_object"},
        "usage": {"include": True},
    }
    for attempt in range(6):
        status, data = harness._post(harness.ENDPOINTS["openrouter"], harness.KEYS["openrouter"], body, 120)
        if status == 200:
            break
        time.sleep(15 * (attempt + 1) if status == 429 else 3)
    txt = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
    m = re.search(r"\{.*\}", txt, re.S)
    try:
        ans = json.loads(m.group(0)) if m else {}
    except ValueError:
        ans = {}
    return {
        "scene": scene, "sentence": text, "supported": ans.get("supported"), "why": ans.get("why"),
        "cost_usd": (data.get("usage") or {}).get("cost"), "status": status,
    }


def run_facts(run: Path, model: str) -> dict[str, object]:
    script = (run / "transcript-modell.md").read_text(encoding="utf-8")
    items = spoken(script)
    tag = model.split("/")[-1].replace("~", "")
    first = check(model, items[0])  # writes the cache
    with ThreadPoolExecutor(3) as pool:
        rows = [first, *pool.map(lambda it: check(model, it), items[1:])]
    (run / f"factcheck-{tag}.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), "utf-8"
    )
    bad = [r for r in rows if r["supported"] is False]
    return {
        "checked": len(rows), "unsupported": len(bad), "invalid": sum(r["supported"] is None for r in rows),
        "check_cost": round(sum(float(r["cost_usd"] or 0) for r in rows), 4),
    }


def run_meta(run: Path) -> dict[str, object]:
    log = (run / "run.log").read_text(encoding="utf-8", errors="replace")
    meta = json.loads((run / "meta.json").read_text()) if (run / "meta.json").exists() else {}
    craft = re.search(r"craft (\d+)/100 -> (\w+)", log)
    script = run / "transcript-modell.md"
    words = len(re.findall(r"\w+", "\n".join(s for _, _, s in spoken(script.read_text("utf-8"))))) if script.exists() else 0
    return {
        "run": run.name,
        "wall_min": round(meta.get("wall_s", 0) / 60, 1),
        "billed_usd": meta.get("billed_usd"),
        "craft": int(craft.group(1)) if craft else None,
        "verdict": craft.group(2) if craft else None,
        "refused_answers": log.count("refused:"),
        "script_by": (re.search(r"script by: (\S+)", log) or [None, None])[1],
        "concepts_by": (re.search(r"concepts by: (\S+)", log) or [None, None])[1],
        "spoken_words_checkable": words,
        "length": (re.search(r"\n\s+length\s+(\d+)\s+(.*)", log) or [None, None, None])[2],
    }


if __name__ == "__main__":
    do_check = "--no-check" not in sys.argv
    only = [a for a in sys.argv[1:] if not a.startswith("--")]
    for run in sorted(p for p in RUNS.iterdir() if p.is_dir()):
        if only and run.name not in only:
            continue
        row = run_meta(run)
        if do_check and (run / "transcript-modell.md").exists():
            row["haiku_check"] = run_facts(run, "anthropic/claude-haiku-5.5")
            if "claude" in str(row["script_by"]) or "claude" in run.name or "haiku" in run.name or "sonnet" in run.name:
                row["deepseek_check"] = run_facts(run, "~deepseek/deepseek-flash-latest")
        print(json.dumps(row, ensure_ascii=False))
