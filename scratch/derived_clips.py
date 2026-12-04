"""Derived clips of a long-form unboxing, made INSIDE the pipeline run.

``scratch/run_pipeline.py`` calls ``derive`` before it plans anything, so one command makes the
whole video: the hook (a second recording in a window over the talking head), the recap of the
earlier part, the firework montage and the shop recording in its window. Each entry of the run
config (``showcase``, ``recap``, ``montage``, ``screen_card``) is built by the reusable vfx_engine
functions (never a hand edit), only when its inputs or settings changed (a ``.key`` file beside
the clip), and comes back as what the pipeline understands:

* the hook REPLACES the take in the inputs (the original stays untouched);
* the recap, the montage and the screen clip are ``interludes`` (whole clips placed after the
  sentence that says their anchor phrase);
* each gets its graphic as a ``graphics`` wish (``part_recap``, ``cinema_bars``, ``window_card``).

The ``make_*.py`` scripts next to this file are only previews of the same functions.
"""

import hashlib
import json
import re
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from media_house.core.application.ports import ProcessRunner, ProcessSpec
from media_house.core.infrastructure.process import SubprocessRunner
from media_house.modules.audio_intelligence.application.contracts import AudioCatalog
from media_house.modules.media_library.application.contracts import MediaLibrary
from media_house.modules.screen_recording_intelligence.application.contracts import (
    PlanRecordingCommand,
    PlanScreenRecording,
)
from media_house.modules.screen_recording_intelligence.infrastructure.ffmpeg_probe import (
    FfmpegRecordingProbe,
)
from media_house.modules.vfx_engine.domain.highlights import pick_highlights
from media_house.modules.vfx_engine.domain.montage import cut_list
from media_house.modules.vfx_engine.domain.product_reel import (
    Hit,
    ProductLine,
    body_layout,
    distinct_words,
    find_phrase,
    find_products,
    frequent,
    product_lines,
)
from media_house.modules.vfx_engine.domain.showcase import ShowcaseLayout, ShowcaseSound, WindowRect
from media_house.modules.vfx_engine.infrastructure.bookend_render import render_bookend
from media_house.modules.vfx_engine.infrastructure.montage_render import (
    measure_moments,
    render_montage,
)
from media_house.modules.vfx_engine.infrastructure.recap_render import (
    cut_lines,
    envelope,
    read_json3,
    render_recap,
)
from media_house.modules.vfx_engine.infrastructure.reel_render import (
    ReelCut,
    render_reel,
)
from media_house.modules.vfx_engine.infrastructure.screen_clip import render_screen_clip
from media_house.modules.vfx_engine.infrastructure.showcase_render import render_showcase
from media_house.modules.vfx_engine.infrastructure.voiceover_render import (
    render_voiceover,
)
from media_house.modules.video_intelligence.application.contracts import (
    ProductSpot,
    ProductSpotter,
    VideoCatalog,
)
from media_house.modules.visual_asset_generation.infrastructure.static_matte import (
    render_person_matte,
)
from media_house.shared.errors import Err


class SfxEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    at: float
    file: Path
    gain_db: float = -8.0
    ends_at: bool = False


class ShowcaseEntry(BaseModel):
    """The hook: ``show`` in a window over ``main`` (big first, then into a corner)."""

    model_config = ConfigDict(extra="forbid")

    main: Path
    show: Path
    out: Path
    seconds: float
    window: tuple[float, float]
    main_start: float = 0.0
    show_start: float = 0.0
    shrink_at: float = 0.0
    #: mosaic block sizes that never resolve (a teaser); empty: the mosaic resolves to sharp
    veil: list[int] = []
    crop: tuple[float, float, float] | None = None
    eq: str = ""
    #: keep the person sharp inside the mosaic (a locked-off shot: the model cuts them out)
    person_matte: bool = False
    sfx: list[SfxEntry] = []


class RecapEntry(BaseModel):
    """The recap of the earlier part: its best lines, cut fast, under the ``part_recap`` graphic."""

    model_config = ConfigDict(extra="forbid")

    footage: Path
    captions: Path
    thumbnail: Path
    out: Path
    anchor: str
    title: str = ""
    sub: str = ""
    count: int = 6
    previous: str = "TEIL 1"
    this: str = "TEIL 2"


class MontageSource(BaseModel):
    """A further recording the montage switches to (another angle on the same subject)."""

    model_config = ConfigDict(extra="forbid")

    footage: Path
    start: float = 0.0
    end: float


