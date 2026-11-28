"""Technical scorecard of a finished video: measured numbers with pass/warn/fail, nothing judged.

    uv run python scripts/video_scorecard.py VIDEO [--out scorecard.json] [--md scorecard.md]
        [--allow-black-at-ends 1.5]

Measured (ffmpeg/ffprobe only, deterministic):

* format: resolution, frame rate, constant frame rate, codecs, audio rate/channels;
* loudness: integrated LUFS, LRA, true peak (YouTube target -14 LUFS, <= -1 dBTP) and sample
  peaks at 0 dBFS (clipping);
* picture faults: black stretches (``blackdetect``) away from the very start/end, frozen picture
  (``freezedetect``; a still graphic is legal, so only long freezes warn);
* sound faults: silent stretches under speech level (``silencedetect``): dead air;
* rhythm (from ``scripts/layer5/reference_metrics.py``): cuts per minute, soft picture events
  per minute, longest stretch without any picture event.

The subjective categories (hook, storytelling, VFX fit ...) are NOT scored here: a number from a
filter does not say a video is entertaining. ``docs/vfx/quality-rubric.md`` holds that rubric.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent / "layer5"))
import reference_metrics as rm


def _err(args: list[str]) -> str:
    p = subprocess.run(args, capture_output=True, check=False)
    return (p.stderr + p.stdout).decode("utf-8", errors="ignore")


def spans(log: str, start: str, end: str) -> list[tuple[float, float]]:
    s = [float(x) for x in re.findall(rf"{start}:\s*([\d.]+)", log)]
    e = [float(x) for x in re.findall(rf"{end}:\s*([\d.]+)", log)]
    return list(zip(s, e, strict=False))


def measure(video: str, ends: float) -> dict[str, Any]:
    pr = json.loads(
        subprocess.run(
            ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", video],  # noqa: S607
            capture_output=True, check=True,
        ).stdout
    )  # fmt: skip
    v = next(s for s in pr["streams"] if s["codec_type"] == "video")
    a = next((s for s in pr["streams"] if s["codec_type"] == "audio"), {})
    dur = float(pr["format"]["duration"])
    num, den = (int(x) for x in v["r_frame_rate"].split("/"))
    anum, aden = (int(x) for x in v.get("avg_frame_rate", "0/1").split("/"))
    out: dict[str, Any] = {
        "duration_s": round(dur, 3),
        "width": int(v["width"]),
        "height": int(v["height"]),
        "fps": round(num / den, 3),
        "constant_frame_rate": aden > 0 and abs(num / den - anum / aden) < 0.01,
        "video_codec": v["codec_name"],
        "pix_fmt": v.get("pix_fmt"),
        "audio_codec": a.get("codec_name"),
        "audio_rate": int(a.get("sample_rate", 0)),
        "audio_channels": int(a.get("channels", 0)),
    }
    out["loudness"] = rm.loudness(video)
    log = _err(
        [
            "ffmpeg",
            "-v",
            "info",
            "-i",
            video,
            "-af",
            "astats=measure_overall=Peak_level+Number_of_samples:measure_perchannel=none",
            "-vn",
            "-f",
            "null",
            "-",
        ]
    )
    peak = re.findall(r"Peak level dB:\s*(-?[\d.inf]+)", log)
    out["sample_peak_dbfs"] = float(peak[-1]) if peak and peak[-1] not in ("-inf", "inf") else None
    log = _err(
        [
            "ffmpeg",
            "-v",
            "info",
            "-i",
            video,
            "-vf",
            "blackdetect=d=0.1:pix_th=0.08",
            "-an",
            "-f",
            "null",
            "-",
        ]
    )
    black = [
        (s, e) for s, e in spans(log, "black_start", "black_end") if s > ends and e < dur - ends
    ]
    out["black_stretches"] = black
    log = _err(
        [
            "ffmpeg",
            "-v",
            "info",
            "-i",
            video,
            "-vf",
            "freezedetect=n=0.002:d=4",
            "-an",
            "-f",
            "null",
            "-",
        ]
    )
    out["frozen_stretches"] = spans(log, "freeze_start", "freeze_end")
    log = _err(
        [
            "ffmpeg",
            "-v",
            "info",
            "-i",
            video,
            "-af",
            "silencedetect=n=-45dB:d=1.2",
            "-vn",
            "-f",
            "null",
            "-",
        ]
    )
    out["silent_stretches"] = [
        (s, e) for s, e in spans(log, "silence_start", "silence_end") if s > ends and e < dur - ends
    ]
    scores = rm.scene_scores(video)
    out["rhythm"] = rm.rhythm(scores, dur)
    return out


def verdicts(m: dict[str, Any]) -> list[tuple[str, str, str]]:
    """(check, value, pass|warn|fail)."""
    loud = m["loudness"]
    i = loud.get("lufs") if isinstance(loud, dict) else None
    tp = loud.get("true_peak_dbtp") if isinstance(loud, dict) else None
    r = m["rhythm"] if isinstance(m["rhythm"], dict) else {}
    rows = [
        ("resolution", f"{m['width']}x{m['height']}", "pass" if m["height"] >= 1080 else "warn"),
        (
            "frame rate",
            f"{m['fps']} ({'CFR' if m['constant_frame_rate'] else 'VFR'})",
            "pass" if m["constant_frame_rate"] and m["fps"] >= 23.9 else "warn",
        ),
        (
            "integrated loudness",
            f"{i} LUFS",
            "pass" if i is not None and abs(i + 14) <= 1.0 else "warn",
        ),
        ("true peak", f"{tp} dBTP", "pass" if tp is not None and tp <= -1.0 else "fail"),
        (
            "sample peak",
            f"{m['sample_peak_dbfs']} dBFS",
            "pass"
            if m["sample_peak_dbfs"] is not None and m["sample_peak_dbfs"] < -0.1
            else "fail",
        ),
        (
            "black stretches (not at the ends)",
            str(len(m["black_stretches"])),
            "pass" if not m["black_stretches"] else "fail",
        ),
        (
            "frozen picture >= 4 s",
            str(len(m["frozen_stretches"])),
            "pass" if not m["frozen_stretches"] else "warn",
        ),
        (
            "dead air >= 1.2 s",
            str(len(m["silent_stretches"])),
            "pass" if not m["silent_stretches"] else "warn",
        ),
    ]
    info = (
        ("cuts_per_min", "hard cuts / min"),
        ("soft_events_per_min", "picture events / min"),
        ("longest_without_any_event_s", "longest stretch without a picture event (s)"),
    )
    for key, label in info:
        if key in r:
            rows.append((label, str(r[key]), "info"))
    return rows


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--md", type=Path)
    ap.add_argument("--allow-black-at-ends", type=float, default=1.5)
    a = ap.parse_args()
    m = measure(a.video, a.allow_black_at_ends)
    rows = verdicts(m)
    md = ["| Check | Value | Verdict |", "| --- | --- | --- |"] + [
        f"| {c} | {v} | {s} |" for c, v, s in rows
    ]
    print("\n".join(md))
    if a.out:
        a.out.write_text(
            json.dumps({"measured": m, "verdicts": rows}, indent=1, default=str), encoding="utf-8"
        )
    if a.md:
        a.md.write_text("\n".join(md) + "\n", encoding="utf-8")
    return 1 if any(s == "fail" for _, _, s in rows) else 0


if __name__ == "__main__":
    raise SystemExit(main())
