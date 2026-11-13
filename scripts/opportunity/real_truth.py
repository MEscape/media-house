# ruff: noqa: PTH207, S608
"""SpokenTruth on the real takes: stored WhisperX transcripts against the script.

uv run python scripts/opportunity/real_truth.py --home HOME --script transcript.md --out DIR
"""

import argparse
import glob
import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path

from media_house.modules.spoken_truth.application.build_spoken_truth import BuildSpokenTruth
from media_house.modules.spoken_truth.application.contracts import (
    BuildSpokenTruthCommand,
    WordIn,
    divergence_report,
    to_json,
)


def names(db: Path) -> dict[str, str]:
    con = sqlite3.connect(db)
    tables = [r[0] for r in con.execute("select name from sqlite_master where type='table'")]
    out: dict[str, str] = {}
    for t in tables:
        cols = [r[1] for r in con.execute(f"pragma table_info({t})")]
        if "id" in cols and any(
            c in cols for c in ("original_name", "name", "path", "source_path")
        ):
            col = next(c for c in ("original_name", "name", "path", "source_path") if c in cols)
            for i, n in con.execute(f"select id, {col} from {t}"):
                out[str(i)] = str(n)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", type=Path, required=True)
    ap.add_argument("--script", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    script = a.script.read_text(encoding="utf-8")
    nm = names(a.home / "data" / "media_library.db")
    a.out.mkdir(parents=True, exist_ok=True)
    rows = []
    for f in sorted(glob.glob(str(a.home / "data/media/other/*/*/*.json"))):
        try:
            d = json.loads(Path(f).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if d.get("document_type") != "transcript":
            continue
        src = d["metadata"]["source_asset_id"]
        label = Path(nm.get(src, src)).stem
        words = tuple(
            WordIn(w["raw_word"], w["start"], w["end"], w["confidence"])
            for w in d["words"]
            if w["start"] is not None
        )
        t = BuildSpokenTruth().build(BuildSpokenTruthCommand(label, words, script_text=script))
        kinds = Counter(x.kind.value for x in t.divergences)
        rows.append(
            (
                label,
                d["metadata"]["duration"],
                len(words),
                [s.scene_id for s in t.scenes],
                len(t.conflicts),
                dict(kinds),
            )
        )
        (a.out / f"{label}.spoken_truth.json").write_text(to_json(t), encoding="utf-8")
        (a.out / f"{label}.divergence_report.md").write_text(divergence_report(t), encoding="utf-8")
    for r in rows:
        print(r)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