class MontageEntry(BaseModel):
    """A firework montage from clean stretches of one or more recordings, under letterbox bars.
    It moves on through the footage and switches framing and recording from slice to slice."""

    model_config = ConfigDict(extra="forbid")

    footage: Path
    out: Path
    end: float
    #: The sentence after which it plays as an interlude; empty = it only covers (see
    #: ``ProductReelEntry.opening``).
    anchor: str = ""
    start: float = 0.0
    bpm: float = 120.0
    label: str = ""
    #: seconds after the anchor phrase starts that the bars close
    bars_offset: float = 1.0
    also: list[MontageSource] = []
    #: The frame (a Short: 1080x1920), the stages (slice length in beats, how many) and whether
    #: the letterbox bars lie over it; ``None`` = the default long-form montage.
    width: int = 1920
    height: int = 1080
    stages: list[tuple[float, int]] | None = None
    hold_beats: float = 2.0
    bars: bool = True


class ScreenCardEntry(BaseModel):
    """A screen recording of the shop, small in a window on the black grid."""

    model_config = ConfigDict(extra="forbid")

    recording: Path
    out: Path
    #: Empty = no interlude and no graphic: the clip only covers (a Short's ending).
    anchor: str = ""
    #: A tall canvas (a Short: 1080x1920, the window is as wide as ``window_width``) with the
    #: shop's address under it, instead of the long-form window card.
    tall: bool = False
    seconds: float = 7.0
    title: str = ""
    url: str = ""
    logo: Path | None = None
    window_width: int = 1100
    offset: float = 0.3


class BookendEntry(BaseModel):
    """The channel intro and outro in the shape of a Short (9:16), with a mosaic at the opening
    and closing: the intro resolves out of blocks and breaks into blocks again as the take starts,
    the outro the other way round."""

    model_config = ConfigDict(extra="forbid")

    intro_seconds: float = 4.2
    outro_seconds: float = 3.4
    #: Seconds of mosaic at the clip's outer end (the brand side) and at the take's side.
    mosaic_outer: float = 0.8
    mosaic_inner: float = 0.45
    #: The intro's logo sits in the middle: shown larger. The outro keeps its edges.
    intro_zoom: float = 1.7
    out_dir: Path


class OverviewEntry(BaseModel):
    """The overview of the fireworks as a mosaic that never resolves (a teaser: the viewer is
    kept hungry), the whole frame, for the opening of a Short."""

    model_config = ConfigDict(extra="forbid")

    footage: Path
    out: Path
    anchor: str = ""
    start: float = 0.0
    seconds: float = 3.0
    veil: tuple[int, int] = (56, 36)


class ProductReelEntry(BaseModel):
    """Every product the take says, shown from the long recordings where it is held up.

    The take reads its list aloud ("Smaragd ... Medusa ..."). Each name is looked up in the words of
    ``sources`` (where the product is unboxed and named); the recording and moment where the
    article is best seen win. The part of the Short that tells the products becomes ONE clip,
    ``out``: a fast picture reel with a caption per name, under a voice-over cut from the take to
    the names alone, every name starting a little before the one before ends (overlapping
    voices). The Short plays it after the take's first sentence; the take's list is cut. The take
    is never changed, and with ``voice_track`` it is only ever a voice (black picture)."""

    model_config = ConfigDict(extra="forbid")

    take: Path
    sources: list[Path]
    out: Path
    #: Clips that cover the take's first sentence, one after the other (a Short's opening), and the
    #: speech after the last product (its ending).
    opening: list[Path] = []
    closing: list[Path] = []
    #: Sentences of the closing speech that are cut (the net sum).
    drop_phrases: list[str] = []
    #: A product the take names badly (the recogniser): a part of its name -> the words the long
    #: recordings say it with ("Tapematch": "Tape Match").
    aliases: dict[str, str] = {}
    #: The take only as a voice: a copy with a black picture (its sound untouched, the time the
    #: same). The Short is made from the copy, so the speaker can never show.
    voice_track: Path | None = None
    #: Seconds a name starts before the one before it ends, the longest a name is said, the
    #: seconds of silence kept around a word, the seconds the last picture stays after its name.
    overlap: float = 0.3
    longest: float = 1.4
    pad: tuple[float, float] = (0.03, 0.07)
    tail: float = 0.3
    width: int = 1080
    height: int = 1920


class CoverSpec(BaseModel):
    """A cover of a stretch of one recording by a stretch of another (ids are made by the run)."""

    footage: Path
    over: Path
    over_start: float
    over_end: float
    footage_start: float
    most: float
    note: str


class SkipSpec(BaseModel):
    """A stretch of a take that is not played (it is shown in the reel instead)."""

    take: Path
    start: float
    end: float
    reason: str
    #: Only the words inside it go (a price off a name), not whole sentences.
    words: bool = False


