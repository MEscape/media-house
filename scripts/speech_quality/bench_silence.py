r"""Synthetic silence benchmark: how well do the activity detectors find KNOWN silences?

Per condition and detector (production default ``current``, explicit ``adaptive``,
``local_hysteresis``, ``silero`` if installed):

* silence recall      share of ground-truth gap time (gaps >= 0.5 s, shrunk 80 ms per side)
                      detected inactive
* speech damage       share of true word time marked inactive, and the number of word onsets /
                      tails clipped by more than 40 ms
* confirmation rate   share of true gaps >= 0.5 s for which the PRODUCTION ``detect_pauses``
                      (fed a Transcript made from the true word times) reports
                      ``silence_ratio >= 0.8``: the gate of automatic cutting

    python -m scripts.speech_quality.bench_silence --seeds 2 --out docs/speech-quality/x.json
"""

import argparse
import json
import tempfile
import time
import wave
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from scripts.speech_quality.synth_corpus import (
    CONDITIONS,
    Condition,
    Truth,
    synthesize,
    write_wav,
)

from media_house.modules.audio_intelligence.domain.analysis.acoustic import (
    SILENCE_FLOOR_DB,
    AcousticTrack,
)
from media_house.modules.audio_intelligence.domain.analysis.config import (
    AcousticConfig,
    AnalysisConfig,
)
from media_house.modules.audio_intelligence.domain.analysis.pauses import detect_pauses
from media_house.modules.audio_intelligence.domain.analysis.snap import snap_to_speech
from media_house.modules.audio_intelligence.domain.transcript import (
    Transcript,
    TranscriptMetadata,
    TranscriptSegment,
    TranscriptWord,
    WordTiming,
)
from media_house.modules.audio_intelligence.infrastructure.acoustic_extractor import (
    AcousticExtractor,
)
from media_house.modules.audio_intelligence.infrastructure.silero_vad import (
    NOT_AVAILABLE,
    SileroVoiceActivityDetector,
)
from media_house.shared.concurrency import CancellationToken

DETECTORS = ("current", "adaptive", "local_hysteresis", "silero")
MIN_GAP_S = 0.5
SHORT_PAUSE_MIN_S = 0.20
SHORT_PAUSE_MAX_S = 0.35
SHORT_PAUSE_SHRINK_S = 0.04
SHORT_PAUSE_TOLERANCE_S = 0.06
SNAP_GAP_MIN_S = 1.0
SHRINK_S = 0.08
CLIP_TOLERANCE_S = 0.04
#: ``EditingProfile.pause_confirm``: the ratio an automatic trim needs.
PAUSE_CONFIRM = 0.8
_GRID = 0.01


@dataclass
class Tally:
    silent_s: float = 0.0
    silent_detected_s: float = 0.0
    word_s: float = 0.0
    word_lost_s: float = 0.0
    words: int = 0
    onsets_clipped: int = 0
    tails_clipped: int = 0
    gaps: int = 0
    gaps_confirmed: int = 0
    short_pauses: int = 0
    short_pauses_preserved: int = 0
    snap_gaps: int = 0
    snap_gaps_confirmed: int = 0
    audio_s: float = 0.0
    wall_s: float = 0.0
    clips: int = 0
    ratios: list[float] = field(default_factory=list)

    def row(self) -> dict[str, float | int | None]:
        def share(a: float, b: float) -> float | None:
            return round(a / b, 4) if b else None

        return {
            "clips": self.clips,
            "silence_recall": share(self.silent_detected_s, self.silent_s),
            "word_time_lost": share(self.word_lost_s, self.word_s),
            "onsets_clipped": self.onsets_clipped,
            "tails_clipped": self.tails_clipped,
            "words": self.words,
            "gap_confirmation": share(self.gaps_confirmed, self.gaps),
            "gaps": self.gaps,
            "short_pause_preserve": share(self.short_pauses_preserved, self.short_pauses),
            "short_pauses": self.short_pauses,
            "snap_gap_confirm": share(self.snap_gaps_confirmed, self.snap_gaps),
            "snap_gaps": self.snap_gaps,
            "wall_seconds": round(self.wall_s, 3),
            "rtf": round(self.wall_s / self.audio_s, 4) if self.audio_s else None,
        }


def _mask(spans: Sequence[tuple[float, float]], duration: float) -> np.ndarray:
    grid = np.zeros(round(duration / _GRID) + 1, dtype=bool)
    for start, end in spans:
        grid[round(start / _GRID) : round(end / _GRID)] = True
    return grid


def _track_spans(track: AcousticTrack) -> list[tuple[float, float]]:
    spans: list[tuple[float, float]] = []
    begin: int | None = None
    for index, value in enumerate([*track.speech, 0.0]):
        if value >= 0.5 and begin is None:
            begin = index
        elif value < 0.5 and begin is not None:
            spans.append((track.frame_start(begin), track.frame_start(index)))
            begin = None
    return spans


