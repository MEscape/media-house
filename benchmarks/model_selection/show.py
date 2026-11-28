"""Print a compact table from ``bench_fact_check.py --score`` output (stdin)."""

import json
import sys

for line in sys.stdin:
    d = json.loads(line)
    print(
        d["subset"][:6].ljust(6), d["route"][:48].ljust(48), "acc", f"{d['acc']:.3f}",
        "F1", f"{d['f1_unsup']:.3f}", "auc", d["auc"], "inv", d["invalid"],
        "$/1k", d["usd_per_1k"], "p50", d["p50_s"], "miss", ",".join(d["missed"]),
        "fa", ",".join(d["false_alarm"]),
    )