class Derived(BaseModel):
    """What the run takes over: the inputs, the whole-clip placements and the graphic wishes."""

    files: list[Path]
    #: The channel intro without its leading black, when it has one (else ``None``).
    intro: Path | None = None
    outro: Path | None = None
    interludes: dict[Path, str] = {}
    graphics: list[dict[str, object]] = []
    covers: list[CoverSpec] = []
    skips: list[SkipSpec] = []
    #: Where the reel goes when the config names no sentence.
    reel_anchor: str = ""


def _key(entry: BaseModel, *sources: Path) -> str:
    stats = [(str(p), p.stat().st_size, int(p.stat().st_mtime)) for p in sources if p.exists()]
    text = json.dumps([entry.model_dump(mode="json"), stats], sort_keys=True, default=str)
    return hashlib.sha256(text.encode()).hexdigest()[:20]


def _fresh(out: Path, key: str) -> bool:
    mark = out.with_suffix(".key")
    return out.exists() and mark.exists() and mark.read_text(encoding="utf-8") == key


def _mark(out: Path, key: str) -> None:
    out.with_suffix(".key").write_text(key, encoding="utf-8")


def _probe(runner: ProcessRunner, path: Path) -> tuple[int, int, float]:
    """(width, height, duration s) of a recording."""
    done = runner.run(
        ProcessSpec(
            "ffprobe",
            ["-v", "error", "-select_streams", "v:0", "-show_entries",
             "stream=width,height:format=duration", "-of", "json", str(path)],
            check=True,
        )
    )  # fmt: skip
    data = json.loads(done.stdout)
    stream = data["streams"][0]
    return int(stream["width"]), int(stream["height"]), float(data["format"]["duration"])


_BLACK = re.compile(r"black_start:([\d.]+)\s+black_end:([\d.]+)")


def _without_leading_black(runner: ProcessRunner, clip: Path, out: Path) -> Path | None:
    """``clip`` from the end of its leading black (a fade in from black next to a hook is a black
    hole in the edit), stream copy; ``None`` when it does not start black."""
    done = runner.run(
        ProcessSpec(
            "ffmpeg",
            ["-hide_banner", "-i", str(clip), "-vf", "blackdetect=d=0.2:pix_th=0.08", "-an",
             "-f", "null", "-"],
            check=True,
        )
    )  # fmt: skip
    first = _BLACK.search(done.stderr)
    if first is None or float(first.group(1)) > 0.05:
        return None
    key = f"{clip}:{clip.stat().st_size}:{first.group(2)}"
    if not (out.exists() and out.with_suffix(".key").read_text(encoding="utf-8") == key):
        runner.run(
            ProcessSpec(
                "ffmpeg",
                ["-y", "-loglevel", "error", "-ss", first.group(2), "-i", str(clip), "-c", "copy",
                 str(out)],
                check=True,
                timeout_seconds=600,
            )
        )  # fmt: skip
        out.with_suffix(".key").write_text(key, encoding="utf-8")
    print(f"derived: the intro without its {first.group(2)} s of leading black: {out.name}")
    return out


def _bookend(
    runner: ProcessRunner, source: Path, out: Path, seconds: float, mosaic_in: float,
    mosaic_out: float, zoom: float = 1.0,
) -> Path:  # fmt: skip
    key = f"{source}:{source.stat().st_size}:{seconds}:{mosaic_in}:{mosaic_out}:{zoom}:v2"
    if not (out.exists() and out.with_suffix(".key").read_text(encoding="utf-8") == key):
        render_bookend(
            runner=runner, source=source, out=out, seconds=seconds, mosaic_in=mosaic_in,
            mosaic_out=mosaic_out, zoom=zoom,
        )  # fmt: skip
        out.with_suffix(".key").write_text(key, encoding="utf-8")
    print(f"derived: {source.name} as a Short bookend with a mosaic: {out.name}")
    return out


def _showcase(runner: ProcessRunner, e: ShowcaseEntry) -> None:
    key = _key(e, e.main, e.show)
    if _fresh(e.out, key):
        print(f"derived: {e.out.name} is current")
        return
    matte: Path | None = None
    if e.person_matte:
        matte = e.out.with_name(e.out.stem + "_matte.mkv")
        _w, _h, length = _probe(runner, e.show)
        print(f"derived: person matte of {e.show.name} ({length:.0f} s) ...")
        render_person_matte(runner=runner, footage=e.show, start=0.0, duration=length, out=matte)
    layout = ShowcaseLayout(
        start=e.window[0], end=e.window[1], shrink_at=e.shrink_at, veil=tuple(e.veil),
        mosaic=() if e.veil else (96, 48, 24, 12), source_crop=e.crop, source_eq=e.eq,
        big=WindowRect(0.17, 0.09, 0.66), small=WindowRect(0.62, 0.04, 0.36),
    )  # fmt: skip
    print(f"derived: the hook {e.out.name} ...")
    render_showcase(
        runner=runner, main=e.main, main_start=e.main_start, duration=e.seconds, show=e.show,
        show_start=e.show_start, out=e.out, layout=layout, person_matte=matte,
        sounds=[ShowcaseSound(s.at, str(s.file), s.gain_db, s.ends_at) for s in e.sfx],
    )  # fmt: skip
    _mark(e.out, key)


