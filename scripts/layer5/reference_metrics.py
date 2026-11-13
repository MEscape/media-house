"""Identical, model-free measurements for any finished video (reference or our own output).

    python scripts/layer5/reference_metrics.py VIDEO [--out metrics.json] [--sheet sheet.jpg]

Needs ffmpeg/ffprobe on PATH and numpy.  Everything here is *measured*, nothing is judged:
loudness (integrated, LRA, true peak, short-term spread), the cut rhythm (shot-length
percentiles, cuts per minute in 30 s windows), "soft picture events" (a graphic entering or a
zoom moving changes the picture without cutting) and audio onset density.  The same numbers for
a reference channel and for our output make the gap a table, not an opinion.
"""

import argparse
import json
import re
import statistics
import subprocess
import sys
from itertools import pairwise
from pathlib import Path

import numpy as np

HARD_CUT = 0.35  # scene score above this is a cut
SOFT_LOW = 0.06  # between SOFT_LOW and HARD_CUT it is a graphic/zoom/transition event
SOFT_GAP = 0.6  # soft events closer than this belong to the same movement
WINDOW = 30.0  # rhythm window, seconds
QUIET_S = 12.0  # a stretch this long without any picture event is reported with its time code
RATE = 16_000


def run(args: list[str], *, binary: bool = False) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(args, capture_output=True, check=False)


def text(p: subprocess.CompletedProcess[bytes]) -> str:
    return (p.stderr + p.stdout).decode("utf-8", errors="ignore")


def probe(video: str) -> dict[str, float]:
    p = run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,r_frame_rate:format=duration",
            "-of",
            "json",
            video,
        ]
    )
    info = json.loads(p.stdout)
    num, den = info["streams"][0]["r_frame_rate"].split("/")
    return {
        "duration_s": float(info["format"]["duration"]),
        "fps": float(num) / float(den),
        "width": info["streams"][0]["width"],
        "height": info["streams"][0]["height"],
    }


def loudness(video: str) -> dict[str, object]:
    out = text(
        run(
            [
                "ffmpeg",
                "-hide_banner",
                "-nostats",
                "-i",
                video,
                "-vn",
                "-af",
                "ebur128=peak=true:framelog=verbose",
                "-f",
                "null",
                "-",
            ]
        )
    )
    tail = out[out.rfind("Summary:") :]
    short = [float(x) for x in re.findall(r"S:\s*(-?\d+\.\d+)", out) if float(x) > -70]
    res: dict[str, object] = {
        "lufs": float(re.search(r"I:\s+(-?[\d.]+) LUFS", tail).group(1)),  # type: ignore[union-attr]
        "lra": float(re.search(r"LRA:\s+(-?[\d.]+) LU", tail).group(1)),  # type: ignore[union-attr]
        "true_peak_dbtp": float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail).group(1)),  # type: ignore[union-attr]
    }
    if short:
        a = np.array(short)
        res["short_term_lufs_p10_p50_p90"] = [
            round(float(np.percentile(a, q)), 1) for q in (10, 50, 90)
        ]
    return res


def scene_scores(video: str, width: int = 480) -> list[tuple[float, float]]:
    out = text(
        run(
            [
                "ffmpeg",
                "-hide_banner",
                "-nostats",
                "-i",
                video,
                "-an",
                "-vf",
                f"scale={width}:-2,select='gte(scene,{SOFT_LOW})',metadata=print:file=-",
                "-f",
                "null",
                "-",
            ]
        )
    )
    times = [float(x) for x in re.findall(r"pts_time:([\d.]+)", out)]
    scores = [float(x) for x in re.findall(r"lavfi\.scene_score=([\d.]+)", out)]
    return list(zip(times, scores, strict=False))


