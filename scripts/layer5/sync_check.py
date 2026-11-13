"""How well do sound effects land on the graphics they belong to? (master prompt H6, gate G3)

    python scripts/layer5/sync_check.py VIDEO EVENTS.json [--window 0.5]

``EVENTS.json`` is a list of ``{"t": seconds, "what": "..."}``: the moments a graphic hits (its
entry peak) on the timeline. The audio of ``VIDEO`` is searched for the nearest sharp transient
(the same energy-rise detector as ``reference_metrics.py``) inside ``+-window`` of each event. The
lead is reported in frames at 30 fps: negative = the sound comes BEFORE the picture hit.

Measured on the rendered mix, so it sees what a viewer hears, not what the plan intended. A
transient can also be speech or music: the number is an upper bound on how well sound and graphic
agree, never proof that a sound effect is there.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

RATE = 16_000
HOP = RATE // 200  # 5 ms


def transients(video: str) -> np.ndarray:
    p = subprocess.run(
        [  # noqa: S607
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
        ],
        capture_output=True,
        check=False,
    )
    x = np.frombuffer(p.stdout, dtype=np.float32)
    frames = x[: x.size // HOP * HOP].reshape(-1, HOP)
    d = np.abs(np.diff(frames, axis=1, prepend=frames[:, :1])).mean(axis=1)
    env = 20 * np.log10(d + 1e-7)
    flux = np.maximum(0, np.diff(env, prepend=env[0]))
    thr = float(np.percentile(flux, 98))
    peaks = np.flatnonzero((flux > thr) & (flux >= np.roll(flux, 1)) & (flux >= np.roll(flux, -1)))
    return peaks * (HOP / RATE)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("events")
    ap.add_argument("--window", type=float, default=0.5)
    ap.add_argument("--fps", type=float, default=30.0)
    a = ap.parse_args()
    events = json.loads(Path(a.events).read_text(encoding="utf-8"))
    onsets = transients(a.video)
    leads: list[float] = []
    rows = []
    for e in events:
        near = onsets[np.abs(onsets - e["t"]) <= a.window]
        if near.size == 0:
            rows.append({**e, "lead_frames": None})
            continue
        best = float(near[np.argmin(np.abs(near - e["t"]))])
        lead = round((best - e["t"]) * a.fps, 1)
        leads.append(lead)
        rows.append({**e, "lead_frames": lead})
    arr = np.array(leads) if leads else np.array([0.0])
    # Chance level: the same events moved by offsets that match no graphic. Speech has about 100
    # transients a minute, so most windows contain one by luck; only the excess is evidence.
    chance_window, chance_2f = [], []
    for shift in (-3.1, -1.7, 1.9, 3.3):
        hit = []
        for e in events:
            near = onsets[np.abs(onsets - (e["t"] + shift)) <= a.window]
            if near.size:
                hit.append(float(np.min(np.abs(near - (e["t"] + shift)))) * a.fps)
        chance_window.append(len(hit) / max(len(events), 1))
        chance_2f.append(sum(h <= 2 for h in hit) / max(len(events), 1))
    summary = {
        "events": len(events),
        "with_a_transient_within_window": len(leads),
        "median_lead_frames": round(float(np.median(arr)), 1),
        "p10_p90_lead_frames": [round(float(np.percentile(arr, q)), 1) for q in (10, 90)],
        "share_within_2_frames": round(float((np.abs(arr) <= 2).mean()), 2) if leads else 0.0,
        "chance_share_with_a_transient_in_window": round(float(np.mean(chance_window)), 2),
        "chance_share_within_2_frames": round(float(np.mean(chance_2f)), 2),
    }
    json.dump({"summary": summary, "events": rows}, sys.stdout, indent=1)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