def _recap(runner: ProcessRunner, e: RecapEntry) -> tuple[dict[str, object], dict[str, object]]:
    """The clip's wish for the graphic (its spec is also what the clip is built to)."""
    _w, _h, span = _probe(runner, e.footage)
    meta = e.out.with_suffix(".json")
    key = _key(e, e.footage, e.captions)
    if not (_fresh(e.out, key) and meta.exists()):
        lines, words = read_json3(e.captions)
        moments = pick_highlights(lines, count=e.count)
        chosen = [ln for ln in lines if any(abs(ln.start - m.start) < 1e-6 for m in moments)]
        print(f"derived: the recap {e.out.name} from {len(chosen)} lines of {e.footage.name} ...")
        cuts = cut_lines(envelope(runner, e.footage), chosen, words)
        render_recap(runner=runner, footage=e.footage, cuts=cuts, out=e.out)
        at, marks = 0.0, []
        for c in cuts:
            marks.append([round(at, 2), round(c.start)])
            at += c.length
        meta.write_text(
            json.dumps({"marks": marks, "length": round(3.2 + at, 2)}), encoding="utf-8"
        )
        _mark(e.out, key)
    info = json.loads(meta.read_text(encoding="utf-8"))
    ins, tail = 1.0, 1.4
    duration = round(ins + float(info["length"]) + tail, 2)
    spec = {
        "from": e.previous, "to": e.this, "title": e.title, "sub": e.sub, "span": round(span),
        "ins": ins, "thumb": 3.2, "tail": tail, "dur": duration, "marks": info["marks"],
    }  # fmt: skip
    wish = {
        "kind": "scene", "say": e.anchor, "variant": "overlay", "offset": 0.0, "duration": duration,
        "slots": {
            "component": "part_recap",
            "images": ["file:" + str(e.thumbnail)],
            "spec": json.dumps(spec, ensure_ascii=False),
        },
    }  # fmt: skip
    return wish, {}


def _motion(app: object, runner: ProcessRunner, footage: Path) -> tuple[list[float] | None, float]:
    """The footage's ``motion_energy`` curve from the video analysis (and its samples per
    second): the pipeline's own measurement of how the camera moves."""
    library = app.container.resolve(MediaLibrary)  # type: ignore[attr-defined]
    imported = library.import_file(footage)
    if isinstance(imported, Err):
        return None, 0.0
    found = app.container.resolve(VideoCatalog).latest(imported.value.asset.id)  # type: ignore[attr-defined]
    analysis = None if isinstance(found, Err) or found.value is None else found.value[0]
    if analysis is None:
        return None, 0.0
    _w, _h, length = _probe(runner, footage)
    curve = next((c for c in analysis.curves if c.name == "motion_energy"), None)
    if curve is None or not length:
        return None, 0.0
    return list(curve.values), len(curve.values) / length


def _montage(app: object, runner: ProcessRunner, e: MontageEntry) -> dict[str, object] | None:
    recordings = [(e.footage, e.start, e.end), *((a.footage, a.start, a.end) for a in e.also)]
    key = _key(e, *(r[0] for r in recordings))
    if not _fresh(e.out, key):
        moments = []
        for index, (path, start, end) in enumerate(recordings):
            motion, rate = _motion(app, runner, path)
            print(
                f"derived: the montage {e.out.name}: {path.name} {start:.0f}-{end:.0f} s "
                f"({'with' if motion else 'without'} the camera's steadiness) ..."
            )
            moments += measure_moments(
                runner, path, start=start, end=end, motion=motion, motion_rate=rate, source=index
            )
        cuts = cut_list(
            moments,
            bpm=e.bpm,
            hold_beats=e.hold_beats,
            **({} if e.stages is None else {"stages": tuple(e.stages)}),
        )
        render_montage(
            runner=runner, footage=[r[0] for r in recordings], cuts=cuts, out=e.out,
            width=e.width, height=e.height,
        )  # fmt: skip
        e.out.with_suffix(".length").write_text(str(sum(c.length for c in cuts)), encoding="utf-8")
        _mark(e.out, key)
    if not e.bars:
        return None
    length = float(e.out.with_suffix(".length").read_text(encoding="utf-8"))
    spec = {"ratio": 2.39, "label": e.label}
    return {
        "kind": "scene", "say": e.anchor, "variant": "overlay", "offset": e.bars_offset,
        "duration": round(length + 0.8, 2),
        "slots": {"component": "cinema_bars", "spec": json.dumps(spec, ensure_ascii=False)},
    }  # fmt: skip


