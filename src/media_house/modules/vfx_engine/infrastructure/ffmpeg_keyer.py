"""Key a green/blue-screen element into an alpha overlay with FFmpeg (``domain/keying``)."""

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from media_house.core.application.ports import ProcessRunner, ProcessSpec
from media_house.modules.vfx_engine.domain.keying import (
    KeySettings,
    KeyVerdict,
    key_filter,
    key_settings,
    verdict,
)

#: Frames sampled for the key colour and for the matte check.
_SAMPLES = 5
_W = 320


@dataclass(frozen=True, slots=True)
class KeyResult:
    output: Path
    settings: KeySettings | None
    verdict: KeyVerdict | None
    reason: str = ""


class FfmpegKeyer:
    def __init__(
        self, runner: ProcessRunner, *, ffmpeg: str = "ffmpeg", ffprobe: str = "ffprobe"
    ) -> None:
        self._runner = runner
        self._ffmpeg = ffmpeg
        self._ffprobe = ffprobe

    def _probe(self, path: Path) -> tuple[int, int, float]:
        out = self._runner.run(
            ProcessSpec(
                self._ffprobe,
                ["-v", "error", "-select_streams", "v:0", "-show_entries",
                 "stream=width,height:format=duration", "-of", "json", str(path)],
                timeout_seconds=60.0, check=True,
            )
        )  # fmt: skip
        data = json.loads(out.stdout)
        st = data["streams"][0]
        return int(st["width"]), int(st["height"]), float(data["format"]["duration"])

    def _frames(self, path: Path, duration: float, pix: str, ch: int) -> list[np.ndarray]:
        out: list[np.ndarray] = []
        raw_file = path.with_name(f".{path.stem}.sample.raw")
        try:
            for i in range(_SAMPLES):
                t = duration * (i + 0.5) / _SAMPLES
                self._runner.run(
                    ProcessSpec(
                        self._ffmpeg,
                        ["-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(path), "-frames:v", "1",
                         "-vf", f"scale={_W}:-2,format={pix}", "-f", "rawvideo", str(raw_file)],
                        timeout_seconds=120.0, check=True,
                    )
                )  # fmt: skip
                raw = np.fromfile(raw_file, dtype=np.uint8)
                h = raw.size // (_W * ch)
                out.append(raw[: h * _W * ch].reshape(h, _W, ch))
        finally:
            raw_file.unlink(missing_ok=True)
        return out

    def key(self, source: Path, output: Path, settings: KeySettings | None = None) -> KeyResult:
        _, _, duration = self._probe(source)
        if settings is None:
            border: list[tuple[int, int, int]] = []
            for f in self._frames(source, duration, "rgb24", 3):
                edge = np.concatenate([f[0], f[-1], f[:, 0], f[:, -1]])
                border += [tuple(int(c) for c in p) for p in edge[:: max(1, len(edge) // 400)]]  # type: ignore[misc]
            settings = key_settings(border)
            if settings is None:
                return KeyResult(output, None, None, "the border is not a green or blue screen")
        output.parent.mkdir(parents=True, exist_ok=True)
        self._runner.run(
            ProcessSpec(
                self._ffmpeg,
                ["-v", "error", "-y", "-i", str(source), "-vf", key_filter(settings), "-an",
                 "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le",
                 "-vendor", "apl0", str(output)],
                timeout_seconds=3600.0, check=True,
            )
        )  # fmt: skip
        alphas = [
            f[..., 3].astype(np.float32) / 255.0 for f in self._frames(output, duration, "rgba", 4)
        ]
        transparent = float(np.mean([np.mean(a < 0.02) for a in alphas]))
        partial = float(np.mean([np.mean((a >= 0.02) & (a <= 0.98)) for a in alphas]))
        return KeyResult(output, settings, verdict(transparent, partial))
