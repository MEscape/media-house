# ruff: noqa: RUF001
"""Read a Brief-to-Cut style script: scenes, the words that are spoken, and the fact table.

Format (the owner's transcript files): ``## S07 · ca. 2:18-2:58 · Title`` headings, the spoken
text after ``SPRECHTEXT:``, directions in ``[brackets]``, optional sentences in ``{SLOT: "..."}``,
``[OPTIONAL]`` and ``[NUR_MIT_LIDL_FREIGABE]`` blocks, and markdown tables of facts. Anything the
script marks as droppable is flagged ``optional``: not saying it is not a divergence.
"""

import re
from dataclasses import dataclass, field
from decimal import Decimal

from media_house.modules.spoken_truth.domain.model import (
    Direction,
    Fact,
    ScriptScene,
    ScriptToken,
)
from media_house.modules.spoken_truth.domain.numbers import extract_mentions

_HEADING = re.compile(r"^##\s+(S\d+)\b(.*)$")
_WINDOW = re.compile(r"(\d+):(\d{2})\s*[–-]\s*(\d+):(\d{2})")
_BLOCKS = {
    "[OPTIONAL]": "[/OPTIONAL]",
    "[NUR_MIT_LIDL_FREIGABE]": "[/NUR_MIT_LIDL_FREIGABE]",
}
_SLOT = re.compile(r"\{([A-Z][A-Z0-9_]*)(?::\s*([^}]*))?\}")
_DIRECTION = re.compile(r"\[[^\]]*\]")
_QUOTES = "„“”\"'‚‘’«»"


def _seconds(minutes: str, seconds: str) -> float:
    return float(int(minutes) * 60 + int(seconds))


def _clean_spoken(line: str, optional: bool) -> tuple[list[tuple[str, bool]], list[str]]:
    """Words of one line with their optional flag, plus the slot names met."""
    slots: list[str] = []
    pieces: list[tuple[str, bool]] = []
    pos = 0
    for m in _SLOT.finditer(line):
        pieces.append((line[pos : m.start()], optional))
        slots.append(m[1])
        if m[2]:
            pieces.append((m[2].strip(_QUOTES + " "), True))
        pos = m.end()
    pieces.append((line[pos:], optional))
    out: list[tuple[str, bool]] = []
    for text, opt in pieces:
        text = _DIRECTION.sub(" ", text)
        out.extend((w, opt) for w in text.split())
    return out, slots


@dataclass
class _SceneDraft:
    scene_id: str
    title: str
    start: float | None
    end: float | None
    words: list[tuple[str, bool]] = field(default_factory=list)
    slots: list[str] = field(default_factory=list)


def parse_script(text: str) -> tuple[tuple[ScriptScene, ...], tuple[ScriptToken, ...]]:
    """Scenes and the spoken tokens in order. A script with no scene headings has none."""
    scenes: list[ScriptScene] = []
    current: _SceneDraft | None = None

    def close() -> None:
        nonlocal current
        if current is None:
            return
        words = [w for w, _ in current.words]
        scenes.append(
            ScriptScene(
                scene_id=current.scene_id,
                title=current.title,
                spoken=" ".join(words),
                optional=bool(words) and all(o for _, o in current.words),
                slots=tuple(dict.fromkeys(current.slots)),
                prior_start=current.start,
                prior_end=current.end,
            )
        )
        current = None

    in_speech = False
    block_end: str | None = None
    for line in text.splitlines():
        h = _HEADING.match(line)
        if h:
            close()
            rest = h[2]
            w = _WINDOW.search(rest)
            title = rest.split("·")[-1].strip() if "·" in rest else rest.strip()
            current = _SceneDraft(
                scene_id=h[1],
                title=title,
                start=_seconds(w[1], w[2]) if w else None,
                end=_seconds(w[3], w[4]) if w else None,
            )
            in_speech, block_end = False, None
            continue
        if line.startswith("## ") or line.strip() == "---":
            close()
            in_speech = False
            continue
        if current is None:
            continue
        stripped = line.strip()
        if stripped.startswith("SPRECHTEXT"):
            in_speech = True
            continue
        if stripped in _BLOCKS:
            block_end = _BLOCKS[stripped]
            continue
        if stripped in _BLOCKS.values():
            block_end = None
            continue
        if not in_speech or not stripped:
            continue
        words, slots = _clean_spoken(stripped, block_end is not None)
        current.words.extend(words)
        current.slots.extend(slots)
    close()
    out_scenes = tuple(scenes)
    return out_scenes, tuple(_tokens_of(text, out_scenes))


def _tokens_of(text: str, scenes: tuple[ScriptScene, ...]) -> list[ScriptToken]:
    """Re-walk the text so every token carries its scene and optional flag."""
    tokens: list[ScriptToken] = []
    cur: str | None = None
    in_speech = False
    block_end: str | None = None
    scene_optional: dict[str, bool] = {s.scene_id: s.optional for s in scenes}
    for line in text.splitlines():
        h = _HEADING.match(line)
        if h:
            cur, in_speech, block_end = h[1], False, None
            continue
        if line.startswith("## ") or line.strip() == "---":
            cur, in_speech = None, False
            continue
        if cur is None:
            continue
        s = line.strip()
        if s.startswith("SPRECHTEXT"):
            in_speech = True
            continue
        if s in _BLOCKS:
            block_end = _BLOCKS[s]
            continue
        if s in _BLOCKS.values():
            block_end = None
            continue
        if not in_speech or not s:
            continue
        words, _ = _clean_spoken(s, block_end is not None or scene_optional.get(cur, False))
        for w, opt in words:
            tokens.append(ScriptToken(text=w, scene_id=cur, index=len(tokens), optional=opt))
    return tokens