def _overview(runner: ProcessRunner, e: OverviewEntry) -> None:
    key = _key(e, e.footage)
    if _fresh(e.out, key):
        return
    print(f"derived: the overview {e.out.name}: {e.footage.name} as a mosaic ...")
    render_bookend(
        runner=runner, source=e.footage, out=e.out, seconds=e.seconds, start=e.start,
        zoom=3.2, veil=e.veil,
    )  # fmt: skip
    _mark(e.out, key)


def _words_of(app: object, path: Path) -> list[tuple[str, float, float]]:
    """The recorded words of ``path`` (the pipeline's own transcript of it)."""
    library = app.container.resolve(MediaLibrary)  # type: ignore[attr-defined]
    imported = library.import_file(path)
    if isinstance(imported, Err):
        return []
    found = app.container.resolve(AudioCatalog).latest(imported.value.asset.id)  # type: ignore[attr-defined]
    if isinstance(found, Err) or found.value is None:
        return []
    return [(w.raw_word, w.start, w.end) for w in found.value[0].transcript.words]


_NOT_PRODUCT = frozenset({"gutscheincode", "kommen", "steuern", "wir", "code", "sparen"})


def _says(words: list[tuple[str, float, float]]) -> set[str]:
    """The plain lower-case words of a stretch."""
    return {"".join(c for c in w[0].lower() if c.isalnum()) for w in words}


def _voice_track(runner: ProcessRunner, take: Path, out: Path, width: int, height: int) -> None:
    """``take``'s sound under a black picture of the same length (the take is never changed)."""
    key = hashlib.sha256(f"vt1|{take.stat().st_size}|{width}x{height}".encode()).hexdigest()[:16]
    if _fresh(out, key):
        return
    length = _probe(runner, take)[2]
    print(f"derived: the voice track {out.name}: {take.name}'s sound over black, {length:.0f} s")
    out.parent.mkdir(parents=True, exist_ok=True)
    runner.run(
        ProcessSpec(
            "ffmpeg",
            ["-y", "-loglevel", "error", "-f", "lavfi",
             "-i", f"color=c=black:s={width}x{height}:r=30000/1001:d={length:.3f}",
             "-i", str(take), "-map", "0:v", "-map", "1:a:0", "-c:v", "libx264",
             "-preset", "veryfast", "-tune", "stillimage", "-crf", "35", "-pix_fmt", "yuv420p",
             "-c:a", "copy", "-t", f"{length:.3f}", "-movflags", "+faststart", str(out)],
            check=True,
            timeout_seconds=1800,
        )
    )  # fmt: skip
    _mark(out, key)


def _bounded(
    said: list[tuple[str, float, float]], a: float, b: float, pad: tuple[float, float]
) -> tuple[float, float]:
    """``a``-``b`` widened by the pads, never into a neighbouring word."""
    before = max([w[2] for w in said if w[1] < a - 1e-3] or [0.0])
    after = min([w[1] for w in said if w[1] > b - 1e-3] or [b + pad[1]])
    return max(a - pad[0], min(before, a)), min(b + pad[1], max(after, b))


def _clip_covers(
    runner: ProcessRunner, take: Path, clips: list[Path], start: float, end: float, note: str
) -> list[CoverSpec]:
    """``clips`` one after the other over the take's stretch ``start``-``end``."""
    covers: list[CoverSpec] = []
    cursor = start
    for i, clip in enumerate(clips):
        stop = end if i == len(clips) - 1 else min(end, cursor + _probe(runner, clip)[2])
        covers.append(
            CoverSpec(
                footage=clip, over=take, over_start=cursor, over_end=stop, footage_start=0.0,
                most=stop - cursor, note=note,
            )
        )  # fmt: skip
        cursor = stop
        if cursor >= end:
            break
    if end - cursor > 0.05:
        print(f"derived: the {note} clips are {end - cursor:.1f} s short of the speech")
    return covers


