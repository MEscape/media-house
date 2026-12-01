"""Render actual edit-plan ranges against deterministic audiovisual speech surrogates.

The FFmpeg renderer here is a test harness. Production rendering remains Resolve. Unique word
tones and white speech frames prove retention, silence reduction and synchronization without
claiming speech recognition or semantic model accuracy on synthetic media.
"""

import json
import math
import shutil
import wave
from pathlib import Path

import numpy as np
import pytest
from numpy.typing import NDArray

from media_house.core.application.ports import ProcessSpec
from media_house.core.infrastructure.process.subprocess_runner import SubprocessRunner
from media_house.modules.editing_intelligence.domain.engine import plan_edit
from media_house.modules.editing_intelligence.domain.model import EditPlan
from media_house.modules.editing_intelligence.domain.profile import EditConfig, EditingProfile
from media_house.modules.editing_intelligence.domain.semantic import (
    SpeechClassification,
    SpeechEdit,
)
from media_house.modules.editing_intelligence.domain.values import TrackKind
from tests.support.edit_fakes import Recording, S, Sec, meta, story, talk

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
        reason="requires FFmpeg and FFprobe",
    ),
]

RATE = 48_000
FPS = 25


def _run(runner: SubprocessRunner, executable: str, args: list[str]) -> str:
    return runner.run(ProcessSpec(executable, args, timeout_seconds=60, check=True)).stdout


def _frequency(word_index: int) -> int:
    return 500 + word_index * 100


