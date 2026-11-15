"""Text facts of a brief the number parser does not keep: per-entity text columns ("Typ":
"Teppich"), the category winners line and the on-screen titles the scene directions ask for.
Pure string parsing of the owner's script (Markdown)."""

import re
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class BriefTables:
    #: entity -> column -> text (only cells without a digit).
    labels: dict[str, dict[str, str]] = field(default_factory=dict)
    #: (category, winners) in the brief's order.
    winners: tuple[tuple[str, str], ...] = ()
    #: (scene id, text) of on-screen titles the directions quote.
    titles: tuple[tuple[str | None, str], ...] = ()
    #: Web addresses the brief names (``lidl.de/feuerwerk-vorbestellung``).
    urls: tuple[str, ...] = ()
    #: Two-column rows (label -> the value cell verbatim, with its notes in brackets).
    amounts: dict[str, str] = field(default_factory=dict)


_ROW = re.compile(r"^\|(.+)\|\s*$")
_SCENE = re.compile(r"^##\s+(S\d+)\b")
#: "Titeltext ab Frame 1: „…“": the quote must follow the word closely (a later quote in the
#: same line belongs to something else).
_TITLE = re.compile(r"Titeltext[^„\"]{0,24}[„\"]([^“\"]+)[“\"]")
_URL = re.compile(r"\b[a-z0-9-]+\.(?:de|com|net|org|eu|at|ch)(?:/[\w./-]*[\w/])?", re.IGNORECASE)
_WINNERS = re.compile(r"^Kategorie-Sieger[^:]*:\s*(.+)$", re.IGNORECASE)


def _cells(line: str) -> list[str]:
    m = _ROW.match(line.strip())
    return [c.strip() for c in m.group(1).split("|")] if m else []


def parse_brief_tables(script: str, entities: set[str]) -> BriefTables:
    labels: dict[str, dict[str, str]] = {}
    amounts: dict[str, str] = {}
    winners: list[tuple[str, str]] = []
    titles: list[tuple[str | None, str]] = []
    head: list[str] = []
    scene: str | None = None
    for raw in script.splitlines():
        line = raw.strip()
        if (m := _SCENE.match(line)) is not None:
            scene = m.group(1)
        if (t := _TITLE.search(line)) is not None and scene is not None:
            titles.append((scene, t.group(1).strip()))
        if (w := _WINNERS.match(line)) is not None:
            for part in re.split(r"\s+·\s+", w.group(1)):
                words = part.strip(" .").split(" ", 1)
                if len(words) == 2 and words[0] and words[1]:
                    winners.append((words[0], words[1]))
        cells = _cells(line)
        if not cells:
            head = []
            continue
        if set("".join(cells)) <= set("-: "):
            continue
        if not head:
            head = cells
            continue
        name = cells[0]
        if len(cells) == 2 and re.search(r"\d", cells[1]):
            amounts[name] = cells[1]
        if name in entities:
            for h, cell in zip(head[1:], cells[1:], strict=False):
                if cell and not re.search(r"\d", cell) and len(cell) <= 24:
                    labels.setdefault(name, {})[h] = cell
    found = list(dict.fromkeys(m.group(0).rstrip(".,") for m in _URL.finditer(script)))
    urls = tuple(u for u in found if not any(o != u and o.startswith(u) for o in found))
    return BriefTables(
        labels=labels, winners=tuple(winners), titles=tuple(titles), urls=urls, amounts=amounts
    )
