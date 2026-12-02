"""The brochure show as a pipeline stage: the edit's talking clips and timeline words go to the
Brochure Show, the rendered stage comes back as a library asset the timeline places over the
talking picture.

Product pictures for the focus moments are kept in the Media Library and the asset vault: the
designer's own cut-out from the PDF when the picture has a soft mask, else a background-removed
copy made by Visual Asset Generation (its quality gate decides; a failed cut-out keeps the
original crop). A product already in the vault (same article number or same picture, by
perceptual hash, under a matching name) is reused instead of cut again.
"""

import hashlib
import tempfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from itertools import pairwise
from pathlib import Path

from media_house.core.application.ports.process_runner import ProcessRunner, ProcessSpec
from media_house.modules.audio_intelligence.application.contracts import AudioIntelligenceTimeline
from media_house.modules.brochure_show.application.contracts import (
    Box,
    Brochure,
    BrochureFile,
    BrochureItem,
    BrochureShowMaker,
    Look,
    ProductArt,
    ProductPicture,
    ShowCommand,
    ShowResult,
    SpokenWord,
    StageRules,
    TalkingClip,
    fold,
    hamming,
)
from media_house.modules.media_library.application.contracts import (
    AddToVault,
    AssetVault,
    MediaLibrary,
    VaultEntry,
    VaultKind,
)
from media_house.modules.media_pipeline.application.edit_view import EditView, fr, rat
from media_house.modules.music_and_sound_design.application.contracts import (
    EventSource,
    SyncEvent,
)
from media_house.modules.video_intelligence.application.contracts import FaceFinder
from media_house.modules.visual_asset_generation.application.contracts import (
    AdjustImageCommand,
    AdjustmentSettings,
    BackgroundRemoval,
    Canvas,
    Glow,
    HexColor,
    ImageAdjuster,
)
from media_house.shared.concurrency import JobContext
from media_house.shared.errors import Err, Ok, Result
from media_house.shared.logging import get_logger

_log = get_logger(__name__)

#: Library operation of the rendered stage (a derived asset of the anchor recording).
STAGE_OPERATION = "brochure_show.stage"
#: Hamming distance (of 64 bits) under which two product pictures are the same picture.
_SAME_PICTURE = 6


@dataclass(frozen=True, slots=True)
class StageOutcome:
    """What the timeline needs: the stage asset and the timeline spans it covers."""

    asset_id: str
    spans: tuple[tuple[float, float], ...]
    result: ShowResult


@dataclass(frozen=True, slots=True)
class BrochureSettings:
    files: tuple[BrochureFile, ...]
    plate: Path | None
    logo: Path | None
    font_bold: Path | None
    font_regular: Path | None
    out_dir: Path
    known_names: tuple[str, ...] = ()
    aliases: Mapping[str, tuple[str, ...]] | None = None
    preview_seconds: float | None = None
    workers: int = 6
    era: str = ""
    #: A 9:16 delivery: the stage is laid out for a Short.
    portrait: bool = False


def timeline_words(
    view: EditView, transcripts: Mapping[str, AudioIntelligenceTimeline]
) -> list[SpokenWord]:
    """Every word the edit plays, at its timeline time."""
    out: list[SpokenWord] = []
    for clip in view.sound():
        transcript = transcripts.get(clip.asset_id)
        if transcript is None:
            continue
        a, b = fr(clip.source_start), fr(clip.source_end)
        offset = fr(clip.timeline_start) - a
        for w in transcript.words_between(float(a), float(b)):
            start = Fraction(str(w.word.start))
            if not a <= start < b:
                continue
            end = min(Fraction(str(w.word.end)), b)
            out.append(SpokenWord(w.word.raw_word, float(start + offset), float(end + offset)))
    return sorted(out, key=lambda w: w.start)


def talking_clips(view: EditView, library: MediaLibrary) -> list[TalkingClip]:
    """The main-picture clips of the edit (not the bookends) with their recordings' files."""
    out: list[TalkingClip] = []
    paths: dict[str, Path | None] = {}
    for c in view.clips:
        if not c.picture or c.layer != 0 or c.bookend:
            continue
        if c.asset_id not in paths:
            found = library.local_path(c.asset_id)
            paths[c.asset_id] = found.value if isinstance(found, Ok) else None
        path = paths[c.asset_id]
        if path is None:
            continue
        start = float(fr(c.timeline_start))
        end = start + float(fr(c.source_end) - fr(c.source_start))
        out.append(TalkingClip(start, end, c.asset_id, path, float(fr(c.source_start))))
    return out


