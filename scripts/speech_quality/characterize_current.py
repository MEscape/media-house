"""Characterize current audio behavior without changing application code or media.

Default: synthetic policy and activity probes only. Optional reference diagnostics decode
exactly two bounded excerpts (45 seconds total) into temporary WAVs, use installed signal
analysis only, and never load ASR, VAD neural weights, or remote services. Output is JSON on
stdout. Reference output belongs outside the repository; it is not human ground truth.
"""

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import time
from importlib.metadata import version
from pathlib import Path

import numpy as np
from tests.support.edit_fakes import S, Sec, edit, story, talk

from media_house.modules.audio_improvement.infrastructure.quality_metrics import measure_signal
from media_house.modules.audio_intelligence.domain.analysis.config import AcousticConfig
from media_house.modules.audio_intelligence.infrastructure.acoustic_extractor import (
    AcousticExtractor,
    measure_activity,
)
from media_house.modules.audio_intelligence.infrastructure.wav_io import read_mono_pcm16
from media_house.modules.editing_intelligence.domain.facts import PacingFacts, PausePacing
from media_house.modules.editing_intelligence.domain.values import TrackKind
from media_house.shared.concurrency import CancellationToken


def policy_probe(gap: float, silence: float, verdict: str) -> dict[str, object]:
    recording = talk(
        [S("the screen is bright and sharp"), S("it also gets very hot", gap=gap)],
        silence=silence,
    )
    gap_start, gap_end = recording.spans[0][1], recording.spans[1][0]
    pacing = PacingFacts(
        analysis_id="synthetic-audit",
        profile="generic",
        strategy="balanced",
        pauses=(
            PausePacing(
                asset_id="a1",
                start=gap_start,
                end=gap_end,
                verdict=verdict,
                keep=None if verdict == "meaningful" else 0.3,
                reasons=("synthetic characterization",),
                confidence=0.9,
            ),
        ),
        advice=(),
        identity="synthetic-audit-1",
    )
    plan = edit(story(recording, [Sec("all", (0, 1), "essential")]), recording, pacing=pacing)
    trims = [trim for decision in plan.decisions for trim in decision.trims]
    return {
        "input_gap_seconds": gap,
        "input_silence_ratio": silence,
        "input_pacing_verdict": verdict,
        "removed_seconds": sum(trim.range.seconds for trim in trims),
        "audio_placements": len(plan.track(TrackKind.AUDIO)),
        "trims": [
            {
                "start": trim.range.start.value,
                "end": trim.range.end.value,
                "executability": trim.executability.value,
                "reason": trim.reason,
            }
            for trim in trims
        ],
    }


def activity_probes() -> list[dict[str, object]]:
    config = AcousticConfig()
    results: list[dict[str, object]] = []
    for name, voiced in (("constant_unvoiced_level", False), ("constant_voiced_level", True)):
        level = np.full(500, -35.0)
        pitch = np.full(500, 150.0 if voiced else np.nan)
        confidence = np.full(500, 0.95 if voiced else np.nan)
        mask = measure_activity(level, pitch, confidence, config)
        results.append({"case": name, "active_fraction": float(mask.mean())})
    level = np.full(500, -60.0)
    level[150:350] = -25.0
    level[350:370] = -53.0
    mask = measure_activity(level, np.full(500, np.nan), np.full(500, np.nan), config)
    results.append(
        {
            "case": "quiet_unvoiced_tail_below_energy_margin",
            "tail_dbfs": -53.0,
            "tail_active_fraction": float(mask[350:370].mean()),
            "interpretation": "constructed feature probe; not evidence of real phoneme damage",
        }
    )
    return results