def rhythm(scores: list[tuple[float, float]], duration: float) -> dict[str, object]:
    cuts = [t for t, s in scores if s >= HARD_CUT]
    soft: list[float] = []
    for t, s in scores:
        if SOFT_LOW <= s < HARD_CUT and (not soft or t - soft[-1] >= SOFT_GAP):
            soft.append(t)
    edges = [0.0, *cuts, duration]
    shots = [b - a for a, b in pairwise(edges) if b - a > 0.05]
    arr = np.array(shots)
    n_win = int(duration // WINDOW) + 1

    def curve(ts: list[float]) -> list[int]:
        c = [0] * n_win
        for t in ts:
            c[min(int(t // WINDOW), n_win - 1)] += 1
        return [round(x * 60 / WINDOW) for x in c]

    marks = sorted([*cuts, *soft])
    quiet = [
        [round(a, 1), round(b - a, 1)]
        for a, b in zip([0.0, *marks], [*marks, duration], strict=False)
        if b - a >= QUIET_S
    ]
    return {
        "quiet_stretches_s": quiet,  # [start, length]: no cut and no graphic/zoom event
        "cuts_per_min": round(len(cuts) / duration * 60, 1),
        "soft_events_per_min": round(len(soft) / duration * 60, 1),
        "shot_length_s": {
            "mean": round(float(arr.mean()), 2),
            "p10_p50_p90": [round(float(np.percentile(arr, q)), 2) for q in (10, 50, 90)],
            "longest": round(float(arr.max()), 1),
            "share_under_1s": round(float((arr < 1).mean()), 2),
            "share_over_6s": round(float((arr > 6).mean()), 2),
        },
        "cuts_per_min_by_30s": curve(cuts),
        "soft_per_min_by_30s": curve(soft),
        "longest_without_any_event_s": round(
            max(
                b - a
                for a, b in zip(
                    [0.0, *sorted([*cuts, *soft])],
                    [*sorted([*cuts, *soft]), duration],
                    strict=False,
                )
            ),
            1,
        ),
    }


def onsets(video: str, duration: float) -> dict[str, object]:
    p = run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            video,
            "-vn",
            "-ac",
            "1",
            "-ar",
            str(RATE),
            "-f",
            "f32le",
            "-",
        ]
    )
    x = np.frombuffer(p.stdout, dtype=np.float32)
    if x.size < RATE:
        return {}
    hop = RATE // 100  # 10 ms
    frames = x[: x.size // hop * hop].reshape(-1, hop)
    # broadband transient energy: first difference removes most speech body, keeps clicks/bangs
    d = np.abs(np.diff(frames, axis=1, prepend=frames[:, :1])).mean(axis=1)
    env = 20 * np.log10(d + 1e-7)
    flux = np.maximum(0, np.diff(env, prepend=env[0]))
    thr = float(np.percentile(flux, 97))
    peaks = np.flatnonzero((flux > thr) & (flux >= np.roll(flux, 1)) & (flux >= np.roll(flux, -1)))
    times = peaks * 0.01
    kept: list[float] = []
    for t in times:
        if not kept or t - kept[-1] >= 0.25:
            kept.append(float(t))
    return {
        "transient_onsets_per_min": round(len(kept) / duration * 60, 1),
        "min_gap_s_p10": round(float(np.percentile(np.diff(kept), 10)), 2)
        if len(kept) > 3
        else None,
    }


def sheet(video: str, out: str, duration: float, every: float) -> None:
    n = max(1, int(duration // every))
    rows = (n + 5) // 6
    run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-i",
            video,
            "-vf",
            f"fps=1/{every},scale=384:-2,tile=6x{rows}",
            "-frames:v",
            "1",
            out,
        ]
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--out")
    ap.add_argument("--sheet")
    ap.add_argument("--every", type=float, default=10.0)
    a = ap.parse_args()
    meta = probe(a.video)
    dur = meta["duration_s"]
    res: dict[str, object] = {"video": Path(a.video).name, **meta}
    res.update(loudness(a.video))
    res.update(rhythm(scene_scores(a.video), dur))
    res.update(onsets(a.video, dur))
    res["median_shot_s"] = statistics.median([res["shot_length_s"]["p10_p50_p90"][1]])  # type: ignore[index]
    if a.sheet:
        sheet(a.video, a.sheet, dur, a.every)
    body = json.dumps(res, indent=1)
    if a.out:
        Path(a.out).write_text(body, encoding="utf-8")
    sys.stdout.write(body + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
