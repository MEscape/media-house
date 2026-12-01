"""The asset vault: assets kept for the long term and reused across projects.

A vault entry says WHAT an asset shows (an entity: a brand, a product, a firework plate), in which
season/version, under which licence, and how often it was used. Everything here is pure: matching
entities against spoken words, ranking entries for a request, and deciding which files of a new
project deserve a place in the vault.

The decisions are rules with reasons (every score carries the sentences that produced it), so
the owner can see why an asset was picked or recommended and the result is stable run to run.
"""

import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from difflib import SequenceMatcher
from enum import StrEnum

from media_house.shared.errors import InvariantViolation

#: Tag every vault asset carries in the media library, plus ``vault:kind:<k>`` and
#: ``vault:entity:<slug>`` (so ``MediaQuery(tags=...)`` finds them without reading metadata).
VAULT_TAG = "vault"
#: Metadata key of the vault entry on the library asset.
VAULT_METADATA_KEY = "vault"


class VaultKind(StrEnum):
    """What role an asset plays when it is reused."""

    LOGO = "logo"  # a brand mark (ALDI, Lidl, Weco, Nico)
    PACKSHOT = "packshot"  # one product, clean picture (box, battery)
    PRODUCT_PHOTO = "product_photo"  # a product in a scene (shelf, shop window)
    ARCHIVE = "archive"  # dated material: last year's box, a brochure page
    PLATE = "plate"  # a full-screen background video/still (fireworks, particles)
    FOOTAGE = "footage"  # reusable B-roll (own effect footage)
    MUSIC = "music"
    SFX = "sfx"
    OVERLAY = "overlay"  # transparent overlays, frames, light leaks
    BRAND = "brand"  # channel identity: avatar, intro, outro, banner
    REACTION = "reaction"  # the presenter's reaction poses (thumbnails), tagged ``reaction``
    OTHER = "other"


#: Kinds that show ONE entity and can be presented on screen when it is named.
SHOWABLE = frozenset(
    {VaultKind.LOGO, VaultKind.PACKSHOT, VaultKind.PRODUCT_PHOTO, VaultKind.ARCHIVE}
)


def fold(text: str) -> str:
    """Comparable form of a name: lower case, umlauts spelled out, accents and punctuation gone,
    one space between words ("Colour-Beast" == "colour beast", "Süd" == "sued")."""
    text = (
        text.casefold().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    )
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text).split())


def slug(text: str) -> str:
    return fold(text).replace(" ", "-")


@dataclass(frozen=True, slots=True)
class VaultEntry:
    """One kept asset. ``file`` is relative to the vault folder; ``sha256`` is its identity."""

    key: str
    kind: VaultKind
    entity: str
    file: str
    sha256: str
    aliases: tuple[str, ...] = ()
    brand: str = ""
    #: Season or version the asset shows ("2026/27", "2023"); "" = timeless (a logo).
    era: str = ""
    tags: tuple[str, ...] = ()
    licence: str = ""
    source: str = ""
    #: Who made it, when a third party did (a small on-screen credit whenever it is used).
    credit: str = ""
    #: None = not cleared yet (shown in the UI, never used in a commercial render without it
    #: unless the run allows uncleared material).
    commercial_use: bool | None = None
    notes: str = ""
    added: str = ""
    uses: int = 0
    last_used: str = ""
    #: Prepared look (``cutout``, ``glow``) the planner may ask the library for.
    prepared: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.key or not self.file or not self.sha256:
            raise InvariantViolation("a vault entry needs key, file and sha256")

    @property
    def names(self) -> tuple[str, ...]:
        """Every name the entity may be spoken or written as (canonical first)."""
        seen: list[str] = []
        for n in (self.entity, *self.aliases):
            if n and fold(n) not in {fold(s) for s in seen}:
                seen.append(n)
        return tuple(seen)

    def library_tags(self) -> tuple[str, ...]:
        """The tags the library copy carries."""
        return (
            VAULT_TAG,
            f"vault:kind:{self.kind.value}",
            *(f"vault:entity:{slug(n)}" for n in self.names),
            *((f"vault:brand:{slug(self.brand)}",) if self.brand else ()),
            # the thumbnail module's reaction collection reads this tag
            *(("reaction",) if self.kind is VaultKind.REACTION else ()),
        )

    def reaction_metadata(self) -> dict[str, str]:
        """``reaction`` metadata of a pose from its ``key:value`` tags (expression, gaze ...)."""
        out = {"status": "approved", "kind": "vault"}
        for t in self.tags:
            k, sep, v = t.partition(":")
            if sep and k in {"expression", "gaze", "gesture", "pose_id"}:
                out[k] = v
        return out


