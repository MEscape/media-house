"""Score a candidate's removal decisions against human speech/silence labels (backlog A10).

Labels CSV (one reviewed event per row): ``clip_id, source_file, source_start_s,
source_end_s, event_start_in_clip_s, event_end_in_clip_s, suspected_category, label,
keep_ms_if_shorten, notes``; ``label`` is ``keep | cut | shorten | unsure`` (empty = not
labelled yet). Decisions JSON: ``{"clips": {"clip_01": [[start_s, end_s], ...], ...}}`` - the
spans the candidate would REMOVE, in clip seconds. A clip missing from ``clips`` has no
decision (unknown); an empty list means "remove nothing".

Event-level scoring follows docs/speech-quality/SILENCE_AND_SPEECH_QUALITY_METRICS.md:
a removal is proposed for an event when at least ``MIN_REMOVAL_S`` inside it is removed;
``cut``/``shorten`` events are removable, ``keep`` events are protected. ``unsure`` and
unlabelled rows are excluded from every rate and counted. Anything that cannot be computed
(no denominator, no ``keep_ms_if_shorten``, listening results) is ``null`` - never imputed.

    python -m scripts.speech_quality.score --labels labels.csv --decisions decisions.json
"""

import argparse
import csv
import json
import math
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

LABELS = frozenset({"keep", "cut", "shorten", "unsure"})
REMOVABLE = frozenset({"cut", "shorten"})
COLUMNS = (
    "clip_id",
    "source_file",
    "source_start_s",
    "source_end_s",
    "event_start_in_clip_s",
    "event_end_in_clip_s",
    "suspected_category",
    "label",
    "keep_ms_if_shorten",
    "notes",
)
#: Less than this removed inside an event counts as "kept" (frame rounding is not a decision).
MIN_REMOVAL_S = 0.05
MATCH_IOU = 0.5

type Span = tuple[float, float]
type Decisions = Mapping[str, Sequence[Span]]


@dataclass(frozen=True, slots=True)
class LabelRow:
    clip_id: str
    start: float
    end: float
    category: str
    #: ``None`` = not labelled yet.
    label: str | None
    #: ``None`` = not given (only meaningful for ``shorten``).
    keep_ms: float | None

    @property
    def duration(self) -> float:
        return self.end - self.start


def read_labels(path: Path) -> list[LabelRow]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        missing = [c for c in COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"labels file lacks columns: {', '.join(missing)}")
        rows: list[LabelRow] = []
        for number, raw in enumerate(reader, start=2):
            label = (raw["label"] or "").strip().lower() or None
            if label is not None and label not in LABELS:
                raise ValueError(f"line {number}: unknown label {label!r}")
            start, end = float(raw["event_start_in_clip_s"]), float(raw["event_end_in_clip_s"])
            if not end > start >= 0:
                raise ValueError(f"line {number}: event must have 0 <= start < end")
            keep = (raw["keep_ms_if_shorten"] or "").strip()
            rows.append(
                LabelRow(
                    clip_id=raw["clip_id"].strip(),
                    start=start,
                    end=end,
                    category=(raw["suspected_category"] or "").strip() or "unknown",
                    label=label,
                    keep_ms=float(keep) if keep else None,
                ),
            )
    return rows


def read_decisions(path: Path) -> dict[str, list[Span]]:
    document = json.loads(path.read_text(encoding="utf-8"))
    return {
        clip: [(float(s), float(e)) for s, e in spans] for clip, spans in document["clips"].items()
    }


def _overlap(spans: Sequence[Span], start: float, end: float) -> float:
    return sum(max(0.0, min(e, end) - max(s, start)) for s, e in spans)


def _ratio(numerator: float, denominator: float) -> float | None:
    return None if denominator == 0 else round(numerator / denominator, 6)


def _summary(values: list[float]) -> dict[str, float | int | None]:
    if not values:
        return {"n": 0, "mean_signed": None, "abs_p50": None, "abs_p95": None, "abs_max": None}
    absolute = sorted(abs(v) for v in values)

    def percentile(q: float) -> float:
        position = q * (len(absolute) - 1)
        low, high = math.floor(position), math.ceil(position)
        return absolute[low] + (absolute[high] - absolute[low]) * (position - low)

    return {
        "n": len(values),
        "mean_signed": round(sum(values) / len(values), 4),
        "abs_p50": round(percentile(0.5), 4),
        "abs_p95": round(percentile(0.95), 4),
        "abs_max": round(absolute[-1], 4),
    }