def _group_covers(
    runner: ProcessRunner,
    take: Path,
    clips: list[Path],
    groups: list[tuple[float, float]],
    note: str,
) -> list[CoverSpec]:
    """``clips`` laid one after the other over the stretches of speech that are kept: a clip is
    used up by speech, never by the pauses between the stretches (those are cut)."""
    lengths = [_probe(runner, c)[2] for c in clips]
    covers: list[CoverSpec] = []
    index, used = 0, 0.0
    for start, end in groups:
        cursor = start
        while cursor < end - 0.02 and index < len(clips):
            piece = min(end - cursor, lengths[index] - used)
            covers.append(
                CoverSpec(
                    footage=clips[index], over=take, over_start=cursor, over_end=cursor + piece,
                    footage_start=used, most=piece, note=note,
                )
            )  # fmt: skip
            cursor += piece
            used += piece
            if used >= lengths[index] - 0.02:
                index, used = index + 1, 0.0
        if cursor < end - 0.05:
            print(f"derived: the {note} clips are {end - cursor:.1f} s short of the speech")
            break
    return covers


def _speech_groups(
    said: list[tuple[str, float, float]],
    after: float,
    dropped: list[tuple[float, float]],
    pad: tuple[float, float],
    gap: float = 0.6,
) -> list[tuple[float, float]]:
    """The stretches of speech after ``after`` that stay (not the dropped phrases), split where
    the speaker pauses for more than ``gap`` seconds (the editor cuts those pauses)."""
    words = [
        w
        for w in said
        if w[1] >= after - 1e-3 and not any(a - 1e-3 <= w[1] < b for a, b in dropped)
    ]
    groups: list[list[tuple[str, float, float]]] = []
    for w in words:
        if groups and w[1] - groups[-1][-1][2] <= gap:
            groups[-1].append(w)
        else:
            groups.append([w])
    return [_bounded(said, g[0][1], g[-1][2], pad) for g in groups]


def _pick_views(
    app: object,
    runner: ProcessRunner,
    e: ProductReelEntry,
    kept: list[tuple[ProductLine, list[Hit]]],
    queries: dict[float, str],
    paths: dict[str, Path],
    key: str,
) -> dict[float, tuple[str, float, float, float, float, float]]:
    """Per product, where its article is held up in focus: (recording, second, crop centre x and
    y, crop height, score). The recordings that name it are searched (the two best hits); the
    best crop of all wins."""
    folder = e.out.parent / "products"
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / "picks.json"
    marker = file.with_suffix(".key")
    picks: dict[str, list[object]] = {}
    if file.exists() and marker.exists() and marker.read_text(encoding="utf-8") == key:
        picks = json.loads(file.read_text(encoding="utf-8"))
    spotter = app.container.resolve(ProductSpotter)  # type: ignore[attr-defined]
    for ln, hits in kept:
        slot = f"{ln.start:.2f}"
        if slot in picks:
            continue
        best: tuple[Hit, ProductSpot] | None = None
        for hit in hits[:4]:
            spot = spotter.spot(paths[hit.take], hit.at, queries[ln.start])
            if best is None or spot.score > best[1].score:
                best = (hit, spot)
        if best is None:
            raise SystemExit(f"no recording names {ln.name!r}")
        hit, spot = best
        picks[slot] = [hit.take, spot.start, spot.cx, spot.cy, spot.height, spot.score]
        print(
            f"derived: {ln.name!r}: held up in {hit.take} at {spot.start:.1f} s "
            f"(crop {spot.cx:.2f}/{spot.cy:.2f}, height {spot.height:.2f}, sure {spot.score:.2f})"
        )
        file.write_text(json.dumps(picks), encoding="utf-8")
        marker.write_text(key, encoding="utf-8")
    return {float(k): (str(v[0]), *(float(x) for x in v[1:])) for k, v in picks.items()}  # type: ignore[arg-type,misc]


def _caption_of(words: list[tuple[str, float, float]]) -> str:
    """What the name is called on screen: its words, capitals, no marks."""
    text = " ".join("".join(c for c in w[0] if c.isalnum()) for w in words)
    return " ".join(text.upper().split())


