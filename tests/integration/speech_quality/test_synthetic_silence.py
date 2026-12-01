"""Reduced synthetic silence benchmark: deterministic corpus and regression gates (<15 s)."""

from pathlib import Path

from scripts.speech_quality.bench_silence import run
from scripts.speech_quality.synth_corpus import CONDITIONS, SAMPLE_RATE, synthesize, write_wav

_FAST = tuple(
    c
    for c in CONDITIONS
    if c.name
    in {"clean", "pink_snr20", "breaths", "breaths_edge", "harmonic_music", "short_vs_long"}
)


def test_corpus_is_deterministic_and_truth_is_consistent(tmp_path: Path) -> None:
    first, truth = synthesize(_FAST[0], 7, phrases=2)
    again, same = synthesize(_FAST[0], 7, phrases=2)
    assert (first == again).all()
    assert truth == same
    assert len(first) == round(truth.duration * SAMPLE_RATE)
    assert all(a < b for a, b in truth.words)
    assert all(a[1] <= b[0] for a, b in zip(truth.words, truth.words[1:], strict=False))
    write_wav(tmp_path / "x.wav", first)
    assert (tmp_path / "x.wav").stat().st_size > len(first)


def test_reduced_benchmark_confirms_silence_and_preserves_speech_and_short_pauses() -> None:
    report = run(("current",), _FAST, seeds=1, phrases=4)
    detectors = report["detectors"]
    assert isinstance(detectors, dict)
    rows = detectors["current"]["conditions"]
    for name in (
        "clean",
        "pink_snr20",
        "breaths",
        "breaths_edge",
        "harmonic_music",
        "short_vs_long",
    ):
        assert rows[name]["silence_recall"] >= 0.98, name
        assert rows[name]["gap_confirmation"] == 1.0, name
        assert rows[name]["word_time_lost"] < 0.02, name
        assert rows[name]["onsets_clipped"] == 0, name
        assert rows[name]["tails_clipped"] == 0, name
        if rows[name]["short_pauses"]:
            assert rows[name]["short_pause_preserve"] >= 0.95, name
        if rows[name]["snap_gaps"]:
            assert rows[name]["snap_gap_confirm"] == 1.0, name