def spans_of(clips: Sequence[TalkingClip], gap: float = 0.05) -> tuple[tuple[float, float], ...]:
    merged: list[tuple[float, float]] = []
    for c in sorted(clips, key=lambda c: c.start):
        if merged and c.start <= merged[-1][1] + gap:
            merged[-1] = (merged[-1][0], max(merged[-1][1], c.end))
        else:
            merged.append((c.start, c.end))
    return tuple(merged)


class PipelineFaces:
    """The ``FaceLocator`` of the show: stills by FFmpeg, faces by Video Intelligence."""

    def __init__(self, runner: ProcessRunner, finder: FaceFinder) -> None:
        self._runner = runner
        self._finder = finder

    def face(self, path: Path, at_seconds: Sequence[float]) -> tuple[Box | None, tuple[int, int]]:
        with tempfile.TemporaryDirectory() as tmp:
            stills: list[Path] = []
            for k, t in enumerate(at_seconds):
                still = Path(tmp) / f"f{k}.png"
                self._runner.run(
                    ProcessSpec(
                        "ffmpeg",
                        ["-v", "error", "-y", "-ss", f"{max(t, 0.0):.3f}", "-i", str(path),
                         "-frames:v", "1", str(still)],
                        timeout_seconds=120,
                    )
                )  # fmt: skip
                if still.is_file():
                    stills.append(still)
            if not stills:
                return None, (1920, 1080)
            size = self._size(path)
            boxes = [b for b in self._finder.largest_faces(stills) if b is not None]
        if not boxes:
            return None, size
        mid = sorted(boxes, key=lambda b: b.x0 + b.x1)[len(boxes) // 2]
        return Box(mid.x0, mid.y0, mid.x1 - mid.x0, mid.y1 - mid.y0), size

    def tint(
        self, path: Path, at_seconds: Sequence[float], crop: tuple[int, int, int, int]
    ) -> tuple[float, float, float] | None:
        """The window's average colour: FFmpeg scales it to one pixel (a few moments)."""
        x, y, w, h = crop
        reds: list[float] = []
        greens: list[float] = []
        blues: list[float] = []
        with tempfile.TemporaryDirectory() as tmp:
            for k, t in enumerate(at_seconds):
                out = Path(tmp) / f"t{k}.rgb"
                self._runner.run(
                    ProcessSpec(
                        "ffmpeg",
                        ["-v", "error", "-y", "-ss", f"{max(t, 0.0):.3f}", "-i", str(path),
                         "-frames:v", "1", "-vf", f"crop={w}:{h}:{x}:{y},scale=1:1:flags=area",
                         "-f", "rawvideo", "-pix_fmt", "rgb24", str(out)],
                        timeout_seconds=120,
                    )
                )  # fmt: skip
                raw = out.read_bytes() if out.is_file() else b""
                if len(raw) >= 3:
                    reds.append(raw[0] / 255.0)
                    greens.append(raw[1] / 255.0)
                    blues.append(raw[2] / 255.0)
        if not reds:
            return None
        n = len(reds)
        return (sum(reds) / n, sum(greens) / n, sum(blues) / n)

    def _size(self, path: Path) -> tuple[int, int]:
        probe = self._runner.run(
            ProcessSpec(
                "ffprobe",
                ["-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                 "-of", "csv=p=0:s=x", str(path)],
                timeout_seconds=60,
            )
        )  # fmt: skip
        try:
            w, h = probe.stdout.strip().splitlines()[0].split("x")[:2]
            return int(w), int(h)
        except (ValueError, IndexError):
            return 1920, 1080


class VaultProductArt:
    """Product pictures from the PDF, kept in the vault and reused across videos. A picture
    without the designer's cut-out is cut by Visual Asset Generation (its mask gate decides);
    a rejected cut keeps the original crop."""

    def __init__(
        self,
        vault: AssetVault | None,
        folder: Path,
        era: str,
        cutter: Callable[[Path], Path | None] | None = None,
        glower: Callable[[Path], Path | None] | None = None,
    ) -> None:
        self._vault = vault
        self._folder = folder
        self._era = era
        self._cutter = cutter
        self._glower = glower

    def art_for(
        self,
        brochure: Brochure,
        file: BrochureFile,
        items: Sequence[BrochureItem],
        picture_of: Callable[[BrochureItem, Path], ProductPicture],
    ) -> list[ProductArt]:
        self._folder.mkdir(parents=True, exist_ok=True)
        entries = self._vault.entries() if self._vault is not None else []
        root = self._vault.root if self._vault is not None else self._folder
        out: list[ProductArt] = []
        for item in items:
            if item.picture_index is None:
                continue
            saved = picture_of(item, self._folder / "extracted")
            hash_ = saved.dhash
            if item.picture_clipped:
                # the PDF shows the product cut off by the page: no pop-out from it
                out.append(ProductArt(item.item_id, Path(saved.path), "clipped"))
                continue
            reused = _same_in_vault(entries, root, item, hash_)
            if reused is not None:
                out.append(ProductArt(item.item_id, self._lit(reused, "library"), "library"))
                continue
            kind = "designer_cutout" if saved.alpha else "original_crop"
            path = Path(saved.path)
            if not saved.alpha and self._cutter is not None:
                cut = self._cutter(path)
                if cut is not None:
                    path, kind = cut, "segmented"
            out.append(ProductArt(item.item_id, self._lit(path, kind), kind))
            self._keep(item, brochure, file, path, hash_, kind)
        return out

    def _lit(self, path: Path, kind: str) -> Path:
        """The kept cut-out with the library's own glow (Visual Asset Generation, cached by
        fingerprint): the same light every product picture of the show gets. An opaque crop has
        no outline to glow around and stays as it is; so does a picture the glow cannot be made
        for."""
        if self._glower is None or kind == "original_crop":
            return path
        return self._glower(path) or path

    def _keep(
        self,
        item: BrochureItem,
        brochure: Brochure,
        file: BrochureFile,
        path: Path,
        hash_: str,
        kind: str,
    ) -> None:
        if self._vault is None:
            return
        page = brochure.pages[item.page].label or str(item.page + 1)
        tags = [
            "brochure",
            f"source:{file.tag}",
            f"page:{page}",
            f"dhash:{hash_}",
            f"variant:{kind}",
            *([f"article:{item.article}"] if item.article else []),
        ]
        added = self._vault.add(
            AddToVault(
                path=path,
                kind=VaultKind.PACKSHOT,
                entity=item.name,
                era=self._era,
                tags=tuple(tags),
                source=f"{file.title} ({file.path.name}), Seite {page}",
                licence="Händler-Prospekt (Werbematerial); nur zur Prospektbesprechung",
                notes=f"aus dem PDF extrahiert ({kind})"
                + (f", Preis {item.price.text}" if item.price else ""),
            )
        )
        if isinstance(added, Err):
            _log.warning("Product picture not kept", extra={"item": item.item_id})


def _same_in_vault(
    entries: Sequence[VaultEntry], root: Path, item: BrochureItem, hash_: str
) -> Path | None:
    """A kept picture of THIS product: the same picture (perceptual hash) under the same
    article number or a matching name. Unsure = not the same (the new picture is kept)."""
    for e in entries:
        if "brochure" not in e.tags:
            continue
        article = next((t.split(":", 1)[1] for t in e.tags if t.startswith("article:")), "")
        dh = next((t.split(":", 1)[1] for t in e.tags if t.startswith("dhash:")), "")
        same_name = any(fold(n) == fold(item.name) for n in e.names)
        same_article = bool(item.article) and article == item.article
        close = bool(dh) and hamming(dh, hash_) <= _SAME_PICTURE
        path = root / e.file
        if close and (same_article or same_name) and path.is_file():
            return path
    return None


class LibraryCutter:
    """Background removal of one picture through the library (cached by fingerprint)."""

    def __init__(self, library: MediaLibrary, adjuster: ImageAdjuster, ctx: JobContext) -> None:
        self._library = library
        self._adjuster = adjuster
        self._ctx = ctx

    def __call__(self, picture: Path) -> Path | None:
        imported = self._library.import_file(picture, tags=("brochure", "product-picture"))
        if isinstance(imported, Err):
            return None
        settings = AdjustmentSettings(background_removal=BackgroundRemoval(solid=True))
        cut = self._adjuster.execute(
            AdjustImageCommand(source_asset_id=imported.value.asset.id, settings=settings),
            self._ctx,
        )
        if isinstance(cut, Err):
            _log.info("Cut-out rejected, the original crop stays", extra={"file": str(picture)})
            return None
        found = self._library.local_path(cut.value.asset.id)
        return found.value if isinstance(found, Ok) else None


class LibraryGlow:
    """A product cut-out with a soft glow, made by the library's image adjuster (cached by
    fingerprint: the same picture is lit once, in every later video)."""

    def __init__(
        self,
        library: MediaLibrary,
        adjuster: ImageAdjuster,
        ctx: JobContext,
        rgb: tuple[int, int, int],
    ) -> None:
        self._library = library
        self._adjuster = adjuster
        self._ctx = ctx
        self._colour = HexColor("#{:02X}{:02X}{:02X}".format(*rgb))

    def __call__(self, cutout: Path) -> Path | None:
        imported = self._library.import_file(cutout, tags=("brochure", "product-picture"))
        if isinstance(imported, Err):
            return None
        settings = AdjustmentSettings(
            background_removal=BackgroundRemoval(enabled=False),
            glow=Glow(enabled=True, color=self._colour, opacity=0.75, radius=40.0, spread=10.0),
            canvas=Canvas(width=900, height=900, padding=70),
        )
        lit = self._adjuster.execute(
            AdjustImageCommand(source_asset_id=imported.value.asset.id, settings=settings),
            self._ctx,
        )
        if isinstance(lit, Err):
            _log.info("Glow not made, the cut-out stays", extra={"file": str(cutout)})
            return None
        found = self._library.local_path(lit.value.asset.id)
        return found.value if isinstance(found, Ok) else None


def run_stage(
    *,
    view: EditView,
    transcripts: Mapping[str, AudioIntelligenceTimeline],
    library: MediaLibrary,
    maker: BrochureShowMaker,
    settings: BrochureSettings,
    faces: PipelineFaces | None,
    vault: AssetVault | None,
    cutter: Callable[[Path], Path | None] | None = None,
    glower: Callable[[Path], Path | None] | None = None,
) -> Result[StageOutcome, str]:
    clips = talking_clips(view, library)
    if not clips:
        return Err("the edit has no talking clip to put on the stage")
    spans = spans_of(clips)
    words = timeline_words(view, transcripts)
    rate = view.frame_rate
    command = ShowCommand(
        brochures=settings.files,
        words=words,
        clips=clips,
        duration=float(fr(view.duration)),
        spans=spans,
        fps=(rate.numerator, rate.denominator),
        out_dir=settings.out_dir,
        plate=settings.plate,
        font_bold=settings.font_bold,
        font_regular=settings.font_regular,
        logo=settings.logo,
        known_names=settings.known_names,
        aliases=dict(settings.aliases or {}),
        workers=settings.workers,
        preview_seconds=settings.preview_seconds,
        look=Look.portrait() if settings.portrait else Look(),
        rules=StageRules.short() if settings.portrait else StageRules(),
    )
    art = VaultProductArt(vault, settings.out_dir / "products", settings.era, cutter, glower)
    match maker.execute(command, art, faces):
        case Err(error):
            return Err(str(error))
        case Ok(result):
            pass
    found = library.find_derived_asset(
        view.anchor_asset_id,
        _fingerprint_of(library, view.anchor_asset_id, result.fingerprint),
    )
    if found is None:
        registered = library.register_derived(
            view.anchor_asset_id,
            result.video,
            operation=STAGE_OPERATION,
            config={"fingerprint": result.fingerprint},
            display_name=f"Prospekt-Show {result.fingerprint[:8]}",
            metadata={"report": str(result.report)},
        )
        if isinstance(registered, Err):
            return Err(f"the stage could not be stored: {registered.error}")
        asset_id = registered.value.asset.id
    else:
        asset_id = found.id
    return Ok(StageOutcome(asset_id, spans, result))


def _fingerprint_of(library: MediaLibrary, anchor: str, fingerprint: str) -> str:
    made = library.fingerprint(anchor, STAGE_OPERATION, {"fingerprint": fingerprint})
    return made.value if isinstance(made, Ok) else hashlib.sha256(fingerprint.encode()).hexdigest()


def stage_events(stage: StageOutcome) -> tuple[SyncEvent, ...]:
    """The stage's own moments as sound sync points: a new sheet slides in (a short whoosh),
    a product comes out of the page (a pop). Small camera pushes stay silent."""
    out: list[SyncEvent] = []
    shots = stage.result.plan.shots
    for prev, shot in pairwise(shots):
        if prev.sheet.key != shot.sheet.key:
            out.append(
                SyncEvent(
                    event_id=f"stage:page:{shot.start:.2f}",
                    source=EventSource.GRAPHICS,
                    kind="page_turn",
                    timeline_at=rat(Fraction(str(round(shot.start, 3)))),
                    strength=0.75,
                    is_mandatory=True,
                    mix_profile="TRANSITION",
                    context_text="brochure page turn",
                )
            )
    for f in stage.result.plan.focuses:
        out.append(
            SyncEvent(
                event_id=f"stage:focus:{f.item_id}:{f.start:.2f}",
                source=EventSource.GRAPHICS,
                kind="pop_in",
                timeline_at=rat(Fraction(str(round(f.start + 0.25, 3)))),
                strength=0.85,
                is_mandatory=True,
                mix_profile="UI_POP",
                context_text="brochure product pop",
            )
        )
    return tuple(out)