def _product_reel(
    app: object, runner: ProcessRunner, e: ProductReelEntry
) -> tuple[list[CoverSpec], list[SkipSpec], str]:
    """The covers of the Short's opening and ending, the stretches of the take that are not played
    (the list: the product clip tells it) and the phrase the product clip follows."""
    said = _words_of(app, e.take)
    takes = {p.name: _words_of(app, p) for p in e.sources}
    paths = {p.name: p for p in e.sources}
    lines = product_lines(said)
    makes = frequent(lines)
    voice = {ln.start: distinct_words(ln, makes, e.longest) or list(ln.name_words) for ln in lines}
    kept: list[tuple[ProductLine, list[Hit]]] = []
    queries: dict[float, str] = {}
    for line in lines:
        if _NOT_PRODUCT & _says(voice[line.start]):
            continue
        alias = next((v for k, v in e.aliases.items() if k.lower() in line.name.lower()), None)
        queries[line.start] = alias or " ".join(w[0] for w in voice[line.start])
        hits = find_products(queries[line.start], takes)
        if not hits:
            print(f"derived: no recording shows {line.name!r}: it is not shown")
            continue
        kept.append((line, hits))
    if not kept or not said:
        return [], [], ""
    key = _key(e, e.take, *e.sources) + "v8"
    views = _pick_views(app, runner, e, kept, queries, paths, key)
    spans = [
        _bounded(said, voice[ln.start][0][1], voice[ln.start][-1][2], e.pad) for ln, _h in kept
    ]
    lengths = [end - start for start, end in spans]
    starts = body_layout(lengths, e.overlap)
    ends = [*starts[1:], starts[-1] + lengths[-1] + e.tail]
    pictures = [b - a for a, b in zip(starts, ends, strict=True)]
    total = starts[-1] + lengths[-1] + e.tail
    mark = key + f"{e.overlap}{e.longest}{e.pad}{e.tail}" + "".join(f"{a:.2f}" for a in starts)
    if not _fresh(e.out, mark):
        print(f"derived: the product clip {e.out.name}: {len(kept)} products in {total:.1f} s")
        cuts = []
        for (ln, _h), length in zip(kept, pictures, strict=True):
            take_name, at, cx, cy, height, _sure = views[round(ln.start, 2)]
            cuts.append(
                ReelCut(
                    paths[take_name], max(0.0, at - 0.1), length, box=(cx, cy, height),
                    caption=_caption_of(voice[ln.start]),
                )
            )  # fmt: skip
        silent = e.out.with_name(e.out.stem + "_picture.mp4")
        render_reel(runner=runner, cuts=cuts, out=silent, width=e.width, height=e.height)
        render_voiceover(
            runner=runner, reel=silent, recording=e.take, spans=spans, starts=starts,
            length=total, out=e.out,
        )  # fmt: skip
        silent.unlink(missing_ok=True)
        _mark(e.out, mark)
    # the take plays its first sentence and its ending; the list in between is the product clip's
    first = next((w for w in said if w[0].strip().endswith((".", "!", "?"))), said[0])
    hook_end = first[2]
    closing_start = kept[-1][0].end
    skips = [
        SkipSpec(take=e.take, start=hook_end + 0.01, end=closing_start, reason="told in the clip")
    ]
    for phrase in e.drop_phrases:
        if (span := find_phrase(said, phrase)) is None:
            print(f"derived: the phrase {phrase!r} is not in the take")
            continue
        skips.append(SkipSpec(take=e.take, start=span[0], end=span[1], reason="price talk"))
    covers: list[CoverSpec] = []
    if e.opening:
        covers += _clip_covers(runner, e.take, e.opening, said[0][1], hook_end, "opening")
    if e.closing:
        dropped = [d for d in (find_phrase(said, ph) for ph in e.drop_phrases) if d is not None]
        groups = _speech_groups(said, closing_start, dropped, e.pad)
        covers += _group_covers(runner, e.take, e.closing, groups, "closing")
    if e.voice_track is not None:
        _voice_track(runner, e.take, e.voice_track, e.width, e.height)
        covers = [c.model_copy(update={"over": e.voice_track}) for c in covers]
        skips = [k.model_copy(update={"take": e.voice_track}) for k in skips]
    phrase_before = " ".join(w[0] for w in said if w[2] <= hook_end)[-40:].strip()
    print(
        f"derived: {len(kept)} of the take's products are shown; the take's list "
        f"({closing_start - hook_end:.0f} s) is cut; the clip plays after '{phrase_before}'"
    )
    return covers, skips, " ".join(phrase_before.split()[-3:])


