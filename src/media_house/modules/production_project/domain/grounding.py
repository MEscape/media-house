"""Is what the script says in the brief or in the panel? Checked per product, in code.

The fact lint (``compliance.py``) compares prices, dates and unit numbers with the WHOLE fact
table. A script can still be wrong in ways that pass: a number that belongs to another product
("zehn Schuss" for a rocket set), a number spelled as a word, a detail of one product told about
another ("kein Doppelknall mehr", said of the wrong set), a source nobody named ("laut
Berichten", "die Community"), or a word the brief never uses. This module checks each sentence
against the facts of the product the scene is about (and the campaign facts), including the
values the creator entered in the panel (they are facts too). It decides nothing about taste and
it cannot judge a sentence that is wrong in a way no word or number shows: a person still reads
the script. German only. Pure: no I/O, no model.
"""

import re
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from fractions import Fraction

from media_house.modules.production_project.domain.brief import Fact
from media_house.modules.production_project.domain.facts import products
from media_house.modules.production_project.domain.numbers import number_tokens, parse_number
from media_house.modules.production_project.domain.script import Script, ScriptSentence
from media_house.modules.production_project.domain.script_tools import heading_title

BLOCKER = "blocker"
WARNING = "warning"

_UNITS = {
    "ein": 1,
    "eins": 1,
    "eine": 1,
    "zwei": 2,
    "drei": 3,
    "vier": 4,
    "fünf": 5,
    "sechs": 6,
    "sieben": 7,
    "acht": 8,
    "neun": 9,
}
_TEENS = {
    "zehn": 10,
    "elf": 11,
    "zwölf": 12,
    "dreizehn": 13,
    "vierzehn": 14,
    "fünfzehn": 15,
    "sechzehn": 16,
    "siebzehn": 17,
    "achtzehn": 18,
    "neunzehn": 19,
}
_TENS = {
    "zwanzig": 20,
    "dreißig": 30,
    "dreissig": 30,
    "vierzig": 40,
    "fünfzig": 50,
    "sechzig": 60,
    "siebzig": 70,
    "achtzig": 80,
    "neunzig": 90,
}
_WORD = re.compile(r"[A-Za-zÄÖÜäöüß]+")
_DATE = re.compile(
    r"\d{1,2}\.\s?(?:\d{1,2}\.|(?:januar|februar|märz|april|mai|juni|juli|august"
    r"|september|oktober|november|dezember))",
    re.IGNORECASE,
)
_TIME = re.compile(r"\d{1,2}:\d{2}")
#: A number after one of these words is a position or a counter, not a measurement.
_RANK_BEFORE = frozenset(
    [
        "platz",
        "nummer",
        "nr",
        "rang",
        "zähler",
        "stufe",
        "neuheit",
        "szene",
        "kapitel",
        "teil",
        "batterie",
        "artikel",
        "runde",
    ]
)
_ANALOGY = re.compile(
    r"\bwie (ein|eine|einen|einem)\b|\bso \w+ wie\b|\bals würde\b|\bals wäre\b|\bstockwerk|"
    r"\bhaus\b|\bhochhaus\b|\bherzschlag\b|\bmünze\b|\bcent\b|\bzuckerwürfel\b|\blkw\b",
    re.IGNORECASE,
)
_SOURCE_CLAIMS = (
    ("community", re.compile(r"\bcommunity\b", re.IGNORECASE)),
    ("berichten", re.compile(r"\blaut berichten\b|\bberichten zufolge\b", re.IGNORECASE)),
    ("experten", re.compile(r"\bexperten\b", re.IGNORECASE)),
    ("studie", re.compile(r"\bstudie[n]?\b", re.IGNORECASE)),
    ("umfrage", re.compile(r"\bumfrage[n]?\b", re.IGNORECASE)),
)
#: Words of the channel and of speaking that no brief needs to contain.
_FREE_WORDS = frozenset(
    [
        "freunde",
        "pyros",
        "kommentare",
        "kommentar",
        "abonnieren",
        "schwarzpulver",
        "inhalieren",
        "zuschauer",
        "video",
        "videos",
        "kanal",
        "kanals",
        "sicherheit",
        "sprecher",
        "moment",
        "pause",
        "blickfang",
        "ergebnis",
        "zwischenstand",
        "ergebnisse",
        "abrechnung",
        "vergleich",
        "entscheidung",
    ]
)


@dataclass(frozen=True, slots=True)
class Issue:
    scene_id: str
    quote: str
    #: ``number``, ``other_product``, ``foreign_term``, ``source``, ``not_in_brief``.
    kind: str
    severity: str
    message: str
    fix: str


