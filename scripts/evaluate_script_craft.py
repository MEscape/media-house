"""Score transcripts on the script-craft criteria (hook, spoken language, rhythm ...).

Example:
    uv run --no-sync python scripts/evaluate_script_craft.py a.md b.md --target 7.5 9.5 --passages

Reads the transcript format of ``production_project`` (``## S01 · ... / SPRECHTEXT:``). Prints one
table per file: the weighted score, the verdict and every criterion with the counted evidence.
It is a rule check (see ``domain/craft.py``), not a prediction of viewer retention.
"""

import argparse
import sys
from pathlib import Path

from media_house.modules.production_project.domain.craft import evaluate_script
from media_house.modules.production_project.domain.script import parse_script


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--target", nargs=2, type=float, metavar=("MIN", "MAX"), default=(0, 0))
    parser.add_argument("--passages", action="store_true", help="also print the weak passages")
    args = parser.parse_args()
    for path in args.files:
        script = parse_script(path.read_text(encoding="utf-8"))
        report = evaluate_script(script, target_minutes=(args.target[0], args.target[1]))
        m = report.measures
        print(f"\n{path.name}: {report.score}/100 -> {report.verdict}")
        print(
            f"  {m.scenes} scenes, {m.sentences} sentences, {m.words} words, ~{m.minutes} min, "
            f"median {m.median_sentence_words:g} words/sentence, {m.questions} questions, "
            f"{m.delivery_directions} delivery directions"
        )
        for c in report.criteria:
            print(f"  {c.key:<13}{c.score:>4}  (x{c.weight})  {c.evidence}")
            if args.passages:
                for p in c.passages[:3]:
                    print(f"      - {p.scene_id} {p.text!r}: {p.problem}")


if __name__ == "__main__":
    main()