def reference_probe(root: Path, ffmpeg: str) -> list[dict[str, object]]:
    results: list[dict[str, object]] = []
    config = AcousticConfig()
    # Historical review windows, not accepted silence annotations.
    windows = (("lidlnico_talking_1.MP4", 45, 30), ("lidlnico_talking_2.MP4", 23, 15))
    with tempfile.TemporaryDirectory(prefix="media-house-speech-audit-") as temporary:
        for index, (name, start, duration) in enumerate(windows):
            source = root / "01_cam" / name
            before = source.stat()
            wav = Path(temporary) / f"excerpt-{index}.wav"
            command = [
                ffmpeg,
                "-nostdin",
                "-hide_banner",
                "-loglevel",
                "error",
                "-threads",
                "1",
                "-ss",
                str(start),
                "-i",
                str(source),
                "-t",
                str(duration),
                "-map",
                "0:a:0",
                "-vn",
                "-ac",
                "1",
                "-ar",
                "16000",
                "-c:a",
                "pcm_s16le",
                str(wav),
            ]
            began = time.perf_counter()
            subprocess.run(command, check=True, capture_output=True, timeout=60)
            decode_seconds = time.perf_counter() - began
            began = time.perf_counter()
            measurement = AcousticExtractor(max_workers=1).measure(wav, config, CancellationToken())
            analysis_seconds = time.perf_counter() - began
            samples, rate = read_mono_pcm16(wav)
            began = time.perf_counter()
            quality = measure_signal(samples.astype(np.float64).reshape(-1, 1), rate)
            quality_seconds = time.perf_counter() - began
            activity = measurement.track.speech
            inactive = []
            first: int | None = None
            for frame in range(len(activity) + 1):
                quiet = frame < len(activity) and not activity[frame]
                if quiet and first is None:
                    first = frame
                elif not quiet and first is not None:
                    if (frame - first) * config.hop >= 0.3:
                        inactive.append(
                            {"start": start + first * config.hop, "end": start + frame * config.hop}
                        )
                    first = None
            after = source.stat()
            results.append(
                {
                    "source": str(source),
                    "source_size": before.st_size,
                    "source_mtime_ns": before.st_mtime_ns,
                    "source_stat_unchanged": (before.st_size, before.st_mtime_ns)
                    == (after.st_size, after.st_mtime_ns),
                    "excerpt_start_seconds": start,
                    "excerpt_duration_seconds": len(samples) / rate,
                    "prepared_wav_sha256": hashlib.sha256(wav.read_bytes()).hexdigest(),
                    "preparation": "first audio stream, mono 16000 Hz PCM16, no normalization",
                    "acoustic_identity": measurement.identity,
                    "decode_seconds": decode_seconds,
                    "acoustic_seconds": analysis_seconds,
                    "quality_seconds": quality_seconds,
                    "acoustic_active_fraction": sum(activity) / max(1, len(activity)),
                    "quality_active_fraction": quality.speech_ratio,
                    "inactive_spans_at_least_300ms": inactive,
                    "warnings": list(measurement.warnings),
                    "label_status": (
                        "unreviewed candidate reference; no cut decisions or accuracy claim"
                    ),
                }
            )
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-dir", type=Path)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    args = parser.parse_args()
    repository = Path(__file__).resolve().parents[2]
    relevant_files = (
        "scripts/speech_quality/characterize_current.py",
        "src/media_house/modules/audio_intelligence/infrastructure/acoustic_extractor.py",
        "src/media_house/modules/audio_intelligence/domain/analysis/config.py",
        "src/media_house/modules/audio_improvement/infrastructure/quality_metrics.py",
        "src/media_house/modules/editing_intelligence/domain/assemble.py",
        "src/media_house/modules/editing_intelligence/domain/profile.py",
        "tests/support/edit_fakes.py",
    )
    result: dict[str, object] = {
        "evaluation_kind": "current implementation characterization, not an accuracy benchmark",
        "python": sys.version,
        "source_file_sha256": {
            name: hashlib.sha256((repository / name).read_bytes()).hexdigest()
            for name in relevant_files
        },
        "versions": {
            name: version(name) for name in ("numpy", "scipy", "praat-parselmouth", "whisperx")
        },
        "policy_probes": [
            policy_probe(0.8, 0.97, "meaningful"),
            policy_probe(2.5, 0.97, "meaningful"),
            policy_probe(0.8, 0.3, "dead_air"),
        ],
        "activity_probes": activity_probes(),
        "reference_probes": reference_probe(args.reference_dir, args.ffmpeg)
        if args.reference_dir
        else [],
        "human_review_performed": False,
        "source_media_edited": False,
        "neural_models_loaded": False,
        "network_calls": 0,
    }
    sys.stdout.write(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