def _metadata(duration: float) -> TranscriptMetadata:
    return TranscriptMetadata(
        source_asset_id="synthetic",
        audio_asset_id="synthetic",
        duration=duration,
        language="en",
        language_detected=False,
        transcription_engine="synthetic",
        engine_version="1",
        model="truth",
        model_source=None,
        alignment_engine=None,
        alignment_model=None,
        alignment_method="none",
        processing_version=1,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
        sample_rate=16_000,
        channels=1,
        device="cpu",
        compute_type="none",
    )


def transcript_of(truth: Truth, *, stretch_gaps: bool = False) -> Transcript:
    raw_words: list[TranscriptWord] = []
    for i, (start, end) in enumerate(truth.words):
        word_end = end
        if stretch_gaps and i + 1 < len(truth.words):
            next_start = truth.words[i + 1][0]
            if next_start - end >= SNAP_GAP_MIN_S:
                word_end = next_start - 0.02
        raw_words.append(
            TranscriptWord(
                index=i,
                segment_id=0,
                raw_word="w",
                normalized_word="w",
                start=start,
                end=word_end,
                timing=WordTiming.PROVIDER,
            )
        )
    words = tuple(raw_words)
    segment = TranscriptSegment(0, words[0].start, words[-1].end, "w", words)
    return Transcript(_metadata(truth.duration), (segment,))


class _Detector:
    """Measures a clip into an ``AcousticTrack`` (speech column = the detector's decision)."""

    def __init__(self, name: str) -> None:
        self.name = name
        self._silero = SileroVoiceActivityDetector() if name == "silero" else None
        self._extractor = AcousticExtractor()
        self.unavailable = self._silero.unavailable() if self._silero else None

    def track(self, path: Path, duration: float) -> AcousticTrack:
        if self._silero is None:
            config = (
                AcousticConfig()
                if self.name == "current"
                else AcousticConfig(activity_detector=self.name)
            )
            return self._extractor.measure(path, config, CancellationToken()).track
        spans = [(r.start, r.end) for r in self._silero.detect(path, CancellationToken())]
        hop = 0.02
        frames = int(duration / hop) + 1
        speech = _mask(spans, frames * hop)
        nan = [float("nan")] * frames
        return AcousticTrack.of(
            origin=0.0,
            hop=hop,
            f0=nan,
            pitch_confidence=nan,
            rms_db=[SILENCE_FLOOR_DB] * frames,
            loudness=nan,
            speech=[1.0 if speech[round(i * hop / _GRID)] else 0.0 for i in range(frames)],
        )


def score_clip(track: AcousticTrack, truth: Truth, tally: Tally) -> None:
    mask = _mask(_track_spans(track), truth.duration)
    for start, end in truth.gaps:
        if end - start < MIN_GAP_S:
            continue
        inner = mask[round((start + SHRINK_S) / _GRID) : round((end - SHRINK_S) / _GRID)]
        tally.silent_s += len(inner) * _GRID
        tally.silent_detected_s += int((~inner).sum()) * _GRID
    for start, end in truth.words:
        inside = mask[round(start / _GRID) : round(end / _GRID)]
        tally.words += 1
        tally.word_s += len(inside) * _GRID
        tally.word_lost_s += int((~inside).sum()) * _GRID
        active = np.flatnonzero(inside)
        if len(active) == 0:
            tally.onsets_clipped += 1
            tally.tails_clipped += 1
            continue
        tally.onsets_clipped += int(active[0] * _GRID > CLIP_TOLERANCE_S)
        tally.tails_clipped += int((len(inside) - 1 - active[-1]) * _GRID > CLIP_TOLERANCE_S)
    analysis = AnalysisConfig()
    transcript = transcript_of(truth)
    pauses = detect_pauses(transcript, track, analysis)
    for pause in pauses:
        if pause.duration < MIN_GAP_S:
            continue
        tally.gaps += 1
        if pause.silence_ratio is not None:
            tally.ratios.append(pause.silence_ratio)
        tally.gaps_confirmed += int(
            pause.silence_ratio is not None and pause.silence_ratio >= PAUSE_CONFIRM
        )
    # Short natural pause preservation after production snap_to_speech + detect_pauses
    snapped_clean = snap_to_speech(
        transcript,
        track,
        min_silence=analysis.snap_min_silence,
        hangover=analysis.snap_hangover,
        max_lead=analysis.snap_max_lead,
        min_change=analysis.snap_min_change,
    )
    snapped_by_pair = {
        (p.before_word, p.after_word): p for p in detect_pauses(snapped_clean, track, analysis)
    }
    for i in range(len(truth.words) - 1):
        start, end = truth.words[i][1], truth.words[i + 1][0]
        dur = end - start
        if not (SHORT_PAUSE_MIN_S <= dur <= SHORT_PAUSE_MAX_S):
            continue
        tally.short_pauses += 1
        inner = mask[
            round((start + SHORT_PAUSE_SHRINK_S) / _GRID) : round(
                (end - SHORT_PAUSE_SHRINK_S) / _GRID
            )
        ]
        interior_silent = bool(len(inner) and float((~inner).mean()) >= 0.5)
        found = snapped_by_pair.get((i, i + 1))
        if (
            found is not None
            and found.duration < MIN_GAP_S
            and abs(found.duration - dur) <= SHORT_PAUSE_TOLERANCE_S
            and interior_silent
        ):
            tally.short_pauses_preserved += 1
    # Stretched-word recovery via production snap_to_speech + detect_pauses
    stretched = transcript_of(truth, stretch_gaps=True)
    snapped_stretched = snap_to_speech(
        stretched,
        track,
        min_silence=analysis.snap_min_silence,
        hangover=analysis.snap_hangover,
        max_lead=analysis.snap_max_lead,
        min_change=analysis.snap_min_change,
    )
    recovered_by_pair = {
        (p.before_word, p.after_word): p for p in detect_pauses(snapped_stretched, track, analysis)
    }
    for i in range(len(truth.words) - 1):
        dur = truth.words[i + 1][0] - truth.words[i][1]
        if dur < SNAP_GAP_MIN_S:
            continue
        tally.snap_gaps += 1
        found = recovered_by_pair.get((i, i + 1))
        if (
            found is not None
            and found.duration >= MIN_GAP_S
            and found.silence_ratio is not None
            and found.silence_ratio >= PAUSE_CONFIRM
        ):
            tally.snap_gaps_confirmed += 1


