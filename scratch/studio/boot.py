"""Start the real application (same settings as the GUI: .env + OS environment)."""
import os, sys
from pathlib import Path
from media_house.bootstrap.application import Application, StartupOptions
from media_house.shared.configuration import load_dotenv_file

def start() -> Application:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    return Application.start(StartupOptions(env={**load_dotenv_file(Path(".env")), **os.environ}, shared_installs=True))
