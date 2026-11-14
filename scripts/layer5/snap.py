"""Fast still previewer: compose a scene part with the production composer, screenshot it at given
times with the bundled headless Chrome over a background frame, and tile the frames.

    python snap.py SKIN PARAMS.json OUTDIR --times 0.5,1,2 [--bg bg.png] [--image a.png] [--full 1.5,3] [--tag name]
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(r"C:\Users\L14\Documents\Programming\media-house")
sys.path.insert(0, str(REPO / "scripts/layer5"))
from media_house.modules.motion_graphics_engine.application.ports import FontAsset, ImageAsset, SkinScene  # noqa: E402
from media_house.modules.motion_graphics_engine.infrastructure.skin_composer import compose_skin  # noqa: E402
from media_house.core.domain import Rational  # noqa: E402
import skin_preview as sp  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("skin"); ap.add_argument("params"); ap.add_argument("outdir")
    ap.add_argument("--bg", default=r"C:\Users\L14\mh-opp-out\prev\bg.png")
    ap.add_argument("--image", action="append", default=[])
    ap.add_argument("--times", default="0.3,0.6,0.9,1.2,1.6,2.2,2.8,3.4")
    ap.add_argument("--full", default="")
    ap.add_argument("--tag", default="")
    ap.add_argument("--crop", default="", help="x:y:w:h crop for the sheet tiles")
    a = ap.parse_args()
    out = Path(a.outdir); out.mkdir(parents=True, exist_ok=True)
    tag = a.tag or a.skin
    params = {**sp.BASE, **json.loads(Path(a.params).read_text(encoding="utf-8"))}
    fonts = tuple(FontAsset(key=k, family=f, weight=w, path=sp.FONTS / rel, sha256=sp.sha(sp.FONTS / rel)) for k, (f, w, rel) in sp.FACES.items())
    images = tuple(ImageAsset(asset_id=f"sample{i}", path=Path(p), checksum=sp.sha(Path(p))) for i, p in enumerate(a.image))
    scene = SkinScene(skin=a.skin, params=params, fps=Rational(30, 1), frames=round(params["duration"] * 30), width=1920, height=1080, images=images)
    composed = compose_skin(scene, fonts)
    project = out / f"_snap-{tag}"
    if project.exists():
        shutil.rmtree(project)
    project.mkdir(parents=True)
    doc = composed.document
    # background frame + seek to #t after fonts are ready (the skin itself ran at parse time like production)
    shutil.copyfile(a.bg, project / "bg.png")
    doc = doc.replace("html, body { margin: 0; padding: 0; background: transparent; }",
                      "html, body { margin: 0; padding: 0; background: #000 url(bg.png) 0 0 / 1920px 1080px no-repeat; }")
    i0 = doc.index("<script>\nconst P = ")
    i1 = doc.index("</script>", i0)
    body = doc[i0 + len("<script>"):i1]
    body = ("(async () => { const ff = ['body','text','regular'].map(r => \"700 20px 'mh-poppins_700'\");"
            "await Promise.all(['mh-poppins_700','mh-poppins_800','mh-poppins_400'].map(f => document.fonts.load(\"20px '\" + f + \"'\")));"
            "await document.fonts.ready;\n" + body +
            "\nconst __t=parseFloat(location.hash.slice(1)||'0'); tl.seek(__t, false); })();")
    doc = doc[:i0 + len("<script>")] + body + doc[i1:]
    (project / "index.html").write_text(doc, encoding="utf-8")
    shutil.copyfile(sp.INSTALL / "node_modules/gsap/dist/gsap.min.js", project / "gsap.min.js")
    for name, src in composed.files:
        (project / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, project / name)
    chrome = sp.chrome()
    url = (project / "index.html").resolve().as_uri()
    times = [float(x) for x in a.times.split(",") if x.strip()]
    fulls = [float(x) for x in a.full.split(",") if x.strip()]
    allt = sorted(set(times + fulls))

    def shot(t: float) -> Path:
        png = project / f"f{t:05.2f}.png"
        for _ in range(3):
            try:
                subprocess.run([str(chrome), "--headless", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files",
                                "--force-device-scale-factor=1", "--window-size=1920,1080", "--virtual-time-budget=3000",
                                f"--screenshot={png}", f"{url}#{t}"], capture_output=True, check=False, timeout=90)
                if png.exists():
                    return png
            except subprocess.TimeoutExpired:
                pass
        return png

    with ThreadPoolExecutor(3) as ex:
        pngs = dict(zip(allt, ex.map(shot, allt)))
    for t in fulls:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(pngs[t]), "-q:v", "3", str(out / f"{tag}_at{t:05.2f}.jpg")], check=True)
    if times:
        cols = min(4, len(times))
        crop = f"crop={a.crop.replace(':', ':')}," if a.crop else ""
        inputs, filt = [], []
        for i, t in enumerate(times):
            inputs += ["-i", str(pngs[t])]
            filt.append(f"[{i}]{crop}scale=640:-2,drawtext=fontfile='C\\:/Windows/Fonts/arial.ttf':text='{t:.2f}s':x=8:y=8:fontsize=22:fontcolor=white:box=1:boxcolor=black@0.6[v{i}]")
        rows = (len(times) + cols - 1) // cols
        layout = "|".join(f"{(i % cols)}*640_{(i // cols)}*h0" for i in range(len(times)))
        # xstack needs widths/heights; use explicit expressions
        layout = "|".join(("+".join(["w0"] * (i % cols)) or "0") + "_" + ("+".join(["h0"] * (i // cols)) or "0") for i in range(len(times)))
        fill = ":fill=black" if rows * cols != len(times) else ""
        filt.append("".join(f"[v{i}]" for i in range(len(times))) + f"xstack=inputs={len(times)}:layout={layout}{fill}[o]" if len(times) > 1 else "[v0]null[o]")
        subprocess.run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(filt), "-map", "[o]", "-q:v", "3", str(out / f"{tag}_sheet.jpg")], check=True)
    print("ok", out)


if __name__ == "__main__":
    main()
