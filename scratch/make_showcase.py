"""Compose a showcase window into a talking-head take (vfx_engine ``ShowcaseLayout``).

    .venv/Scripts/python scratch/make_showcase.py MAIN.MP4 SHOW.MP4 OUT.mov \
        --duration 26.3 --window 3.4 15.6 [--show-start 1.0] [--main-start 0] \
        [--x 0.62 --y 0.04 --width 0.36] [--times 4,5,10,14]

The result is a derived clip (ProRes 422 HQ, the main recording's sound, a provenance JSON beside
it); the recordings stay untouched. ``--times`` also grabs preview frames next to OUT.
"""

import argparse
from pathlib import Path

from media_house.core.application.ports import ProcessSpec
from media_house.core.infrastructure.process import SubprocessRunner
from media_house.modules.vfx_engine.domain.showcase import WindowRect, ShowcaseLayout, ShowcaseSound
from media_house.modules.vfx_engine.infrastructure.showcase_render import render_showcase


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("main", type=Path)
    ap.add_argument("show", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--duration", type=float, required=True)
    ap.add_argument("--main-start", type=float, default=0.0)
    ap.add_argument("--show-start", type=float, default=0.0)
    ap.add_argument("--window", type=float, nargs=2, required=True, metavar=("START", "END"))
    ap.add_argument(
        "--big", type=float, nargs=3, default=(0.17, 0.09, 0.66), metavar=("X", "Y", "W")
    )
    ap.add_argument(
        "--small", type=float, nargs=3, default=(0.62, 0.04, 0.36), metavar=("X", "Y", "W")
    )
    ap.add_argument(
        "--shrink-at", type=float, default=0.0, help="clip second the window moves to the corner"
    )
    ap.add_argument(
        "--veil", type=int, nargs="*", default=[], help="mosaic blocks that never resolve"
    )
    ap.add_argument("--keep", type=float, nargs=4, default=(0.585, 0.62, 0.17, 0.40))
    ap.add_argument("--crop", type=float, nargs=3, default=None, metavar=("X", "Y", "W"))
    ap.add_argument("--eq", default="")
    ap.add_argument("--matte", type=Path, default=None, help="person matte video (static_matte)")
    ap.add_argument(
        "--sfx", action="append", default=[],
        help="AT|FILE[|GAIN_DB[|ends]] a sound under the composite (ends: it ENDS at AT)",
    )  # fmt: skip
    ap.add_argument("--blur", type=float, default=14.0)
    ap.add_argument("--times", default="")
    a = ap.parse_args()
    layout = ShowcaseLayout(
        big=WindowRect(*a.big), small=WindowRect(*a.small), start=a.window[0], end=a.window[1],
        shrink_at=a.shrink_at, veil=tuple(a.veil), mosaic=() if a.veil else (96, 48, 24, 12),
        keep=tuple(a.keep), backdrop_blur=a.blur,
        source_crop=tuple(a.crop) if a.crop else None, source_eq=a.eq,
    )  # fmt: skip
    sounds = []
    for spec in a.sfx:
        at, file, *rest = spec.split("|")
        sounds.append(
            ShowcaseSound(float(at), file, float(rest[0]) if rest else -8.0, "ends" in rest)
        )
    runner = SubprocessRunner()
    render_showcase(
        runner=runner, main=a.main, main_start=a.main_start, duration=a.duration, show=a.show,
        show_start=a.show_start, out=a.out, layout=layout, person_matte=a.matte,
        sounds=sounds,
    )  # fmt: skip
    print(a.out)
    for t in [float(x) for x in a.times.split(",") if x]:
        png = a.out.with_name(f"{a.out.stem}_{t:g}.png")
        grab = ["-y", "-loglevel", "error", "-ss", str(t), "-i", str(a.out)]
        grab += ["-frames:v", "1", "-vf", "scale=960:-1", str(png)]
        runner.run(ProcessSpec("ffmpeg", grab, check=True))
        print(png)


if __name__ == "__main__":
    main()
