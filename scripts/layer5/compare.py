"""Side-by-side table of ``reference_metrics.py`` outputs (one JSON per video).

python scripts/layer5/compare.py a.json b.json ...
"""

import json
import sys
from pathlib import Path

ROWS = (
    ("minutes", lambda d: round(d["duration_s"] / 60, 1)),
    ("LUFS", lambda d: d["lufs"]),
    ("true peak dBTP", lambda d: d["true_peak_dbtp"]),
    ("LRA", lambda d: d["lra"]),
    ("short-term LUFS p10/50/90", lambda d: d.get("short_term_lufs_p10_p50_p90")),
    ("cuts/min", lambda d: d["cuts_per_min"]),
    ("soft events/min", lambda d: d["soft_events_per_min"]),
    ("shot p10/50/90 s", lambda d: d["shot_length_s"]["p10_p50_p90"]),
    ("shots < 1 s", lambda d: d["shot_length_s"]["share_under_1s"]),
    ("shots > 6 s", lambda d: d["shot_length_s"]["share_over_6s"]),
    ("longest shot s", lambda d: d["shot_length_s"]["longest"]),
    ("longest no event s", lambda d: d["longest_without_any_event_s"]),
    ("quiet stretches >= 12 s", lambda d: len(d.get("quiet_stretches_s", []))),
    ("audio onsets/min", lambda d: d.get("transient_onsets_per_min")),
)


def main(paths: list[str]) -> int:
    data = [(Path(p).stem[:22], json.loads(Path(p).read_text(encoding="utf-8"))) for p in paths]
    width = 26
    print("metric".ljust(width) + "".join(n.ljust(24) for n, _ in data))
    for label, get in ROWS:
        print(label.ljust(width) + "".join(str(get(d)).ljust(24) for _, d in data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
