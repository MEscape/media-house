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


def test_end_to_end_noisy_breath_audio_through_acoustic_extractor_to_rendered_mkv(
    tmp_path: Path,
) -> None:
    """Real waveform (20 dB pink noise + audible breath + 2.6 s pause + rejected take)
    through AcousticExtractor (local-hysteresis-4 + BREATH), detect_pauses, plan_edit,
    and FFmpeg render."""
    from datetime import UTC, datetime

    from media_house.modules.audio_intelligence.domain.analysis.acoustic import BREATH
    from media_house.modules.audio_intelligence.domain.analysis.config import (
        AcousticConfig,
        AnalysisConfig,
    )
    from media_house.modules.audio_intelligence.domain.analysis.pauses import detect_pauses
    from media_house.modules.audio_intelligence.domain.transcript import (
        Transcript,
        TranscriptMetadata,
        TranscriptSegment,
        TranscriptWord,
        WordTiming,
    )
    from media_house.modules.audio_intelligence.infrastructure.acoustic_extractor import (
        AcousticExtractor,
    )
    from media_house.modules.editing_intelligence.domain.facts import (
        EventFact,
        PauseFact,
        WordFact,
    )
    from media_house.shared.concurrency import CancellationToken

    runner = SubprocessRunner()
    # Words: [0..4] rejected take, [5..6] correction, 2.6s noisy+breath pause, [7..9] closing
    word_specs = [
        ("Das", 0.40, 0.72),
        ("kostet", 0.80, 1.16),
        ("49", 1.24, 1.56),
        ("Euro.", 1.64, 1.96),
        ("Falsch,", 2.16, 2.52),
        ("39", 2.76, 3.08),
        ("Euro.", 3.16, 3.52),
        ("Und", 6.12, 6.44),
        ("genau", 6.52, 6.88),
        ("deshalb.", 6.96, 7.36),
    ]
    duration = 8.0
    rng = np.random.default_rng(1234)
    n_samples = round(duration * RATE)
    # Realistic studio room noise bed (~-52 dBFS)
    white = rng.standard_normal(n_samples)
    freqs = np.fft.rfftfreq(n_samples, 1 / RATE)
    pink = np.fft.irfft(np.fft.rfft(white) / np.maximum(freqs, 20.0) ** 0.5, n=n_samples)
    pink = pink / (np.sqrt(np.mean(pink**2)) + 1e-12) * 0.0025
    signal = pink.copy()
    boxes: list[str] = []
    for idx, (_txt, start, end) in enumerate(word_specs):
        lo, hi = round(start * RATE), round(end * RATE)
        t = np.arange(hi - lo, dtype=np.float64) / RATE
        # Harmonic voiced speech surrogate (~-15 dBFS) at unique fundamental for Praat f0
        f0 = 150.0 + idx * 14.0
        tone = 0.22 * np.sin(2 * np.pi * f0 * t) + 0.11 * np.sin(2 * np.pi * 2 * f0 * t)
        ramp = min(round(0.005 * RATE), len(tone) // 2)
        tone[:ramp] *= np.linspace(0, 1, ramp)
        tone[-ramp:] *= np.linspace(1, 0, ramp)
        signal[lo:hi] += tone
        boxes.append(
            "drawbox=x=0:y=0:w=iw:h=ih:color=white:t=fill:"
            f"enable='gte(t,{start:.6f})*lt(t,{end:.6f})'"
        )
    # Inject a 0.36 s audible unvoiced inhale breath (~-37 dBFS, 22 dB below speech)
    b_lo, b_hi = round(4.60 * RATE), round(4.96 * RATE)
    b_env = np.hanning(b_hi - b_lo)
    b_raw = rng.standard_normal(b_hi - b_lo)
    b_freqs = np.fft.rfftfreq(b_hi - b_lo, 1 / RATE)
    b_band = np.fft.irfft(
        np.fft.rfft(b_raw) * ((b_freqs >= 250.0) & (b_freqs <= 3500.0)), n=b_hi - b_lo
    )
    b_band = b_band / (np.sqrt(np.mean(b_band**2)) + 1e-12) * 0.014 * b_env
    signal[b_lo:b_hi] += b_band
    signal = np.clip(signal, -0.98, 0.98)

    wav48 = tmp_path / "noisy_source.wav"
    with wave.open(str(wav48), "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(RATE)
        writer.writeframes(np.round(signal * 32767).astype("<i2").tobytes())

    # Extract 16 kHz mono WAV for AcousticExtractor (matches production audio_intelligence prep)
    wav16 = tmp_path / "noisy_16k.wav"
    _run(
        runner,
        "ffmpeg",
        ["-nostdin", "-v", "error", "-y", "-i", str(wav48), "-ar", "16000", "-ac", "1", str(wav16)],
    )
    measurements = AcousticExtractor().measure(wav16, AcousticConfig(), CancellationToken())
    breath_events = [e for e in measurements.events if e.kind == BREATH]
    assert breath_events, "AcousticExtractor must emit BREATH event for the inhale"

    t_words = tuple(
        TranscriptWord(
            index=i,
            segment_id=0 if i < 5 else (1 if i < 7 else 2),
            raw_word=txt,
            normalized_word=txt.lower().strip(".,"),
            start=start,
            end=end,
            confidence=0.95,
            timing=WordTiming.FORCED_ALIGNED,
        )
        for i, (txt, start, end) in enumerate(word_specs)
    )
    meta_tr = TranscriptMetadata(
        source_asset_id="noisy",
        audio_asset_id="noisy-wav",
        duration=duration,
        language="de",
        language_detected=False,
        transcription_engine="test",
        engine_version="1",
        model="test",
        model_source=None,
        alignment_engine="test",
        alignment_model=None,
        alignment_method="forced_alignment",
        processing_version=1,
        created_at=datetime(2026, 12, 1, tzinfo=UTC),
        sample_rate=16_000,
        channels=1,
        device="cpu",
        compute_type="none",
    )
    transcript = Transcript(
        metadata=meta_tr,
        segments=(
            TranscriptSegment(0, 0.40, 2.52, "Das kostet 49 Euro. Falsch,", t_words[0:5]),
            TranscriptSegment(1, 2.76, 3.52, "39 Euro.", t_words[5:7]),
            TranscriptSegment(2, 6.12, 7.36, "Und genau deshalb.", t_words[7:10]),
        ),
    )
    pauses = detect_pauses(transcript, measurements.track, AnalysisConfig())
    long_pause = next(p for p in pauses if p.before_word == 6 and p.after_word == 7)
    assert long_pause.silence_ratio is not None and long_pause.silence_ratio >= 0.8

    # Build Recording using real measured pauses & breath events
    rec = talk(
        [
            S("Das kostet 49 Euro. Falsch,", gap=0.4),
            S("39 Euro.", gap=0.4),
            S("Und genau deshalb.", gap=2.6),
        ]
    )
    real_words = tuple(
        WordFact(
            index=w.index,
            start=w.start,
            end=w.end,
            text=w.normalized_word,
            raw=w.raw_word,
            confidence=0.95,
            timing="aligned",
        )
        for w in t_words
    )
    real_pauses = tuple(
        PauseFact(start=p.start, end=p.end, silence_ratio=p.silence_ratio) for p in pauses
    )
    real_events = tuple(
        EventFact(kind=e.kind, start=e.start, end=e.end, strength=e.strength)
        for e in measurements.events
    )
    from dataclasses import replace

    audio_facts = replace(
        rec.audio,
        duration=duration,
        words=real_words,
        pauses=real_pauses,
        events=real_events,
    )
    spans = [(0.40, 2.52), (2.76, 3.52), (6.12, 7.36)]
    assert rec.evidence.content is not None
    real_units = tuple(
        replace(u, start=s, end=e)
        for u, (s, e) in zip(rec.evidence.content.units, spans, strict=True)
    )
    ev = replace(
        rec.evidence,
        audio=audio_facts,
        content=replace(rec.evidence.content, units=real_units),
        source=replace(rec.evidence.source, duration=duration),
    )
    rec_real = Recording(evidence=ev, spans=spans)
    edit = SpeechEdit(
        first_word_id="0",
        last_word_id="4",
        classification=SpeechClassification.INCORRECT_STATEMENT,
        confidence=0.92,
        reason="Speaker rejects 49 Euro with 'Falsch,' and gives 39 Euro.",
        replacement_word_ids=("5", "6"),
        explicit_rejection=True,
    )
    plan = _plan(rec_real, (edit,))
    source = tmp_path / "noisy_source.mkv"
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
            str(wav48),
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
    output = tmp_path / "noisy_edited.mkv"
    _render(runner, source, plan, output)
    edited_samples = _samples(runner, output, tmp_path / "noisy_edited.wav")

    # Output must drop both the rejected take (~2.3s) and ~2.0s of the noisy+breath pause
    assert len(edited_samples) / RATE <= 4.2
    # Verify both the semantic repair and the pause shortening executed cleanly
    applied_kinds = {
        trim.classification
        for decision in plan.decisions
        for trim in decision.trims
        if trim.validation == "PASSED"
    }
    assert SpeechClassification.INCORRECT_STATEMENT.value in applied_kinds
    assert SpeechClassification.UNNECESSARY_SILENCE.value in applied_kinds


def test_render_fast_paced_unboxing_cuts_micro_pauses_and_packaging_while_preserving_demo(
    tmp_path: Path,
) -> None:
    """Full end-to-end audio extraction -> timeline -> views.audio_facts -> plan_edit -> FFmpeg
    render comparing legacy slow unboxing against the upgraded fast-paced unboxing pipeline."""
    from dataclasses import replace
    from datetime import UTC, datetime

    from scipy import signal as dsp

    from media_house.core.domain import Rational
    from media_house.modules.audio_intelligence.domain.analysis.config import (
        AudioIntelligenceConfig,
    )
    from media_house.modules.audio_intelligence.domain.analysis.fusion import build_timeline
    from media_house.modules.audio_intelligence.domain.analysis.scoring import HeuristicScorer
    from media_house.modules.audio_intelligence.domain.builder import BuildContext, build_transcript
    from media_house.modules.audio_intelligence.infrastructure.acoustic_extractor import (
        AcousticExtractor,
    )
    from media_house.modules.editing_intelligence.application.views import audio_facts
    from media_house.modules.editing_intelligence.domain.profile import PROFILES
    from media_house.shared.concurrency import CancellationToken
    from tests.support.analysis_fakes import raw_segments
    from tests.support.audio_fakes import CREATED

    runner = SubprocessRunner()
    sr = 16_000
    rng = np.random.default_rng(123)

    # Timeline layout (total ~16.0 s):
    # S0 (0.40 - 1.40): "hier ist box"  [micro-pause 0.55 s -> 1.95]
    # S1 (1.95 - 2.95): "jetzt packen aus"  [3.40 s plastic packaging crinkle -> 6.35]
    # S2 (6.35 - 7.35): "super teil"  [3.40 s cardboard/object put-away -> 10.75]
    # S3 (10.75 - 11.75): "hört den knall"  [1.80 s intentional product sound impulse -> 13.55]
    # S4 (13.55 - 14.55): "richtig gut"  (spoken WHILE soft plastic rustle plays underneath!)
    word_specs = [
        # (seg, text, start, end)
        (0, "hier", 0.40, 0.70),
        (0, "ist", 0.74, 1.04),
        (0, "box.", 1.08, 1.40),
        (1, "jetzt", 1.95, 2.25),
        (1, "packen", 2.29, 2.59),
        (1, "aus.", 2.63, 2.95),
        (2, "super", 6.35, 6.80),
        (2, "teil.", 6.85, 7.35),
        (3, "hört", 10.75, 11.05),
        (3, "den", 11.09, 11.39),
        (3, "knall.", 11.43, 11.75),
        (4, "richtig", 13.55, 14.00),
        (4, "gut.", 14.05, 14.55),
    ]
    duration = 15.60
    sig16 = (rng.standard_normal(round(duration * sr)) * 3e-4).astype(np.float64)

    def _add_voice(start: float, end: float, f0: float = 140.0) -> None:
        lo, hi = round(start * sr), round(end * sr)
        t = np.arange(hi - lo, dtype=np.float64) / sr
        w = sum((0.20 / k) * np.sin(2 * np.pi * k * f0 * t) for k in range(1, 7))
        env = np.minimum(1.0, np.minimum(t / 0.015, (end - start - t) / 0.015))
        sig16[lo:hi] += w * np.clip(env, 0.0, 1.0)

    for idx, (_, _, s, e) in enumerate(word_specs):
        _add_voice(s, e, f0=130.0 + (idx % 4) * 12.0)

    # Gap 1 (2.95 - 6.35): loud high-frequency plastic packaging crinkle (3.30 - 5.90)
    lo, hi = round(3.30 * sr), round(5.90 * sr)
    crinkle_raw = rng.standard_normal(hi - lo)
    crinkle = dsp.sosfilt(dsp.butter(4, 3200.0, "highpass", fs=sr, output="sos"), crinkle_raw)
    t_c = np.arange(hi - lo) / sr
    mod = 0.5 + 0.5 * np.sin(2 * np.pi * 14 * t_c)
    sig16[lo:hi] += crinkle / (np.std(crinkle) + 1e-9) * 0.22 * mod

    # Gap 2 (7.35 - 10.75): cardboard box / putting product away handling (7.70 - 10.30)
    lo, hi = round(7.70 * sr), round(10.30 * sr)
    box_raw = rng.standard_normal(hi - lo)
    box_sos = dsp.butter(4, [250.0, 1800.0], "bandpass", fs=sr, output="sos")
    box_noise = dsp.sosfilt(box_sos, box_raw)
    sig16[lo:hi] += box_noise / (np.std(box_noise) + 1e-9) * 0.20

    # Gap 3 (11.75 - 13.55): intentional product sound demo (sharp transient impulse at 12.40s)
    imp_lo = round(12.40 * sr)
    imp_len = round(0.06 * sr)
    t_imp = np.arange(imp_len) / sr
    sig16[imp_lo : imp_lo + imp_len] += (
        rng.standard_normal(imp_len) * 0.45 * np.exp(-t_imp / 0.010)
    )
    # Also add slight unvoiced settling sound right around impulse so gap is non-silent
    lo, hi = round(12.35 * sr), round(12.75 * sr)
    settle_sos = dsp.butter(4, [300.0, 2000.0], "bandpass", fs=sr, output="sos")
    sig16[lo:hi] += dsp.sosfilt(settle_sos, rng.standard_normal(hi - lo)) * 0.08

    # S4 (13.55 - 14.55): speech MIXED with simultaneous background plastic rustle (Example D!)
    lo, hi = round(13.55 * sr), round(14.55 * sr)
    mix_sos = dsp.butter(4, 3200.0, "highpass", fs=sr, output="sos")
    mix_raw = dsp.sosfilt(mix_sos, rng.standard_normal(hi - lo))
    sig16[lo:hi] += mix_raw / (np.std(mix_raw) + 1e-9) * 0.06

    sig16 = np.clip(sig16, -0.95, 0.95)
    wav16 = tmp_path / "unboxing16.wav"
    with wave.open(str(wav16), "wb") as w_out:
        w_out.setnchannels(1)
        w_out.setsampwidth(2)
        w_out.setframerate(sr)
        w_out.writeframes(np.round(sig16 * 32767).astype("<i2").tobytes())

    # Upsample to 48 kHz for MKV rendering
    sig48 = dsp.resample_poly(sig16, 3, 1)
    wav48 = tmp_path / "unboxing48.wav"
    with wave.open(str(wav48), "wb") as w_out:
        w_out.setnchannels(1)
        w_out.setsampwidth(2)
        w_out.setframerate(RATE)
        w_out.writeframes(np.round(np.clip(sig48, -0.98, 0.98) * 32767).astype("<i2").tobytes())

    # Run real production AcousticExtractor + build_timeline + views.audio_facts!
    cfg = AudioIntelligenceConfig()
    measurements = AcousticExtractor().measure(wav16, cfg.acoustic, CancellationToken())
    groups = [
        [(text, s, e) for seg, text, s, e in word_specs if seg == sid]
        for sid in range(5)
    ]
    transcript = build_transcript(
        raw_segments(groups, language="de"),
        BuildContext("a1", "a1-wav", duration, 0.0, sr, 1, 1, CREATED),
    )
    segments = transcript.segments
    tl = build_timeline(
        transcript=transcript,
        measurements=measurements,
        config=cfg,
        scorer=HeuristicScorer(),
        audio_offset=0.0,
        created_at=datetime.now(UTC),
    )
    real_facts = audio_facts(tl, "a1")

    # Build Recording shell with real acoustic AudioFacts
    rec_shell = talk(
        [S(seg.text) for seg in segments],
        duration=duration,
        fps=Rational(FPS, 1),
    )
    spans = [(seg.start, seg.end) for seg in segments]
    assert rec_shell.evidence.content is not None
    real_units = tuple(
        replace(u, start=s, end=e)
        for u, (s, e) in zip(rec_shell.evidence.content.units, spans, strict=True)
    )
    ev = replace(
        rec_shell.evidence,
        audio=real_facts,
        content=replace(rec_shell.evidence.content, units=real_units),
        source=replace(rec_shell.evidence.source, duration=duration),
    )
    rec_real = Recording(evidence=ev, spans=spans)
    st = story(rec_real, [Sec("unboxing", (0, 1, 2, 3, 4), "essential")])

    legacy_profile = EditingProfile(
        name="legacy_unboxing",
        pause_max=1.6,
        pause_keep=0.7,
        keep_unconfirmed_gaps=True,
        cut_handling_noise=False,
        cut_fillers=False,
    )
    legacy_plan = plan_edit(st, {"a1": ev}, EditConfig(profile=legacy_profile), meta())
    upgraded_plan = plan_edit(st, {"a1": ev}, EditConfig(profile=PROFILES["unboxing"]), meta())

    # Render source video and BOTH edited outputs with FFmpeg
    boxes = [
        f"drawbox=x=0:y=0:w=iw:h=ih:color=white:t=fill:enable='gte(t,{s:.6f})*lt(t,{e:.6f})'"
        for _, _, s, e in word_specs
    ]
    source_mkv = tmp_path / "unboxing_source.mkv"
    _run(
        runner,
        "ffmpeg",
        [
            "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", f"color=c=black:s=160x90:r={FPS}:d={duration:.6f}",
            "-i", str(wav48),
            "-vf", ",".join(boxes),
            "-map", "0:v", "-map", "1:a",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "pcm_s16le", "-t", f"{duration:.6f}",
            str(source_mkv),
        ],
    )
    legacy_mkv = tmp_path / "legacy_out.mkv"
    upgraded_mkv = tmp_path / "upgraded_out.mkv"
    _render(runner, source_mkv, legacy_plan, legacy_mkv)
    _render(runner, source_mkv, upgraded_plan, upgraded_mkv)

    legacy_samples = _samples(runner, legacy_mkv, tmp_path / "legacy.wav")
    upgraded_samples = _samples(runner, upgraded_mkv, tmp_path / "upgraded.wav")
    legacy_dur = len(legacy_samples) / RATE
    upgraded_dur = len(upgraded_samples) / RATE

    # 1. Dramatic measurable pacing improvement: > 5.5 s of dead air & packaging/handling removed!
    assert legacy_dur - upgraded_dur >= 5.5
    assert upgraded_dur <= 9.5

    # 2. Check exact trim classifications applied in upgraded plan
    applied_classes = {
        t.classification
        for d in upgraded_plan.decisions
        for t in d.trims
        if t.executability.name == "EXECUTABLE"
    }
    assert SpeechClassification.UNNECESSARY_SILENCE.value in applied_classes
    assert SpeechClassification.PACKAGING_NOISE.value in applied_classes
    assert SpeechClassification.OBJECT_HANDLING.value in applied_classes

    # 3. Every single spoken word (including S4 mixed with background rustle!) is 100% retained!
    for w in real_facts.words:
        matches = [
            p
            for p in upgraded_plan.track(TrackKind.AUDIO)
            if p.source.start.value <= w.start + 1e-6 and p.source.end.value >= w.end - 1e-6
        ]
        assert len(matches) == 1, f"word {w.index} ({w.text!r}) lost or split!"
        mid = (
            matches[0].timeline_start.value
            + (w.start + w.end) / 2
            - matches[0].source.start.value
        )
        center = round(mid * RATE)
        probe = upgraded_samples[center - RATE // 20 : center + RATE // 20]
        assert math.sqrt(float(np.mean(probe**2))) > 0.05, f"word {w.text!r} audio missing!"

    # 4. Intentional product sound demonstration (12.40 s impulse after "hört den knall.") is KEPT!
    demo_placements = [
        p
        for p in upgraded_plan.track(TrackKind.AUDIO)
        if p.source.start.value <= 12.40 <= p.source.end.value
    ]
    assert len(demo_placements) == 1, "Intentional product sound demo impulse was wrongly cut!"

    # 5. Audio and video streams remain frame-synchronized within 1 frame
    pixels = tmp_path / "upgraded_sync.gray"
    _run(
        runner,
        "ffmpeg",
        [
            "-nostdin", "-v", "error", "-y", "-i", str(upgraded_mkv),
            "-map", "0:v", "-vf", "scale=1:1,format=gray", "-f", "rawvideo", str(pixels),
        ],
    )
    video_frames = len(pixels.read_bytes())
    assert abs(video_frames / FPS - upgraded_dur) <= 1 / FPS + 1e-3