def run(
    detectors: Sequence[str] = DETECTORS,
    conditions: Sequence[Condition] = CONDITIONS,
    seeds: int = 2,
    phrases: int = 8,
) -> dict[str, object]:
    results: dict[str, dict[str, object]] = {}
    with tempfile.TemporaryDirectory(prefix="silence_bench_") as tmp:
        clips: list[tuple[Condition, Path, Truth]] = []
        for condition in conditions:
            for seed in range(seeds):
                samples, truth = synthesize(condition, 1000 + seed, phrases)
                path = Path(tmp) / f"{condition.name}_{seed}.wav"
                write_wav(path, samples)
                clips.append((condition, path, truth))
        for name in detectors:
            detector = _Detector(name)
            if detector.unavailable is not None:
                results[name] = {"status": NOT_AVAILABLE, "reason": detector.unavailable}
                continue
            tallies: dict[str, Tally] = {c.name: Tally() for c in conditions}
            for condition, path, truth in clips:
                started = time.perf_counter()
                track = detector.track(path, truth.duration)
                tally = tallies[condition.name]
                tally.wall_s += time.perf_counter() - started
                tally.audio_s += truth.duration
                tally.clips += 1
                score_clip(track, truth, tally)
            overall = Tally()
            for tally in tallies.values():
                for key in vars(tally):
                    if key == "ratios":
                        overall.ratios.extend(tally.ratios)
                    else:
                        setattr(overall, key, getattr(overall, key) + getattr(tally, key))
            results[name] = {
                "conditions": {k: t.row() for k, t in tallies.items()},
                "overall": overall.row(),
            }
    return {"seeds": seeds, "phrases": phrases, "detectors": results}


def _pct(value: object) -> str:
    return "n/a" if value is None else f"{float(str(value)) * 100:.1f}%"


def markdown(report: dict[str, object]) -> str:
    detectors = report["detectors"]
    if not isinstance(detectors, dict):
        raise TypeError("report['detectors'] must be a dict")
    lines: list[str] = []
    for name, data in detectors.items():
        if "status" in data:
            lines.append(f"### {name}\n\n{data['status']}: {data['reason']}\n")
            continue
        lines += [
            f"### {name}",
            "",
            "| condition | silence recall | word time lost | onsets clipped | tails clipped "
            "| gap confirm | short pause preserve | snap confirm | wall s | RTF |",
            "|---|---|---|---|---|---|---|---|---|---|",
        ]
        rows = {**data["conditions"], "**overall**": data["overall"]}
        for cond, row in rows.items():
            lines.append(
                f"| {cond} | {_pct(row['silence_recall'])} | {_pct(row['word_time_lost'])} "
                f"| {row['onsets_clipped']}/{row['words']} | {row['tails_clipped']}/{row['words']} "
                f"| {_pct(row['gap_confirmation'])} ({row['gaps']}) "
                f"| {_pct(row['short_pause_preserve'])} ({row['short_pauses']}) "
                f"| {_pct(row['snap_gap_confirm'])} ({row['snap_gaps']}) "
                f"| {row['wall_seconds']} | {row['rtf']} |"
            )
        lines.append("")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0] if __doc__ else "")
    parser.add_argument("--seeds", type=int, default=3)
    parser.add_argument("--phrases", type=int, default=8)
    parser.add_argument("--detectors", nargs="+", default=list(DETECTORS))
    parser.add_argument("--out", type=Path, help="JSON path; a .md table is written next to it")
    args = parser.parse_args(argv)
    report = run(args.detectors, CONDITIONS, args.seeds, args.phrases)
    table = markdown(report)
    print(table)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2), encoding="utf-8")
        args.out.with_suffix(".md").write_text(table, encoding="utf-8")
    return 0


def _wav_seconds(path: Path) -> float:
    with wave.open(str(path), "rb") as wav:
        return wav.getnframes() / wav.getframerate()


if __name__ == "__main__":
    raise SystemExit(main())
