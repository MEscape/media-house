"""End-to-end Thumbnail Studio run in a throw-away home (never the owner's library)."""
import os, shutil, sys, time
from dataclasses import replace
from pathlib import Path
from media_house.bootstrap.application import Application, StartupOptions
from media_house.shared.configuration import load_dotenv_file
from media_house.modules.media_library.application.contracts import MediaLibrary
from media_house.modules.thumbnail_design.application.contracts import (
    POSES, ReactionLibrary, ReactionStatus, ReactionKind, ThumbnailStudioService, VideoIdea, Refinement,
)
from media_house.shared.concurrency import JobContext
from media_house.shared.errors import Err

sys.stdout.reconfigure(encoding="utf-8")
HOME = Path("scratch/studio/home")
OUT = Path("scratch/studio/demo_out"); OUT.mkdir(exist_ok=True)
app = Application.start(StartupOptions(env={**load_dotenv_file(Path(".env")), **os.environ}, home=HOME, shared_installs=True))
ctx = JobContext.detached()
try:
    lib = app.container.resolve(MediaLibrary)
    reactions = app.container.resolve(ReactionLibrary)
    studio = app.container.resolve(ThumbnailStudioService)
    if not reactions.entries():
        poses = [l.strip() for l in open("scratch/studio/poses.txt")]
        imported = reactions.import_photos([Path(p) for p in poses], ctx)
        assert not isinstance(imported, Err), imported
        for e, pose in zip(imported.value, POSES):
            info = replace(e.info, name=pose.label, expression=pose.expression, gaze=pose.gaze, gesture=pose.gesture,
                           kind=ReactionKind.GENERATED, status=ReactionStatus.APPROVED, pose_id=pose.pose_id)
            reactions.update(info)
    def pic(path):
        r = lib.import_file(Path(path)); assert not isinstance(r, Err), r; return r.value.asset.id
    box, big, viking, logo = (pic(p) for p in ("scratch/studio/box_cut.png", "scratch/studio/prod_bigsurprise.png",
                                               "scratch/studio/prod_viking.png", "scratch/studio/logo_lidl.png"))
    ideas = {
        "ranking": VideoIdea(title="Top 10 BESTE Lidl Feuerwerk Batterien 2026/27", products=(big, viking, box), logo_id=logo),
        "product": VideoIdea(title="Golden Empire: das neue FEUERWERK bei Lidl", products=(box,), logo_id=logo, price="29,99 €"),
        "mystery": VideoIdea(title="Was ist das GEHEIME Lidl Produkt?", products=(viking,), logo_id=logo),
    }
    which = sys.argv[1:] or list(ideas)
    for name in which:
        t = time.time()
        p = studio.propose(ideas[name], ctx)
        if isinstance(p, Err):
            print(name, "ERR", p.error); continue
        print(f"== {name}: {p.value.guess.format.value} ({p.value.words_from}) {time.time()-t:.0f}s")
        for c in p.value.concepts:
            r = c.rendered
            shutil.copy(r.path, OUT / f"{name}_{c.concept.concept_id}.png")
            print(f"  {c.concept.concept_id} {c.concept.name}: {r.score.total if r.score else '-'}  weak={list(r.score.weak) if r.score else []}")
finally:
    app.shutdown()
