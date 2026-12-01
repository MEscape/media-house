"""The detector benchmark runner on synthetic clips only (never client media)."""

import csv
import json
from pathlib import Path

import numpy as np
import pytest
from scripts.speech_quality import bench_detectors
from scripts.speech_quality.score import COLUMNS

from tests.support.analysis_fakes import harmonic, write_wav

pytestmark = pytest.mark.integration


def make_labels_dir(root: Path) -> Path:
    root.mkdir()
    rows = []
    for index, label in enumerate(("cut", "keep"), start=1):
        voice = harmonic(1.5, lambda _t: 150.0, lambda _t: 0.3)
        silence = (0.0005 * np.random.default_rng(index).standard_normal(16_000)).tolist()
        write_wav(root / f"clip_{index:02d}.wav", voice + silence + voice)
        rows.append(
            {
                "clip_id": f"clip_{index:02d}",
                "event_start_in_clip_s": "1.5",
                "event_end_in_clip_s": "2.5",
                "suspected_category": "pause",
                "label": label,
            },
        )
    with (root / "labels.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows([{c: r.get(c, "") for c in COLUMNS} for r in rows])
    return root


def test_each_detector_is_timed_scored_and_recorded(tmp_path: Path) -> None:
    labels = make_labels_dir(tmp_path / "labels")
    out = tmp_path / "out"

    manifest = bench_detectors.run(labels, out, ("current", "local_hysteresis"), 0.3, 0.05)

    detectors = manifest["detectors"]
    assert isinstance(detectors, dict)
    for name in ("current", "local_hysteresis"):
        assert detectors[name]["status"] == "ok"
        assert detectors[name]["timing"]["rtf"] > 0
        scores = json.loads((out / f"scores_{name}.json").read_text(encoding="utf-8"))
        # the 1 s pause is found by both: the "cut" clip is a hit, the "keep" clip a false removal
        assert scores["confusion"] == {"tp": 1, "fp": 1, "fn": 0, "tn": 0}
        decisions = json.loads((out / f"decisions_{name}.json").read_text(encoding="utf-8"))
        assert set(decisions["clips"]) == {"clip_01", "clip_02"}
    assert detectors["local_hysteresis"]["identity"]["activity"] == "local-hysteresis-4"
    assert json.loads((out / "manifest.json").read_text(encoding="utf-8"))["clips"] == 2


def test_output_inside_the_repository_is_refused(tmp_path: Path) -> None:
    labels = make_labels_dir(tmp_path / "labels")

    with pytest.raises(SystemExit, match="inside the repository"):
        bench_detectors.run(
            labels, bench_detectors.REPOSITORY / "bench-out", ("current",), 0.3, 0.05
        )
    assert not (bench_detectors.REPOSITORY / "bench-out").exists()


def test_removal_proposals_are_padded_inactive_runs() -> None:
    speech = [(0.0, 1.0), (1.2, 2.0), (3.0, 4.0)]

    assert bench_detectors.removals(speech, 5.0, 0.3, 0.05) == [(2.05, 2.95), (4.05, 4.95)]
