"""Run the media pipeline on real files and print what happened.

    uv run python scratch/run_pipeline.py --input clip.mp4
    uv run python scratch/run_pipeline.py --input footage_dir --stages inspect,audio_analysis
    uv run python scratch/run_pipeline.py --input clip.mp4 --dry-run
    uv run python scratch/run_pipeline.py --input clip.mp4 --all --output out/ -v
    uv run python scratch/run_pipeline.py --input clip.mp4 --config pipeline.toml --cpu-only
    uv run python scratch/run_pipeline.py --input clip.mp4 --stages edit_plan,layer4         --output-format 9:16 --format-profile shorts_haul --report-json out/report.json

Everything runs through the real modules and the real Media Library under ``--home`` (default
``~/.media_house_scratch/pipeline``). Running the same input again reports ``reused``: the owners
stored their results in the library the first time. A dry run imports nothing and writes nothing.

Exit codes: 0 ok; 1 a task or input failed; 2 bad arguments or configuration; 130 cancelled
(Ctrl+C once = finish cleanly, twice = stop now).

Not offered on purpose: ``--force`` / ``--no-cache``. The owning modules expose no common way to
recompute, so a flag here could only pretend. Use a fresh ``--home`` to recompute everything.

A configuration file (``--config``, TOML or JSON) may set: ``stages``, ``content_uses_video``,
``cpu_only``, ``allow_model_download``, ``transcription_language``, ``gpu_slots``, ``cpu_slots``, ``light_slots``, ``video_analysis_profile``,
``proxy_profile``, ``audio_improvement_profile``, ``video_source_profile``,
``video_processing_profile``, ``story_format``, ``story_llm``, ``edit_profile``,
``edit_target_seconds``, ``edit_target_hard``, ``pacing_profile``, ``pacing_strategy``,
``reframing_target``, ``reframing_resolution``, ``reframing_profile``, ``reframing_safe_areas``,
and for Layer 4: ``output_format``, ``output_resolution``, ``format_profile``, ``sponsored``,
``graphics_profile``, ``caption_profile``, ``transition_profile``, ``vfx_profile``,
``sound_profile``, ``layer4_render``, and for Layer 5: ``timeline_derivatives``,
``timeline_conflict_policy``, ``timeline_fit``, ``timeline_full_rebuild``, and for DaVinci Resolve:
``resolve_policy``, ``resolve_project``, ``resolve_adopt_project``, ``resolve_allow_switch``,
``resolve_captions``, ``resolve_render_profile``, and for the audio mix: ``mix_profile``, ``mix_delivery``,
and for hosted AI: ``llm_provider``, ``llm_model``, ``transcription_engine``, ``transcription_model``,
``allow_remote_ai``. Command-line options win over the file.

Hosted AI (for machines without a usable GPU; see docs/overhaul/ai-providers.md):

    *** WARNING: remote engines UPLOAD CLIENT AUDIO / TRANSCRIPT TEXT to a third party. ***
    *** Do not use them for NDA material unless the client agreed and the provider's    ***
    *** terms fit (no training on API data). Never use Gemini's free tier for it.       ***

``--transcription-engine local|groq`` (default ``local`` = WhisperX on this machine): ``groq``
sends the prepared audio to Groq's whisper-large-v3-turbo (``--transcription-model`` to change)
in 10-minute FLAC windows. ``--llm-provider local|ollama|groq|cerebras|openrouter|gemini`` with
``--llm-model ID`` picks the model behind ``--story-llm`` (default ``local`` = the in-process
Qwen model; hosted model ids change, so there is no default: check the provider's model list).
Every remote choice also needs ``--allow-remote-ai`` (``allow_remote_ai = true``), else the run
stops with exit code 2. Keys come from the environment only: ``MEDIA_HOUSE_SECRET_GROQ_API_KEY``,
``MEDIA_HOUSE_SECRET_CEREBRAS_API_KEY``, ``MEDIA_HOUSE_SECRET_OPENROUTER_API_KEY``,
``MEDIA_HOUSE_SECRET_GEMINI_API_KEY``. Remote transcripts get their own cache key (engine,
host, model), so they never replace or reuse a local WhisperX transcript.

    uv run python scratch/run_pipeline.py --input clip.mp4 --stages audio_analysis,story
        --story-llm --transcription-engine groq --llm-provider groq
        --llm-model openai/gpt-oss-120b --allow-remote-ai

Layer 4 (``--stages layer4`` = visual_style, graphics, captions, transitions, vfx, sound_design):
add ``edit_plan`` to work on the edit; without it (or for a recording without speech) every
Layer 4 plan is made for the whole recording. The format comes from ONE place: ``--format-profile``
/ ``--output-format`` resolve the channel style, and each module maps the style's format profile
to its own unless its ``--<module>-profile`` is given. ``--report-json`` lists per asset the
"layer4" package: every plan document id and rendered asset id. Import the sound library first
with ``scratch/import_sound_library.py`` (same ``--home``).

Layer 5 (``--stages timeline`` or ``--stages layer4,timeline``): compile the edit and every Layer 4
plan of the run (the stored ones for plans the run does not make) into ONE validated
``timeline_specification``, stored as a document of the clip. ``--report-json`` lists per asset the
"timeline" package. A Layer 4 task of the run that failed blocks it; ``--timeline-derivatives
prefer_improved`` points clips at the stored improved audio / video where one exists.

``--stages timeline_build`` (implies ``timeline``) CONSTRUCTS the timeline from that specification:
tracks that hold their clips in order, one source table (original, derivative, proxy), each
picture clip's processing chain, transitions that join two named clips, mix instructions, markers,
a dependency manifest and findings, stored as a document of the clip. ``--report-json`` lists the
"built_timeline" package. A person's earlier changes to the stored build survive a rebuild
(``--timeline-conflict-policy preserve|replace|review``); ``--timeline-full-rebuild`` rebuilds
every element; ``--timeline-fit`` says how a source of another shape meets the frame.

``--stages resolve_execute`` (implies ``timeline_build``) CARRIES THE TIMELINE OUT IN DAVINCI RESOLVE:
a project, the media pool, tracks, clips, markers, then reads it back to verify it. Resolve must be
running with External scripting set to Local (``--resolve-lib`` / ``--resolve-api`` if it is not in
the default place); otherwise the task is ``skipped_unavailable``. What Resolve's scripting cannot
do (transitions, retime, native effects, moving crops) is reported and marked in the timeline for a
person to finish in Resolve; fixes made there are read back with ``scratch/resolve_sync.py``.
``--stages audio_mix`` (implies ``timeline_build``; needs no Resolve) MIXES the timeline's sound: a
versioned mix specification, one stem per bus (dialogue, production audio, music, effects, ambience), the
final mix, loudness measured against the delivery (``--mix-delivery youtube|shorts|social|broadcast_r128``)
and the mix profile (``--mix-profile generic|talking_head|tutorial|product_demo|cinematic``; default from the
creator identity's format profile). A stem or mix whose inputs did not change is reused.
``--stages deliver`` (needs ``resolve_execute`` with ``--resolve-render`` and ``audio_mix``) puts the final mix
under the rendered picture (video copied, sound replaced) and measures that file: the delivered
loudness is a measurement. It is a review copy: nothing is approved, exported or uploaded.
The run brief (``graphics``, ``cover``, ``screens``, ``background_footage``, ``intro``, ``outro``,
``screen_style``, ``focus_blur``, ``vfx_overrides``) is AUTOMATIC for a project folder in the owner's
convention (``project_folder``; default: the folder above ``--script`` when the script is in a
``00_*`` folder): every key the config does not set is derived from the folder's files and what the
library already knows (``media_pipeline`` ``AutoBriefer``); a key the config sets wins whole (an
empty list means "none"); ``vfx_overrides`` merge per path. ``auto_brief = false`` turns it off.
Every automatic decision and its reason is printed and written to ``<--output>/auto_brief.json``.
Without ``--product-images`` the folder's ``*_pck`` folder is used.
Brand pictures (``wolf_mascot``, ``fire_plate`` ...) are imported with ``scratch/import_brand_assets.py``
(same ``--home``) and bound with ``--brand-asset SLOT=ASSET_ID`` (the import script prints the flags).
``--resolve-policy`` says what may be done to a project that already has work (default
``require_conflict_review``); ``--resolve-render youtube|master`` renders and checks the file.
"""

import argparse
import dataclasses
import json
import os
import re
import signal
import sys
import tempfile
import threading
import tomllib
from collections.abc import Mapping, Sequence
from fractions import Fraction
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlsplit

from derived_clips import (
    BookendEntry,
    CoverSpec,
    MontageEntry,
    OverviewEntry,
    ProductReelEntry,
    RecapEntry,
    ScreenCardEntry,
    ShowcaseEntry,
    SkipSpec,
    derive,
)
from pydantic import BaseModel, ConfigDict, Field, PositiveInt, ValidationError

from media_house.bootstrap.application import Application, StartupOptions
from media_house.bootstrap.modules import installed_modules
from media_house.core.domain import Rational
from media_house.core.modules import ApplicationModule
from media_house.modules.audio_intelligence.application.contracts import AudioCatalog
from media_house.modules.audio_intelligence.infrastructure.groq_transcription import (
    RemoteTranscriptionSettings,
)
from media_house.modules.audio_intelligence.module import AudioIntelligenceModule
from media_house.modules.content_intelligence.domain.config import (
    LLM_PROVIDERS,
    LOOPBACK_HOSTS,
    LlmSettings,
)
from media_house.modules.content_intelligence.module import ContentIntelligenceModule
from media_house.modules.media_inspection.application.contracts import (
    InspectionCatalog,
    InspectMediaCommand,
    MediaInspector,
)
from media_house.modules.media_library.application.contracts import (
    SHOWABLE,
    AssetVault,
    MediaLibrary,
    VaultKind,
    entity_of_file,
    fold,
    split_brand,
)
from media_house.modules.media_pipeline.application.contracts import (
    AUTO_KEYS,
    DEFAULT_STAGES,
    LAYER4_STAGES,
    AssetReport,
    AutoBriefCommand,
    AutoBriefer,
    ExcludedSpeech,
    GraphicWish,
    Lane,
    MediaPipeline,
    PipelineReport,
    RunPipelineCommand,
    ShowPicture,
    StageSettings,
    StillPicture,
    TaskKind,
    TaskRecord,
    TaskReport,
    TaskStatus,
    apply_auto_brief,
    decisions,
    next_attempt,
)
from media_house.modules.motion_graphics_engine.application.contracts import SlotValue
from media_house.modules.production_project.application.contracts import (
    TranscriptLine,
    conform,
    fact_rows,
    parse_script,
    sentence_lines,
)
from media_house.modules.reframing_intelligence.application.contracts import (
    KEEP_OUT_PRESETS,
    KeepOut,
    SafeArea,
)
from media_house.modules.resolve_adapter.infrastructure.install import ResolveInstall
from media_house.modules.resolve_adapter.module import ResolveAdapterModule
from media_house.modules.story_architecture.application.contracts import StoryCatalog
from media_house.modules.video_intelligence.application.contracts import (
    ReadStillText,
    VideoCatalog,
)
from media_house.modules.visual_asset_generation.application.contracts import (
    AdjustImageCommand,
    AdjustmentSettings,
    BackgroundRemoval,
    FrameGrabber,
    GrabFrameCommand,
    ImageAdjuster,
)
from media_house.shared.concurrency import CancellationToken, JobContext, JobProgress
from media_house.shared.configuration import Environment, load_dotenv_file
from media_house.shared.errors import Err

EXIT_OK, EXIT_FAILED, EXIT_USAGE, EXIT_CANCELLED = 0, 1, 2, 130
MEDIA_SUFFIXES = frozenset(
    {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".mxf", ".mts", ".wav", ".mp3", ".flac"}
    | {".m4a", ".aac", ".ogg", ".opus"}
)
SYMBOL = {
    TaskStatus.SUCCEEDED: "+",
    TaskStatus.REUSED: "=",
    TaskStatus.PARTIAL: "~",
    TaskStatus.FAILED: "x",
    TaskStatus.SKIPPED_DISABLED: "-",
    TaskStatus.SKIPPED_DEPENDENCY: "!",
    TaskStatus.SKIPPED_UNAVAILABLE: "o",
    TaskStatus.CANCELLED: "#",
}
LEGEND = (
    "+ computed   = reused from library   ~ partial   x failed   ! skipped (dependency failed)\n"
    "  o not applicable / capability missing   - not requested   # cancelled"
)


