"""Render one craft skin with sample params through the production composer, composite it over a
footage frame and write a filmstrip, so the skin is judged by eye (not by its code).

    python scripts/layer5/skin_preview.py SKIN PARAMS.json OUTDIR [--bg frame.png] [--image cut.png]
        [--fps 30] [--strips 0:1.5,2:1.2] [--software-gl]

PARAMS.json holds the skin's params (see ``domain/skins.py: plan_skin``); missing base keys are
filled with defaults for a 1920x1080 canvas.  Needs the HyperFrames install of the app
(``scripts/setup_hyperframes.py``); no GPU needed with --software-gl (the default).
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from media_house.core.domain import Rational
from media_house.modules.motion_graphics_engine.application.ports import FontAsset, ImageAsset, SkinScene
from media_house.modules.motion_graphics_engine.infrastructure.skin_composer import compose_skin
from media_house.modules.motion_graphics_engine.domain import skins as skin_domain

FONTS = Path(__file__).resolve().parents[2] / "src/media_house/modules/visual_style_engine/infrastructure/fonts"
INSTALL = Path(os.environ["LOCALAPPDATA"]) / "media-house/Cache/motion_graphics/hyperframes"
FACES = {
    "bangers_400": ("Bangers", 400, "bangers/Bangers-Regular.ttf"),
    "anton_400": ("Anton", 400, "anton/Anton-Regular.ttf"),
    "poppins_800": ("Poppins", 800, "poppins/Poppins-ExtraBold.ttf"),
    "poppins_700": ("Poppins", 700, "poppins/Poppins-Bold.ttf"),
    "poppins_400": ("Poppins", 400, "poppins/Poppins-Regular.ttf"),
}
BASE = {
    "w": 1920, "h": 1080, "zone": {"left": 0, "top": 0, "width": 1920, "height": 1080},
    "duration": 3.2, "impact": 0.28, "seed": 7,
    "colors": {"red": "#C4131A", "yellow": "#F4DE19", "black": "#0B0B0D", "white": "#FFFFFF",
               "fire": "#FF7A1A", "charcoal": "#1B1B20"},
    "fonts": {"display": "bangers_400", "heavy": "anton_400", "body": "poppins_800", "text": "poppins_700", "regular": "poppins_400"},
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def chrome() -> Path:
    return next((INSTALL / "home/.cache/hyperframes/chrome").rglob("chrome-headless-shell.exe"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("skin"); ap.add_argument("params"); ap.add_argument("outdir")
    ap.add_argument("--bg"); ap.add_argument("--image", action="append", default=[]); ap.add_argument("--at", default="", help="seconds: full-size frames as JPG, e.g. 0.5,1.5,3"); ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--strips", default="0:1.5")
    ap.add_argument("--hardware-gl", action="store_true")
    a = ap.parse_args()
    out = Path(a.outdir); out.mkdir(parents=True, exist_ok=True)
    params = {**BASE, **json.loads(Path(a.params).read_text(encoding="utf-8"))}
    fps = Rational(a.fps, 1)
    frames = round(params["duration"] * a.fps)
    fonts = tuple(FontAsset(key=k, family=f, weight=w, path=FONTS / rel, sha256=sha(FONTS / rel)) for k, (f, w, rel) in FACES.items())
    images = tuple(ImageAsset(asset_id=f"sample{i}", path=Path(p), checksum=sha(Path(p))) for i, p in enumerate(a.image))
    scene = SkinScene(skin=a.skin, params=params, fps=fps, frames=frames, width=params["w"], height=params["h"], images=images)
    composed = compose_skin(scene, fonts)
    project = out / f"{a.skin}-project"
    if project.exists():
        shutil.rmtree(project)
    project.mkdir(parents=True)
    (project / "index.html").write_text(composed.document, encoding="utf-8")
    shutil.copyfile(INSTALL / "node_modules/gsap/dist/gsap.min.js", project / "gsap.min.js")
    for name, src in composed.files:
        (project / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, project / name)
    mov = out / f"{a.skin}.mov"
    home = str(INSTALL / "home")
    env = {**os.environ, "HOME": home, "USERPROFILE": home, "HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1",
           "HYPERFRAMES_NO_UPDATE_CHECK": "1", "HYPERFRAMES_NO_AUTO_INSTALL": "1", "HYPERFRAMES_SKIP_SKILLS": "1",
           "HYPERFRAMES_FONT_CACHE_DIR": home + "/fonts", "HYPERFRAMES_BROWSER_PATH": str(chrome())}
    cmd = ["node", str(INSTALL / "node_modules/hyperframes/bin/hyperframes.mjs"), "render", str(project), "--format", "mov",
           "--fps", str(a.fps), "--output", str(mov), "--workers", "4", "--quiet", "--strict"]
    if not a.hardware_gl:
        cmd.append("--no-browser-gpu")
    r = subprocess.run(cmd, env=env, capture_output=True, text=True, cwd=project)
    if r.returncode != 0 or not mov.exists():
        sys.exit("render failed:\n" + (r.stderr or r.stdout)[-2000:])
    print("rendered", mov, "frames", frames)
    if a.bg:
        comp = out / f"{a.skin}_comp.mp4"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-framerate", str(a.fps), "-i", a.bg, "-i", str(mov),
                        "-filter_complex", "[0][1]overlay=shortest=1", "-t", str(params["duration"]),
                        "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", str(comp)], check=True)
        see = Path(__file__).with_name("see.py")
        for i, spec in enumerate(a.strips.split(",")):
            start, secs = spec.split(":")
            subprocess.run([sys.executable, str(see), "strip", str(comp), str(out / f"{a.skin}_strip{i}.jpg"),
                            "--start", start, "--seconds", secs, "--every-frames", "3", "--cols", "5"], check=True)
        print("strips written next to", comp)
        for t in [x for x in a.at.split(",") if x.strip()]:
            jpg = out / f"{a.skin}_at{float(t):05.2f}.jpg"
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", t, "-i", str(comp), "-frames:v", "1", "-q:v", "3", str(jpg)], check=True)
        if a.at:
            print("frames written:", a.at)


if __name__ == "__main__":
    main()
