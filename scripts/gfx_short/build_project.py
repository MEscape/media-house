"""Write the HyperFrames project of a graphics-first Short and render it to a transparent MOV."""

import json
import shutil
import subprocess
from pathlib import Path

from media_house.modules.motion_graphics_engine.infrastructure.hyperframes import locate, run_env

HERE = Path(__file__).parent
FONTS = HERE.parents[1] / "src/media_house/modules/visual_style_engine/infrastructure/fonts"
INSTALL = Path.home() / "AppData/Local/media-house/Cache/motion_graphics/hyperframes"
FPS_NUM, FPS_DEN = 30000, 1001
W, H = 1080, 1920


def write_project(project: Path, plan: dict, files: dict[str, Path]) -> None:
    """``files``: project-relative name -> source file. ``plan`` is inlined as ``PLAN``."""
    if project.exists():
        shutil.rmtree(project)
    (project / "fonts").mkdir(parents=True)
    runtime = locate(INSTALL)
    if isinstance(runtime, str):
        raise SystemExit(runtime)
    shutil.copyfile(runtime.gsap, project / "gsap.min.js")
    shutil.copyfile(FONTS / "anton/Anton-Regular.ttf", project / "fonts/anton.ttf")
    shutil.copyfile(FONTS / "poppins/Poppins-ExtraBold.ttf", project / "fonts/poppins-xb.ttf")
    for name, src in files.items():
        dest = project / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
    frames = round(plan["duration"] * FPS_NUM / FPS_DEN)
    duration = f"{frames * FPS_DEN / FPS_NUM:.6f}".rstrip("0").rstrip(".")
    kit = (HERE / "kit.js").read_text(encoding="utf-8")
    # every picture is declared in the markup: it is then part of the page load (a worker must not capture
    # before the pictures are there) and sits in the decoded cache when the scenes use it
    preload = "".join(f'<img src="{name}" decoding="sync" alt="">' for name in sorted(files)
                      if name.lower().endswith((".png", ".jpg", ".jpeg", ".webp")))
    html = f"""<!doctype html>
<html lang="de"><head><meta charset="UTF-8">
<meta name="viewport" content="width={W}, height={H}">
<script src="gsap.min.js"></script>
<style>
@font-face {{ font-family: 'Anton'; src: url('fonts/anton.ttf') format('truetype'); font-display: block; }}
@font-face {{ font-family: 'Poppins ExtraBold'; src: url('fonts/poppins-xb.ttf') format('truetype'); font-weight: 800; font-display: block; }}
html, body {{ margin: 0; padding: 0; background: transparent; }}
#root {{ position: relative; width: {W}px; height: {H}px; overflow: hidden; background: transparent; }}
#stage {{ position: absolute; left: 0; top: 0; width: {W}px; height: {H}px; }}
</style></head><body>
<div id="root" data-composition-id="gs" data-start="0" data-duration="{duration}" data-width="{W}" data-height="{H}">
<div id="stage" class="clip" data-start="0" data-duration="{duration}" data-track-index="0"></div>
<div id="preload" style="position:absolute;left:-4000px;top:0;width:1px;height:1px;overflow:hidden">{preload}</div>
</div>
<script>
const PLAN = {json.dumps(plan, ensure_ascii=False)};
{kit}
</script></body></html>
"""
    (project / "index.html").write_text(html, encoding="utf-8")


def render_mov(project: Path, out: Path, workers: int = 4, fmt: str = "mov") -> None:
    runtime = locate(INSTALL)
    if isinstance(runtime, str):
        raise SystemExit(runtime)
    env = {**__import__("os").environ, **run_env(INSTALL, runtime.browser)}
    cmd = ["node", str(runtime.cli), "render", str(project), "--format", fmt, "--fps",
           f"{FPS_NUM}/{FPS_DEN}", "--output", str(out), "--workers", str(workers), "--quiet", "--strict"]
    r = subprocess.run(cmd, cwd=project, env=env, capture_output=True, text=True, check=False)
    if r.returncode != 0 or not out.exists():
        raise SystemExit(f"hyperframes failed ({r.returncode}): {(r.stderr or r.stdout)[-2500:]}")


def _alpha_rows(mov: Path, crop: str) -> list[tuple[float, float]]:
    import re
    r = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(mov), "-vf",
         f"{crop}alphaextract,fps=4,signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-", "-f", "null", "-"],
        capture_output=True, text=True, check=False)
    return [(float(t), float(y)) for t, y in re.findall(
        r"pts_time:([\d.]+)\s+lavfi.signalstats.YAVG=([\d.]+)", r.stdout + r.stderr)]


def blank_moments(mov: Path, plan: dict) -> list[float]:
    """Seconds where a spoken word's caption should be on screen but its band is fully transparent (a render
    worker that captured nothing), or where a full scene should be up but the frame is almost empty."""
    band = {t: y for t, y in _alpha_rows(mov, "crop=1080:260:0:1430,")}
    full = {t: y for t, y in _alpha_rows(mov, "")}
    bad = [t for t, y in band.items() if y < 6 and any(w["s"] + 0.12 < t < w["e"] - 0.05 for w in plan["words"])]
    scenes = [b for b in plan["beats"] if b["type"] in ("article", "calendar", "brochure", "cta", "facts", "hero", "doc")]
    bad += [t for t, y in full.items() if y < 1500 and any(b["t0"] + 0.9 < t < b["t1"] - 0.6 for b in scenes)]
    return sorted(set(bad))