def score(labels: Sequence[LabelRow], decisions: Decisions) -> dict[str, Any]:
    counts = {"events": len(labels), "unsure": 0, "unlabelled": 0, "no_decision": 0, "scored": 0}
    confusion = {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
    by_category: dict[str, dict[str, int]] = {}
    onset: list[float] = []
    offset: list[float] = []
    amount: list[float] = []
    ious: list[float] = []
    protected_total = protected_lost = removable_total = removable_removed = 0.0
    shorten_keep_unknown = over_shortened = 0
    for row in labels:
        if row.label is None:
            counts["unlabelled"] += 1
            continue
        if row.label == "unsure":
            counts["unsure"] += 1
            continue
        if row.clip_id not in decisions:
            counts["no_decision"] += 1
            continue
        counts["scored"] += 1
        removals = decisions[row.clip_id]
        removed = _overlap(removals, row.start, row.end)
        proposed, removable = removed >= MIN_REMOVAL_S, row.label in REMOVABLE
        outcome = ("tp" if removable else "fp") if proposed else ("fn" if removable else "tn")
        confusion[outcome] += 1
        category = by_category.setdefault(row.category, {"tp": 0, "fp": 0, "fn": 0, "tn": 0})
        category[outcome] += 1
        if row.label == "keep":
            protected_total += row.duration
            protected_lost += removed
        elif row.label == "cut":
            removable_total += row.duration
            removable_removed += removed
            touching = [(s, e) for s, e in removals if e > row.start and s < row.end]
            if proposed and touching:
                lo, hi = min(s for s, _ in touching), max(e for _, e in touching)
                onset.append(lo - row.start)
                offset.append(hi - row.end)
                union = max(hi, row.end) - min(lo, row.start)
                ious.append(_overlap(touching, row.start, row.end) / union)
        elif row.keep_ms is None:
            shorten_keep_unknown += 1
        else:
            keep = min(row.keep_ms / 1000, row.duration)
            allowed = row.duration - keep
            protected_total += keep
            protected_lost += max(0.0, removed - allowed)
            over_shortened += int(removed - allowed > MIN_REMOVAL_S)
            removable_total += allowed
            removable_removed += min(removed, allowed)
            amount.append(removed - allowed)
    tp, fp, fn = confusion["tp"], confusion["fp"], confusion["fn"]
    decidable = counts["events"] - counts["unsure"] - counts["unlabelled"]
    return {
        "counts": counts,
        "confusion": confusion,
        "precision": _ratio(tp, tp + fp),
        "recall": _ratio(tp, tp + fn),
        "f1": _ratio(2 * tp, 2 * tp + fp + fn),
        "false_removal_rate": _ratio(fp, tp + fp),
        "missed_unwanted_rate": _ratio(fn, tp + fn),
        "removable_seconds_recall": _ratio(removable_removed, removable_total),
        "protected_damage_pct": (
            None if protected_total == 0 else round(100 * protected_lost / protected_total, 4)
        ),
        "protected_seconds": {"total": round(protected_total, 4), "lost": round(protected_lost, 4)},
        "over_shortened": over_shortened,
        "shorten_keep_unknown": shorten_keep_unknown,
        "boundary_onset_s": _summary(onset),
        "boundary_offset_s": _summary(offset),
        "cut_iou": {
            **_summary(ious),
            "below_match_iou": sum(1 for v in ious if v < MATCH_IOU),
        },
        "shorten_removal_error_s": _summary(amount),
        "coverage": _ratio(counts["scored"], decidable),
        "by_category": dict(sorted(by_category.items())),
        # Needs blind listening / timed review: never derived from detector output.
        "audible_artifacts": None,
        "human_correction_seconds": None,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--decisions", type=Path, required=True)
    args = parser.parse_args(argv)
    result = score(read_labels(args.labels), read_decisions(args.decisions))
    json.dump(result, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