class CoverEntry(BaseModel):
    """Footage to show over named speech (needs ``--script``): from the line that says ``over``
    to the end of the line that says ``until`` (else that line), at most ``seconds``."""

    model_config = ConfigDict(extra="forbid")

    over: str
    footage: Path
    until: str | None = None
    start: float = 0.0
    seconds: float = 8.0
    #: Start this far (source seconds) into the line, and cover at most ``upto`` of it.
    skip: float = 0.0
    upto: float | None = None


class ScreenEntry(BaseModel):
    """A screen recording shown as its page only: ``window`` = x, y, w, h (normalised)."""

    model_config = ConfigDict(extra="forbid")

    footage: Path
    window: tuple[float, float, float, float]


type _Slot = str | int | list[str] | list[list[str]]


class GraphicEntry(BaseModel):
    """A graphic over named speech (``say``). A slot value ``file:PATH`` is imported and passed as
    its library asset id; ``brand:SLOT`` is the asset bound to that brand slot."""

    model_config = ConfigDict(extra="forbid")

    kind: str
    say: str
    slots: dict[str, _Slot] = {}
    variant: str = ""
    occurrence: int = 1
    offset: float = 0.0
    duration: float | None = None
    zone: str = ""
    emphasis: int | None = None


class ThumbnailEntry(BaseModel):
    """The ``[thumbnail]`` table: the video's A/B/C thumbnails (stage ``thumbnail_design``).

    Files are imported into the library (stored once); ``products`` and ``device_product`` are
    names of the ``--product-images`` pictures. Without ``reaction`` the newest picture tagged
    ``reaction`` is used, else the best moment of the analysed footage.
    """

    model_config = ConfigDict(extra="forbid")

    headline: list[str]
    alt_headline: list[str] | None = None
    reaction: Path | None = None
    flip_reaction: bool = False
    products: list[str] | None = None
    logo: Path | None = None
    device_product: str | None = None
    device_price: str | None = None
    device_button: str | None = None
    device_screen: Path | None = None
    badge: str | None = None
    plate: Path | None = None


class RunConfig(BaseModel):
    """The configuration file. Unknown keys are errors, so a typo cannot silently do nothing."""

    model_config = ConfigDict(extra="forbid")

    stages: list[TaskKind] | None = None
    content_uses_video: bool | None = None
    cpu_only: bool | None = None
    allow_model_download: bool | None = None
    transcription_language: str | None = None
    transcription_prompt: str = ""
    gpu_slots: PositiveInt | None = None
    cpu_slots: PositiveInt | None = None
    light_slots: PositiveInt | None = None
    video_analysis_profile: str | None = None
    proxy_profile: str | None = None
    audio_improvement_profile: str | None = None
    video_source_profile: str | None = None
    video_processing_profile: str | None = None
    story_format: str | None = None
    story_llm: bool | None = None
    #: The text of the per-video context file (``--context``), background for the story model.
    story_context: str | None = None
    #: The text of ``--script``: on-screen figure text is grounded in it.
    script_text: str | None = None
    #: Brand slot -> library asset id (``scratch/import_brand_assets.py`` prints them).
    brand_assets: dict[str, str] | None = None
    edit_profile: str | None = None
    edit_target_seconds: float | None = None
    edit_target_hard: bool | None = None
    pacing_profile: str | None = None
    pacing_strategy: str | None = None
    broll_profile: str | None = None
    continuity_profile: str | None = None
    continuity_strictness: float | None = None
    reframing_target: str | None = None
    reframing_resolution: str | None = None
    reframing_profile: str | None = None
    reframing_safe_areas: list[str] | None = None
    reframing_keep_out: list[str] | None = None
    output_format: str | None = None
    output_resolution: str | None = None
    format_profile: str | None = None
    sponsored: bool | None = None
    #: Overlapping voices: the next sentence starts up to this many seconds into the last word of
    #: the one before (technique for fast Shorts; None/0 = off).
    voice_overlap: float | None = None
    #: False: earlier manual cuts of the recording are not carried into this plan.
    carry_overrides: bool | None = None
    #: Plan the graphics with the Opportunity Engine (needs ``--script``).
    opportunities: bool | None = None
    graphics_feel: str | None = None
    #: Overlay VFX style (vfx_engine FX_STYLES: off, clean, cinematic, creator_fun).
    fx_style: str | None = None
    #: overlay categories that are the channel's topic (e.g. ["pyro"] for a fireworks channel)
    fx_topic: list[str] = []
    #: The shop / channel a Short is about (named on screen over the opening and the end).
    brand: str = ""
    brand_url: str = ""
    #: Added to the brief a take makes of itself: the discount code and the address the speaker
    #: names ("Gutscheincode 5MESCYT. Shop: pyroteam-store.de").
    brief_notes: str = ""
    #: The shop recording's capture (shop-capture.json): when each article's page is on screen.
    shop_capture: str = ""
    #: The whole text of ``--script`` (facts table, scenes): the number truth.
    opportunity_script: str | None = None
    graphics_profile: str | None = None
    caption_profile: str | None = None
    transition_profile: str | None = None
    vfx_profile: str | None = None
    sound_profile: str | None = None
    #: Dotted-path overrides, e.g. ``{"music.max_tracks": 1}`` / ``{"punch_in.apply": "never"}``.
    sound_overrides: dict[str, str | int | float | bool | list[str]] | None = None
    vfx_overrides: dict[str, str | int | float | bool | list[str]] | None = None
    layer4_render: bool | None = None
    jump_cut_zoom: float | None = None
    cut_punch: float | None = None
    camera_beat: float | None = None
    #: A Short from the long edit: the best (low, high) seconds highlight only.
    edit_excerpt: tuple[float, float] | None = None
    #: ``narrative`` (default: whole thoughts that follow from one another), ``condensed`` (hook,
    #: every item, verdict) or ``contiguous`` (one stretch).
    edit_excerpt_mode: Literal["narrative", "condensed", "contiguous"] | None = None
    cover: list[CoverEntry] | None = None
    #: Clips the run makes itself before it plans (``derived_clips``): the hook (a second
    #: recording in a window over the talking head, replacing that take in the inputs), the recap
    #: of the earlier part, a firework montage and the shop recording in a window. The last
    #: three are placed as ``interludes`` with their graphics.
    showcase: ShowcaseEntry | None = None
    recap: RecapEntry | None = None
    montage: MontageEntry | None = None
    #: A second montage (a Short's ending: the whole collection again), only covering speech.
    montage_end: MontageEntry | None = None
    screen_card: ScreenCardEntry | None = None
    #: Short-shaped (9:16) channel intro and outro with a mosaic at their opening and closing.
    short_bookends: BookendEntry | None = None
    #: The fireworks overview as a mosaic (a Short's opening) and every product the take says,
    #: shown from the long recordings (covers over its sentences + a fast reel).
    overview: OverviewEntry | None = None
    product_reel: ProductReelEntry | None = None
    #: Where derived clips that are not named in an entry (the intro without its leading black)
    #: are written.
    derived_dir: Path | None = None
    screens: list[ScreenEntry] | None = None
    graphics: list[GraphicEntry] | None = None
    thumbnail: ThumbnailEntry | None = None
    #: Lines to leave out (a slip that cannot be cut around): the line that says the phrase.
    drop: list[str] | None = None
    #: The channel's intro / outro clips (played whole: intro before the greeting).
    intro: Path | None = None
    outro: Path | None = None
    screen_style: str | None = None
    focus_blur: float | None = None
    #: Moving footage under full-frame cards (never shown as B-roll).
    background_footage: Path | None = None
    #: The brochure show (stage ``brochure_stage``): brochure PDFs as "path" or
    #: "path|tag|title", the plate behind the brochure, the retailer's logo, names the brief
    #: knows, extra spellings per name, a preview length, the render folder, the season.
    brochures: list[str] = Field(default_factory=list)
    #: Recordings made later for one spot: file name -> anchor phrase (the recording plays
    #: right after the sentence that says it). Without an entry the file name is read
    #: ("...-nach-balerino-kommen").
    inserts: dict[str, str] = Field(default_factory=dict)
    #: Whole clips with no sentences to edit (a montage, a screen capture, a recap): file path ->
    #: anchor phrase. Each plays untouched right after the sentence that says the phrase.
    interludes: dict[Path, str] = Field(default_factory=dict)
    #: Re-recorded passages: file name -> "first phrase | last phrase" (the sentences from the one
    #: saying the first phrase to the one saying the last leave, the recording plays instead).
    replaces: dict[str, str] = Field(default_factory=dict)
    #: Passages that only go: "first phrase | last phrase" (no replacement recording).
    drops: list[str] = Field(default_factory=list)
    brochure_plate: Path | None = None
    brochure_logo: Path | None = None
    brochure_known_names: list[str] = Field(default_factory=list)
    brochure_aliases: dict[str, list[str]] = Field(default_factory=dict)
    brochure_preview: float | None = None
    brochure_out: Path | None = None
    brochure_era: str = ""
    #: The owner's project folder (``00_kontext`` ... ``06_gfx``) the automatic brief reads.
    project_folder: Path | None = None
    #: The channel's shared brand folder: the intro / outro of EVERY video (one place, always
    #: used; a project's own ``06_gfx`` intro / outro wins). Default: the asset vault's ``brand``.
    channel_dir: Path | None = None
    #: ``false``: no automatic brief (only the hand entries above).
    auto_brief: bool | None = None
    #: Attempts at a Short: after one fails the quality gate, its remedies plan the next.
    gate_iterations: int | None = None
    resolve_auto_grade: bool | None = None
    timeline_derivatives: str | None = None
    timeline_conflict_policy: str | None = None
    timeline_fit: str | None = None
    timeline_full_rebuild: bool | None = None
    resolve_policy: str | None = None
    resolve_project: str | None = None
    resolve_adopt_project: bool | None = None
    resolve_allow_switch: bool | None = None
    resolve_captions: str | None = None
    resolve_render_profile: str | None = None
    mix_profile: str | None = None
    mix_delivery: str | None = None
    #: ``local`` (in-process model) or a key of ``LLM_PROVIDERS``; used with ``story_llm``.
    llm_provider: str | None = None
    llm_model: str | None = None
    #: ``local`` (WhisperX) or ``groq`` (uploads the audio).
    transcription_engine: str | None = None
    transcription_model: str | None = None
    #: Consent that audio/text may leave this machine. Required by every remote engine.
    allow_remote_ai: bool | None = None


class ConsoleObserver:
    """Live progress lines. Calls arrive from several threads, so printing is serialised."""

    def __init__(self, verbose: bool) -> None:
        self._verbose = verbose
        self._lock = threading.Lock()

    def task_started(self, task_id: object, lane: Lane) -> None:
        self._say(f"  > start   {task_id}  [{lane.value}]")

    def task_progress(self, task_id: object, progress: JobProgress) -> None:
        if self._verbose and progress.message:
            self._say(f"      {task_id}: {progress.message}")

    def task_finished(self, record: TaskRecord) -> None:
        status = record.result.status
        via = " (pre-flight)" if record.preflight_hit else ""
        self._say(
            f"  {SYMBOL[status]} {status.value:<19} {record.id}  {record.run_seconds:6.1f}s{via}"
            + (f"  {record.result.detail}" if record.result.detail else "")
        )

    def _say(self, text: str) -> None:
        with self._lock:
            print(text, flush=True)


def parse_stages(text: str) -> list[TaskKind]:
    """Stage names, comma separated; ``layer4`` stands for every Layer 4 stage."""
    names = [n.strip() for n in text.split(",") if n.strip()]
    try:
        return [
            kind
            for n in names
            for kind in (sorted(LAYER4_STAGES) if n == "layer4" else [TaskKind(n)])
        ]
    except ValueError as exc:
        valid = ", ".join(k.value for k in TaskKind)
        raise argparse.ArgumentTypeError(f"{exc}. Valid stages: {valid}, layer4") from exc