def _screen_card(runner: ProcessRunner, scratch: Path, e: ScreenCardEntry) -> dict[str, object]:
    key = _key(e, e.recording)
    meta = e.out.with_suffix(".json")
    if not (_fresh(e.out, key) and meta.exists()):
        probe = FfmpegRecordingProbe(runner, scratch)
        plan = PlanScreenRecording(probe, None).plan(
            PlanRecordingCommand(path=e.recording, steps=(), read_text=False)
        )
        main = max(plan.crop.segments, key=lambda s: s.t1 - s.t0)
        width, height, _length = _probe(runner, e.recording)
        crop = (main.rect.x0, main.rect.y0, main.rect.x1, main.rect.y1)
        start = max(plan.start_rec_t, main.t0) + 0.3
        seconds = max(2.0, min(e.seconds, main.t1 - start - 0.2))
        aspect = (main.rect.w * width) / (main.rect.h * height)
        w = e.window_width
        h = round(w / aspect / 2) * 2
        canvas = (1080, 1920) if e.tall else (1920, 1080)
        window = (
            (canvas[0] - w) // 2,
            max(150, (canvas[1] - h) // 2 - (0 if e.tall else 20)),
            w,
            h,
        )
        print(
            f"derived: the shop window {e.out.name}: page {crop[0]:.2f}-{crop[2]:.2f} x "
            f"{crop[1]:.2f}-{crop[3]:.2f}, from {start:.1f} s for {seconds:.1f} s"
        )
        render_screen_clip(
            runner=runner, recording=e.recording, start=start, seconds=seconds, crop=crop,
            window=window, out=e.out, canvas=canvas,
        )  # fmt: skip
        meta.write_text(json.dumps({"hole": list(window), "seconds": seconds}), encoding="utf-8")
        _mark(e.out, key)
    info = json.loads(meta.read_text(encoding="utf-8"))
    if not e.anchor:
        return {}
    spec = {"title": e.title, "url": e.url, "hole": info["hole"], "ins": 0.6, "tail": 0.9}
    slots: dict[str, object] = {
        "component": "window_card", "spec": json.dumps(spec, ensure_ascii=False),
    }  # fmt: skip
    if e.logo is not None:
        slots["images"] = ["file:" + str(e.logo)]
    return {
        "kind": "scene", "say": e.anchor, "variant": "overlay", "offset": e.offset,
        "duration": round(float(info["seconds"]) + 0.6, 2), "slots": slots,
    }  # fmt: skip


def derive(
    app: object,
    files: list[Path],
    *,
    scratch: Path,
    showcase: ShowcaseEntry | None = None,
    recap: RecapEntry | None = None,
    montage: MontageEntry | None = None,
    montage_end: MontageEntry | None = None,
    screen_card: ScreenCardEntry | None = None,
    intro: Path | None = None,
    intro_out: Path | None = None,
    outro: Path | None = None,
    bookends: BookendEntry | None = None,
    overview: OverviewEntry | None = None,
    product_reel: ProductReelEntry | None = None,
) -> Derived:
    """Build what the run config asks for; return the inputs and placements to use."""
    runner = SubprocessRunner()
    out = Derived(files=list(files))
    if intro is not None and intro_out is not None:
        out.intro = _without_leading_black(runner, intro, intro_out)
    if bookends is not None:
        src = out.intro or intro
        if src is not None:
            out.intro = _bookend(
                runner, src, bookends.out_dir / "short_intro.mov", bookends.intro_seconds,
                bookends.mosaic_outer, bookends.mosaic_inner, bookends.intro_zoom,
            )  # fmt: skip
        if outro is not None:
            out.outro = _bookend(
                runner, outro, bookends.out_dir / "short_outro.mov", bookends.outro_seconds,
                bookends.mosaic_inner, bookends.mosaic_outer,
            )  # fmt: skip
    if overview is not None:
        _overview(runner, overview)
        if overview.anchor:
            out.interludes[overview.out] = overview.anchor
    if showcase is not None:
        _showcase(runner, showcase)
        out.files = [
            showcase.out if p.resolve() == showcase.main.resolve() else p for p in out.files
        ]
    if recap is not None:
        wish, _ = _recap(runner, recap)
        out.interludes[recap.out] = recap.anchor
        out.graphics.append(wish)
    if montage is not None:
        if (bars := _montage(app, runner, montage)) is not None:
            out.graphics.append(bars)
        if montage.anchor:
            out.interludes[montage.out] = montage.anchor
    if montage_end is not None:
        _montage(app, runner, montage_end)
        if montage_end.anchor:
            out.interludes[montage_end.out] = montage_end.anchor
    if screen_card is not None:
        if wish := _screen_card(runner, scratch, screen_card):
            out.graphics.append(wish)
        if screen_card.anchor:
            out.interludes[screen_card.out] = screen_card.anchor
    if product_reel is not None:
        out.covers, out.skips, phrase = _product_reel(app, runner, product_reel)
        if phrase:
            out.interludes[product_reel.out] = phrase
        voice_track = product_reel.voice_track
        if voice_track is not None and voice_track.exists():
            take = product_reel.take.resolve()
            out.files = [voice_track if p.resolve() == take else p for p in out.files]
    # an interlude must be inspected like every input (the edit needs to know it has sound)
    out.files += [p for p in out.interludes if p not in out.files]
    return out
