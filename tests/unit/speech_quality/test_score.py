"""The A10 speech-label scorer on synthetic label rows (no client data)."""

import csv
import json
from pathlib import Path

import pytest
from scripts.speech_quality.score import COLUMNS, LabelRow, main, read_labels, score


def row(
    clip: str, label: str | None, start: float = 2.0, end: float = 3.0, **kw: object
) -> LabelRow:
    return LabelRow(
        clip_id=clip,
        start=start,
        end=end,
        category=str(kw.get("category", "pause")),
        label=label,
        keep_ms=kw.get("keep_ms"),  # type: ignore[arg-type]
    )


def test_event_confusion_precision_recall_and_rates() -> None:
    labels = [row("a", "cut"), row("b", "cut"), row("c", "keep"), row("d", "keep")]
    decisions = {"a": [(2.0, 3.0)], "b": [], "c": [(2.5, 3.0)], "d": [(2.98, 3.5)]}

    result = score(labels, decisions)

    assert result["confusion"] == {"tp": 1, "fp": 1, "fn": 1, "tn": 1}
    assert result["precision"] == 0.5
    assert result["recall"] == 0.5
    assert result["f1"] == 0.5
    assert result["false_removal_rate"] == 0.5
    assert result["missed_unwanted_rate"] == 0.5
    # 0.5 s of "c" and 0.02 s of "d" lost out of 2 s protected
    assert result["protected_damage_pct"] == pytest.approx(26.0)


def test_unsure_unlabelled_and_undecided_rows_are_counted_not_scored() -> None:
    labels = [row("a", "unsure"), row("b", None), row("c", "cut"), row("d", "cut")]

    result = score(labels, {"c": [(2.0, 3.0)]})

    assert result["counts"] == {
        "events": 4,
        "unsure": 1,
        "unlabelled": 1,
        "no_decision": 1,
        "scored": 1,
    }
    assert result["coverage"] == 0.5
    assert result["confusion"]["fn"] == 0  # no decision is unknown, never "kept"


def test_undefined_rates_stay_unknown() -> None:
    result = score([row("a", "keep")], {"a": []})

    assert result["precision"] is None
    assert result["recall"] is None
    assert result["f1"] is None
    assert result["false_removal_rate"] is None
    assert result["boundary_onset_s"]["abs_p50"] is None
    assert result["audible_artifacts"] is None
    assert result["human_correction_seconds"] is None


def test_cut_boundaries_are_signed_onset_and_offset_errors() -> None:
    result = score([row("a", "cut")], {"a": [(2.1, 2.5), (2.6, 3.2)]})

    assert result["boundary_onset_s"]["mean_signed"] == pytest.approx(0.1)
    assert result["boundary_offset_s"]["mean_signed"] == pytest.approx(0.2)
    assert result["cut_iou"]["abs_max"] == pytest.approx(0.8 / 1.2, abs=1e-4)


def test_shorten_keeps_its_requested_beat_and_unknown_keep_stays_unknown() -> None:
    labels = [
        row("a", "shorten", keep_ms=300.0),
        row("b", "shorten", keep_ms=300.0),
        row("c", "shorten"),
    ]
    decisions = {"a": [(2.1, 2.8)], "b": [(2.0, 3.0)], "c": [(2.0, 3.0)]}

    result = score(labels, decisions)

    assert result["confusion"]["tp"] == 3
    assert result["over_shortened"] == 1  # "b" removed its 300 ms beat too
    assert result["shorten_keep_unknown"] == 1
    assert result["shorten_removal_error_s"]["n"] == 2
    assert result["protected_seconds"] == {"total": 0.6, "lost": 0.3}


def test_per_category_counts() -> None:
    labels = [row("a", "cut", category="breath"), row("b", "keep", category="pause")]

    result = score(labels, {"a": [(2.0, 3.0)], "b": [(2.0, 3.0)]})

    assert result["by_category"] == {
        "breath": {"tp": 1, "fp": 0, "fn": 0, "tn": 0},
        "pause": {"tp": 0, "fp": 1, "fn": 0, "tn": 0},
    }


def write_labels(path: Path, rows: list[dict[str, str]]) -> Path:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        for values in rows:
            writer.writerow({c: values.get(c, "") for c in COLUMNS})
    return path


def labelled(clip: str, label: str, keep: str = "") -> dict[str, str]:
    return {
        "clip_id": clip,
        "event_start_in_clip_s": "2.0",
        "event_end_in_clip_s": "3.0",
        "suspected_category": "pause",
        "label": label,
        "keep_ms_if_shorten": keep,
    }


def test_the_csv_reader_and_command_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    labels = write_labels(
        tmp_path / "labels.csv",
        [labelled("a", "CUT"), labelled("b", ""), labelled("c", "shorten", "250")],
    )
    decisions = tmp_path / "d.json"
    decisions.write_text(json.dumps({"clips": {"a": [[2.0, 3.0]], "c": []}}), encoding="utf-8")

    rows = read_labels(labels)
    assert [r.label for r in rows] == ["cut", None, "shorten"]
    assert rows[2].keep_ms == 250.0
    assert main(["--labels", str(labels), "--decisions", str(decisions)]) == 0
    assert json.loads(capsys.readouterr().out)["confusion"] == {"tp": 1, "fp": 0, "fn": 1, "tn": 0}


@pytest.mark.parametrize(
    ("values", "message"),
    [({"label": "maybe"}, "unknown label"), ({"event_end_in_clip_s": "1.0"}, "start < end")],
)
def test_invalid_label_rows_are_refused(
    tmp_path: Path, values: dict[str, str], message: str
) -> None:
    path = write_labels(tmp_path / "labels.csv", [{**labelled("a", "cut"), **values}])

    with pytest.raises(ValueError, match=message):
        read_labels(path)


def test_a_labels_file_without_the_expected_columns_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "labels.csv"
    path.write_text("clip_id,label\na,cut\n", encoding="utf-8")

    with pytest.raises(ValueError, match="lacks columns"):
        read_labels(path)
