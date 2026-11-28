import os
from pathlib import Path
from media_house.bootstrap.application import Application, StartupOptions
from media_house.shared.configuration import load_dotenv_file
from media_house.modules.media_library.application.contracts import MediaLibrary, MediaQuery
from media_house.modules.thumbnail_design.application.contracts import ThumbnailStudioService
from media_house.shared.concurrency import JobContext
app = Application.start(StartupOptions(env={**load_dotenv_file(Path(".env")), **os.environ}, home=Path("scratch/studio/home"), shared_installs=True))
lib = app.container.resolve(MediaLibrary); st = app.container.resolve(ThumbnailStudioService)
items = [a for a in lib.search(MediaQuery(page_size=200)).items if a.metadata.get("processing_type") == "thumbnail_studio" and a.metadata.get("label") == "Reaction + hero"]
a = sorted(items, key=lambda x: x.created_at)[-2]
d = st.reopen(a.id)
from media_house.modules.thumbnail_design.domain.composer import compose
from media_house.modules.thumbnail_design.application.ports import StudioScene
from media_house.modules.thumbnail_design.application.inputs import channel_look, channel_style
files = st._files_for(d, JobContext.detached()).value
look = channel_look(channel_style(st._styles, st._clock, a.id).value, st._fonts)
rep = st._renderer.render(StudioScene(composition=compose(d), font=look.font, colours=look.colours, files=files), Path("scratch/studio/_dbg.png"), JobContext.detached().cancellation)
print(d.caption, rep.boxes)
app.shutdown()
