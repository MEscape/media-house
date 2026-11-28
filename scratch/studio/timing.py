import os, sys, time
from pathlib import Path
from media_house.bootstrap.application import Application, StartupOptions
from media_house.shared.configuration import load_dotenv_file
from media_house.modules.thumbnail_design.application.contracts import ThumbnailStudioService, VideoIdea, ThumbnailAdvisorSlot
from media_house.modules.media_library.application.contracts import MediaLibrary, MediaQuery
from media_house.shared.concurrency import JobContext
app = Application.start(StartupOptions(env={**load_dotenv_file(Path(".env")), **os.environ}, home=Path("scratch/studio/home"), shared_installs=True))
try:
    studio = app.container.resolve(ThumbnailStudioService)
    slot = app.container.resolve(ThumbnailAdvisorSlot)
    t=time.time(); a = slot.creative.concepts({"title": "Golden Empire bei Lidl", "format": "product"}); print("ai", round(time.time()-t,1), a)
    import media_house.modules.thumbnail_design.application.studio as S
    orig = S.ThumbnailStudioService._files_for
    def timed(self, d, ctx):
        t=time.time(); r=orig(self,d,ctx); print("files", round(time.time()-t,1)); return r
    S.ThumbnailStudioService._files_for = timed
    orig2 = S.ThumbnailStudioService._draw
    def timed2(self,*a,**k):
        t=time.time(); r=orig2(self,*a,**k); print("draw", round(time.time()-t,1)); return r
    S.ThumbnailStudioService._draw = timed2
    lib = app.container.resolve(MediaLibrary)
    box = [x for x in lib.search(MediaQuery(page_size=200)).items if x.display_name.startswith("box_cut")][0].id
    t=time.time(); studio.propose(VideoIdea(title="Golden Empire bei Lidl", products=(box,), price="9,99 €"), JobContext.detached()); print("total", round(time.time()-t,1))
finally:
    app.shutdown()
