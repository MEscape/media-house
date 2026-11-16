"""The FFmpeg renderer of a cut preview, against a fake process runner (no FFmpeg is run): the
decode, the waveform peaks and the proposed join."""

import os
import time
import wave
from pathlib import Path
from typing import Any

import numpy as np

from media_house.core.application.ports import ProcessResult, ProcessSpec
from media_house.modules.control_center.application.cut_review import PreviewWindow
from media_house.modules.control_center.infrastructure.ffmpeg_audio_clips import (
    KEEP_SECONDS,
    PREVIEW_RATE,
    FfmpegAudioClips,
    peaks,
    prune,
    splice,
)
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import Err, Ok, ToolNotFoundError


class Runner:
    def __init__(self, *, fail: str = "", missing: bool = False, samples: int = 2) -> None:
        self.specs: list[ProcessSpec] = []
        self.samples = samples
        self.fail, self.missing = fail, missing

    def run(self, spec: ProcessSpec, **_: Any) -> ProcessResult:
        self.specs.append(spec)
        if self.missing:
            raise ToolNotFoundError("ffmpeg not found")
        if self.fail:
            return ProcessResult(1, "", self.fail, 0.0)
        np.full(self.samples, 0.5, dtype="<f4").tofile(spec.args[-1])
        return ProcessResult(0, "", "", 0.0)


def test_decodes_the_window_of_the_first_audio_stream_as_mono_float() -> None:
    runner = Runner()

    result = FfmpegAudioClips(runner).decode(Path("a.mp4"), 7.0, 3.5, 48000, CancellationToken())

    assert isinstance(result, Ok) and result.value.tolist() == [0.5, 0.5]
    args = list(runner.specs[0].args)
    assert args[args.index("-ss") + 1] == "7.000000" and args[args.index("-t") + 1] == "3.500000"
    assert args.index("-ss") < args.index("-i")  # input seeking
    assert "0:a:0" in args and args[args.index("-ac") + 1] == "1"


def test_a_missing_decoder_or_a_bad_file_is_an_explicit_error() -> None:
    token = CancellationToken()
    missing = FfmpegAudioClips(Runner(missing=True)).decode(Path("a"), 0, 1, 48000, token)
    broken = FfmpegAudioClips(Runner(fail="Invalid data")).decode(Path("a"), 0, 1, 48000, token)

    assert isinstance(missing, Err) and isinstance(broken, Err)
    assert "Invalid data" in broken.error


def test_writes_a_playable_mono_wav(tmp_path: Path) -> None:
    path = tmp_path / "x" / "p.wav"

    result = FfmpegAudioClips(Runner()).write_wav(
        path, np.array([0.0, 1.0, -2.0], dtype=np.float32), 48000
    )

    assert result == Ok(path)
    with wave.open(str(path)) as wav:
        assert (wav.getnchannels(), wav.getframerate(), wav.getnframes()) == (1, 48000, 3)


def test_render_writes_the_original_and_the_join_without_the_cut(tmp_path: Path) -> None:
    runner = Runner(samples=7 * PREVIEW_RATE)
    original, proposed = tmp_path / "o.wav", tmp_path / "p.wav"

    result = FfmpegAudioClips(runner).render(
        Path("a.mp4"),
        PreviewWindow(7.0, 14.0, 10.0, 11.0),
        original=original,
        proposed=proposed,
        cancellation=CancellationToken(),
    )

    assert isinstance(result, Ok) and result.value.seconds == 7.0 and result.value.peaks
    with wave.open(str(original)) as a, wave.open(str(proposed)) as b:
        removed = a.getnframes() - b.getnframes()
    assert removed == PREVIEW_RATE + round(0.010 * PREVIEW_RATE)  # the cut plus the fade overlap


def test_peaks_are_min_and_max_per_bucket() -> None:
    samples = np.array([0.0, 1.0, -1.0, 0.5, -0.25, 0.25], dtype=np.float32)
    assert peaks(samples, 3) == ((0.0, 1.0), (-1.0, 0.5), (-0.25, 0.25))
    assert len(peaks(samples, 1000)) == len(samples)  # never more buckets than samples
    assert peaks(np.array([], dtype=np.float32), 10) == ()


def test_the_proposed_join_removes_the_cut_with_a_short_crossfade() -> None:
    samples = np.concatenate([np.ones(100), np.zeros(50), np.ones(100)]).astype(np.float32)

    joined = splice(samples, 100, 150, 10)

    assert len(joined) == 250 - 50 - 10  # the sides overlap by the fade
    assert np.all(joined[:90] == 1.0) and np.all(joined[100:] == 1.0)
    assert np.all(joined[90:100] >= 0.99)  # equal power: no dip between two loud sides
    assert len(splice(samples, 0, 100, 10)) == 150  # nothing before the cut: no fade


def render(runner: Runner, folder: Path, stem: str = "k") -> Any:
    return FfmpegAudioClips(runner).render(
        Path("a.mp4"),
        PreviewWindow(7.0, 14.0, 10.0, 11.0),
        original=folder / f"{stem}-original.wav",
        proposed=folder / f"{stem}-proposed.wav",
        cancellation=CancellationToken(),
    )


def test_a_preview_whose_files_exist_is_read_back_not_decoded_again(tmp_path: Path) -> None:
    runner = Runner(samples=7 * PREVIEW_RATE)

    first, again = render(runner, tmp_path), render(runner, tmp_path)

    assert len(runner.specs) == 1  # FFmpeg ran once
    assert isinstance(first, Ok) and first == again


def test_a_broken_preview_file_is_rendered_again(tmp_path: Path) -> None:
    runner = Runner(samples=PREVIEW_RATE)
    render(runner, tmp_path)
    (tmp_path / "k-proposed.wav").write_bytes(b"not a wav")

    assert isinstance(render(runner, tmp_path), Ok) and len(runner.specs) == 2


def test_writing_a_preview_deletes_old_ones_and_keeps_only_the_newest(tmp_path: Path) -> None:
    now = time.time()
    for i in range(6):
        path = tmp_path / f"p{i}.wav"
        path.write_bytes(b"")
        os.utime(path, (now - i, now - i))
    stale = tmp_path / "stale.wav"
    stale.write_bytes(b"")
    os.utime(stale, (now - KEEP_SECONDS - 1, now - KEEP_SECONDS - 1))
    (tmp_path / "notes.txt").write_text("kept")

    removed = prune(tmp_path, keep_files=4, now=now)

    assert removed == 3
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "notes.txt", "p0.wav", "p1.wav", "p2.wav", "p3.wav"
    ]  # fmt: skip
    render(Runner(samples=PREVIEW_RATE), tmp_path)  # a render prunes its folder
    assert (tmp_path / "k-original.wav").exists() and (tmp_path / "p0.wav").exists()