def positive(text: str) -> int:
    try:
        value = int(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"{text!r} is not a whole number") from exc
    if value < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return value


def load_config(path: Path | None) -> RunConfig:
    if path is None:
        return RunConfig()
    try:
        raw = path.read_bytes()
        data: Any = tomllib.loads(raw.decode()) if path.suffix == ".toml" else json.loads(raw)
        return RunConfig.model_validate(data)
    except (OSError, ValueError, ValidationError) as exc:  # tomllib/json errors are ValueErrors
        raise argparse.ArgumentTypeError(f"configuration {path}: {exc}") from exc


_GOPRO_NAME = re.compile(r"^G[HX](\d{2})(\d{4})$", re.IGNORECASE)


def recording_order(path: Path) -> tuple[str, int, str]:
    """Name order, except that the chapters of one GoPro recording stay together: GX01 2010,
    GX02 2010, GX03 2010 are ONE take that the camera cut into 4 GB pieces, so they come before
    the next recording (GX01 2012) and not after every first chapter."""
    found = _GOPRO_NAME.match(path.stem.rsplit("_", 1)[-1])
    if found is None:
        return (str(path.parent), 0, path.name)
    return (str(path.parent), int(found.group(2)), found.group(1))


def collect_inputs(inputs: Sequence[Path]) -> tuple[list[Path], list[str]]:
    files: list[Path] = []
    problems: list[str] = []
    for item in inputs:
        if item.is_dir():
            found = sorted(
                (p for p in item.rglob("*") if p.suffix.lower() in MEDIA_SUFFIXES),
                key=recording_order,
            )
            if not found:
                problems.append(f"{item}: no media files found")
            files.extend(found)
        elif item.is_file():
            files.append(item)
        else:
            problems.append(f"{item}: does not exist")
    return files, problems