def _source(runner: SubprocessRunner, directory: Path, recording: Recording) -> Path:
    duration = recording.audio.duration
    signal = np.zeros(round(duration * RATE), dtype=np.float64)
    boxes: list[str] = []
    for word in recording.audio.words:
        first, last = round(word.start * RATE), round(word.end * RATE)
        time = np.arange(last - first, dtype=np.float64) / RATE
        tone = 0.25 * np.sin(2 * np.pi * _frequency(word.index) * time)
        ramp = min(round(0.002 * RATE), len(tone) // 2)
        tone[:ramp] *= np.linspace(0, 1, ramp)
        tone[-ramp:] *= np.linspace(1, 0, ramp)
        signal[first:last] = tone
        boxes.append(
            "drawbox=x=0:y=0:w=iw:h=ih:color=white:t=fill:"
            f"enable='gte(t,{word.start:.6f})*lt(t,{word.end:.6f})'"
        )
    wav = directory / "source.wav"
    with wave.open(str(wav), "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(RATE)
        writer.writeframes(np.round(signal * 32767).astype("<i2").tobytes())
    source = directory / "source.mkv"
    _run(
        runner,
        "ffmpeg",
        [
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"color=c=black:s=160x90:r={FPS}:d={duration:.6f}",
            "-i",
            str(wav),
            "-vf",
            ",".join(boxes),
            "-map",
            "0:v",
            "-map",
            "1:a",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "pcm_s16le",
            "-t",
            f"{duration:.6f}",
            str(source),
        ],
    )
    return source


def _render(runner: SubprocessRunner, source: Path, plan: EditPlan, destination: Path) -> None:
    pictures = plan.track(TrackKind.VIDEO)
    assert pictures
    count = len(pictures)
    graph = [
        f"[0:v]split={count}" + "".join(f"[vin{i}]" for i in range(count)),
        f"[0:a]asplit={count}" + "".join(f"[ain{i}]" for i in range(count)),
    ]
    for i, picture in enumerate(pictures):
        sound = plan.placement(picture.linked or "")
        assert sound is not None
        assert (sound.source, sound.timeline_start, sound.timeline_duration) == (
            picture.source,
            picture.timeline_start,
            picture.timeline_duration,
        )
        start, end = picture.source.start.value, picture.source.end.value
        # These are the plan's ranges, without extra padding or altered boundaries.
        graph.extend(
            [
                f"[vin{i}]trim=start={start:.9f}:end={end:.9f},setpts=PTS-STARTPTS[v{i}]",
                f"[ain{i}]atrim=start={start:.9f}:end={end:.9f},asetpts=PTS-STARTPTS[a{i}]",
            ]
        )
    graph.append("".join(f"[v{i}][a{i}]" for i in range(count)) + f"concat=n={count}:v=1:a=1[v][a]")
    _run(
        runner,
        "ffmpeg",
        [
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(source),
            "-filter_complex",
            ";".join(graph),
            "-map",
            "[v]",
            "-map",
            "[a]",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "pcm_s16le",
            str(destination),
        ],
    )


def _samples(runner: SubprocessRunner, source: Path, destination: Path) -> NDArray[np.float64]:
    _run(
        runner,
        "ffmpeg",
        [
            "-nostdin",
            "-v",
            "error",
            "-y",
            "-i",
            str(source),
            "-map",
            "0:a",
            "-c:a",
            "pcm_s16le",
            str(destination),
        ],
    )
    with wave.open(str(destination), "rb") as reader:
        assert reader.getframerate() == RATE and reader.getnchannels() == 1
        return (
            np.frombuffer(reader.readframes(reader.getnframes()), dtype="<i2").astype(np.float64)
            / 32768
        )


def _longest_silence(samples: NDArray[np.float64]) -> float:
    hop = RATE // 100
    trimmed = samples[: len(samples) // hop * hop].reshape(-1, hop)
    silent = np.sqrt(np.mean(trimmed**2, axis=1)) < 0.005
    active = np.flatnonzero(~silent)
    assert len(active), "fixture must contain audible words"
    # Measure pacing inside speech; opening and closing room tone has a different purpose.
    silent = silent[active[0] : active[-1] + 1]
    longest = current = 0
    for value in silent:
        current = current + 1 if value else 0
        longest = max(longest, current)
    return longest / 100


def _assert_word_tones(
    recording: Recording, plan: EditPlan, samples: NDArray[np.float64], retained: set[int]
) -> None:
    for word in recording.audio.words:
        placements = [
            placement
            for placement in plan.track(TrackKind.AUDIO)
            if placement.source.start.value <= word.start + 1e-8
            and placement.source.end.value >= word.end - 1e-8
        ]
        if word.index not in retained:
            assert not placements
            continue
        assert len(placements) == 1, (
            f"word {word.index} must be retained completely and exactly once"
        )
        [placement] = placements
        midpoint = (
            placement.timeline_start.value
            + (word.start + word.end) / 2
            - placement.source.start.value
        )
        center = round(midpoint * RATE)
        probe = samples[center - RATE // 20 : center + RATE // 20]
        spectrum = np.abs(np.fft.rfft(probe))
        dominant = np.fft.rfftfreq(len(probe), 1 / RATE)[int(np.argmax(spectrum))]
        assert abs(dominant - _frequency(word.index)) <= 10
        assert math.sqrt(float(np.mean(probe**2))) > 0.1


def _assert_sync(runner: SubprocessRunner, output: Path, samples: NDArray[np.float64]) -> float:
    probe = json.loads(
        _run(runner, "ffprobe", ["-v", "error", "-show_streams", "-of", "json", str(output)])
    )
    video = next(stream for stream in probe["streams"] if stream["codec_type"] == "video")
    audio = next(stream for stream in probe["streams"] if stream["codec_type"] == "audio")
    assert video["avg_frame_rate"] == f"{FPS}/1"
    assert int(audio["sample_rate"]) == RATE
    pixels = output.with_suffix(".gray")
    _run(
        runner,
        "ffmpeg",
        [
            "-nostdin",
            "-v",
            "error",
            "-y",
            "-i",
            str(output),
            "-map",
            "0:v",
            "-vf",
            "scale=1:1,format=gray",
            "-f",
            "rawvideo",
            str(pixels),
        ],
    )
    white = np.frombuffer(pixels.read_bytes(), dtype=np.uint8) > 100
    video_edges = np.flatnonzero(np.diff(white.astype(np.int8))) + 1
    hop = RATE // 100
    blocks = samples[: len(samples) // hop * hop].reshape(-1, hop)
    voiced = np.sqrt(np.mean(blocks**2, axis=1)) > 0.01
    audio_edges = np.flatnonzero(np.diff(voiced.astype(np.int8))) + 1
    assert len(video_edges) == len(audio_edges)
    discrepancy = float(np.max(np.abs(video_edges / FPS - audio_edges / 100)))
    assert discrepancy <= 1 / FPS + 1e-6
    assert abs(len(white) / FPS - len(samples) / RATE) <= 1 / FPS + 1e-6
    return discrepancy


def _plan(recording: Recording, edits: tuple[SpeechEdit, ...] = ()) -> EditPlan:
    return plan_edit(
        story(recording, [Sec("speech", tuple(range(len(recording.spans))))]),
        {recording.evidence.source.asset_id: recording.evidence},
        EditConfig(
            profile=EditingProfile(name="speech-render", cut_fillers=False, cut_redundant=False)
        ),
        meta(),
        speech_edits={recording.evidence.source.asset_id: edits},
    )


def test_render_shortens_long_silence_without_losing_words(tmp_path: Path) -> None:
    runner = SubprocessRunner()
    recording = talk([S("Begin useful information", gap=0.4), S("Final useful statement", gap=3.2)])
    source = _source(runner, tmp_path, recording)
    baseline = _samples(runner, source, tmp_path / "baseline.wav")
    plan = _plan(recording)
    output = tmp_path / "edited.mkv"

    _render(runner, source, plan, output)
    samples = _samples(runner, output, tmp_path / "edited.wav")

    _assert_word_tones(recording, plan, samples, {w.index for w in recording.audio.words})
    sync = _assert_sync(runner, output, samples)
    before, after = _longest_silence(baseline), _longest_silence(samples)
    assert before >= 3.1 and after <= 0.7
    assert len(baseline) / RATE - len(samples) / RATE >= 2.5
    (tmp_path / "metrics.json").write_text(
        json.dumps(
            {
                "baseline_longest_silence": before,
                "edited_longest_silence": after,
                "max_av_error": sync,
                "retained_words": len(recording.audio.words),
            }
        ),
        encoding="utf-8",
    )


def test_render_removes_a_rejected_take_and_keeps_its_correction(tmp_path: Path) -> None:
    runner = SubprocessRunner()
    recording = talk(
        [S("Das kostet 49 Euro.", gap=0.4), S("Moment nein", gap=0.4), S("39 Euro.", gap=0.4)]
    )
    source = _source(runner, tmp_path, recording)
    edit = SpeechEdit(
        first_word_id="0",
        last_word_id="5",
        classification=SpeechClassification.INCORRECT_STATEMENT,
        confidence=0.99,
        reason="Synthetic advisor: explicit rejection followed by a corrected price.",
        replacement_word_ids=("6", "7"),
        explicit_rejection=True,
    )
    plan = _plan(recording, (edit,))
    output = tmp_path / "corrected.mkv"

    _render(runner, source, plan, output)
    samples = _samples(runner, output, tmp_path / "corrected.wav")

    _assert_word_tones(recording, plan, samples, {6, 7})
    _assert_sync(runner, output, samples)
    assert len(samples) / RATE < recording.audio.duration / 2
    speech_trims = [
        trim
        for decision in plan.decisions
        for trim in decision.trims
        if trim.classification == SpeechClassification.INCORRECT_STATEMENT.value
    ]
    assert speech_trims and all(trim.validation == "PASSED" for trim in speech_trims)