#: Key prefixes of a key/value facts table (Brief-to-Cut writes ``shots_<product>``) -> the
#: column name a product table would use.
_KEY_ATTRIBUTES = {
    "shots": "Schuss", "schuss": "Schuss", "duration": "Brenndauer", "dauer": "Brenndauer",
    "height": "Effekthöhe", "hoehe": "Effekthöhe", "höhe": "Effekthöhe", "kaliber": "Kaliber",
    "caliber": "Kaliber", "effektmasse": "Effektmenge", "nem": "Effektmenge",
    "effektmenge": "Effektmenge", "price": "Preis", "preis": "Preis", "weight": "Gewicht",
}  # fmt: skip
_KEY_HEADERS = ("schlüssel", "key", "schluessel")
#: A value cell: a number with at most a short unit ("100 Schuss", "15 mm", "79,99 €", "ca. 40 m").
_VALUE_CELL = re.compile(r"^\s*(ca\.\s*|≈\s*|~\s*)?[\d.,]+\s*[^\W\d]{0,8}\.?\s*€?\s*$")


#: A product table cell that holds a value starts with it ("ca. 80 s (Etikett ...)", "498 g").
_LEADING_VALUE = re.compile(r"^\s*(?:ca\.?|≈|~|rund|bis|je)?\s*[\d]", re.IGNORECASE)


def _key_value_facts(rows: list[list[str]]) -> list[Fact]:
    """A key/value table (``| shots_plasma-pulse | 100 Schuss | S. 2 | nein |``): the product of a
    slug is the value of its ``product_<slug>`` row; only the value column holds facts."""
    names = {
        key.partition("_")[2]: cells[1].strip()
        for key, *_ in rows
        for cells in [[key, *_]]
        if key.casefold().startswith("product_") and len(cells) > 1
    }
    out: list[Fact] = []
    for cells in rows:
        if len(cells) < 2:
            continue
        prefix, sep, slug = cells[0].partition("_")
        if not sep or prefix.casefold() == "product":
            continue
        if not _VALUE_CELL.match(cells[1]):
            continue  # free text ("Neu laut Forum; Karton druckt 80m ...") is not a value
        entity = names.get(slug, "")
        attribute = _KEY_ATTRIBUTES.get(prefix.casefold(), prefix.replace("-", " ").capitalize())
        for m in extract_mentions(cells[1].split()):
            if m.unit in ("date", "time"):
                continue
            out.append(
                Fact(
                    label=f"{entity} {attribute}".strip() if entity else cells[0],
                    value=m.value,
                    unit=m.unit,
                    entity=entity,
                    attribute=attribute if entity else cells[0],
                )
            )
            break
    return out


def parse_facts(text: str) -> tuple[Fact, ...]:
    """Numbers from every markdown table: label = row name (+ column header for 2-D tables). A
    key/value table (first header "Schlüssel") is read by its keys (``_key_value_facts``)."""
    facts: list[Fact] = []
    kv_rows: list[list[str]] = []
    header: list[str] = []
    for line in text.splitlines():
        s = line.strip()
        if not s.startswith("|"):
            header = []
            continue
        cells = [c.strip().strip("`") for c in s.strip("|").split("|")]
        if all(re.fullmatch(r"[-: ]+", c) for c in cells if c):
            continue
        if not header:
            header = cells
            continue
        if header[0].casefold() in _KEY_HEADERS:
            kv_rows.append(cells)
            continue
        row_label = cells[0]
        two_d = len(header) > 2
        for col, cell in zip(header[1:], cells[1:], strict=False):
            if two_d and not _LEADING_VALUE.match(cell):
                continue  # prose ("kein Vorbild gefunden ... Seite 2026") is no value of the column
            for m in extract_mentions(cell.split()):
                if m.unit in ("date", "time"):
                    continue
                label = f"{row_label} {col}" if two_d else row_label
                facts.append(
                    Fact(
                        label=label,
                        value=m.value,
                        unit=m.unit,
                        entity=row_label if two_d else "",
                        attribute=col if two_d else row_label,
                    )
                )
                if two_d:
                    break  # a cell holds ONE value; later figures are its notes ("80 s (... 80m)")
    facts += _key_value_facts(kv_rows)
    return tuple(facts)


def fact_values(facts: tuple[Fact, ...]) -> dict[Decimal, str]:
    return {f.value: f.label for f in facts}


_NOT_DIRECTIONS = ("OPTIONAL", "/OPTIONAL", "NUR_MIT_LIDL_FREIGABE", "/NUR_MIT_LIDL_FREIGABE")


def parse_directions(text: str) -> tuple[Direction, ...]:
    """Stage directions inside the spoken text, with the number of spoken tokens before each."""
    out: list[Direction] = []
    cur: str | None = None
    in_speech = False
    count = 0
    for line in text.splitlines():
        h = _HEADING.match(line)
        if h:
            cur, in_speech = h[1], False
            continue
        if line.startswith("## ") or line.strip() == "---":
            cur, in_speech = None, False
            continue
        s = line.strip()
        if cur is None:
            continue
        if s.startswith("SPRECHTEXT"):
            in_speech = True
            continue
        if not in_speech or not s or s in _BLOCKS or s in _BLOCKS.values():
            continue
        pos = 0
        for m in _DIRECTION.finditer(s):
            count += len(_clean_spoken(s[pos : m.start()], False)[0])
            body = m.group(0)[1:-1].strip()
            if (
                body
                and not body.startswith(("FALLBACK", "PLATZHALTER"))
                and body not in _NOT_DIRECTIONS
            ):
                out.append(Direction(scene_id=cur, text=body, at_token=count))
            pos = m.end()
        count += len(_clean_spoken(s[pos:], False)[0])
    return tuple(out)
