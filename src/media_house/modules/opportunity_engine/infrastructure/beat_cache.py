"""The beat planner's answers on disk (one small JSON text per chunk, named by its input hash)."""

import re
from pathlib import Path

_KEY = re.compile(r"^[0-9a-f]{16,64}$")


class FileBeatCache:
    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def get(self, key: str) -> str | None:
        if not _KEY.match(key):
            return None
        path = self._folder / f"{key}.json"
        try:
            return path.read_text(encoding="utf-8") if path.is_file() else None
        except OSError:
            return None

    def put(self, key: str, text: str) -> None:
        if not _KEY.match(key):
            return
        try:
            self._folder.mkdir(parents=True, exist_ok=True)
            tmp = self._folder / f"{key}.tmp"
            tmp.write_text(text, encoding="utf-8")
            tmp.replace(self._folder / f"{key}.json")
        except OSError:
            return  # a cache that cannot be written only costs a model call next time
