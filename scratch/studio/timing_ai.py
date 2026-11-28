import os, time
from pathlib import Path
from media_house.bootstrap.application import Application, StartupOptions
from media_house.shared.configuration import load_dotenv_file
from media_house.modules.thumbnail_design.application.contracts import ThumbnailAdvisorSlot
from media_house.modules.content_intelligence.application.contracts import TaskTextGenerator, TaskProfile
app = Application.start(StartupOptions(env={**load_dotenv_file(Path(".env")), **os.environ}, home=Path("scratch/studio/home"), shared_installs=True))
try:
    gen = app.container.resolve(TaskTextGenerator)
    for p in (TaskProfile.CREATIVE_LONGFORM,): print(p, gen.identity(p))
    slot = app.container.resolve(ThumbnailAdvisorSlot)
    for title in ("Top 10 BESTE Lidl Batterien 2026/27", "Was ist das GEHEIME Lidl Produkt?"):
        t=time.time(); a = slot.creative._json(TaskProfile.CREATIVE_LONGFORM, "Write German YouTube thumbnail words for three different concepts, max 3 words each, prefer 1-2. Return JSON only: {\"concepts\": [{\"lines\": [\"...\"], \"accent\": \"...\", \"hook\": \"...\"}]}", {"title": title, "format": "ranking", "rules": "max 3 words"}, required=("concepts",)); print("ai", round(time.time()-t,1), [c.get("lines") for c in (a or {}).get("concepts", [])])
finally:
    app.shutdown()
