"""Fetch a third-party video by URL and cut the wanted part (yt-dlp + FFmpeg).

Certificates are always verified: the operating system's trust store is used when ``truststore`` is
installed (some networks re-sign TLS with a CA only the OS knows); checking is never turned off.
Only the wanted section is downloaded when a range is given. The creator comes from the video's own
metadata (the channel that uploaded it) and travels with the clip as its on-screen credit.
"""

import shutil
import tempfile
from pathlib import Path
from typing import Any

from media_house.modules.media_library.application.ports import FetchedClip
from media_house.shared.errors import Err, Ok, Result, ValidationError


def _creator(info: dict[str, Any]) -> str:
    for key in ("channel", "uploader", "creator", "artist"):
        value = info.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


class YtDlpClipFetcher:
    """``ClipFetcher`` on yt-dlp (optional dependency: ``pip install yt-dlp truststore``)."""

    def __init__(self, workdir: Path | None = None, max_height: int = 1080) -> None:
        self._workdir = workdir
        self._max_height = max_height

    def fetch(
        self, url: str, start: float | None, end: float | None
    ) -> Result[FetchedClip, ValidationError]:
        try:
            import yt_dlp  # type: ignore[import-untyped]
            from yt_dlp.utils import download_range_func  # type: ignore[import-untyped]
        except ImportError:
            return Err(
                ValidationError(
                    "yt-dlp is not installed",
                    user_message="Für Clip-Abruf fehlt yt-dlp (pip install yt-dlp truststore).",
                )
            )
        try:
            import truststore

            truststore.inject_into_ssl()  # verify with the OS certificate store
        except ImportError:
            pass
        target = Path(tempfile.mkdtemp(prefix="clip-", dir=self._workdir))
        options: dict[str, Any] = {
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "format": f"bv*[height<={self._max_height}]+ba/b[height<={self._max_height}]/b",
            "merge_output_format": "mp4",
            "outtmpl": str(target / "clip.%(ext)s"),
        }
        if start is not None or end is not None:
            options["download_ranges"] = download_range_func(None, [(start or 0.0, end or 1e9)])
            options["force_keyframes_at_cuts"] = True
        try:
            with yt_dlp.YoutubeDL(options) as ydl:
                info = ydl.extract_info(url, download=True)
        except Exception as exc:  # noqa: BLE001 - yt-dlp raises its own error family
            shutil.rmtree(target, ignore_errors=True)
            return Err(
                ValidationError(
                    f"clip fetch failed: {exc}",
                    user_message="Der Clip konnte nicht geladen werden.",
                )
            )
        files = sorted(target.glob("clip.*"))
        if not files or not isinstance(info, dict):
            shutil.rmtree(target, ignore_errors=True)
            return Err(ValidationError("no file was written", user_message="Kein Clip geladen."))
        duration = float(info.get("duration") or 0.0)
        if start is not None or end is not None:
            duration = max(0.0, (end if end is not None else duration) - (start or 0.0))
        return Ok(
            FetchedClip(
                path=files[0],
                title=str(info.get("title") or ""),
                creator=_creator(info),
                source_url=url,
                duration_seconds=duration,
            )
        )