def write_json_atomically(path: Path, data: object) -> None:
    """Write beside the target, then rename: a reader never sees half a report."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        temporary.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the Media-House analysis pipeline.")
    add = parser.add_argument
    add(
        "--input",
        "-i",
        action="append",
        type=Path,
        default=[],
        help="file or directory (repeatable)",
    )
    add("--asset-id", action="append", default=[], help="asset already in the library (repeatable)")
    add(
        "--home",
        type=Path,
        default=Path.home() / ".media_house_scratch" / "pipeline",
        help="application home: library, caches, logs",
    )
    add("--output", "-o", type=Path, help="directory for the JSON report (report.json)")
    add("--report-json", type=Path, help="exact path of the JSON report (wins over --output)")
    add("--config", type=Path, help="TOML or JSON settings file")
    add(
        "--stages",
        type=parse_stages,
        help="comma separated; default: " + ",".join(sorted(k.value for k in DEFAULT_STAGES)),
    )
    add("--all", action="store_true", help="every stage, including proxy and improvement")
    add(
        "--content-uses-video",
        action="store_true",
        default=None,
        help="content analysis waits for video analysis and uses it",
    )
    add(
        "--cpu-only",
        action="store_true",
        default=None,
        help="never use the GPU (audio, video and content models run on the CPU)",
    )
    add(
        "--allow-model-download",
        action="store_true",
        default=None,
        help="video analysis may download a missing model once (pinned checksum); off by default",
    )
    add(
        "--language",
        dest="transcription_language",
        help="pin the transcription language (ISO code such as de); default: auto-detect",
    )
    add(
        "--transcription-prompt",
        help="names the recogniser must spell right, e.g. 'Pyrounion, Röder Feuerwerk' (Whisper's initial prompt)",
    )
    add(
        "--story-format",
        help="story format to plan for (generic, review, tutorial, interview, short ...)",
    )
    add(
        "--story-llm",
        action="store_true",
        default=None,
        help="let a local language model reword the story plan (grounded; off = deterministic)",
    )
    add(
        "--context",
        type=Path,
        help="the per-video context (pipeline-context.md of a Brief-to-Cut project): background "
        "text the story model reads; with --story-llm only",
    )
    add(
        "--llm-provider",
        choices=["local", *LLM_PROVIDERS],
        help="model behind --story-llm: local (default, in-process) or a served/hosted provider",
    )
    add("--llm-model", help="model id at --llm-provider (required for every provider but local)")
    add(
        "--transcription-engine",
        choices=["local", "groq"],
        help="local = WhisperX on this machine (default); groq = UPLOADS the audio to Groq",
    )
    add("--transcription-model", help="model for --transcription-engine groq")
    add(
        "--allow-remote-ai",
        action="store_true",
        default=None,
        help="consent that client audio/text may be sent to the chosen remote AI provider (NDA!)",
    )
    add(
        "--edit-profile",
        help="editing profile for --stages edit_plan (talking_head, tutorial, documentary, short ...)",
    )
    add(
        "--edit-target",
        dest="edit_target_seconds",
        type=float,
        help="target length of the edit in seconds (an upper bound; a preference unless --edit-target-hard)",
    )
    add(
        "--pacing-profile",
        help="pacing profile (talking_head, tutorial, documentary, shorts_reels ...); default: by story format",
    )
    add(
        "--broll-profile",
        help="B-roll profile for --stages broll (tutorial, documentary, product_review ...); default: by story format",
    )
    add(
        "--continuity-profile",
        help="continuity profile for --stages continuity (cinematic_dialogue, talking_head ...)",
    )
    add(
        "--continuity-strictness",
        type=float,
        help="0.5 lenient .. 1.5 strict (default 1.0)",
    )
    add(
        "--reframe-target",
        dest="reframing_target",
        help="output shape for --stages reframing: 9:16, 16:9, 1:1 or any W:H (no default: a crop "
        "means nothing without one)",
    )
    add(
        "--reframe-resolution",
        dest="reframing_resolution",
        help="output size in pixels, WIDTHxHEIGHT (default: the standard size of the target)",
    )
    add(
        "--reframe-profile",
        dest="reframing_profile",
        help="reframing profile (talking_head, interview_podcast, shorts_reels, cinematic ...); "
        "default: by story format",
    )
    add(
        "--reframe-safe-area",
        dest="reframing_safe_areas",
        action="append",
        help="a reserved rectangle of the OUTPUT picture, NAME=x0,y0,x1,y1 in 0-1 (repeatable; "
        "none is assumed)",
    )
    add(
        "--reframe-keep-out",
        dest="reframing_keep_out",
        action="append",
        help="a colour of the SOURCE picture that must not be visible (a set's wall): green, blue, "
        "red, or NAME=hue_min-hue_max[,min_saturation,min_value] (repeatable). The reframing "
        "crops in until it is gone and keeps the subject inside; with no --reframe-target the "
        "output format is the target",
    )
    add(
        "--pacing-strategy",
        choices=["concise", "balanced", "detailed", "high_energy", "cinematic"],
        help="how tight the pacing recommendations are (default balanced)",
    )
    add(
        "--edit-target-hard",
        action="store_true",
        default=None,
        help="treat --edit-target as a hard constraint",
    )
    add(
        "--output-format",
        dest="output_format",
        choices=["16:9", "9:16", "1:1"],
        help="delivery shape of every Layer 4 plan (default: the reframing target, else the "
        "format profile's own shape)",
    )
    add(
        "--output-resolution",
        dest="output_resolution",
        help="delivery size in pixels, WIDTHxHEIGHT (default: the standard size of the shape)",
    )
    add(
        "--format-profile",
        dest="format_profile",
        help="channel format profile (generic, ranking, brochure_review, shopping_tour, unboxing, "
        "compilation, nye_uncut, shorts_meme, shorts_haul, shorts_product_test, shorts_versus); "
        "default: by story format, then output shape",
    )
    add(
        "--sponsored",
        action="store_true",
        default=None,
        help='a sponsored video: the mandatory "Werbung" label is planned',
    )
    add(
        "--overlap-voices",
        dest="voice_overlap",
        nargs="?",
        type=float,
        const=0.3,
        default=None,
        metavar="SECONDS",
        help="overlapping voices (fast creator style): the next sentence starts while the last "
        "word of the one before still rings out, by at most SECONDS (default 0.3); every word "
        "stays understandable, off by default",
    )
    add(
        "--opportunities",
        action="store_true",
        default=None,
        help="plan graphics over the whole timeline with the Opportunity Engine (needs --script)",
    )
    add(
        "--graphics-feel",
        choices=("comic", "clean"),
        help="look of the information graphics: comic (default) or clean (hairline cards)",
    )
    for module in ("graphics", "caption", "transition", "vfx", "sound"):
        add(
            f"--{module}-profile",
            dest=f"{module}_profile",
            help=f"{module} profile (default: mapped from the format profile)",
        )
    add(
        "--brand-asset",
        dest="brand_asset",
        action="append",
        default=[],
        metavar="SLOT=ASSET_ID",
        help="bind a brand slot (wolf_mascot, fire_plate ...) to a library asset (repeatable)",
    )
    add(
        "--no-render",
        dest="layer4_render",
        action="store_false",
        default=None,
        help="Layer 4 plans only: render no graphics, captions, overlays, VFX clips or stem",
    )
    add(
        "--timeline-derivatives",
        dest="timeline_derivatives",
        choices=("original", "prefer_improved"),
        help="which version of a recording the timeline points at (default: original)",
    )
    add(
        "--timeline-conflict-policy",
        dest="timeline_conflict_policy",
        choices=("preserve", "replace", "review"),
        help="when a new specification changes what a person changed (default: review)",
    )
    add(
        "--timeline-fit",
        dest="timeline_fit",
        choices=("contain", "cover", "stretch", "none"),
        help="how a source of another shape meets the frame (default: contain)",
    )
    add(
        "--resolve-policy",
        dest="resolve_policy",
        choices=(
            "create_new",
            "update_managed_elements",
            "preserve_manual_edits",
            "require_conflict_review",
            "full_rebuild_with_backup",
        ),
        help="what may be done to a Resolve project that already has work (default: "
        "require_conflict_review)",
    )
    add(
        "--mix-profile",
        dest="mix_profile",
        choices=("generic", "talking_head", "tutorial", "product_demo", "cinematic"),
        help="how the audio buses are balanced and processed (default: from the creator identity)",
    )
    add(
        "--mix-delivery",
        dest="mix_delivery",
        choices=("youtube", "shorts", "social", "broadcast_r128"),
        help="loudness, true peak and format the mix must meet (default: youtube)",
    )
    add("--resolve-project", dest="resolve_project", help="name of the Resolve project")
    add("--resolve-lib", dest="resolve_lib", type=Path, help="Resolve's fusionscript library")
    add("--resolve-api", dest="resolve_api", type=Path, help="Resolve's Developer/Scripting folder")
    add(
        "--resolve-adopt-project",
        dest="resolve_adopt_project",
        action="store_true",
        default=None,
        help="use a Resolve project of that name that Media House did not make",
    )
    add(
        "--resolve-allow-switch",
        dest="resolve_allow_switch",
        action="store_true",
        default=None,
        help="save and leave the project that is open in Resolve if it is another one",
    )
    add(
        "--resolve-captions",
        dest="resolve_captions",
        choices=("rendered", "rendered_with_editable_cues"),
        help="also import the caption cues as a subtitle file, to correct words in Resolve",
    )
    add(
        "--resolve-render",
        dest="resolve_render_profile",
        choices=("youtube", "master"),
        help="render the verified timeline with Resolve and check the file",
    )
    add(
        "--timeline-full-rebuild",
        dest="timeline_full_rebuild",
        action="store_true",
        default=None,
        help="rebuild every element of the timeline instead of carrying over unchanged ones",
    )
    add("--gpu-slots", type=positive, help="tasks that may use the GPU lane at once (default 1)")
    add("--cpu-slots", type=positive, help="tasks that may use the CPU lane at once (default 2)")
    add(
        "--light-slots", type=positive, help="tasks that may use the light lane at once (default 4)"
    )
    add(
        "--max-workers",
        type=positive,
        help="most tasks running at once across all lanes (1 = one at a time)",
    )
    add("--dry-run", action="store_true", help="show the execution graph; import and run nothing")
    add(
        "--script",
        type=Path,
        help="with --project: a scripted transcript (## S01 ... SPRECHTEXT:). The recordings are "
        "ordered by the scene they speak (stored transcripts needed: run the analysis first); "
        "recordings that speak no script line stay out of the story (B-roll still finds them); "
        "speech the script excludes (approval-gated, unfilled {SLOT}) is cut",
    )
    add(
        "--clip",
        action="append",
        default=[],
        help="a third-party video by URL: 'URL|start|end|name|anchor phrase or end' (seconds; the name keeps it "
        "in the asset vault with its creator as credit and reuses it next time; it plays right after "
        "the sentence that says the anchor phrase, with a small creator credit)",
    )
    add(
        "--cover-clip",
        action="append",
        default=[],
        help="a kept vault clip over the sentence that says a phrase, the voice playing on: "
        "'vault name|phrase said|footage start|seconds' (the creator credit chip shows with it)",
    )
    add(
        "--cut-word",
        action="append",
        default=[],
        help="a spoken word to cut out, the first time it is said (a false start such as 'erwerblich,')",
    )
    add(
        "--patch",
        type=Path,
        help="the owner's fixes to a finished Short: a JSON file {'graphics': [{'at': 30.0, 'drop': true}, "
        "{'at': 31.2, 'add': {'component': 'stamp_slam', 'spec': {'text': 'AB 18'}}}]} at TIMELINE "
        "seconds of the last render; only those graphics change, everything else is reused",
    )
    add(
        "--gate-iterations",
        type=int,
        help="how many times the Short is rendered again while the gate still fails (default 3; "
        "1 for a quick fix run)",
    )
    add(
        "--product-images",
        type=Path,
        help="a folder of product pictures named after the product (pure-impact.png -> 'Pure "
        "Impact'): a section that speaks the name shows that picture on its product card/sticker",
    )
    add(
        "--show-images",
        type=Path,
        action="append",
        default=[],
        help="a folder of pictures (logos, packshots) shown whenever their brand or product is "
        "named (repeatable; the project's *_pck and *_gfx folders and the asset vault are used "
        "anyway)",
    )
    add(
        "--brochure",
        action="append",
        default=[],
        help="a brochure PDF for the brochure show (stage brochure_stage), as PATH or "
        "PATH|TAG|TITLE|CUE,CUE (cues: words naming it, e.g. its region; repeatable; the order is the order the brochures are presented in)",
    )
    add(
        "--no-vault",
        action="store_true",
        help="do not use the asset vault (~/Documents/MediaHouseAssets/library) for showcases",
    )
    add(
        "--project",
        action="store_true",
        help="all inputs, in the order given (a folder: sorted by name), make ONE video; the first "
        "recording is the anchor the story, edit and every later stage are planned on",
    )
    add("--verbose", "-v", action="store_true", help="show per-task progress messages and facts")
    return parser


def _shop_pages(path: str) -> tuple[tuple[str, float, float], ...]:
    """(article name, first, last second its page is on screen) from a shop capture file."""
    if not path:
        return ()
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return tuple(
        (str(p["name"]), float(p["page_seen"][0]), float(p["page_seen"][1]))
        for p in data.get("products", [])
        if isinstance(p.get("page_seen"), list) and len(p["page_seen"]) == 2
    )


def parse_resolution(
    text: str | None, flag: str = "--reframe-resolution"
) -> tuple[int, int] | None:
    if text is None:
        return None
    width, _, height = text.lower().partition("x")
    if not (width.isdigit() and height.isdigit()):
        raise SystemExit(f"{flag} wants WIDTHxHEIGHT, not {text!r}")
    return int(width), int(height)


def parse_safe_areas(texts: Sequence[str] | None) -> tuple[SafeArea, ...]:
    areas = []
    for text in texts or ():
        name, _, numbers = text.partition("=")
        try:
            x0, y0, x1, y1 = (float(n) for n in numbers.split(","))
        except ValueError:
            raise SystemExit(f"--reframe-safe-area wants NAME=x0,y0,x1,y1, not {text!r}") from None
        areas.append(SafeArea(name or "area", x0, y0, x1, y1))
    return tuple(areas)


def parse_keep_out(texts: Sequence[str] | None) -> tuple[KeepOut, ...]:
    rules = []
    for text in texts or ():
        if text in KEEP_OUT_PRESETS:
            rules.append(KEEP_OUT_PRESETS[text])
            continue
        name, _, numbers = text.partition("=")
        parts = numbers.replace("-", ",").split(",")
        try:
            hue_min, hue_max, *rest = (float(p) for p in parts)
            rules.append(KeepOut(name, hue_min, hue_max, *rest[:2]))
        except (ValueError, TypeError):
            presets = ", ".join(KEEP_OUT_PRESETS)
            raise SystemExit(
                f"--reframe-keep-out wants {presets} or NAME=hue_min-hue_max[,sat,val], not {text!r}"
            ) from None
    return tuple(rules)


def import_product_images(
    app: Application,
    folder: Path,
    settings: StageSettings,
    script: Path | None = None,
    cut_all: bool = False,
) -> StageSettings:
    """Import every picture of the folder (stored once) and name it after its file. With a
    script, every product its fact tables name gets a full-screen intro and data card (its
    picture cut out by the library's own cut-out operation, reused when stored). ``cut_all``
    (a take without a script): every picture is cut out, the take names the facts."""
    library = app.container.resolve(MediaLibrary)
    named: list[tuple[str, str]] = []
    for path in sorted(folder.iterdir()):
        if path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
            continue
        imported = library.import_file(path)
        if isinstance(imported, Err):
            print(f"  ! {path.name}: {imported.error.user_message}")
            continue
        name = " ".join(w.capitalize() for w in path.stem.replace("_", "-").split("-") if w)
        named.append((name, imported.value.asset.id))
    print(f"product pictures: {', '.join(n for n, _ in named) or 'none'}")
    cards: list[tuple[str, str, tuple[tuple[str, str], ...]]] = []
    if script is not None or cut_all:
        rows = (
            fact_rows(script.read_text(encoding="utf-8"), [n for n, _ in named])
            if script is not None
            else {n: () for n, _ in named}
        )
        adjuster = app.container.resolve(ImageAdjuster)
        for name, asset_id in named:
            if name not in rows:
                continue
            cut = adjuster.execute(
                AdjustImageCommand(source_asset_id=asset_id, settings=PACKSHOT_CUT),
                JobContext.detached(),
            )
            if isinstance(cut, Err):
                print(f"  ! {name}: no cut-out ({cut.error.user_message})")
                continue
            cards.append((name, cut.value.asset.id, rows[name]))
        print(f"product cards: {', '.join(n for n, _, _ in cards) or 'none'}")
    print()
    return dataclasses.replace(settings, product_images=tuple(named), product_cards=tuple(cards))


_PICTURES = {".png", ".jpg", ".jpeg", ".webp"}
#: A product picture is one solid object (holes filled, a lost white lid recovered).
PACKSHOT_CUT = AdjustmentSettings(background_removal=BackgroundRemoval(solid=True))


def import_show_pictures(
    app: Application,
    settings: StageSettings,
    folder: Path | None,
    extra: Sequence[Path],
    *,
    use_vault: bool,
    script: Path | None,
    output: Path | None,
) -> StageSettings:
    """Every picture that may be SHOWN when its brand or product is named: the asset vault's
    logos and packshots, the project's packshots (cut-outs), its logos (``*_gfx``) and any extra
    folder. Pictures are cut out once by the library (reused when stored); a transparent PNG
    logo is used as it is. Also prints which project files the vault recommends keeping."""
    library = app.container.resolve(MediaLibrary)
    adjuster = app.container.resolve(ImageAdjuster)
    vault = app.container.resolve(AssetVault)

    def cut(asset_id: str, keep: bool, solid: bool = False) -> str:
        if keep:
            return asset_id
        settings = PACKSHOT_CUT if solid else AdjustmentSettings()
        made = adjuster.execute(
            AdjustImageCommand(source_asset_id=asset_id, settings=settings), JobContext.detached()
        )
        return made.value.asset.id if not isinstance(made, Err) else asset_id

    shows: dict[tuple[str, str, bool], ShowPicture] = {}

    def keep(p: ShowPicture) -> None:
        shows.setdefault((fold(p.entity), p.era, p.logo), p)

    # the project's own pictures first: they show THIS season (era 9999 = newest)
    for name, cut_id, _ in settings.product_cards:
        keep(ShowPicture(entity=name, image=cut_id, era="9999"))
    for name, asset_id in settings.product_images:
        if (fold(name), "9999", False) not in shows:
            keep(ShowPicture(entity=name, image=cut(asset_id, False, solid=True), era="9999"))
    dirs = [*extra]
    if folder is not None:
        dirs += [d for d in sorted(folder.iterdir()) if d.is_dir() and d.name.endswith("_gfx")]
    for d in dirs:
        for path in sorted(d.iterdir()):
            if path.suffix.lower() not in _PICTURES:
                continue
            imported = library.import_file(path)
            if isinstance(imported, Err):
                continue
            entity, brand = split_brand(entity_of_file(path.stem))
            logo = "logo" in path.stem.casefold() or d.name.endswith("_gfx")
            aliases = tuple(
                a
                for a in (
                    brand and f"{brand} {entity}",
                    entity.split()[0] if logo and len(entity.split()) > 1 else "",
                )
                if a
            )
            png = path.suffix.lower() == ".png"
            keep(
                ShowPicture(
                    entity=entity,
                    image=cut(imported.value.asset.id, logo and png),
                    aliases=aliases,
                    logo=logo,
                    era="" if logo else "9999",
                )
            )
    if use_vault:
        ids = vault.sync()
        for e in vault.entries():
            if e.kind not in SHOWABLE or e.key not in ids:
                continue
            logo = e.kind is VaultKind.LOGO
            keep(
                ShowPicture(
                    entity=e.entity,
                    image=cut(ids[e.key], logo and e.file.endswith(".png")),
                    aliases=e.aliases,
                    logo=logo,
                    era=e.era,
                )
            )
    print(f"show pictures: {len(shows)} ({', '.join(sorted(p.entity for p in shows.values()))})")
    stills: list[StillPicture] = []
    if folder is not None:
        reader = app.container.resolve(ReadStillText)
        arc = [d for d in sorted(folder.iterdir()) if d.is_dir() and d.name.endswith("_arc")]
        for d in arc:
            for path in sorted(d.iterdir()):
                if path.suffix.lower() not in _PICTURES:
                    continue
                imported = library.import_file(path)
                if isinstance(imported, Err):
                    continue
                asset_id = imported.value.asset.id
                read = reader.execute(asset_id)
                texts = (
                    tuple((t.text, t.x, t.y, t.w, t.h) for t in read.value if t.score >= 0.6)
                    if not isinstance(read, Err)
                    else ()
                )
                stills.append(StillPicture(f"still:{path.stem}", asset_id, path.stem, texts))
        print(f"stills: {len(stills)} read ({sum(1 for x in stills if x.texts)} with text)")
    if folder is not None:
        text = script.read_text(encoding="utf-8") if script is not None else ""
        recs = [
            r
            for r in vault.recommend(folder, text=text)
            if r.score >= 0.55 and r.status in {"new", "new_version"}
        ]
        if recs:
            print(
                f"asset vault: {len(recs)} files recommended for long-term keeping "
                f'(scripts/asset_vault.py recommend "{folder}" --accept):'
            )
            for r in recs[:12]:
                print(
                    f"  {r.score:.2f} {r.kind.value:9} {r.entity:26} {Path(r.candidate.path).name}"
                )
        if output is not None:
            output.mkdir(parents=True, exist_ok=True)
            (output / "vault_recommendations.json").write_text(
                json.dumps(
                    [
                        {
                            "file": r.candidate.path,
                            "kind": r.kind.value,
                            "entity": r.entity,
                            "era": r.era,
                            "score": r.score,
                            "status": r.status,
                            "reasons": list(r.reasons),
                        }
                        for r in recs
                    ],
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
    print()
    return dataclasses.replace(settings, show_pictures=tuple(shows.values()), stills=tuple(stills))


#: Project folders (``04_arc``) whose recordings are footage to cover with, even when they carry
#: speech (a screen recording of somebody else's video): never takes of the script.
_NOT_SPEAKING = frozenset({"arc", "scr", "bg", "gfx"})


def conform_to_script(
    app: Application,
    files: list[Path],
    script_path: Path,
    settings: StageSettings,
    cover: list[CoverEntry],
    drop: list[str] | None = None,
) -> tuple[list[Path], StageSettings]:
    """Order the recordings by the script scene they speak and collect the excluded speech. Reads
    stored transcripts only; a recording without one is left out and named."""
    script = parse_script(script_path.read_text(encoding="utf-8"))
    library = app.container.resolve(MediaLibrary)
    catalog = app.container.resolve(AudioCatalog)
    by_id: dict[str, Path] = {}
    lines: list[TranscriptLine] = []
    for path in files:
        imported = library.import_file(path)
        if isinstance(imported, Err):
            print(f"  ! {path.name}: {imported.error.user_message}")
            continue
        asset_id = imported.value.asset.id
        stored = catalog.latest(asset_id)
        if isinstance(stored, Err) or stored.value is None:
            print(f"  ! {path.name}: no stored transcript (run the analysis first)")
            continue
        by_id[asset_id] = path
        if path.parent.name.casefold().rpartition("_")[2] in _NOT_SPEAKING:
            continue  # archive, screen and background footage never speak a script line
        lines += sentence_lines(
            asset_id,
            [(w.raw_word, w.start, w.end) for w in stored.value[0].transcript.words],
        )
    result = conform(script, lines, list(by_id))
    print(f"script: {len(script.scenes)} scenes, {len(script.sentences)} sentences")
    for asset_id in result.order:
        scenes = sorted(
            {m.scene_id for m in result.matches if m.line.asset_id == asset_id and m.scene_id},
            key=lambda sid: int(sid[1:]),
        )
        print(f"  {by_id[asset_id].name}: {', '.join(scenes) or 'speaks no script line'}")
    for m in result.excluded:
        print(
            f"  - cut {by_id[m.line.asset_id].name} {m.line.start:.1f}-{m.line.end:.1f}s "
            f"({m.exclusion.value}, match {m.score})"
        )
    for take in result.rejected:
        print(
            f"  - cut {by_id[take.line.asset_id].name} {take.line.start:.1f}-{take.line.end:.1f}s "
            f"({take.reason}): {take.line.text[:70]}"
        )
    if result.missing_scenes:
        print(f"  ! no recording speaks: {', '.join(result.missing_scenes)}")
    print()
    placed = [by_id[a] for a in result.order if a not in result.unplaced]
    excluded = tuple(
        ExcludedSpeech(m.line.asset_id, m.line.start, m.line.end, f"script: {m.exclusion.value}")
        for m in result.excluded
    ) + tuple(
        ExcludedSpeech(t.line.asset_id, t.line.start, t.line.end, t.reason, t.retake)
        for t in result.rejected
    )
    for phrase in drop or []:
        line = _line_saying(lines, phrase)
        if line is None:
            print(f"  ! drop: nobody says {phrase!r}")
            continue
        print(
            f"  - cut {by_id[line.asset_id].name} {line.start:.1f}-{line.end:.1f}s (dropped): {line.text[:70]}"
        )
        excluded += (
            ExcludedSpeech(line.asset_id, line.start, line.end, f"owner: drop {phrase!r}"),
        )
    wishes = cover_wishes(library, lines, cover, by_id)
    return placed, dataclasses.replace(settings, excluded_speech=excluded, cover_wishes=wishes)


def thumbnail_settings(
    app: Application, settings: StageSettings, entry: ThumbnailEntry | None
) -> StageSettings:
    """Import the thumbnail pictures and hand the brief to the ``thumbnail_design`` stage."""
    if entry is None:
        return settings
    library = app.container.resolve(MediaLibrary)

    def picture(path: Path | None, tags: tuple[str, ...] = ()) -> str | None:
        if path is None:
            return None
        imported = library.import_file(path, tags=tags)
        if isinstance(imported, Err):
            sys.exit(f"thumbnail: {path}: {imported.error.user_message}")
        if tags:
            library.add_tags(imported.value.asset.id, tags)  # a stored duplicate joins too
        return imported.value.asset.id

    def plate(path: Path | None) -> str | None:
        """A picture as it is; a clip (the vault's fireworks plates are footage): its middle
        frame, grabbed and stored by the library's own frame grabber."""
        asset_id = picture(path)
        if (
            path is None
            or asset_id is None
            or path.suffix.lower() not in MEDIA_SUFFIXES - _PICTURES
        ):
            return asset_id
        stored = library.get(asset_id)
        length = stored.value.duration_seconds if not isinstance(stored, Err) else None
        middle = Fraction(str(length or 2.0)) / 2
        grabbed = app.container.resolve(FrameGrabber).execute(
            GrabFrameCommand(
                video_asset_id=asset_id, source_time=Rational(middle.numerator, middle.denominator)
            ),
            JobContext.detached(),
        )
        if isinstance(grabbed, Err):
            sys.exit(f"thumbnail: {path}: no still ({grabbed.error})")
        return grabbed.value.asset.id

    print(f"thumbnail: {' / '.join(entry.headline)}")
    return dataclasses.replace(
        settings,
        thumbnail_headline=tuple(entry.headline),
        thumbnail_alt_headline=tuple(entry.alt_headline or ()),
        thumbnail_reaction=picture(entry.reaction, ("reaction",)),
        thumbnail_flip_reaction=entry.flip_reaction,
        thumbnail_products=tuple(entry.products or ()),
        thumbnail_logo=picture(entry.logo),
        thumbnail_device_product=entry.device_product,
        thumbnail_device_price=entry.device_price,
        thumbnail_device_button=entry.device_button,
        thumbnail_device_screen=picture(entry.device_screen),
        thumbnail_badge=entry.badge,
        thumbnail_plate=plate(entry.plate),
    )


def brief_graphics(
    app: Application,
    settings: StageSettings,
    screens: list[ScreenEntry],
    graphics: list[GraphicEntry],
    intro: Path | None = None,
    outro: Path | None = None,
    background: Path | None = None,
    inserts: Sequence[tuple[Path, str]] = (),
    replaces: Sequence[tuple[Path | None, str, str]] = (),
    interludes: Mapping[Path, str] | None = None,
) -> StageSettings:
    """Screen windows and the brief's graphics, with their files as library asset ids."""
    library = app.container.resolve(MediaLibrary)
    brand = dict(settings.brand_assets)

    def asset(path: Path) -> str | None:
        imported = library.import_file(path.expanduser())
        if isinstance(imported, Err):
            print(f"  ! {path}: {imported.error.user_message}")
            return None
        return imported.value.asset.id

    windows = []
    for screen in screens:
        if (asset_id := asset(screen.footage)) is not None:
            windows.append((asset_id, *screen.window))

    def slot(value: _Slot) -> SlotValue:
        if isinstance(value, list):
            return tuple(  # type: ignore[return-value]
                tuple(v) if isinstance(v, list) else slot(v) for v in value
            )
        if isinstance(value, str) and value.startswith("file:"):
            return asset(Path(value[5:])) or value
        if isinstance(value, str) and value.startswith("brand:"):
            return brand.get(value[6:], value)
        return value

    wishes = tuple(
        GraphicWish(
            kind=g.kind,
            say=g.say,
            slots=tuple((k, slot(v)) for k, v in sorted(g.slots.items())),
            variant=g.variant,
            occurrence=g.occurrence,
            offset=g.offset,
            duration=g.duration,
            zone=g.zone,
            emphasis=g.emphasis,
        )
        for g in graphics
    )
    if windows or wishes:
        print(f"brief: {len(windows)} screen window(s), {len(wishes)} graphic(s)")
    return dataclasses.replace(
        settings,
        screen_windows=tuple(sorted(windows)),
        graphic_wishes=wishes,
        intro_asset_id=asset(intro) if intro is not None else None,
        outro_asset_id=asset(outro) if outro is not None else None,
        background_footage=asset(background) if background is not None else None,
        edit_inserts=tuple(
            (a, phrase) for path, phrase in inserts if (a := asset(path)) is not None
        ),
        edit_interludes=tuple(
            (a, phrase)
            for path, phrase in (interludes or {}).items()
            if (a := asset(path)) is not None
        ),
        edit_replaces=tuple(
            ("" if path is None else a, first, last)
            for path, first, last in replaces
            if path is None or (a := asset(path)) is not None
        ),
    )


#: A recording named for its spot ("...-muss-nach-balerino-kommen-...", "direkt-nach-seite-11-
#: also-nach-double-crusher-..."): the anchor is the last "nach-<words>" before a filler word.
_INSERT_NAME = re.compile(r"nach-([a-z0-9-]+?)-(?:kommen|also|das|regional|info|rein)\b")


def clip_inserts(
    app: Application, settings: StageSettings, specs: Sequence[str], files: list[Path]
) -> StageSettings:
    """Third-party clips by URL ('URL|start|end|name|anchor phrase'): fetched, cut and kept in the
    asset vault with the creator as credit (a kept one with the same name is reused), added to the
    run's recordings and placed after the anchor phrase."""
    if not specs:
        return settings
    vault = app.container.resolve(AssetVault)
    library = app.container.resolve(MediaLibrary)
    inserts = list(settings.edit_inserts)
    credited = list(settings.clip_credits)
    for spec in specs:
        url, start, end, name, anchor = ([*spec.split("|"), "", "", "", ""] + [""])[:5]
        entry = next(
            (e for e in vault.entries() if name and e.entity.casefold() == name.strip().casefold()),
            None,
        )
        if entry is None:
            made = vault.add_clip(
                url.strip(),
                entity=name.strip() or url.strip(),
                start=float(start) if start.strip() else None,
                end=float(end) if end.strip() else None,
            )
            if isinstance(made, Err):
                print(f"  ! clip {url}: {made.error.user_message}")
                continue
            entry = made.value
        path = vault.root / entry.file
        imported = library.import_file(path)
        if isinstance(imported, Err):
            print(f"  ! clip {path.name}: {imported.error.user_message}")
            continue
        asset_id = imported.value.asset.id
        inspect_extra(app, asset_id)
        if anchor.strip() and anchor.strip() != "end":
            files.append(path)  # a clip with speech: placed after the sentence saying the anchor
            inserts.append((asset_id, anchor.strip()))
        else:
            # a clip without speech (fireworks, a sound check) plays whole, after the last sentence
            settings = dataclasses.replace(settings, outro_asset_id=asset_id)
        if entry.credit:
            credited.append((asset_id, entry.credit))
        print(
            f"clip: {entry.entity} (credit: {entry.credit or '-'}), after '{anchor.strip() or 'end'}'"
        )
    return dataclasses.replace(settings, edit_inserts=tuple(inserts), clip_credits=tuple(credited))


def inspect_extra(app: Application, asset_id: str) -> None:
    """Probe a kept clip the run places but does not take as an input (an outro, a cover): its
    frame rate and size are what the timeline cuts it by (a 60 fps clip cut by 29.97 fps frame
    counts played for half its time)."""
    result = app.container.resolve(MediaInspector).execute(
        InspectMediaCommand(asset_id), JobContext.detached()
    )
    if isinstance(result, Err):
        print(f"  ! inspect {asset_id[:8]}: {result.error.user_message}")


def cover_clips(app: Application, settings: StageSettings, specs: Sequence[str]) -> StageSettings:
    """Kept vault clips as covers over the sentence that says their phrase (credit chip too)."""
    if not specs:
        return settings
    vault = app.container.resolve(AssetVault)
    library = app.container.resolve(MediaLibrary)
    covers = list(settings.cover_clips)
    emotions = list(settings.cover_emotions)
    credited = list(settings.clip_credits)
    for spec in specs:
        name, phrase, start, seconds, emotion = ([*spec.split("|"), "", "", "", "", ""])[:5]
        entry = next(
            (e for e in vault.entries() if e.entity.casefold() == name.strip().casefold()), None
        )
        if entry is None:
            print(f"  ! cover clip: no vault clip named {name!r} (fetch it with asset_vault.py)")
            continue
        imported = library.import_file(vault.root / entry.file)
        if isinstance(imported, Err):
            print(f"  ! cover clip {entry.file}: {imported.error.user_message}")
            continue
        asset_id = imported.value.asset.id
        inspect_extra(app, asset_id)
        if emotion.strip():
            emotions.append((asset_id, emotion.strip()))
        covers.append(
            (
                asset_id,
                phrase.strip(),
                float(start) if start.strip() else 0.0,
                float(seconds) if seconds.strip() else 6.0,
            )
        )
        if entry.credit:
            credited.append((asset_id, entry.credit))
        print(f"cover clip: {entry.entity} (credit: {entry.credit or '-'}) over '{phrase.strip()}'")
    return dataclasses.replace(
        settings,
        cover_clips=tuple(covers),
        clip_credits=tuple(credited),
        cover_emotions=tuple(emotions),
    )


def insert_anchor(stem: str) -> str | None:
    found = _INSERT_NAME.findall(stem.casefold())
    return found[-1].replace("-", " ") if found else None


def insert_files(paths: Sequence[Path], given: dict[str, str]) -> list[tuple[Path, str]]:
    """Recordings to place after an anchor: named in the run config, else by their file name."""
    out: list[tuple[Path, str]] = []
    files = [f for p in paths for f in (sorted(p.glob("*")) if p.is_dir() else [p])]
    for f in files:
        phrase = given.get(f.name) or given.get(f.stem) or insert_anchor(f.stem)
        if phrase:
            out.append((f, phrase))
    return out


def replace_files(
    paths: Sequence[Path], replaces: dict[str, str], drops: Sequence[str]
) -> list[tuple[Path | None, str, str]]:
    """Passages to leave out of the edit: re-recorded by a file ("first | last"), or only cut."""
    out: list[tuple[Path | None, str, str]] = []
    files = {f.name: f for p in paths for f in (sorted(p.glob("*")) if p.is_dir() else [p])}
    for name, spec in replaces.items():
        file = files.get(name) or next((f for n, f in files.items() if Path(n).stem == name), None)
        first, _, last = spec.partition("|")
        if file is not None and first.strip():
            out.append((file, first.strip(), (last or first).strip()))
    for spec in drops:
        first, _, last = spec.partition("|")
        if first.strip():
            out.append((None, first.strip(), (last or first).strip()))
    return out


def _said(text: str) -> list[str]:
    return re.findall(r"\w+", text.casefold())


def _line_saying(lines: list[TranscriptLine], phrase: str) -> TranscriptLine | None:
    wanted = _said(phrase)
    for line in lines:
        words = _said(line.text)
        if any(words[i : i + len(wanted)] == wanted for i in range(len(words))):
            return line
    return None


def skipped_speech(app: Application, skips: Sequence[SkipSpec]) -> tuple[ExcludedSpeech, ...]:
    """The derived skips of whole lines as speech the editor cuts (an override on every sentence
    inside)."""
    out = [
        ExcludedSpeech(_asset_of(app, k.take), k.start, k.end, k.reason)
        for k in skips
        if not k.words
    ]
    print(f"brief: {len(out)} product line(s) are left out, not played")
    return tuple(out)


def skipped_words(
    app: Application, skips: Sequence[SkipSpec]
) -> tuple[tuple[str, float, float, str], ...]:
    """The derived skips of words (a price off a name) as the editor's word cuts."""
    out = tuple((_asset_of(app, k.take), k.start, k.end, k.reason) for k in skips if k.words)
    print(f"brief: {len(out)} stretch(es) of words are cut out of kept sentences")
    return out


def _asset_of(app: Application, path: Path) -> str:
    imported = app.container.resolve(MediaLibrary).import_file(path)
    if isinstance(imported, Err):
        raise SystemExit(f"cannot import {path}: {imported.error}")
    return imported.value.asset.id


def product_cover_wishes(
    app: Application, covers: Sequence[CoverSpec]
) -> tuple[tuple[str, str, float, float, float, float, str], ...]:
    """The derived product covers as the editor's cover wishes (footage asset id, asset id of the
    recording it covers, the covered stretch, where the footage starts, longest, note)."""
    library = app.container.resolve(MediaLibrary)
    ids: dict[Path, str] = {}

    def asset(path: Path) -> str:
        if path not in ids:
            imported = library.import_file(path)
            if isinstance(imported, Err):
                raise SystemExit(f"cannot import {path}: {imported.error}")
            ids[path] = imported.value.asset.id
        return ids[path]

    return tuple(
        (
            asset(c.footage), asset(c.over), c.over_start, c.over_end, c.footage_start, c.most,
            c.note,
        )
        for c in covers
    )  # fmt: skip


def cover_wishes(
    library: MediaLibrary,
    lines: list[TranscriptLine],
    cover: list[CoverEntry],
    by_id: dict[str, Path],
) -> tuple[tuple[str, str, float, float, float, float, str], ...]:
    """Each cover entry as a wish over the transcript line that says its phrase."""
    out: list[tuple[str, str, float, float, float, float, str]] = []
    for entry in cover:
        line = _line_saying(lines, entry.over)
        if line is None:
            print(f"  ! cover: nobody says {entry.over!r}")
            continue
        end = line.end
        start = line.start + entry.skip
        if entry.upto is not None:
            end = min(end, start + entry.upto)
        if entry.until is not None:
            later = [x for x in lines if x.asset_id == line.asset_id and x.start >= line.start]
            last = _line_saying(later, entry.until)
            if last is None:
                print(f"  ! cover: {entry.until!r} is not said after {entry.over!r}")
                continue
            end = last.end
        imported = library.import_file(entry.footage.expanduser())
        if isinstance(imported, Err):
            print(f"  ! cover: {entry.footage}: {imported.error.user_message}")
            continue
        footage = imported.value.asset.id
        print(
            f"  cover {entry.footage.name} over {by_id[line.asset_id].name} "
            f"{start:.1f}-{end:.1f}s ({entry.over!r})"
        )
        out.append((footage, line.asset_id, start, end, entry.start, entry.seconds, entry.over))
    return tuple(out)


def screen_pages(folder: Path) -> tuple[tuple[str, str, float, float], ...]:
    """Each cart product's own page in a shop recording (``00_*/shop-capture.json``): (file
    name, spoken name, start, end) of its longest visit; the spoken name is the product's
    picture name (``03_pck/<name>.png``), the name the speaker uses."""
    out: list[tuple[str, str, float, float]] = []
    for f in sorted(folder.glob("00_*/*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not (isinstance(data, dict) and "recording" in data and "products" in data):
            continue
        name = Path(str(data["recording"])).name
        visits = [v for v in data.get("visits", []) if not v[3]]
        for prod in data["products"]:
            if not prod.get("page") or not prod.get("picture"):
                continue
            spans = [(v[1], v[2]) for v in visits if v[0] == prod["page"]]
            if spans:
                a, b = max(spans, key=lambda ab: ab[1] - ab[0])
                spoken = Path(str(prod["picture"])).stem.replace("-", " ")
                out.append((name, spoken, float(a), float(b)))
        # the cart itself, for lines that name it ("36 Artikel im Warenkorb"): its first long
        # visit (the full cart before any change the summary does not speak of)
        carts = [(v[1], v[2]) for v in visits if "warenkorb" in v[0] or "cart" in v[0]]
        long_visits = [ab for ab in carts if ab[1] - ab[0] >= 10.0]
        if long_visits:
            a, b = long_visits[0]
            out.append((name, "warenkorb", float(a), float(b)))
    if out:
        print(f"screen recordings: {len(out)} product pages known")
    return tuple(out)


def screen_clicks(folder: Path, library: MediaLibrary) -> tuple[tuple[str, float], ...]:
    """Clicks on the recorded shop worth a sound (a product put into the cart), as
    ``scripts/extract_shop_capture.py`` found them: (recording asset id, second). The recording
    is looked up by its own file (stored once): a silent screen recording is not among the
    script's takes."""
    out: list[tuple[str, float]] = []
    for f in sorted(folder.glob("00_*/*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and "recording" in data and "cart_adds" in data:
            recording = Path(str(data["recording"]))
            if not recording.is_file():  # the project folder moved: find it by its name
                recording = next(iter(sorted(folder.glob(f"*/{recording.name}"))), recording)
            stored = library.import_file(recording) if recording.is_file() else None
            if stored is not None and not isinstance(stored, Err):
                out += [(stored.value.asset.id, float(t)) for t in data["cart_adds"]]
    if out:
        print(f"screen recordings: {len(out)} add-to-cart clicks")
    return tuple(out)


def screen_skip(folder: Path) -> tuple[tuple[str, float, float], ...]:
    """Source ranges of screen recordings that must never be shown (another window in front, an
    account or checkout page), as ``scripts/extract_shop_capture.py`` found them
    (``00_*/shop-capture.json``); none without such a file."""
    out: list[tuple[str, float, float]] = []
    for f in sorted(folder.glob("00_*/*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and "recording" in data and "unusable_spans" in data:
            name = Path(str(data["recording"])).name
            out += [(name, float(a), float(b)) for a, b in data["unusable_spans"]]
    if out:
        print(f"screen recordings: {len(out)} ranges never shown (other windows, private pages)")
    return tuple(out)


def _is_portrait(shape: str | None) -> bool:
    """``W:H`` taller than wide (``9:16``): a Short."""
    width, _, height = (shape or "").partition(":")
    try:
        return float(height) > float(width)
    except ValueError:
        return False


def project_folder(
    config: RunConfig, script: Path | None, recordings: Path | None = None
) -> Path | None:
    """The configured project folder, else the one the script's ``00_*`` folder sits in, else the
    one whose ``NN_cam`` folder the recordings come from (the project template's layout)."""
    if config.project_folder is not None:
        return config.project_folder.expanduser()
    if script is not None and script.parent.name.startswith("00_"):
        return script.parent.parent
    if recordings is not None and recordings.is_dir() and recordings.name.endswith("_cam"):
        return recordings.parent
    return None


def auto_brief(
    app: Application,
    settings: StageSettings,
    config: RunConfig,
    folder: Path,
    files: list[Path],
    script: Path | None,
    output: Path | None,
) -> StageSettings:
    """The automatic brief of the project folder for every brief key the config leaves out."""
    library = app.container.resolve(MediaLibrary)
    recordings = []
    for path in files:
        imported = library.import_file(path)
        if not isinstance(imported, Err):
            recordings.append(imported.value.asset.id)
    briefer = AutoBriefer(
        library,
        app.container.resolve(AudioCatalog),
        app.container.resolve(VideoCatalog),
        app.container.resolve(InspectionCatalog),
        app.container.resolve(StoryCatalog),
    )
    settings = dataclasses.replace(
        settings,
        screen_skip=screen_skip(folder),
        screen_pages=screen_pages(folder),
        screen_clicks=screen_clicks(folder, library),
    )
    result = briefer.execute(
        AutoBriefCommand(
            files=tuple(p for p in sorted(folder.glob("*/*")) if p.is_file()),
            recordings=tuple(recordings),
            script=script.read_text(encoding="utf-8") if script is not None else None,
            settings=settings,
            # the channel's intro / outro belong to long videos: a Short ends on its payoff
            channel_dir=None
            if _is_portrait(config.output_format)
            else (
                config.channel_dir or Path.home() / "Documents" / "MediaHouseAssets" / "brand"
            ).expanduser(),
        )
    )
    given = frozenset(k for k in AUTO_KEYS if getattr(config, k) is not None)
    log = decisions(result, given)
    print(f"auto brief ({result.brief.format_profile}) of {folder}:")
    for d in log:
        mark = "+" if d["used"] else "-"
        print(f"  {mark} {d['key']}: {d['what']}  [{d['source']}]")
    for name, why in result.skipped:
        print(f"  ! {name}: {why}")
    if given:
        print(f"  (hand entries win: {', '.join(sorted(given))})")
    print()
    if output is not None:
        write_json_atomically(output / "auto_brief.json", log)
    return apply_auto_brief(settings, result.brief, given)


def _overrides(
    given: dict[str, str | int | float | bool | list[str]] | None,
) -> tuple[tuple[str, str | int | float | bool | tuple[str, ...]], ...]:
    return tuple(
        sorted((k, tuple(v) if isinstance(v, list) else v) for k, v in (given or {}).items())
    )


def _brochure(spec: str) -> tuple[str, str, str, tuple[str, ...]]:
    """``path`` or ``path|tag|title|cue,cue`` -> (path, tag, title, cues); tag and title from
    the file name when not given."""
    path, tag, title, cues = (spec.split("|") + ["", "", ""])[:4]
    stem = Path(path).stem
    return (
        path,
        tag or stem.split("-")[0].lower()[:12],
        title or stem,
        tuple(c.strip() for c in cues.split(",") if c.strip()),
    )


def _brochure_names(specs: Sequence[str]) -> tuple[str, ...]:
    """The product names printed in the brochures (the edit learns where a passage ends)."""
    if not specs:
        return ()
    from media_house.modules.brochure_show.domain.layout import read_page
    from media_house.modules.brochure_show.infrastructure.pdfium_reader import (
        PdfiumBrochureReader,
    )

    reader = PdfiumBrochureReader()
    names: list[str] = []
    for spec in specs:
        path = Path(_brochure(spec)[0])
        if path.is_file():
            names += [i.name for p in reader.primitives(path) for i in read_page(p).items]
    return tuple(dict.fromkeys(names))


def settings_from(config: RunConfig) -> StageSettings:
    return StageSettings(
        video_analysis_profile=config.video_analysis_profile,
        proxy_profile=config.proxy_profile,
        audio_improvement_profile=config.audio_improvement_profile,
        video_source_profile=config.video_source_profile,
        video_processing_profile=config.video_processing_profile,
        story_format=config.story_format,
        story_llm=bool(config.story_llm),
        story_context=config.story_context or "",
        script_text=config.script_text or "",
        brand_assets=tuple(sorted((config.brand_assets or {}).items())),
        edit_profile=config.edit_profile,
        edit_target_seconds=config.edit_target_seconds,
        edit_target_hard=bool(config.edit_target_hard),
        pacing_profile=config.pacing_profile,
        pacing_strategy=config.pacing_strategy,
        broll_profile=config.broll_profile,
        continuity_profile=config.continuity_profile,
        continuity_strictness=config.continuity_strictness or 1.0,
        reframing_target=config.reframing_target,
        reframing_resolution=parse_resolution(config.reframing_resolution),
        reframing_profile=config.reframing_profile,
        reframing_safe_areas=parse_safe_areas(config.reframing_safe_areas),
        reframing_keep_out=parse_keep_out(config.reframing_keep_out),
        cpu_only=bool(config.cpu_only),
        allow_model_download=bool(config.allow_model_download),
        transcription_language=config.transcription_language,
        transcription_prompt=config.transcription_prompt,
        output_format=config.output_format,
        output_resolution=parse_resolution(config.output_resolution, "--output-resolution"),
        format_profile=config.format_profile,
        sponsored=bool(config.sponsored),
        voice_overlap=float(config.voice_overlap or 0.0),
        carry_overrides=config.carry_overrides is not False,
        opportunities=bool(config.opportunities),
        graphics_feel=config.graphics_feel,
        fx_style=config.fx_style,
        fx_topic=tuple(config.fx_topic),
        brand=config.brand,
        brand_url=config.brand_url,
        brief_notes=f"\n{config.brief_notes}\n" if config.brief_notes else "",
        shop_pages=_shop_pages(config.shop_capture),
        opportunity_script=config.opportunity_script or "",
        graphics_profile=config.graphics_profile,
        caption_profile=config.caption_profile,
        transition_profile=config.transition_profile,
        vfx_profile=config.vfx_profile,
        sound_profile=config.sound_profile,
        sound_overrides=_overrides(config.sound_overrides),
        jump_cut_zoom=config.jump_cut_zoom,
        cut_punch=config.cut_punch,
        camera_beat=config.camera_beat,
        edit_excerpt=config.edit_excerpt,
        edit_excerpt_mode=config.edit_excerpt_mode or "narrative",
        screen_style=config.screen_style or "crop",
        focus_blur=config.focus_blur or 0.0,
        resolve_auto_grade=bool(config.resolve_auto_grade),
        vfx_overrides=_overrides(config.vfx_overrides),
        layer4_render=config.layer4_render is not False,
        timeline_derivatives=config.timeline_derivatives,
        timeline_conflict_policy=config.timeline_conflict_policy,
        timeline_fit=config.timeline_fit,
        brochures=tuple(_brochure(b) for b in config.brochures),
        edit_entities=_brochure_names(config.brochures),
        brochure_plate=str(config.brochure_plate) if config.brochure_plate else None,
        brochure_logo=str(config.brochure_logo) if config.brochure_logo else None,
        brochure_known_names=tuple(config.brochure_known_names),
        brochure_aliases=tuple(sorted((k, tuple(v)) for k, v in config.brochure_aliases.items())),
        brochure_preview=config.brochure_preview,
        brochure_out=str(config.brochure_out) if config.brochure_out else "",
        brochure_era=config.brochure_era,
        timeline_full_rebuild=config.timeline_full_rebuild is True,
        resolve_policy=config.resolve_policy,
        resolve_project=config.resolve_project or "",
        resolve_adopt_project=config.resolve_adopt_project is True,
        resolve_allow_switch=config.resolve_allow_switch is True,
        resolve_captions=config.resolve_captions,
        resolve_render_profile=config.resolve_render_profile,
        mix_profile=config.mix_profile,
        mix_delivery=config.mix_delivery,
    )


def print_report(report: PipelineReport, verbose: bool) -> None:
    print("\n=== Result " + "=" * 60)
    for asset in report.assets:
        print_asset(asset, verbose)
    for failure in report.failures:
        print(f"\n  x input {failure.source}: {failure.reason}")
    counts = ", ".join(f"{n} {k}" for k, n in sorted(report.counts().items()))
    print(f"\n  tasks: {counts or 'none'}")
    caches = ", ".join(f"{n} {k}" for k, n in sorted(report.cache_counts().items()))
    if caches:
        print(f"  cache: {caches}")
    if not report.dry_run:
        peaks = ", ".join(f"{lane.value}={n}" for lane, n in report.peak_running.items() if n)
        print(
            f"  wall {report.wall_seconds:.1f}s; most tasks at once: {report.peak_total} ({peaks})"
        )
    print("  " + LEGEND)
    verdict = "CANCELLED" if report.cancelled else "OK" if report.ok else "FAILED"
    print(f"\n  => {verdict}")


def print_asset(asset: AssetReport, verbose: bool) -> None:
    print(f"\n{asset.name}  [{asset.media_type}, {asset.origin}]  {asset.asset_id}")
    for note in asset.notes:
        print(f"    note: {note}")
    for task in asset.tasks:
        print_task(task, verbose)
    package = asset.layer4_package()
    if package and isinstance(plans := package["plans"], dict):
        rendered = package["rendered"]
        lists = rendered.values() if isinstance(rendered, dict) else ()
        count = sum(len(v) for v in lists if isinstance(v, list))
        print(f"  layer4 ({package['path']}): {len(plans)} plans, {count} rendered assets")
        for kind, plan in plans.items():
            if isinstance(plan, dict):
                print(f"        {kind:<13} {plan.get('plan_asset_id')}")
    print_timeline(asset)
    print_built_timeline(asset)
    print_resolve(asset)
    print_mix(asset)


def print_built_timeline(asset: AssetReport) -> None:
    package = asset.build_package()
    if package is None:
        return
    print(
        f"  built timeline: {package['status']}  {package.get('plan_asset_id')}  "
        f"{package.get('video_tracks')}V+{package.get('audio_tracks')}A tracks, "
        f"{package.get('video_clips')} picture + {package.get('audio_clips')} sound clips, "
        f"{package.get('transitions')} transitions, {package.get('markers')} markers; "
        f"{package.get('unresolved')} unresolved, {package.get('unsupported')} unsupported, "
        f"{package.get('reviews')} to review ({package.get('mode')}, "
        f"{package.get('elements_reused')}/{package.get('elements_total')} carried over)"
    )


def with_resolve_install(lib: Path | None, api: Path | None) -> list[ApplicationModule]:
    """The product's modules, with Resolve's scripting library where ``--resolve-lib`` /
    ``--resolve-api`` say (Blackmagic's documented install location otherwise)."""
    overrides = {
        **({"RESOLVE_SCRIPT_LIB": str(lib)} if lib else {}),
        **({"RESOLVE_SCRIPT_API": str(api)} if api else {}),
    }
    install = ResolveInstall.defaults(sys.platform, overrides)
    return [
        *(m for m in installed_modules() if m.name != "resolve_adapter"),
        ResolveAdapterModule(install=install),
    ]


def with_ai_engines(modules: list[ApplicationModule], config: RunConfig) -> list[ApplicationModule]:
    """Swap in the hosted engines the configuration asks for; ``ValueError`` explains a refusal."""
    remote_ok = config.allow_remote_ai is True
    replace: dict[str, ApplicationModule] = {}
    engine = config.transcription_engine or "local"
    if engine not in {"local", "groq"}:
        raise ValueError(f"transcription_engine must be local or groq, not {engine!r}")
    if engine == "groq":
        if not remote_ok:
            raise ValueError(
                "transcription_engine groq uploads client audio: add --allow-remote-ai"
            )
        audio = RemoteTranscriptionSettings()
        if config.transcription_model:
            audio = dataclasses.replace(audio, model=config.transcription_model)
        replace["audio_intelligence"] = AudioIntelligenceModule(remote_transcription=audio)
        print(f"! transcription: audio is UPLOADED to {audio.endpoint} ({audio.model})")
    provider = config.llm_provider or "local"
    if provider != "local":
        preset = LLM_PROVIDERS.get(provider)
        if preset is None:
            raise ValueError(
                f"unknown llm_provider {provider!r}; use local or {sorted(LLM_PROVIDERS)}"
            )
        if not config.llm_model:
            raise ValueError(f"llm_provider {provider} needs llm_model (the provider's model id)")
        remote = urlsplit(preset.endpoint).hostname not in LOOPBACK_HOSTS
        if remote and not remote_ok:
            raise ValueError(
                f"llm_provider {provider} sends transcript text: add --allow-remote-ai"
            )
        settings = LlmSettings(
            model=config.llm_model,
            endpoint=preset.endpoint,
            api_key_secret=preset.api_key_secret,
            allow_remote_endpoint=remote,
        )
        replace["content_intelligence"] = ContentIntelligenceModule(generation=settings)
        where = "SENT to" if remote else "served by"
        print(f"! story wording: text is {where} {preset.endpoint} ({config.llm_model})")
    return [replace.get(m.name, m) for m in modules]


def print_mix(asset: AssetReport) -> None:
    package = asset.mix_package()
    if package is None:
        return
    if "state" not in package:
        print(f"  audio mix: {package['status']}  {package.get('detail', '')}")
        return
    print(
        f"  audio mix: {package['status']}  {package.get('state')}  profile {package.get('profile')}, "
        f"delivery {package.get('delivery')}: {package.get('integrated_lufs')} LUFS, true peak "
        f"{package.get('true_peak_dbtp')} dBTP, {package.get('stems')} stems "
        f"({package.get('stems_reused')} reused); {package.get('errors')} errors, "
        f"{package.get('warnings')} warnings  -> {package.get('mix_asset_id')}"
    )


def print_resolve(asset: AssetReport) -> None:
    package = asset.resolve_package()
    if package is None:
        return
    if "outcome" not in package:  # Resolve was not reached: nothing was done
        print(f"  resolve: {package['status']}  {package.get('detail', '')}")
        return
    print(
        f"  resolve: {package['status']}  {package.get('outcome', '')}  project "
        f"{package.get('project', '')!r} ({package.get('resolve_edition', '')} "
        f"{package.get('resolve_version', '')}): {package.get('executed')} executed, "
        f"{package.get('partial')} left for a person, {package.get('unsupported')} unsupported, "
        f"{package.get('failed')} failed, {package.get('verified')} verified; "
        f"{package.get('open_conflicts')} open conflicts, {package.get('human_modified')} "
        "changed by a person"
    )
    if package.get("render_status"):
        print(
            f"  resolve render: {package['render_status']} {package.get('render_outcome')} "
            f"-> {package.get('render_asset_id')}"
        )


def print_timeline(asset: AssetReport) -> None:
    package = asset.timeline_package()
    if package is None:
        return
    print(
        f"  timeline: {package['status']}  {package.get('plan_asset_id')}  "
        f"{package.get('video_items')} picture, {package.get('audio_items')} sound, "
        f"{package.get('overlays')} overlays, {package.get('warning_items')} warnings, "
        f"{package.get('conflicts')} conflicts"
    )


def print_task(task: TaskReport, verbose: bool) -> None:
    if task.status is None:
        after = ", ".join(k.value for k in (*task.needs, *task.wants)) or "-"
        mark = " (implied)" if task.implied else ""
        lane = task.lane.value if task.lane else ""
        print(f"  . planned {task.kind.value:<18}{mark} [{lane}] after: {after}")
        return
    timing = ""
    if task.started_at is not None:
        timing = f"{task.run_seconds:6.1f}s (queued {task.queued_seconds:.1f}s)"
    via = f" [{task.cache}]" if task.cache else ""
    detail = f"  {task.detail}" if task.detail else ""
    print(
        f"  {SYMBOL[task.status]} {task.kind.value:<18} {task.status.value:<19} {timing}{via}{detail}"
    )
    if verbose or task.status in (TaskStatus.PARTIAL, TaskStatus.FAILED):
        for warning in task.warnings:
            print(f"        warning: {warning}")
    if verbose:
        for key, value in task.facts.items():
            print(f"        {key}: {value}")


def install_interrupt(token: CancellationToken) -> None:
    """First Ctrl+C asks the run to stop cleanly; the second one stops the process."""

    def handler(_signum: int, _frame: object) -> None:
        if token.is_cancelled:
            raise KeyboardInterrupt
        print(
            "\ninterrupt: finishing running tasks, starting nothing new (Ctrl+C again to stop now)",
            flush=True,
        )
        token.cancel()

    signal.signal(signal.SIGINT, handler)


def main(argv: Sequence[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.input and not args.asset_id:
        parser.error("give --input or --asset-id")
    if args.all and args.stages:
        parser.error("--all and --stages exclude each other")
    try:
        config = load_config(args.config)
    except argparse.ArgumentTypeError as exc:
        parser.error(str(exc))

    files, problems = collect_inputs(args.input)
    for problem in problems:
        print(f"x {problem}", file=sys.stderr)
    if args.stages:
        stages = frozenset(args.stages)
    elif args.all:
        stages = frozenset(TaskKind)
    else:
        stages = frozenset(config.stages) if config.stages else DEFAULT_STAGES
    if (config.output_format or args.output_format) and TaskKind.EDIT_PLAN in stages:
        # another shape than the recording: the edit is planned on the reframed picture
        stages = stages | {TaskKind.REFRAMING}
    merged = config.model_copy(
        update={
            key: getattr(args, key)
            for key in (
                "cpu_only",
                "allow_model_download",
                "transcription_language",
                "transcription_prompt",
                "content_uses_video",
                "gpu_slots",
                "cpu_slots",
                "light_slots",
                "story_format",
                "story_llm",
                "edit_profile",
                "edit_target_seconds",
                "edit_target_hard",
                "pacing_profile",
                "pacing_strategy",
                "broll_profile",
                "continuity_profile",
                "continuity_strictness",
                "reframing_target",
                "reframing_resolution",
                "reframing_profile",
                "reframing_safe_areas",
                "reframing_keep_out",
                "output_format",
                "output_resolution",
                "format_profile",
                "sponsored",
                "voice_overlap",
                "opportunities",
                "graphics_feel",
                "graphics_profile",
                "caption_profile",
                "transition_profile",
                "vfx_profile",
                "sound_profile",
                "layer4_render",
                "timeline_derivatives",
                "timeline_conflict_policy",
                "timeline_fit",
                "timeline_full_rebuild",
                "resolve_policy",
                "resolve_project",
                "resolve_adopt_project",
                "resolve_allow_switch",
                "resolve_captions",
                "resolve_render_profile",
                "mix_profile",
                "mix_delivery",
                "llm_provider",
                "llm_model",
                "transcription_engine",
                "transcription_model",
                "allow_remote_ai",
            )
            if getattr(args, key) is not None
        }
    )
    if args.brochure:
        merged = merged.model_copy(update={"brochures": [*merged.brochures, *args.brochure]})
    if args.context is not None:
        try:
            context_text = args.context.expanduser().read_text(encoding="utf-8")
        except OSError as exc:
            parser.error(f"--context {args.context}: {exc.strerror or exc}")
        merged = merged.model_copy(update={"story_context": context_text})
    if args.brand_asset:
        bound = dict(merged.brand_assets or {})
        for text in args.brand_asset:
            slot, sep, asset_id = text.partition("=")
            if not sep or not slot or not asset_id:
                parser.error(f"--brand-asset expects SLOT=ASSET_ID, got {text!r}")
            bound[slot] = asset_id
        merged = merged.model_copy(update={"brand_assets": bound})
    capacity = {
        lane: slots
        for lane, slots in (
            (Lane.GPU, merged.gpu_slots),
            (Lane.CPU, merged.cpu_slots),
            (Lane.LIGHT, merged.light_slots),
        )
        if slots is not None
    }
    try:
        modules = with_ai_engines(with_resolve_install(args.resolve_lib, args.resolve_api), merged)
    except ValueError as exc:
        parser.error(str(exc))
    token = CancellationToken()
    install_interrupt(token)

    merged_env = {**load_dotenv_file(Path.cwd() / ".env"), **os.environ}  # noqa: TID251 - CLI entry point
    app = Application.start(
        StartupOptions(
            # Secrets (API keys, held as SecretStr) and the AI policy (MEDIA_HOUSE_AI__*) come from the environment.
            env={
                k: v
                for k, v in merged_env.items()
                if k.startswith(("MEDIA_HOUSE_SECRET_", "MEDIA_HOUSE_AI__"))
            },
            home=args.home,
            environment=Environment.DEVELOPMENT,
            shared_installs=True,  # models and HyperFrames are installed once per machine
            modules=modules,
        )
    )
    try:
        pipeline = app.container.resolve(MediaPipeline)
        print(f"Media-House pipeline  (home: {args.home})")
        print(f"stages: {', '.join(sorted(k.value for k in stages))}")
        if merged.cpu_only:
            print("cpu-only: models run on the CPU")
        print()
        if args.script is not None:
            spoken = parse_script(args.script.read_text(encoding="utf-8")).sentences
            merged = merged.model_copy(
                update={"script_text": " ".join(x.text for x in spoken if x.usable)}
            )  # only what is SAID: stage directions never become on-screen text
            merged = merged.model_copy(
                update={"opportunity_script": args.script.read_text(encoding="utf-8")}
            )
        derived_covers: list[CoverSpec] = []
        derived_skips: list[SkipSpec] = []
        if (
            merged.showcase
            or merged.recap
            or merged.montage
            or merged.montage_end
            or merged.screen_card
            or merged.intro
            or merged.short_bookends
            or merged.overview
            or merged.product_reel
        ):
            derived = derive(
                app,
                files,
                scratch=Path(tempfile.gettempdir()) / "media-house-screen-probe",
                showcase=merged.showcase,
                recap=merged.recap,
                montage=merged.montage,
                montage_end=merged.montage_end,
                screen_card=merged.screen_card,
                intro=merged.intro,
                intro_out=merged.derived_dir / "intro_trimmed.mov" if merged.derived_dir else None,
                outro=merged.outro,
                bookends=merged.short_bookends,
                overview=merged.overview,
                product_reel=merged.product_reel,
            )
            files = derived.files
            derived_covers = derived.covers
            derived_skips = derived.skips
            merged = merged.model_copy(
                update={
                    "intro": derived.intro or merged.intro,
                    "outro": derived.outro or merged.outro,
                    "interludes": {**merged.interludes, **derived.interludes},
                    "graphics": [
                        *(merged.graphics or []),
                        *(GraphicEntry.model_validate(g) for g in derived.graphics),
                    ],
                }
            )
        settings = settings_from(merged)
        if derived_skips:
            settings = dataclasses.replace(
                settings,
                excluded_speech=(
                    *settings.excluded_speech,
                    *skipped_speech(app, derived_skips),
                ),
                speech_cuts=(*settings.speech_cuts, *skipped_words(app, derived_skips)),
            )
        if derived_covers:
            settings = dataclasses.replace(
                settings,
                cover_wishes=(*settings.cover_wishes, *product_cover_wishes(app, derived_covers)),
            )
        if args.script is not None:
            if not args.project:
                parser.error("--script needs --project")
            files, settings = conform_to_script(
                app, files, args.script, settings, merged.cover or [], merged.drop
            )
        settings = brief_graphics(
            app,
            settings,
            merged.screens or [],
            merged.graphics or [],
            merged.intro,
            merged.outro,
            merged.background_footage,
            insert_files(args.input, merged.inserts),
            replace_files(args.input, merged.replaces, merged.drops),
            merged.interludes,
        )
        settings = clip_inserts(app, settings, args.clip, files)
        settings = cover_clips(app, settings, args.cover_clip)
        if args.cut_word:
            settings = dataclasses.replace(settings, cut_words=tuple(args.cut_word))
        if args.patch is not None:
            fixes = json.loads(args.patch.read_text(encoding="utf-8")).get("graphics", [])
            settings = dataclasses.replace(
                settings, graphic_patch=tuple(json.dumps(e, sort_keys=True) for e in fixes)
            )
            print(f"patch: {len(fixes)} fix(es) from {args.patch.name}")
        folder = project_folder(merged, args.script, args.input[0] if args.input else None)
        auto = folder is not None and merged.auto_brief is not False
        pictures = args.product_images
        if pictures is None and auto and folder is not None:
            pictures = next((d for d in sorted(folder.iterdir()) if d.name.endswith("_pck")), None)
        if pictures is not None:
            settings = import_product_images(
                app, pictures, settings, args.script, cut_all=bool(merged.opportunities)
            )
        settings = import_show_pictures(
            app, settings, folder, args.show_images, use_vault=not args.no_vault,
            script=args.script, output=args.output,
        )  # fmt: skip
        if auto and folder is not None:
            settings = auto_brief(app, settings, merged, folder, files, args.script, args.output)
        settings = thumbnail_settings(app, settings, merged.thumbnail)
        attempts = max(1, args.gate_iterations or merged.gate_iterations or 3)
        for attempt in range(1, attempts + 1):
            result = pipeline.execute(
                RunPipelineCommand(
                    paths=files,
                    asset_ids=args.asset_id,
                    stages=stages,
                    content_uses_video=bool(merged.content_uses_video),
                    capacity=capacity,
                    dry_run=args.dry_run,
                    project=args.project,
                    max_running=args.max_workers,
                    settings=settings,
                ),
                JobContext("cli", token, JobContext.detached().progress),
                ConsoleObserver(args.verbose),
            )
            if isinstance(result, Err):
                print(f"x {result.error.user_message}", file=sys.stderr)
                return EXIT_USAGE
            report = result.value
            gate = next(
                (t.facts for a in report.assets if (t := a.task(TaskKind.DELIVER)) is not None),
                None,
            )
            if not gate or "gate_passed" not in gate:
                break
            print(
                f"quality gate, attempt {attempt}: {'passed' if gate['gate_passed'] else 'failed'}"
            )
            for finding in gate.get("gate_findings") or []:  # type: ignore[union-attr]
                print(f"  - {finding}")
            if gate["gate_passed"] or attempt == attempts or report.cancelled:
                break
            remedies = tuple(str(r) for r in gate.get("gate_remedies") or [])  # type: ignore[union-attr]
            following = next_attempt(settings, remedies)
            if following is None:
                print("  no remedy can change this attempt: a person decides")
                break
            settings = following
            print(f"  next attempt with: {', '.join(remedies)}")
        if report.dry_run:
            print("Execution graph (tasks in one row are independent):")
            for number, level in enumerate(report.levels, 1):
                print(f"  {number}. " + "  |  ".join(level))
        print_report(report, args.verbose)
        target = args.report_json or (args.output / "report.json" if args.output else None)
        if target:
            write_json_atomically(target, report.to_dict())
            print(f"  report: {target}")
        if report.cancelled:
            return EXIT_CANCELLED
        return EXIT_FAILED if problems else report.exit_code
    finally:
        app.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
