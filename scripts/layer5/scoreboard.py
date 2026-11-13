"""Scoreboard: one row per pass, rubric scores + metrics + what changed, plus an anti-regression check.

    python scripts/layer5/scoreboard.py add  --pass 003 --scope whole --changed "price_swing skin" \
        --scores motion=3.5,layers=4,integration=2,help=3.5,type=4,rhythm=3,variety=3,brand=4,clean=4,notai=3.5 \
        [--metric cuts_per_min=9.2 --metric longest_quiet_s=14] [--sheet path.jpg]
    python scripts/layer5/scoreboard.py show

Writes docs/layer5/scoreboard.csv and scoreboard.json.  ``add`` refuses (exit 2) when the mean or any
dimension fell by more than 0.2 against the best pass of the same scope: fix or revert first
(`--force` records it anyway and marks the row "regressed").
"""

import argparse
import csv
import json
import sys
from pathlib import Path

DOCS = Path(__file__).resolve().parents[2] / "docs" / "layer5"
CSV, JSON = DOCS / "scoreboard.csv", DOCS / "scoreboard.json"
DIMS = ("motion", "layers", "integration", "help", "type", "rhythm", "variety", "brand", "clean", "notai")
TOLERANCE = 0.2


def load() -> list[dict]:
    return json.loads(JSON.read_text(encoding="utf-8")) if JSON.exists() else []


def mean(scores: dict[str, float]) -> float:
    return round(sum(scores.values()) / len(scores), 3)


def parse_kv(items: list[str], cast=float) -> dict:
    out = {}
    for item in items:
        k, v = item.split("=", 1)
        out[k.strip()] = cast(v)
    return out


def save(rows: list[dict]) -> None:
    JSON.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    metrics = sorted({k for r in rows for k in r["metrics"]})
    with CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["pass", "scope", "mean", *DIMS, *metrics, "status", "changed", "evidence"])
        for r in rows:
            w.writerow([r["pass"], r["scope"], r["mean"], *[r["scores"].get(d, "") for d in DIMS],
                        *[r["metrics"].get(m, "") for m in metrics], r["status"], r["changed"], r["evidence"]])


def add(a: argparse.Namespace) -> int:
    rows = load()
    scores = parse_kv(a.scores.split(","))
    unknown = set(scores) - set(DIMS)
    if unknown or set(DIMS) - set(scores):
        print(f"scores need exactly {', '.join(DIMS)} (got {sorted(scores)})", file=sys.stderr)
        return 2
    best = max((r for r in rows if r["scope"] == a.scope and r["status"] != "regressed"), key=lambda r: r["mean"], default=None)
    status = "ok"
    if best is not None:
        drops = [d for d in DIMS if scores[d] < best["scores"][d] - TOLERANCE]
        if mean(scores) < best["mean"] - TOLERANCE or drops:
            status = "regressed"
            print(f"REGRESSION vs pass {best['pass']}: mean {best['mean']} -> {mean(scores)}; dimensions {drops}", file=sys.stderr)
            if not a.force:
                return 2
    rows.append({"pass": a.pass_, "scope": a.scope, "mean": mean(scores), "scores": scores, "metrics": parse_kv(a.metric),
                 "status": status, "changed": a.changed, "evidence": a.sheet or ""})
    save(rows)
    print(f"pass {a.pass_} ({a.scope}) mean {mean(scores)} [{status}]")
    return 0


def show(_: argparse.Namespace) -> int:
    for r in load():
        print(f"{r['pass']:>5} {r['scope']:<8} mean {r['mean']:<5} {r['status']:<9} {r['changed']}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add")
    p.add_argument("--pass", dest="pass_", required=True)
    p.add_argument("--scope", choices=("moment", "segment", "whole"), required=True)
    p.add_argument("--scores", required=True)
    p.add_argument("--metric", action="append", default=[])
    p.add_argument("--changed", default="")
    p.add_argument("--sheet", default="")
    p.add_argument("--force", action="store_true")
    p.set_defaults(fn=add)
    s = sub.add_parser("show")
    s.set_defaults(fn=show)
    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
