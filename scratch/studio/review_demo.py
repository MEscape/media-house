"""Thumbnail review team on real renders in the throw-away demo home (never the owner's library)."""
import os, shutil, sys, time, json
from pathlib import Path
from media_house.bootstrap.application import Application, StartupOptions
from media_house.shared.configuration import load_dotenv_file
from media_house.modules.media_library.application.contracts import MediaLibrary, MediaQuery
from media_house.modules.thumbnail_design.application.contracts import (
    ThumbnailStudioService, ThumbnailReviewService, VideoIdea, ReviewOptions, ReviewContext, ThumbnailFormat,
)
from media_house.shared.concurrency import JobContext
from media_house.shared.errors import Err

sys.stdout.reconfigure(encoding="utf-8")
HOME = Path("scratch/studio/home")
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
vision = "--vision" in sys.argv
which = [a for a in sys.argv[2:] if not a.startswith("--")]
app = Application.start(StartupOptions(env={**load_dotenv_file(Path(".env")), **os.environ}, home=HOME, shared_installs=True))
ctx = JobContext.detached()
try:
    lib = app.container.resolve(MediaLibrary)
    studio = app.container.resolve(ThumbnailStudioService)
    team = app.container.resolve(ThumbnailReviewService)
    def pic(path):
        r = lib.import_file(Path(path)); assert not isinstance(r, Err), r; return r.value.asset.id
    box, big, viking, logo, phone = (pic(p) for p in ("scratch/studio/box_cut.png", "scratch/studio/prod_bigsurprise.png",
                                               "scratch/studio/prod_viking.png", "scratch/studio/logo_lidl.png",
                                               "scratch/studio/prod_phone.png"))
    ideas = {
        "ranking": VideoIdea(title="Top 10 BESTE Lidl Feuerwerk Batterien 2026/27", products=(big, viking, box), logo_id=logo),
        "product": VideoIdea(title="Golden Empire: das neue FEUERWERK bei Lidl", products=(box,), logo_id=logo, price="29,99 €"),
        "mystery": VideoIdea(title="Was ist das GEHEIME Lidl Produkt?", products=(viking,), logo_id=logo),
        "tech": VideoIdea(title="Das 99 Euro Lidl Smartphone im Test: lohnt es sich?", products=(phone,), logo_id=logo,
                          price="99 €", format=ThumbnailFormat.TEST),
        "comparison": VideoIdea(title="Lidl gegen Aldi: welche Batterie ist besser?", products=(big, viking), logo_id=logo,
                                format=ThumbnailFormat.COMPARISON),
    }
    for name in which or list(ideas):
        idea = ideas[name]
        p = studio.propose(idea, ctx)
        if isinstance(p, Err):
            print(name, "ERR", p.error); continue
        concept = p.value.concepts[2 if name == "comparison" else 0]
        context = ReviewContext(title=idea.title, concept=concept.concept.direction)
        t = time.time()
        run = team.refine_automatically(concept.concept.design, ctx, context=context,
                                        options=ReviewOptions(vision=vision, iterations=int(os.environ.get("ITER", "3"))))
        if isinstance(run, Err):
            print(name, "ERR", run.error); continue
        r = run.value
        print(f"\n===== {name} ({time.time()-t:.0f}s) best={r.best} stopped: {r.stopped}")
        for it in r.iterations:
            rv = it.review
            shutil.copy(it.rendered.path, OUT / f"{name}_{it.index}.png")
            open(OUT / f"{name}_{it.index}.json", "w", encoding="utf-8").write(json.dumps(rv.to_json(), ensure_ascii=False, indent=1))
            print(f"-- round {it.index}: {rv.total} {rv.band.value} passed={rv.passed} vision={rv.vision} "
                  f"R{rv.richness:.2f} C{rv.clarity:.2f} H{rv.cohesion:.2f}")
            if it.applied: print("   applied:", it.applied)
            if it.resolved: print("   resolved:", it.resolved)
            if it.introduced: print("   introduced:", it.introduced)
            print("   dims:", " ".join(f"{d.dimension.value}={d.points:.1f}/{d.maximum}" for d in rv.dimensions))
            for m in rv.issues[:14]:
                i = m.issue
                print(f"   [{i.severity.value:8}] {i.reviewer.value[:10]:10} {i.category:20} {i.fix.value if i.fix else '-':16} {i.layer or i.location} | {i.observation[:110]}")
            print("   plan:", [f"{f.fix.value}:{f.layer or f.location}" for f in rv.plan.fixes], rv.plan.conflicts)
            for a in rv.agents:
                if a.source != "measured": print(f"   {a.reviewer.value}/{a.source}: {a.summary[:150]}")
        cmp_rows = r.final.review.comparison
        print("   vs reference:", "; ".join(f"{c.aspect} {c.ratio:.2f} {c.verdict}" for c in cmp_rows))
finally:
    app.shutdown()
