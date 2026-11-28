"""Make the brochure show: read the brochures, follow the speech, plan, prepare art, render.

Identity: the render is named after a fingerprint of everything that changes its pixels (the
PDFs' content, the words and clips, the look, the rules, the plate, fonts and the module
version). The same inputs reuse the existing file without rendering.
"""

import hashlib
import json
from collections.abc import Sequence
from dataclasses import asdict, replace
from pathlib import Path

from media_house.modules.brochure_show.application.contracts import (
    BrochureFile,
    ProductArt,
    ProductArtSource,
    ShowCommand,
    ShowResult,
    TalkingClip,
)
from media_house.modules.brochure_show.application.ports import (
    BrochureReader,
    FaceLocator,
    StageRenderer,
)
from media_house.modules.brochure_show.domain.colour import gain, reference
from media_house.modules.brochure_show.domain.layout import read_page
from media_house.modules.brochure_show.domain.mentions import Mention, Word, find_mentions
from media_house.modules.brochure_show.domain.model import (
    Box,
    Brochure,
    BrochureItem,
    ProductPicture,
)
from media_house.modules.brochure_show.domain.qc import Finding, assess
from media_house.modules.brochure_show.domain.stage import (
    StagePlan,
    TimedMention,
    plan_stage,
    sheets_of,
)
from media_house.shared.errors import Err, ExternalSystemError, Ok, Result, ValidationError
from media_house.shared.logging import get_logger

_log = get_logger(__name__)

#: Bump when the planning or the picture changes for the same inputs.
SHOW_VERSION = 5


