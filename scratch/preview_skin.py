"""Preview one scene skin in seconds: compose its HyperFrames document, render it, show frames.

    .venv/Scripts/python scratch/preview_skin.py sc_calendar_flip '{"date": "3. Dezember"}' \
        --duration 2.6 --times 0.3,0.8,1.4,2.2 --out C:/tmp/cal.png [--variant full] [--image a.png ...]

Frames are laid over a mid-grey (or ``--back`` picture) so alpha reads. Not a product: a bench.
"""

import argparse
import hashlib
import json
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path

from media_house.core.domain import Rational
from media_house.modules.motion_graphics_engine.application.ports import (
    FontAsset,
    ImageAsset,
    SkinScene,
)
from media_house.modules.motion_graphics_engine.infrastructure.composition import image_file
from media_house.modules.motion_graphics_engine.infrastructure.hyperframes import locate, run_env
from media_house.modules.motion_graphics_engine.infrastructure.skin_composer import (
    compose_skin_document,
)

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / "src/media_house/modules/visual_style_engine/infrastructure/fonts"
INSTALL = Path.home() / "AppData/Local/media-house/Cache/motion_graphics/hyperframes"
W, H = 1080, 1920
FACES = {
    "bangers": FONTS / "bangers/Bangers-Regular.ttf",
    "anton": FONTS / "anton/Anton-Regular.ttf",
    "poppins-800": FONTS / "poppins/Poppins-ExtraBold.ttf",
    "poppins-700": FONTS / "poppins/Poppins-Bold.ttf",
    "poppins-400": FONTS / "poppins/Poppins-Regular.ttf",
}
WEIGHT = {"bangers": 400, "anton": 400, "poppins-800": 800, "poppins-700": 700, "poppins-400": 400}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("skin")
    ap.add_argument("spec")
    ap.add_argument("--duration", type=float, default=2.6)
    ap.add_argument("--impact", type=float, default=0.4)
    ap.add_argument("--times", default="0.3,0.9,1.5,2.2")
    ap.add_argument("--variant", default="full")
    ap.add_argument("--headline", default="")
    ap.add_argument("--rank", type=int, default=0)
    ap.add_argument("--price", default="")
    ap.add_argument("--image", action="append", default=[])
    ap.add_argument("--back", default="")
    ap.add_argument("--landscape", action="store_true", help="a 1920x1080 frame (long-form parts)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    global W, H
    if a.landscape:
        W, H = 1920, 1080
    thumb = "scale=640:360" if a.landscape else "scale=360:640"
    out = Path(a.out)
    work = out.parent / (out.stem + "_work")
    if work.exists():
        shutil.rmtree(work)
    (work / "fonts").mkdir(parents=True)
    runtime = locate(INSTALL)
    if isinstance(runtime, str):
        raise SystemExit(runtime)
    shutil.copyfile(runtime.gsap, work / "gsap.min.js")
    fonts, images = [], []
    for key, path in FACES.items():
        fonts.append(FontAsset(key=key, family=key, weight=WEIGHT[key], path=path,
                               sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    for n, src in enumerate(a.image):
        aid = f"preview{n}"
        dest = work / image_file(aid)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
        images.append(ImageAsset(asset_id=aid, path=Path(src), checksum="x"))
    fps = Rational(30000, 1001)
    frames = round(a.duration * 30000 / 1001)
    spec = json.loads(a.spec)
    full = a.variant in ("full", "overlay", "hero", "hero_fire")
    params = {
        "w": W, "h": H, "full": full, "portrait": not a.landscape, "duration": a.duration, "impact": a.impact,
        "seed": 12345, "side": "left",
        "zone": {"left": 0, "top": 0, "width": W, "height": H} if full
        else {"left": 43, "top": 96, "width": 994, "height": 500},
        "colors": {"red": "#C4131A", "yellow": "#F4DE19", "black": "#0B0B0D", "white": "#FFFFFF",
                   "fire": "#FF7A1A", "charcoal": "#1B1B20"},
        "fonts": {"display": "bangers", "heavy": "anton", "body": "poppins-800",
                  "text": "poppins-700", "regular": "poppins-400"},
        "content": {"headline": a.headline, "body": [], "highlight": [], "eyebrow": "",
                    "variant": a.variant, "rank": a.rank or None, "price": a.price, "specs": [],
                    "data": [], "rows": [], "rank_label": "PLATZ", "scene": spec},
    }
    scene = SkinScene(skin=a.skin, params=params, fps=fps, frames=frames, width=W, height=H,
                      images=tuple(images))
    doc = compose_skin_document(scene, tuple(fonts))
    for f in fonts:
        shutil.copyfile(f.path, work / f"fonts/{f.key}.ttf")
    (work / "index.html").write_text(doc, encoding="utf-8")
    mov = work / "out.mov"
    env = {**__import__("os").environ, **run_env(INSTALL, runtime.browser)}
    cmd = ["node", str(runtime.cli), "render", str(work), "--format", "mov", "--fps", "30000/1001",
           "--output", str(mov), "--workers", "2", "--quiet", "--strict"]
    r = subprocess.run(cmd, cwd=work, env=env, capture_output=True, text=True, check=False)
    if r.returncode != 0 or not mov.exists():
        raise SystemExit(f"render failed: {(r.stderr or r.stdout)[-2500:]}")
    times = [float(t) for t in a.times.split(",")]
    pngs = []
    for i, t in enumerate(times):
        raw, png = work / f"raw{i}.png", work / f"f{i}.png"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(t), "-i", str(mov),
                        "-frames:v", "1", "-vf", "format=rgba", str(raw)], check=True)
        back = (["-i", a.back, "-filter_complex", f"[0]scale={W}:{H}[b];[b][1]overlay=format=auto,{thumb}"]
                if a.back else
                ["-f", "lavfi", "-i", f"color=c=0x707070:s={W}x{H}", "-filter_complex",
                 f"[0][1]overlay=format=auto,{thumb}"])
        if a.back:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", a.back, "-i", str(raw),
                            "-filter_complex", f"[0]scale={W}:{H}[b];[b][1]overlay=format=auto,{thumb}",
                            "-frames:v", "1", str(png)], check=True)
        else:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                            f"color=c=0x707070:s={W}x{H}", "-i", str(raw), "-filter_complex",
                            f"[0][1]overlay=format=auto,{thumb}", "-frames:v", "1", str(png)], check=True)
        pngs.append(png)
        del back
    inputs = [x for p in pngs for x in ("-i", str(p))]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex",
                    f"hstack=inputs={len(pngs)}", "-frames:v", "1", str(out)], check=True)
    print(out, float(Fraction(frames, 1)))


if __name__ == "__main__":
    main()
