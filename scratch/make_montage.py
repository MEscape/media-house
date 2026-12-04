"""Cut a firework montage from a recording (vfx_engine ``cut_list`` + ``render_montage``).

    .venv/Scripts/python scratch/make_montage.py FOOTAGE.MP4 OUT.mov --start 0 --end 26 \
        --bpm 120 [--times 0.2,3,6,9,10.5]

Moments are scored from the footage itself; give only a clean stretch (no hands, no faces).
The result is a derived clip (ProRes 422 HQ, no sound, a provenance JSON beside it).
"""

import argparse
from pathlib import Path

from media_house.core.application.ports import ProcessSpec
from media_house.core.infrastructure.process import SubprocessRunner
from media_house.modules.vfx_engine.domain.montage import cut_list, total_beats
from media_house.modules.vfx_engine.infrastructure.montage_render import (
    measure_moments,
    render_montage,
)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("footage", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float, required=True)
    ap.add_argument("--bpm", type=float, default=120.0)
    ap.add_argument("--times", default="")
    a = ap.parse_args()
    runner = SubprocessRunner()
    moments = measure_moments(runner, a.footage, start=a.start, end=a.end)
    cuts = cut_list(moments, bpm=a.bpm)
    print(f"{len(moments)} moments, {len(cuts)} cuts, {total_beats() * 60 / a.bpm:.1f} s")
    render_montage(runner=runner, footage=a.footage, cuts=cuts, out=a.out)
    print(a.out)
    for t in [float(x) for x in a.times.split(",") if x]:
        png = a.out.with_name(f"{a.out.stem}_{t:g}.png")
        grab = ["-y", "-loglevel", "error", "-ss", str(t), "-i", str(a.out)]
        grab += ["-frames:v", "1", "-vf", "scale=640:-1", str(png)]
        runner.run(ProcessSpec("ffmpeg", grab, check=True))
        print(png)


if __name__ == "__main__":
    main()
