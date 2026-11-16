"""Run every speech detector on the labelled clips, time it, and score it (backlog A10-A12).

Detectors (identical WAVs, identical removal rule):

* ``current``          - production acoustic analysis, whole-file ``adaptive`` activity;
* ``local_hysteresis`` - the same analysis with the A11 challenger activity;
* ``silero``           - Silero VAD (optional ``vad`` extra); ``not_available`` when missing.

A detector's speech/no-speech becomes a removal PROPOSAL only for scoring: every inactive run
of at least ``--min-gap`` seconds, shrunk by ``--pad`` on each side. That is a proxy, not the
production editing policy. Per detector the output directory gets ``decisions_<name>.json``
(scoreable with ``score.py``) and ``scores_<name>.json``; ``manifest.json`` records the
identities, settings, versions and timing (wall, CPU, real-time factor).

The output directory must lie OUTSIDE the repository (labels and clips are private media):

    python -m scripts.speech_quality.bench_detectors <labels_dir> --out <private_dir>
"""

import argparse
import json
import platform
import sys
import time
import wave
from collections.abc import Callable, Sequence
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from scripts.speech_quality.score import Span, read_labels, score

from media_house.modules.audio_intelligence.domain.analysis.config import AcousticConfig
from media_house.modules.audio_intelligence.infrastructure.acoustic_extractor import (
    AcousticExtractor,
)
from media_house.modules.audio_intelligence.infrastructure.silero_vad import (
    NOT_AVAILABLE,
    SileroVoiceActivityDetector,
)
from media_house.shared.concurrency import CancellationToken

REPOSITORY = Path(__file__).resolve().parents[2]
DETECTORS = ("current", "local_hysteresis", "silero")

type SpeechFinder = Callable[[Path, float], list[Span]]


def _acoustic(method: str) -> tuple[SpeechFinder, dict[str, object]]:
    extractor, config = AcousticExtractor(), AcousticConfig(activity_detector=method)

    def find(path: Path, duration: float) -> list[Span]:
        track = extractor.measure(path, config, CancellationToken()).track
        active = [value >= 0.5 for value in track.speech]
        spans: list[Span] = []
        for index, on in enumerate(active):
            if on and (index == 0 or not active[index - 1]):
                spans.append((track.frame_start(index), track.frame_start(index)))
            if on:
                spans[-1] = (spans[-1][0], min(duration, track.frame_start(index + 1)))
        return spans

    return find, {"identity": extractor.identity(config), "config": config.to_config()}


def _silero() -> tuple[SpeechFinder | None, dict[str, object]]:
    detector = SileroVoiceActivityDetector()
    reason = detector.unavailable()
    info: dict[str, object] = {"identity": detector.identity()}
    if reason is not None:
        return None, {**info, "status": NOT_AVAILABLE, "reason": reason}

    def find(path: Path, duration: float) -> list[Span]:
        _ = duration
        return [(r.start, r.end) for r in detector.detect(path, CancellationToken())]

    return find, info


def removals(speech: Sequence[Span], duration: float, min_gap: float, pad: float) -> list[Span]:
    """Inactive runs of at least ``min_gap`` seconds, shrunk by ``pad`` on both sides."""
    found: list[Span] = []
    cursor = 0.0
    for start, end in [*sorted(speech), (duration, duration)]:
        if start - cursor >= min_gap and start - cursor > 2 * pad:
            found.append((round(cursor + pad, 4), round(start - pad, 4)))
        cursor = max(cursor, end)
    return found


def _duration(path: Path) -> float:
    with wave.open(str(path), "rb") as wav:
        return wav.getnframes() / wav.getframerate()


def _versions() -> dict[str, str]:
    found = {"python": platform.python_version()}
    for package in ("numpy", "scipy", "praat-parselmouth", "torch", "silero-vad"):
        try:
            found[package] = version(package)
        except PackageNotFoundError:
            found[package] = NOT_AVAILABLE
    return found


def run(
    labels_dir: Path, out: Path, detectors: Sequence[str], min_gap: float, pad: float
) -> dict[str, object]:
    out = out.resolve()
    if out.is_relative_to(REPOSITORY):
        raise SystemExit(f"refusing to write inside the repository: {out}")
    labels = read_labels(labels_dir / "labels.csv")
    clips = sorted({row.clip_id for row in labels})
    out.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, object] = {
        "labels": str(labels_dir / "labels.csv"),
        "clips": len(clips),
        "removal_rule": {"min_gap_s": min_gap, "pad_s": pad},
        "versions": _versions(),
        "detectors": {},
    }
    results: dict[str, object] = {}
    for name in detectors:
        finder, info = (
            _silero() if name == "silero" else _acoustic("adaptive" if name == "current" else name)
        )
        if finder is None:
            results[name] = info
            continue
        decisions: dict[str, list[Span]] = {}
        wall = cpu = audio = 0.0
        per_clip: list[float] = []  # the first includes any cold model load
        for clip in clips:
            path = labels_dir / f"{clip}.wav"
            duration = _duration(path)
            started, cpu_started = time.perf_counter(), time.process_time()
            speech = finder(path, duration)
            per_clip.append(round(time.perf_counter() - started, 4))
            wall += per_clip[-1]
            cpu += time.process_time() - cpu_started
            audio += duration
            decisions[clip] = removals(speech, duration, min_gap, pad)
        scores = score(labels, decisions)
        (out / f"decisions_{name}.json").write_text(
            json.dumps({"detector": name, "clips": decisions}, indent=2), encoding="utf-8"
        )
        (out / f"scores_{name}.json").write_text(json.dumps(scores, indent=2), encoding="utf-8")
        results[name] = {
            **info,
            "status": "ok",
            "timing": {
                "wall_s": round(wall, 3),
                "cpu_s": round(cpu, 3),
                "audio_s": round(audio, 3),
                "rtf": round(wall / audio, 4) if audio else None,
                "per_clip_wall_s": per_clip,
            },
        }
    manifest["detectors"] = results
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("labels_dir", type=Path, help="folder with labels.csv and <clip_id>.wav")
    parser.add_argument("--out", type=Path, required=True, help="private folder outside the repo")
    parser.add_argument("--detectors", default=",".join(DETECTORS))
    parser.add_argument("--min-gap", type=float, default=0.3)
    parser.add_argument("--pad", type=float, default=0.05)
    args = parser.parse_args(argv)
    chosen = [d.strip() for d in args.detectors.split(",") if d.strip()]
    unknown = sorted(set(chosen) - set(DETECTORS))
    if unknown:
        parser.error(f"unknown detectors: {', '.join(unknown)}")
    manifest = run(args.labels_dir, args.out, chosen, args.min_gap, args.pad)
    json.dump(manifest["detectors"], sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