type _Add = Callable[[Issue], None]


def parse_number_word(word: str) -> int | None:
    """ "vierzig" -> 40, "einundzwanzig" -> 21, "zweihundert" -> 200; ``None`` for anything else."""
    w = word.casefold()
    if w in _TEENS:
        return _TEENS[w]
    if w in _TENS:
        return _TENS[w]
    if w in _UNITS and w not in {"ein", "eine"}:
        return _UNITS[w]
    for hundred, factor in (("tausend", 1000), ("hundert", 100)):
        if w.endswith(hundred):
            head = w[: -len(hundred)]
            if not head:
                return factor
            lead = parse_number_word(head) if head not in {"ein"} else 1
            return lead * factor if lead else None
    if "und" in w:
        unit, _, tens = w.partition("und")
        if unit in _UNITS and tens in _TENS:
            return _UNITS[unit] + _TENS[tens]
    return None


def _stems(text: str) -> set[str]:
    return {w.casefold()[:6] for w in _WORD.findall(text) if len(w) >= 6}


def _numbers_in(text: str) -> set[Fraction]:
    found: set[Fraction] = set()
    for raw in number_tokens(text):
        if (value := parse_number(raw)) is not None:
            found.add(value)
    for w in _WORD.findall(text):
        if (n := parse_number_word(w)) is not None:
            found.add(Fraction(n))
    return found


def _subject_of(key: str, subjects: Sequence[str]) -> str:
    for subject in subjects:
        if key.endswith(f"_{subject}"):
            return subject
    return ""


def check_grounding(
    script: Script,
    facts: Sequence[Fact],
    brief_text: str = "",
) -> tuple[Issue, ...]:
    """Every sentence against the facts of its product and the campaign facts."""
    rows = products(tuple(facts))
    names = {r.subject: r.name for r in rows}
    subjects = [r.subject for r in rows]
    by_subject: dict[str, list[Fact]] = {s: [] for s in subjects}
    campaign: list[Fact] = []
    for fact in facts:
        owner = fact.subject or _subject_of(fact.key, subjects)
        by_subject.get(owner, campaign).append(fact)
    own_numbers = {
        s: set().union(*(_numbers_in(f.value) for f in fs)) for s, fs in by_subject.items()
    }
    campaign_numbers: set[Fraction] = set().union(*(_numbers_in(f.value) for f in campaign))
    all_numbers = campaign_numbers.union(*own_numbers.values()) if own_numbers else campaign_numbers
    own_stems = {s: set().union(*(_stems(f.value) for f in fs)) for s, fs in by_subject.items()}
    campaign_stems: set[str] = set().union(*(_stems(f.value) for f in campaign))
    stem_owners = Counter(stem for stems in own_stems.values() for stem in stems)
    brief_stems = _stems(brief_text)
    brief_folded = brief_text.casefold()
    every_stem = (
        brief_stems
        | campaign_stems
        | set().union(*own_stems.values())
        | _stems(" ".join(names.values()))
    )

    issues: list[Issue] = []
    seen: set[tuple[str, str]] = set()

    def add(issue: Issue) -> None:
        key = (issue.kind, f"{issue.scene_id}:{issue.quote}")
        if key not in seen:
            seen.add(key)
            issues.append(issue)

    for scene in script.scenes:
        title = heading_title(scene.heading).casefold()
        current = next((s for s in subjects if names[s].casefold() in title), "")
        named: set[str] = {current} if current else set()
        for sentence in scene.sentences:
            if not sentence.usable and not sentence.text.strip():
                continue
            text = sentence.text
            folded = re.sub(r"\{\{[^}]*\}\}", " ", text).casefold()
            for s in subjects:
                if names[s].casefold() in folded:
                    current = s
                    named.add(s)
            _check_references(add, scene.scene_id, sentence, subjects, names, named, current)
            _check_numbers(
                add,
                scene.scene_id,
                sentence,
                allowed=(own_numbers.get(current, set()) | campaign_numbers)
                if current
                else all_numbers,
                where=names.get(current, ""),
            )
            _check_terms(
                add,
                scene.scene_id,
                sentence,
                current,
                names,
                own_stems,
                campaign_stems,
                stem_owners,
                every_stem,
            )
            for label, pattern in _SOURCE_CLAIMS:
                if pattern.search(text) and label not in brief_folded:
                    add(
                        Issue(
                            scene.scene_id,
                            text[:90],
                            "source",
                            WARNING,
                            f"Die Quelle „{label}“ kommt im Briefing nicht vor.",
                            "Nur Quellen nennen, die das Briefing hat (Forum, Händlerarchiv ...), "
                            "oder den Satz streichen.",
                        )
                    )
    return tuple(issues)