class MakeShow:
    def __init__(self, reader: BrochureReader, renderer: StageRenderer) -> None:
        self._reader = reader
        self._renderer = renderer

    def execute(
        self,
        command: ShowCommand,
        art: ProductArtSource | None = None,
        faces: FaceLocator | None = None,
    ) -> Result[ShowResult, ValidationError | ExternalSystemError]:
        if not command.brochures:
            return Err(ValidationError("a brochure show needs at least one brochure PDF"))
        missing = [str(b.path) for b in command.brochures if not b.path.is_file()]
        if missing:
            return Err(ValidationError(f"brochure PDF not found: {', '.join(missing)}"))
        try:
            brochures = [self._read(b, command.known_names) for b in command.brochures]
            words = [Word(w.text, w.start, w.end) for w in command.words]
            aliases = {k: tuple(v) for k, v in command.aliases.items()}
            cues = _cues(command.brochures)
            mentions = find_mentions(words, brochures, aliases, cues)
            timed = [
                TimedMention(
                    m.start, m.end, m.brochure_id, m.page, m.item_id, m.score, m.evidence, m.region
                )
                for m in mentions
            ]
            plan = plan_stage(timed, brochures, command.duration, command.rules, command.spans)
            focus_items = _focus_items(plan, brochures)
            files = {b.tag: b for b in command.brochures}
            wanted = focus_items
            if command.keep_all_products and art is not None:
                # every product picture goes to the library once (the next brochure reuses it)
                wanted = [(b, i) for b in brochures for i in b.items if i.picture_index is not None]
            prepared = self._art(wanted, brochures, files, art)
            # a focus needs a clean cut-out: none, or one cut off by the page, means no pop-out
            clean = {a.item_id for a in prepared if a.kind != "clipped"}
            plan = replace(
                plan,
                focuses=tuple(
                    f
                    if f.partner_id is None or f.partner_id in clean
                    else replace(f, partner_id=None)
                    for f in plan.focuses
                    if f.item_id in clean
                ),
            )
            cams = self._cams(command.clips, command, faces)
            prices = self._prices(prepared, brochures, files, command.out_dir / "price_art")
            gains = _cam_gains(cams, faces)
            fingerprint = _fingerprint(command, brochures, cams, prepared, prices, gains)
            command.out_dir.mkdir(parents=True, exist_ok=True)
            out = command.out_dir / f"brochure_show_{fingerprint[:16]}.mp4"
            report = command.out_dir / f"brochure_show_{fingerprint[:16]}.json"
            reused = out.is_file() and out.stat().st_size > 0
            if not reused:
                seconds = (
                    command.duration
                    if command.preview_seconds is None
                    else min(command.duration, command.preview_seconds)
                )
                frames = int(seconds * command.fps[0] / command.fps[1])
                self._renderer.render(
                    plan=plan,
                    look=command.look,
                    fps=command.fps,
                    frames=frames,
                    cams=cams,
                    sheets=_sheet_sources(brochures, files),
                    focus_art=_focus_art(prepared, brochures, files),
                    price_art=prices,
                    cam_gains=gains,
                    plate=command.plate,
                    fonts=(command.font_bold, command.font_regular),
                    logo=command.logo,
                    out=out,
                    workers=command.workers,
                )
            findings = assess(plan, mentions, brochures, command.look, command.rules)
            _write_report(report, plan, mentions, brochures, prepared, fingerprint, findings)
        except ExternalSystemError as exc:
            return Err(exc)
        _log.info(
            "Brochure show ready",
            extra={"video": str(out), "reused": reused, "shots": len(plan.shots),
                   "focuses": len(plan.focuses), "mentions": len(mentions)},
        )  # fmt: skip
        return Ok(
            ShowResult(
                video=out,
                reused=reused,
                plan=plan,
                mentions=tuple(mentions),
                brochures=tuple(brochures),
                art=tuple(prepared),
                report=report,
                fingerprint=fingerprint,
            )
        )

    # --- steps ------------------------------------------------------------------------
    def _read(self, file: BrochureFile, known: Sequence[str]) -> Brochure:
        pages = self._reader.primitives(file.path)
        return Brochure(
            file.tag,
            file.title,
            tuple(read_page(p, known, prefix=f"{file.tag}-") for p in pages),
        )

    def _art(
        self,
        items: Sequence[tuple[Brochure, BrochureItem]],
        brochures: Sequence[Brochure],
        files: dict[str, BrochureFile],
        source: ProductArtSource | None,
    ) -> list[ProductArt]:
        out: list[ProductArt] = []
        for b in brochures:
            mine = [i for br, i in items if br.brochure_id == b.brochure_id]
            if not mine:
                continue
            file = files[b.brochure_id]
            if source is not None:

                def picture_of(
                    item: BrochureItem, folder: Path, path: Path = file.path
                ) -> ProductPicture:
                    index = item.picture_index if item.picture_index is not None else -1
                    out = folder / f"{item.item_id}.png"
                    return self._reader.save_picture(path, item.page, index, out)

                out += source.art_for(b, file, mine, picture_of)
            else:
                out += self._own_art(b, file, mine)
        return out

    def _prices(
        self,
        prepared: Sequence[ProductArt],
        brochures: Sequence[Brochure],
        files: dict[str, BrochureFile],
        folder: Path,
    ) -> dict[str, Path]:
        """Each focused product's price as the retailer printed it: the retailer's own design
        (colour, weight, plate) comes from its brochure, never from a house style that could
        look like another retailer's. A price without a plate of its own is absent (the card
        then sets it plainly)."""
        out: dict[str, Path] = {}
        owners = {i.item_id: b for b in brochures for i in b.items}
        for art in prepared:
            item = next((i for b in brochures if (i := b.item(art.item_id))), None)
            if item is None or item.price is None or art.item_id not in owners:
                continue
            file = files[owners[art.item_id].brochure_id]
            saved = self._reader.save_price(
                file.path, item.page, item.price.box, folder / f"{item.item_id}.png"
            )
            if saved is not None:
                out[art.item_id] = saved
        return out

    def _own_art(
        self, brochure: Brochure, file: BrochureFile, items: Sequence[BrochureItem]
    ) -> list[ProductArt]:
        """Without a library: the designer's cut-out from the PDF where it has one."""
        out: list[ProductArt] = []
        folder = file.path.parent / ".brochure_show_art"
        for item in items:
            if item.picture_index is None or not item.picture_alpha:
                continue
            folder.mkdir(exist_ok=True)
            saved = self._reader.save_picture(
                file.path, item.page, item.picture_index, folder / f"{item.item_id}.png"
            )
            kind = "clipped" if item.picture_clipped else "designer_cutout"
            out.append(ProductArt(item.item_id, Path(saved.path), kind))
        _ = brochure
        return out

    def _cams(
        self, clips: Sequence[TalkingClip], command: ShowCommand, faces: FaceLocator | None
    ) -> list[tuple[float, float, Path, float, tuple[int, int, int, int]]]:
        """Each talking clip with its face cam window (head and shoulders, the cam's shape)."""
        _, _, cw, ch = command.look.cam
        aspect = cw / ch
        out: list[tuple[float, float, Path, float, tuple[int, int, int, int]]] = []
        cache: dict[tuple[str, int], tuple[Box | None, tuple[int, int]]] = {}
        for c in sorted(clips, key=lambda c: c.start):
            length = c.end - c.start
            key = (str(c.path), int(c.source_start // 20))
            if key not in cache:
                times = [c.source_start + length * f for f in (0.2, 0.5, 0.8)]
                cache[key] = faces.face(c.path, times) if faces else (None, (1920, 1080))
            face, (fw, fh) = cache[key]
            out.append((c.start, c.end, c.path, c.source_start, cam_window(face, fw, fh, aspect)))
        return out


def _cam_gains(
    cams: Sequence[tuple[float, float, Path, float, tuple[int, int, int, int]]],
    meter: FaceLocator | None,
) -> list[tuple[float, float, float]]:
    """Per talking clip the multipliers that settle its colour on the show's: a recording made
    on another day (other light) then sits next to the main takes without a jump."""
    identity = (1.0, 1.0, 1.0)
    if meter is None:
        return [identity for _ in cams]
    measured: list[tuple[tuple[float, float, float] | None, float]] = []
    cache: dict[tuple[str, int], tuple[float, float, float] | None] = {}
    for start, end, path, source_start, crop in cams:
        length = end - start
        key = (str(path), int(source_start // 20))
        if key not in cache:
            times = [source_start + length * f for f in (0.15, 0.5, 0.85)]
            cache[key] = meter.tint(path, times, crop)
        measured.append((cache[key], length))
    target = reference([(m, w) for m, w in measured if m is not None])
    if target is None:
        return [identity for _ in cams]
    return [gain(m, target) if m is not None else identity for m, _ in measured]


def _cues(files: Sequence[BrochureFile]) -> dict[str, tuple[str, ...]]:
    """Words that name each brochure: its own cues and the words of its title no other
    brochure's title has ("Prospekt" names none of them)."""
    words = {f.tag: {w.casefold() for w in f.title.split()} for f in files}
    out: dict[str, tuple[str, ...]] = {}
    for f in files:
        others = set().union(*(w for t, w in words.items() if t != f.tag))
        own = tuple(w for w in f.title.split() if w.casefold() not in others and len(w) > 3)
        out[f.tag] = (*f.cues, *own)
    return out


def cam_window(face: Box | None, fw: int, fh: int, aspect: float) -> tuple[int, int, int, int]:
    """Head and shoulders around the face (the face in the upper third), the cam's aspect,
    inside the frame. Without a face: the upper middle of the frame."""
    if face is None:
        h = int(fh * 0.8)
        w = int(h * aspect)
        return ((fw - w) // 2, int(fh * 0.05), w, h)
    face_h = face.h * fh
    h = min(int(face_h * 3.6), fh)
    w = min(int(h * aspect), fw)
    h = int(w / aspect)
    cx = face.cx * fw
    top = face.y * fh - face_h * 0.75
    x = int(min(max(cx - w / 2, 0), fw - w))
    y = int(min(max(top, 0), fh - h))
    return (x, y, w - w % 2, h - h % 2)


def _focus_items(
    plan: StagePlan, brochures: Sequence[Brochure]
) -> list[tuple[Brochure, BrochureItem]]:
    out: list[tuple[Brochure, BrochureItem]] = []
    for f in plan.focuses:
        for item_id in (f.item_id, f.partner_id):
            for b in brochures:
                item = b.item(item_id) if item_id else None
                if item is not None:
                    out.append((b, item))
    return out


def _sheet_sources(
    brochures: Sequence[Brochure], files: dict[str, BrochureFile]
) -> list[tuple[str, Path, tuple[int, ...], str]]:
    out: list[tuple[str, Path, tuple[int, ...], str]] = []
    for b in brochures:
        for s in sheets_of(b):
            labels = [b.pages[p].label for p in s.pages if b.pages[p].label]
            pages = f" · Seite {'-'.join(labels)}" if labels else ""
            out.append((s.key, files[b.brochure_id].path, s.pages, f"{b.title}{pages}"))
    return out


def price_text(cents: int) -> str:
    euros, rest = divmod(cents, 100)
    return f"{euros},{rest:02d} €" if rest else f"{euros},- €"


def _focus_art(
    prepared: Sequence[ProductArt], brochures: Sequence[Brochure], files: dict[str, BrochureFile]
) -> list[tuple[str, Path, str, str, tuple[str, ...], str, int, Box]]:
    items = {i.item_id: (b, i) for b in brochures for i in b.items}
    out: list[tuple[str, Path, str, str, tuple[str, ...], str, int, Box]] = []
    for art in prepared:
        if art.item_id not in items:
            continue
        b, item = items[art.item_id]
        if item.picture is None:
            continue
        label = b.pages[item.page].label
        source = f"{b.title}" + (f" · S. {label}" if label else "")
        price = price_text(item.price.cents) if item.price else item.price_note
        details = tuple(d for d in (item.pack,) if d)
        out.append(
            (art.item_id, art.cutout, item.name, price, details, source, item.page, item.picture)
        )
    _ = files
    return out


def _file_sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _fingerprint(
    command: ShowCommand,
    brochures: Sequence[Brochure],
    cams: Sequence[tuple[float, float, Path, float, tuple[int, int, int, int]]],
    art: Sequence[ProductArt] = (),
    prices: dict[str, Path] | None = None,
    gains: Sequence[tuple[float, float, float]] = (),
) -> str:
    payload = {
        "version": SHOW_VERSION,
        "pdfs": [[b.tag, _file_sha(b.path)] for b in command.brochures],
        "words": [[w.text, round(w.start, 3), round(w.end, 3)] for w in command.words],
        "cams": [
            [round(a, 3), round(b, 3), str(p), round(s, 3), list(c)] for a, b, p, s, c in cams
        ],
        "duration": round(command.duration, 3),
        "spans": [[round(a, 3), round(b, 3)] for a, b in command.spans],
        "fps": list(command.fps),
        "look": command.look.tokens(),
        "rules": asdict(command.rules),
        "plate": str(command.plate or ""),
        "fonts": [str(command.font_bold or ""), str(command.font_regular or "")],
        "logo": str(command.logo or ""),
        "aliases": {k: list(v) for k, v in sorted(command.aliases.items())},
        "known": sorted(command.known_names),
        "preview": command.preview_seconds,
        "items": len([i for b in brochures for i in b.items]),
        # the product pictures of the focus moments (a new glow or cut-out changes the pixels)
        "art": sorted([a.item_id, a.kind, _file_sha(a.cutout)] for a in art if a.cutout.is_file()),
        "prices": sorted([k, _file_sha(v)] for k, v in (prices or {}).items() if v.is_file()),
        "gains": [list(g) for g in gains],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


def _write_report(
    path: Path,
    plan: StagePlan,
    mentions: Sequence[Mention],
    brochures: Sequence[Brochure],
    art: Sequence[ProductArt],
    fingerprint: str,
    findings: Sequence[Finding] = (),
) -> None:
    items = {i.item_id: i for b in brochures for i in b.items}

    def name(item_id: str | None) -> str:
        return items[item_id].name if item_id in items else ""

    report = {
        "fingerprint": fingerprint,
        "version": SHOW_VERSION,
        "brochures": [
            {"tag": b.brochure_id, "title": b.title, "pages": len(b.pages),
             "products": len(b.items)}
            for b in brochures
        ],
        "mentions": [
            {"t": round(m.start, 2), "brochure": m.brochure_id, "page": m.page,
             "item": name(m.item_id), "score": m.score, "evidence": m.evidence}
            for m in mentions
        ],
        "shots": [
            {"start": round(s.start, 2), "end": round(s.end, 2), "mode": s.mode.value,
             "sheet": s.sheet.key, "items": [name(i) for i in s.item_ids], "why": s.why}
            for s in plan.shots
        ],
        "focuses": [
            {"start": round(f.start, 2), "end": round(f.end, 2), "item": name(f.item_id),
             "with": name(f.partner_id)}
            for f in plan.focuses
        ],
        "art": [{"item": name(a.item_id), "kind": a.kind, "file": str(a.cutout)} for a in art],
        "findings": [
            {"t": round(f.at, 2), "check": f.check, "severity": f.severity, "message": f.message}
            for f in findings
        ],
    }  # fmt: skip
    path.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
