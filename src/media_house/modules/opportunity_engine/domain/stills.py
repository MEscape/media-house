"""Supplied stills on screen when they are talked about, zoomed onto what is talked about.

A still (shelf photo, brochure page, label close-up, news screenshot) is known by its file name
(its subject: "vitrine", "prospekt", "etikett") and by its printed text (OCR lines with boxes).

* A product named in speech that is printed in a still (recogniser and OCR spellings tolerated:
  "COLOEN PHOENIY" is Golden Phoenix) -> that still, zoomed onto the product.
* The still's subject named in speech ("in der Vitrine ...") -> that still, panning across the
  products named in the next sentences, else a slow move over the whole picture.

Each still/region is shown once; cues keep their distance. The source credit comes from the
script's asset table when it has one ("| S03 | `…vitrine_03…` | „Vitrine: Heutz …“ |"). Pure.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from difflib import SequenceMatcher

from media_house.modules.opportunity_engine.domain.beats import Sentence, fold

#: File-name words that are no subject (series numbers, generic words).
_NOISE = frozenset(
    {"jpg", "png", "webp", "seite", "page", "foto", "bild", "anhang", "forum", "the"}
)
_APART = 8.0
#: The same still is not shown again within this long.
_SAME_STILL = 60.0


@dataclass(frozen=True, slots=True)
class StillIn:
    key: str  # the picture key the cue names in ``products``
    name: str  # file stem
    texts: tuple[tuple[str, float, float, float, float], ...] = ()  # text, x, y, w, h (0-1)
    credit: str = ""


@dataclass(frozen=True, slots=True)
class Region:
    x: float
    y: float
    w: float
    h: float
    label: str = ""


@dataclass(frozen=True, slots=True)
class StillCue:
    key: str
    at: float
    regions: tuple[Region, ...]
    beats: tuple[float, ...]
    credit: str
    full: bool
    reason: str
    #: The brand words the sentence said ("Aldi Süd"): a chip over a brochure page.
    chip: str = ""


def _sim(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def locate(entity: str, texts: Sequence[tuple[str, float, float, float, float]]) -> Region | None:
    """Where ``entity`` is printed: the lines that carry its words, joined, widened from the
    print to the box around it."""
    want = [w for w in fold(entity).split() if len(w) > 2]
    if not want:
        return None
    hits: list[tuple[float, float, float, float]] = []
    matched: set[str] = set()
    for text, x, y, w, h in texts:
        words = fold(text).replace(",", " ").replace(".", " ").split()
        for wv in want:
            best = max((_sim(wv, t) for t in words), default=0.0)
            if best >= (0.8 if len(wv) > 4 else 0.95):
                matched.add(wv)
                hits.append((x, y, w, h))
                break
    if len(matched) < max(1, (len(want) + 1) // 2):
        return None
    # keep the hits that sit together (the name of ONE box), around the first hit
    cx, cy = hits[0][0] + hits[0][2] / 2, hits[0][1] + hits[0][3] / 2
    near = [
        b for b in hits if abs(b[0] + b[2] / 2 - cx) < 0.25 and abs(b[1] + b[3] / 2 - cy) < 0.25
    ]
    x0 = min(b[0] for b in near)
    y0 = min(b[1] for b in near)
    x1 = max(b[0] + b[2] for b in near)
    y1 = max(b[1] + b[3] for b in near)
    w, h = max(x1 - x0, 0.22) * 1.6, max(y1 - y0, 0.18) * 1.8
    x = min(max(0.0, (x0 + x1) / 2 - w / 2), 1 - min(w, 1))
    y = min(max(0.0, (y0 + y1) / 2 - h / 2), 1 - min(h, 1))
    return Region(
        round(float(x), 3), round(float(y), 3), round(float(min(w, 1)), 3),
        round(float(min(h, 1)), 3), entity,
    )  # fmt: skip


def _topic(subject: set[str], said: set[str]) -> set[str]:
    """Subject words said in the sentence; long words tolerate recogniser spellings
    ("Luoyang" for "Liuyang")."""
    return {
        w for w in subject
        if w in said or (len(w) >= 6 and any(len(x) >= 6 and _sim(w, x) >= 0.85 for x in said))
    }  # fmt: skip


def _block(
    entities: Sequence[str], texts: Sequence[tuple[str, float, float, float, float]]
) -> Region | None:
    """The block of a page that holds the named products: where each label is printed (its
    centre), grown up (the picture sits above its label) and sideways. Needs two products."""
    spots = [
        (r.x + r.w / 2, r.y + r.h / 2)
        for e in entities
        if (r := locate(e, texts)) is not None
    ]
    if len(spots) < 2:
        return None
    xs, ys = [s[0] for s in spots], [s[1] for s in spots]
    x0, x1 = max(0.0, min(xs) - 0.17), min(1.0, max(xs) + 0.17)
    y0, y1 = max(0.0, min(ys) - 0.25), min(1.0, max(ys) + 0.12)
    return Region(round(x0, 3), round(y0, 3), round(x1 - x0, 3), round(y1 - y0, 3), "block")


def _stem_words(name: str) -> set[str]:
    """Every word of a file name (brands and products included) that can be spoken."""
    return {
        w
        for w in re.split(r"[^a-z0-9]+", fold(name).replace(" ", "_"))
        if len(w) > 3 and not w.isdigit() and w not in _NOISE
    }  # fmt: skip


def subject_words(name: str) -> set[str]:
    words = {w for w in re.split(r"[^a-z0-9]+", fold(name).replace(" ", "_")) if w}
    return {w for w in words if len(w) > 3 and not w.isdigit() and w not in _NOISE}


#: Notes for the editor inside a credit suggestion, never shown ("(Freigabe nötig)").
_NOTE = re.compile(r"\([^)]*(freigabe|lizenz|pruef|prüf|nötig|noetig)[^)]*\)", re.IGNORECASE)


def credits_from_script(script: str) -> list[tuple[str, str]]:
    """(file token, credit text) from an asset table row: a backticked file and a quoted credit."""
    out: list[tuple[str, str]] = []
    for line in script.splitlines():
        if not line.strip().startswith("|"):
            continue
        credit = re.search(r"[„\"]([^“\"]{3,80})[“\"]", line)
        if credit is None:
            continue
        for path in re.findall(r"`([^`]+)`", line):
            core = re.sub(r"^[.…]+|[.…]+$", "", path.split("/")[-1])
            core = re.sub(r"^.*?…", "", core).strip("…. ")
            if core:
                text = _NOTE.sub("", credit.group(1)).strip(" ,;")
                if text:
                    out.append((fold(core).replace(" ", "_"), text))
    return out


def _credit(still: StillIn, sources: Sequence[tuple[str, str]]) -> str:
    if still.credit:
        return still.credit
    stem = fold(still.name).replace(" ", "_")
    # the token that names the file itself ("vitrine_04") beats one that only appears in it
    # ("power_circus" inside "vitrine_04_..._power-circus")
    hits = [(stem.find(token), -len(token), c) for token, c in sources if token and token in stem]
    return min(hits)[2] if hits else ""


def still_cues(
    said: Sequence[Sentence],
    stills: Sequence[StillIn],
    entities: Sequence[str],
    *,
    script: str = "",
) -> list[StillCue]:
    sources = credits_from_script(script)
    located = {
        s.key: {e: r for e in entities if (r := locate(e, s.texts)) is not None} for s in stills
    }
    # a topic word is what the picture shows as a whole ("vitrine", "prospekt"), never a word of
    # a product or brand name ("monster" of "Nico Boss Monster" is not the topic of that photo)
    name_words = {w for e in entities for w in fold(e).split()} | {"nico", "weco", "aldi", "lidl"}
    subjects = {s.key: {w for w in subject_words(s.name) if w not in name_words} for s in stills}
    # a product's own words are no title of a picture
    product_words = {w for e in entities for w in fold(e).split()}
    last_shown: dict[str, float] = {}
    used: set[tuple[str, str]] = set()
    out: list[StillCue] = []
    for i, sentence in enumerate(said):
        if out and sentence.start - out[-1].at < _APART:
            continue
        fresh = [s for s in stills if sentence.start - last_shown.get(s.key, -1e9) >= _SAME_STILL]
        words = set(fold(sentence.text).split())
        # 0) the sentence names the still by what its file name says ("Aldi Süd ... Jugendfeuerwerk"
        # for ``aldi-sued-prospekt-...-jugendfeuerwerk``): two or more of its words, a brand's
        # brochure page: shown whole, the block of the longest of those words marked
        # (a page named by its file name is shown even when the same page was shown before for a
        # product printed on it: the shop page for "Pyrounion", again for "bei Röder Feuerwerk")
        named = next(
            (
                (s, hits)
                for s in stills
                if (s.key, "*") not in used
                and len(hits := _topic(_stem_words(s.name), words) - product_words) >= 2
            ),
            None,
        )
        if named is not None:
            page, hits = named
            word = max(hits, key=len)
            block = _block(entities, page.texts)
            mark = replace(block, label=word) if block is not None else locate(word, page.texts)
            used.add((page.key, "*"))
            last_shown[page.key] = sentence.start
            # the page comes with the first of its words said, the marker is drawn on the longest
            said_at = next(
                (w.start for w in sentence.words if fold(w.text) == word), sentence.start
            )
            at = min((w.start for w in sentence.words if fold(w.text) in hits), default=said_at)
            out.append(StillCue(
                page.key, at, (mark or Region(0.05, 0.05, 0.9, 0.9),),
                (round(said_at - at + 0.5, 2),), _credit(page, sources), True,
                "the sentence names the picture by its file name: " + ", ".join(sorted(hits)),
                " ".join(w.text.strip(".,!?") for w in sentence.words
                         if fold(w.text) in hits and fold(w.text) != word),
            ))  # fmt: skip
            continue
        # 1) the photo itself is the topic ("in der Vitrine ...")
        topic = next(
            (s for s in fresh if _topic(subjects[s.key], words) and (s.key, "*") not in used), None
        )
        if topic is not None:
            ahead = said[i : i + 3]
            regions: list[Region] = []
            beats: list[float] = []
            for s2 in ahead:
                for w in s2.words:
                    for e, r in located[topic.key].items():
                        if e not in [x.label for x in regions] and fold(e).split()[0] == fold(
                            w.text
                        ):
                            regions.append(r)
                            beats.append(round(w.start - sentence.start, 2))
            used.add((topic.key, "*"))
            last_shown[topic.key] = sentence.start
            out.append(StillCue(
                topic.key, sentence.start, tuple(regions) or (Region(0.05, 0.05, 0.9, 0.9),),
                tuple(beats), _credit(topic, sources), True,
                "the speaker talks about the picture: "
                + ", ".join(sorted(_topic(subjects[topic.key], words))),
            ))  # fmt: skip
            continue
        # 2) a product printed in a still is named
        for s in fresh:
            hit = next(
                ((e, r) for e, r in located[s.key].items()
                 if fold(e) in fold(sentence.text) and (s.key, e) not in used),
                None,
            )  # fmt: skip
            if hit is None:
                continue
            e, r = hit
            used.add((s.key, e))
            last_shown[s.key] = sentence.start
            at = next(
                (w.start for w in sentence.words if fold(w.text) == fold(e).split()[0]),
                sentence.start,
            )
            out.append(StillCue(s.key, at, (r,), (), _credit(s, sources), False,
                                f"{e} is printed in {s.name}"))  # fmt: skip
            break
    return out
