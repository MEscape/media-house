"""Skin composer: one skin id + JSON params -> a HyperFrames document (deterministic).

The document is a full-canvas transparent stage.  ``skins/kit.js`` (shared helpers) and
``skins/<skin>.js`` (the scene code) are inlined, the params are embedded as JSON, GSAP and the
fonts are local files.  Same inputs, byte-identical HTML.  Every skin registers one paused GSAP
timeline; the tail ``progress(1).progress(0)`` records every tween start in order, so parallel
workers that seek to arbitrary frames draw exactly what a sequential render draws.
"""

import json
from fractions import Fraction
from pathlib import Path

from media_house.core.domain import Rational
from media_house.modules.motion_graphics_engine.application.ports import (
    ComposedScene,
    FontAsset,
    SkinScene,
)
from media_house.modules.motion_graphics_engine.infrastructure.composition import (
    COMPOSITION_ID,
    GSAP_FILE,
    image_file,
    scene_digest,
)

SKIN_DIR = Path(__file__).resolve().parent / "skins"


def _duration_text(frames: int, fps: Rational) -> str:
    exact = Fraction(frames) * Fraction(fps.denominator, fps.numerator)
    micro = exact.numerator * 1_000_000 // exact.denominator
    return f"{micro // 1_000_000}.{micro % 1_000_000:06d}".rstrip("0").rstrip(".")


#: Shared code inlined into every skin document (not skins themselves).
_SHARED = frozenset({"kit", "scene_kit", "fx_kit", "short_kit"})


#: Skins outside the scene-part family that draw with the Shorts' comic motion.
_SHORT_USERS = frozenset({"product_sticker"})


def known_skins() -> tuple[str, ...]:
    return tuple(sorted(p.stem for p in SKIN_DIR.glob("*.js") if p.stem not in _SHARED))


def compose_skin_document(scene: SkinScene, fonts: tuple[FontAsset, ...]) -> str:
    kit = (SKIN_DIR / "kit.js").read_text(encoding="utf-8")
    if scene.skin.startswith("sc_"):  # scene parts share the clean design system
        kit += "\n" + (SKIN_DIR / "scene_kit.js").read_text(encoding="utf-8")
    if scene.skin.startswith("sc_") or scene.skin in _SHORT_USERS:
        kit += "\n" + (SKIN_DIR / "short_kit.js").read_text(encoding="utf-8")  # the Shorts' motion
    if scene.skin.startswith("sc_fx_"):  # VFX overlay parts share the particle/light kit
        kit += "\n" + (SKIN_DIR / "fx_kit.js").read_text(encoding="utf-8")
    code = (SKIN_DIR / f"{scene.skin}.js").read_text(encoding="utf-8")
    params = dict(scene.params)
    params["images"] = [image_file(i.asset_id) for i in scene.images]
    params["fontFamily"] = {f.key: f"mh-{f.key}" for f in fonts}
    faces = "\n".join(
        f"@font-face {{ font-family: 'mh-{f.key}';"
        f" src: url('fonts/{f.key}.ttf') format('truetype');"
        f" font-weight: {f.weight}; font-style: normal; font-display: block; }}"
        for f in sorted(fonts, key=lambda f: f.key)
    )
    duration = _duration_text(scene.frames, scene.fps)
    blob = json.dumps(params, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    blob = blob.replace("</", "<\\/")
    w, h = scene.width, scene.height
    return f"""<!doctype html>
<html lang="de">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width={w}, height={h}">
<script src="{GSAP_FILE}"></script>
<style>
{faces}
html, body {{ margin: 0; padding: 0; background: transparent; }}
#root {{ position: relative; width: {w}px; height: {h}px; overflow: hidden;
  background: transparent; }}
#stage {{ position: absolute; left: 0; top: 0; width: {w}px; height: {h}px; }}
.abs {{ position: absolute; left: 0; top: 0; }}
svg {{ overflow: visible; }}
</style>
</head>
<body>
<div id="root" data-composition-id="{COMPOSITION_ID}" data-start="0" data-duration="{duration}"
  data-width="{w}" data-height="{h}">
  <div id="stage" class="clip" data-start="0" data-duration="{duration}" data-track-index="0"></div>
</div>
<script>
const P = {blob};
{kit}
window.SKINS = {{}};
{code}
const tl = gsap.timeline({{ paused: true }});
SKINS["{scene.skin}"](P, K, tl);
tl.set({{}}, {{}}, P.duration);
tl.progress(1).progress(0);
window.__timelines = window.__timelines || {{}};
window.__timelines["{COMPOSITION_ID}"] = tl;
</script>
</body>
</html>
"""


def compose_skin(scene: SkinScene, fonts: tuple[FontAsset, ...]) -> ComposedScene:
    document = compose_skin_document(scene, fonts)
    files: list[tuple[str, Path]] = [(f"fonts/{f.key}.ttf", f.path) for f in fonts]
    checks: list[tuple[str, str]] = [(f"fonts/{f.key}.ttf", f.sha256) for f in fonts]
    for image in scene.images:
        files.append((image_file(image.asset_id), image.path))
        checks.append((image_file(image.asset_id), image.checksum))
    checks.append((GSAP_FILE, "gsap"))
    return ComposedScene(
        document=document,
        files=tuple(files),
        digest=scene_digest(document, checks),
        width=scene.width,
        height=scene.height,
        frames=scene.frames,
        still=False,
    )