def _check_references(
    add: _Add,
    scene_id: str,
    sentence: ScriptSentence,
    subjects: Sequence[str],
    names: dict[str, str],
    named: set[str],
    current: str,
) -> None:
    for key in re.findall(r"\{\{fact:([^}]+)\}\}", sentence.text):
        owner = _subject_of(key, subjects)
        if owner and owner != current and owner not in named:
            add(
                Issue(
                    scene_id,
                    sentence.text[:90],
                    "other_product",
                    BLOCKER,
                    f"Der Fakt „{key}“ gehört zu {names[owner]}, der Satz steht aber bei "
                    f"{names.get(current) or 'einem anderen Thema'}.",
                    f"Nenne {names[owner]} im Satz oder nimm den Fakt des richtigen Produkts.",
                )
            )


def _check_numbers(
    add: _Add,
    scene_id: str,
    sentence: ScriptSentence,
    *,
    allowed: set[Fraction],
    where: str,
) -> None:
    text = sentence.text
    cleaned = re.sub(r"\{\{[^}]*\}\}|\{[A-Z][A-Z0-9_]*\}", " ", text)
    cleaned = _DATE.sub(" ", _TIME.sub(" ", cleaned))
    tokens = [(m.group(0), m.start()) for m in re.finditer(r"\S+", cleaned)]
    analogy = bool(_ANALOGY.search(text))
    for index, (raw, _pos) in enumerate(tokens):
        bare = raw.strip(".,;:!?„“\"'()").casefold()
        value: Fraction | None = None
        if re.fullmatch(r"[\d.,]*\d[\d.,]*", bare):
            value = parse_number(bare)
        elif (n := parse_number_word(bare)) is not None:
            value = Fraction(n)
        if value is None or value <= 3 or (1990 <= value <= 2035 and value.denominator == 1):
            continue
        before = tokens[index - 1][0].strip(".,;:").casefold() if index else ""
        after = tokens[index + 1][0].strip(".,;:").casefold() if index + 1 < len(tokens) else ""
        before2 = tokens[index - 2][0].strip(".,;:").casefold() if index > 1 else ""
        counter = before == "von" and (
            parse_number_word(before2) is not None or before2.strip(",.").isdigit()
        )
        if before in _RANK_BEFORE or after == "von" or counter:
            continue
        if any(abs(value - a) <= max(Fraction(1, 10) * abs(a), Fraction(1, 2)) for a in allowed):
            continue
        what = f" bei {where}" if where else ""
        add(
            Issue(
                scene_id,
                text[:90],
                "number",
                WARNING if analogy else BLOCKER,
                f"Die Zahl „{raw.strip('.,;:!?')}“{what} steht weder im Briefing noch im Panel."
                + (" (Vergleichsrechnung: bitte nachrechnen.)" if analogy else ""),
                "Den Wert aus den Fakten nehmen ({{fact:...}}) oder weglassen. Zahlen rechnet "
                "der Code, nicht das Modell.",
            )
        )


def _check_terms(
    add: _Add,
    scene_id: str,
    sentence: ScriptSentence,
    current: str,
    names: dict[str, str],
    own_stems: dict[str, set[str]],
    campaign_stems: set[str],
    stem_owners: Counter[str],
    every_stem: set[str],
) -> None:
    text = sentence.text
    mine = own_stems.get(current, set()) | campaign_stems
    for index, word in enumerate(_WORD.findall(re.sub(r"\{\{[^}]*\}\}", " ", text))):
        if len(word) < 7:
            continue
        stem = word.casefold()[:6]
        if stem in mine or word.casefold() in _FREE_WORDS:
            continue
        owners = [s for s, stems in own_stems.items() if stem in stems and s != current]
        if current and len(owners) == 1 and stem_owners[stem] == 1:
            add(
                Issue(
                    scene_id,
                    text[:90],
                    "foreign_term",
                    WARNING,
                    f"„{word}“ kommt im Briefing nur bei {names[owners[0]]} vor, hier geht es "
                    f"um {names[current]}.",
                    "Prüfen, ob das Detail zum richtigen Produkt gehört.",
                )
            )
        elif (
            stem not in every_stem and word[0].isupper() and index > 0 and not _ANALOGY.search(text)
        ):
            add(
                Issue(
                    scene_id,
                    text[:90],
                    "not_in_brief",
                    WARNING,
                    f"„{word}“ steht nirgends im Briefing oder Panel.",
                    "Eine Behauptung braucht einen Beleg; ein Bild darf bleiben, wenn es "
                    "erkennbar ein Bild ist.",
                )
            )