# --------------------------------------------------------------------------- #
# Queries
# --------------------------------------------------------------------------- #
@dataclass(frozen=True, slots=True)
class VaultQuery:
    """Advanced search. Every field narrows; ``text`` is fuzzy over names, brand, tags, notes.

    ``era``: an exact season ("2023"), or ``"latest"`` / ``"previous"`` relative to the other
    entries of the SAME entity (the box of this season vs. last season's box)."""

    text: str = ""
    kinds: frozenset[VaultKind] = frozenset()
    entity: str = ""
    brand: str = ""
    era: str = ""
    tags: frozenset[str] = frozenset()
    commercial_only: bool = False
    limit: int = 50


@dataclass(frozen=True, slots=True)
class Hit:
    entry: VaultEntry
    score: float
    why: tuple[str, ...]


def _similar(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def name_score(query: str, entry: VaultEntry) -> float:
    """1.0 exact name, 0.9 all query words inside a name, else the best fuzzy ratio (spelling
    variants of the recogniser: "Colorbeast" vs "Colour Beast")."""
    q = fold(query)
    if not q:
        return 0.0
    best = 0.0
    for n in entry.names:
        f = fold(n)
        if q == f:
            return 1.0
        if set(q.split()) <= set(f.split()):
            best = max(best, 0.9)
        best = max(best, _similar(q.replace(" ", ""), f.replace(" ", "")) * 0.95)
    return best


def _era_key(era: str) -> int:
    """Sortable year of a season ("2026/27" -> 2026, "2023-24" -> 2023, "" -> 0)."""
    m = re.search(r"(19|20)\d\d", era)
    return int(m.group(0)) if m else 0


def search(entries: Iterable[VaultEntry], query: VaultQuery) -> list[Hit]:
    """Entries matching every given criterion, best first (stable: score, then key)."""
    pool = list(entries)
    hits: list[Hit] = []
    for e in pool:
        why: list[str] = []
        score = 1.0
        if query.kinds and e.kind not in query.kinds:
            continue
        if query.commercial_only and e.commercial_use is not True:
            continue
        if (
            query.brand
            and fold(query.brand) != fold(e.brand)
            and fold(query.brand) not in map(fold, e.names)
        ):
            continue
        if query.tags and not query.tags <= {fold(t) for t in e.tags}:
            continue
        if query.entity:
            s = name_score(query.entity, e)
            if s < 0.82:
                continue
            score *= s
            why.append(f"name {s:.2f}")
        if query.text:
            words = fold(query.text).split()
            hay = " ".join(fold(x) for x in (*e.names, e.brand, e.era, *e.tags, e.notes, e.kind))
            found = sum(1 for w in words if w in hay)
            fuzzy = max((name_score(query.text, e),), default=0.0)
            s = max(found / len(words) if words else 0.0, fuzzy)
            if s < 0.5:
                continue
            score *= s
            why.append(f"text {s:.2f}")
        hits.append(Hit(e, score, tuple(why)))
    if query.era:
        hits = _by_era(hits, query.era)
    hits.sort(key=lambda h: (-h.score, h.entry.key))
    return hits[: query.limit]


def _by_era(hits: list[Hit], era: str) -> list[Hit]:
    if era not in {"latest", "previous"}:
        return [h for h in hits if fold(h.entry.era) == fold(era)]
    by_entity: dict[str, list[Hit]] = {}
    for h in hits:
        by_entity.setdefault(fold(h.entry.entity), []).append(h)
    out: list[Hit] = []
    for group in by_entity.values():
        years = sorted({_era_key(h.entry.era) for h in group}, reverse=True)
        want = years[0] if era == "latest" else (years[1] if len(years) > 1 else None)
        out += [
            replace(h, why=(*h.why, f"era {era}")) for h in group if _era_key(h.entry.era) == want
        ]
    return out


# --------------------------------------------------------------------------- #
# Mentions: which vault entities are named in a passage of speech
# --------------------------------------------------------------------------- #
#: Words that say the speaker means an OLDER version ("letztes Jahr", "früher", "Vorjahr").
_PAST = (
    "letztes jahr",
    "letzten jahr",
    "vorjahr",
    "frueher",
    "damals",
    "alte",
    "alten",
    "altes",
    "last year",
    "previous",
    "old",
)
#: How many words before a name may carry a "past" cue.
_PAST_REACH = 6


@dataclass(frozen=True, slots=True)
class Mention:
    """An entity named at word index ``index`` (``count`` words long)."""

    entity: str
    index: int
    count: int
    score: float
    past: bool
    entries: tuple[VaultEntry, ...]


def mentions(
    words: Sequence[str], entries: Iterable[VaultEntry], *, min_score: float = 0.86
) -> list[Mention]:
    """Every place a showable entity is named, earliest first; overlapping names keep the longest
    best match ("Weco Golden Phoenix" beats "Weco"). Spelling variants of the recogniser count
    when they are close (``min_score``); one-word names of 4 letters or fewer must match exactly
    (a fuzzy "Nico" would fire on "nicht")."""
    folded = [fold(w) for w in words]
    by_entity: dict[str, list[VaultEntry]] = {}
    for e in entries:
        if e.kind in SHOWABLE:
            by_entity.setdefault(fold(e.entity), []).append(e)
    found: list[Mention] = []
    for group in by_entity.values():
        names = {fold(n) for e in group for n in e.names if fold(n)}
        for name in names:
            n = len(name.split())
            # the recogniser joins or splits names ("colorbeast", "golden phoe nix")
            for size in sorted({n, max(1, n - 1), n + 1}):
                for i in range(len(folded) - size + 1):
                    window = " ".join(folded[i : i + size])
                    if not window or (size != n and len(name.replace(" ", "")) <= 6):
                        continue
                    if window == name:
                        s = 1.0
                    elif len(name.replace(" ", "")) <= 4:
                        continue
                    else:
                        s = _similar(window.replace(" ", ""), name.replace(" ", ""))
                        if window[:1] != name[:1]:
                            s -= 0.1  # recognisers keep the first letter of a name
                    if s < min_score:
                        continue
                    before = " ".join(folded[max(0, i - _PAST_REACH) : i])
                    past = any(f" {cue} " in f" {before} " for cue in _PAST)
                    found.append(Mention(group[0].entity, i, size, round(s, 3), past, tuple(group)))
    found.sort(key=lambda m: (m.index, -m.count, -m.score))
    kept: list[Mention] = []
    for m in found:
        if any(
            k.index <= m.index < k.index + k.count or m.index <= k.index < m.index + m.count
            for k in kept
        ):
            continue
        kept.append(m)
    return kept


def pick(
    mention: Mention,
    *,
    prefer: Sequence[VaultKind] = (
        VaultKind.PACKSHOT,
        VaultKind.LOGO,
        VaultKind.PRODUCT_PHOTO,
        VaultKind.ARCHIVE,
    ),
    commercial_only: bool = False,
) -> VaultEntry | None:
    """The entry to show for a mention: a "past" mention takes the oldest season, any other the
    newest; then the preferred kind; cleared licences first."""
    pool = [e for e in mention.entries if not commercial_only or e.commercial_use is True]
    if not pool:
        return None
    rank = {k: i for i, k in enumerate(prefer)}

    def key(e: VaultEntry) -> tuple[int, int, int, str]:
        year = _era_key(e.era)
        return (
            year if mention.past else -year,
            rank.get(e.kind, len(rank)),
            0 if e.commercial_use else 1,
            e.key,
        )

    return min(pool, key=key)


# --------------------------------------------------------------------------- #
# Recommendations: which files of a project deserve a place in the vault
# --------------------------------------------------------------------------- #
@dataclass(frozen=True, slots=True)
class Candidate:
    """A file of a project, as the recommender sees it (no I/O here)."""

    path: str
    name: str  # entity guess from the file name ("golden-phoenix" -> "Golden Phoenix")
    role: str  # project folder role: cam, scr, pck, arc, bg, gfx, kontext, ""
    media: str  # image | video | audio | other
    width: int = 0
    height: int = 0
    duration: float = 0.0
    has_alpha: bool = False
    plain_background: bool = False
    sha256: str = ""
    #: Text found in the picture (OCR); a stock plate with text is not reusable.
    text_in_picture: str = ""


@dataclass(frozen=True, slots=True)
class Recommendation:
    candidate: Candidate
    kind: VaultKind
    entity: str
    era: str
    score: float
    reasons: tuple[str, ...]
    #: ``new`` entity, ``new_version`` of a kept entity, ``duplicate`` (already kept).
    status: str = "new"
    brand: str = ""


@dataclass(frozen=True, slots=True)
class ProjectSignals:
    """What the project says about its entities: spoken/script mentions per folded name, names
    that appear in a comparison ("gegen", "statt", "vorher"), the brands of the project."""

    mention_counts: Mapping[str, int] = field(default_factory=dict)
    compared: frozenset[str] = frozenset()
    brands: frozenset[str] = frozenset()
    #: Season the project is about ("2026/27"); a file without its own era gets it.
    season: str = ""


#: File name words that mark one-off, dated material (news screenshots, brochure pages, shop
#: screenshots): useful in this video, rarely in the next.
_ONE_OFF = (
    "news",
    "screenshot",
    "prospekt",
    "brochure",
    "seite",
    "page",
    "forum",
    "anhang",
    "vitrine",
    "etikett",
    "label",
)
#: File name words that say "a previous season" ("vorjahr_", "_2023").
_OLD = ("vorjahr", "vorgaenger", "alt", "old", "archiv")
#: Material of other creators: reference only, never kept for reuse.
_FOREIGN = ("ytref", "yt-referenz", "youtube", "creator")
RECOMMEND_AT = 0.55


def era_of(name: str, season: str) -> str:
    """The season a file name states ("ivanhoe_verpackung_2324" -> "2023/24", "_2023" -> "2023"),
    else the project's own season."""
    f = fold(name)
    if m := re.search(r"\b(\d{2})(\d{2})\b", f):
        a, b = int(m.group(1)), int(m.group(2))
        if b == a + 1:
            return f"20{a:02d}/{b:02d}"
    if m := re.search(r"\b((?:19|20)\d\d)\b", f):
        return m.group(1)
    if any(w in f.split() for w in ("vorjahr",)) and (y := _era_key(season)):
        return f"{y - 1}/{str(y)[-2:]}"
    return season


def _kind_of(c: Candidate, words: set[str]) -> VaultKind | None:
    if c.role == "gfx" and c.media == "image":
        return (
            VaultKind.LOGO
            if words & {"logo", "brand", "marke"} or len(words) <= 3
            else VaultKind.OVERLAY
        )
    if c.role == "pck" and c.media == "image":
        return VaultKind.PACKSHOT
    if c.role == "arc" and c.media == "image":
        return VaultKind.ARCHIVE
    if c.role == "bg":
        return VaultKind.PLATE
    if c.media == "audio":
        return VaultKind.MUSIC if c.duration >= 45 else VaultKind.SFX
    if c.role == "arc" and c.media == "video":
        return VaultKind.FOOTAGE
    if c.media == "image" and words & {"logo"}:
        return VaultKind.LOGO
    return None


def recommend(
    candidates: Iterable[Candidate],
    kept: Iterable[VaultEntry],
    signals: ProjectSignals,
) -> list[Recommendation]:
    """Score every candidate for long-term keeping, best first. Recordings of the presenter and
    screen captures are project material (never recommended); other creators' footage is never
    kept; logos and product pictures of recurring entities are. A product that is compared with
    an older one, or spoken often, is the strongest case: the next season's video compares again."""
    kept = list(kept)
    by_sha = {e.sha256: e for e in kept}
    out: list[Recommendation] = []
    for c in candidates:
        # only the file and its folder speak: the rest of the path is the user's disk
        f = fold(" ".join(c.path.replace("\\", "/").split("/")[-2:]))
        words = set(fold(c.name).split()) | set(f.split())
        if c.role in {"cam", "scr", "kontext"}:
            continue
        if any(w in f for w in _FOREIGN):
            continue
        kind = _kind_of(c, words)
        if kind is None:
            continue
        reasons: list[str] = []
        score = {
            VaultKind.LOGO: 0.7,
            VaultKind.PACKSHOT: 0.45,
            VaultKind.ARCHIVE: 0.3,
            VaultKind.PLATE: 0.45,
            VaultKind.FOOTAGE: 0.2,
            VaultKind.MUSIC: 0.3,
            VaultKind.SFX: 0.3,
            VaultKind.OVERLAY: 0.25,
        }.get(kind, 0.2)
        reasons.append(f"{kind.value}: base {score:.2f}")
        entity, maker = split_brand(c.name)
        name = fold(entity)
        one_off = any(w in f for w in _ONE_OFF) and kind is not VaultKind.LOGO
        n = 0 if one_off else signals.mention_counts.get(name, 0)
        if n:
            add = min(0.2, 0.04 * n)
            score += add
            reasons.append(f"named {n}x in this project (+{add:.2f})")
        if name in signals.compared and not one_off:
            score += 0.15
            reasons.append("compared with another version (+0.15): the next season compares again")
        if kind is VaultKind.FOOTAGE and c.role == "arc":
            score -= 0.25
            reasons.append("footage of unknown origin (-0.25): keep only with the owner's rights")
        brand = maker or next(
            (b for b in signals.brands if fold(b) in words or fold(b) == name), ""
        )
        if brand and kind is VaultKind.LOGO:
            score += 0.15
            reasons.append(f"brand of this channel's videos ({brand}) (+0.15)")
        if any(w in words for w in _OLD) and kind in {VaultKind.PACKSHOT, VaultKind.ARCHIVE}:
            score += 0.15
            reasons.append("an older season's box (+0.15): the baseline for 'new vs old'")
        if one_off:
            score -= 0.3
            reasons.append("one-off, dated material (-0.30)")
        if c.media == "image":
            side = max(c.width, c.height)
            if side and side < 400:
                score -= 0.3
                reasons.append(f"small picture {side}px (-0.30)")
            elif side >= 1000:
                score += 0.05
                reasons.append(f"sharp picture {side}px (+0.05)")
            if c.has_alpha or c.plain_background:
                score += 0.1
                reasons.append("clean background, cuts out well (+0.10)")
        if kind is VaultKind.PLATE and c.text_in_picture.strip():
            score -= 0.6
            reasons.append(
                f"text in the picture ({c.text_in_picture[:30]!r}) (-0.60): not reusable as a plate"
            )
        era = (
            ""
            if kind in {VaultKind.LOGO, VaultKind.PLATE, VaultKind.MUSIC, VaultKind.SFX}
            else era_of(c.path, signals.season)
        )
        status = "new"
        if c.sha256 and c.sha256 in by_sha:
            status = "duplicate"
            score = 0.0
            reasons.append(f"already kept as {by_sha[c.sha256].key}")
        elif any(fold(e.entity) == name and e.kind is kind for e in kept):
            if all(fold(e.era) != fold(era) for e in kept if fold(e.entity) == name):
                status = "new_version"
                score += 0.1
                reasons.append("another season of a kept entity (+0.10)")
            else:
                score -= 0.2
                reasons.append("same entity and season already kept (-0.20)")
        out.append(
            Recommendation(
                c,
                kind,
                entity,
                era,
                round(max(0.0, min(1.0, score)), 3),
                tuple(reasons),
                status,
                brand,
            )
        )
    # One file per entity, kind and season: the sharpest raster wins, the others are alternatives.
    best: dict[tuple[str, VaultKind, str], Recommendation] = {}
    for r in out:
        if r.status == "duplicate":
            continue  # already kept: it competes with nothing
        k = (fold(r.entity), r.kind, r.era)
        size = max(r.candidate.width, r.candidate.height)
        if k not in best or size > max(best[k].candidate.width, best[k].candidate.height):
            best[k] = r
    out = [
        r if r.status == "duplicate" or best[(fold(r.entity), r.kind, r.era)] is r
        else replace(r, score=round(max(0.0, r.score - 0.3), 3), status="alternative",
                     reasons=(*r.reasons, "a sharper file of this entity is kept (-0.30)"))
        for r in out
    ]  # fmt: skip
    out.sort(key=lambda r: (-r.score, r.candidate.path))
    return out


#: Brand names a file or entity may start with ("weco-goldfinger" is Goldfinger by Weco).
KNOWN_BRANDS = ("ALDI", "Lidl", "Weco", "Nico", "Comet", "Zink", "Kaufland", "Penny", "Netto")


#: "ALDI Süd" is a company of its own, not the product "Süd" by ALDI.
_REGIONS = frozenset({"sued", "nord", "deutschland", "de", "logo"})


def split_brand(entity: str) -> tuple[str, str]:
    """("Weco Goldfinger") -> ("Goldfinger", "Weco"); a bare brand stays itself."""
    words = entity.split()
    if len(words) > 1 and fold(" ".join(words[1:])) not in _REGIONS:
        for b in KNOWN_BRANDS:
            if fold(words[0]) == fold(b):
                return " ".join(words[1:]), b
    return entity, ""


def entity_of_file(stem: str, prefixes: Sequence[str] = ()) -> str:
    """Display name from a file stem: project prefixes, role words and years removed
    ("aldi-feuerwerk-2026-27_packshot_golden-phoenix" -> "Golden Phoenix",
    "vorjahr_nico-boss-monster" -> "Nico Boss Monster", "ALDI-Sued-Logo" -> "ALDI Sued")."""
    s = stem
    for p in prefixes:
        if p and s.casefold().startswith(p.casefold()):
            s = s[len(p) :]
    parts = [p for p in re.split(r"[_]+", s) if p]
    drop = {
        "packshot",
        "vorjahr",
        "vorbild",
        "effekt",
        "logo",
        "verpackung",
        "arc",
        "pck",
        "gfx",
        "ersatz",
        "single",
        "shots",
    }
    keep = [
        p for p in parts if fold(p) not in drop and not re.fullmatch(r"\d+(er)?( set)?", fold(p))
    ]
    words = [w for p in keep[:1] for w in re.split(r"[-\s]+", p)]
    words = [w for w in words if w and fold(w) not in drop and not re.fullmatch(r"\d{2,4}", w)]
    return " ".join(w if w.isupper() and len(w) <= 5 else w.capitalize() for w in words) or stem


#: Words that put two products side by side in one sentence.
_COMPARE = (
    "gegen",
    "vs",
    "versus",
    "statt",
    "vergleich",
    "verglichen",
    "vorgaenger",
    "vorbild",
    "frueher",
    "umbenannt",
    "gleiche",
    "gleichen",
    "letztes jahr",
    "vorjahr",
    "lief als",
)


def signals_from_text(
    text: str, names: Iterable[str], *, brands: Iterable[str] = (), season: str = ""
) -> ProjectSignals:
    """How often each name is said or written in the project's text (script, transcript), and
    which names stand in a sentence that compares (a comparison cue, or two names at once)."""
    folded_names = {fold(n) for n in names if fold(n)}
    counts: dict[str, int] = {}
    compared: set[str] = set()
    # a table cell is its own sentence: a fact table names every product in one block
    for sentence in re.split(r"(?<=[.!?:;])\s+|\n+|\|", text):
        f = f" {fold(sentence)} "
        here = {n for n in folded_names if f" {n} " in f}
        for n in here:
            counts[n] = counts.get(n, 0) + f.count(f" {n} ")
        if len(here) >= 2 or (here and any(f" {c} " in f for c in _COMPARE)):
            compared |= here
    return ProjectSignals(counts, frozenset(compared), frozenset(brands), season)
