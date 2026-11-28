"""A condensed short: the whole story told in its strongest phrases, not one stretch of it.

A list video (a ranking, a brochure, a haul, an unboxing) is a run of items. Its short keeps the
story's thread: the opener's first line as the hook, the sentence that announces how many items
follow (the premise), every item in story order compressed to its strongest phrases (the one that
states its rank, price or a spec, plus the line that names it), then the verdict (the closing
payoff and the question it answers) and a short call to action. Every phrase is a whole kept
sentence that starts and ends cleanly, so the cuts fall on phrase boundaries.

Items are the sections that state a rank (``Platz 3``) when at least two do; otherwise the longest
block of consecutive sections that each state a price, rank or spec. A section opening on a
caveat ("but there are rules") qualifies what came before and is no item of its own.

The phrases are fitted to the wanted range by dropping the lowest-priority phrase first; the hook
and each item's strongest phrase are never dropped. No items found: nothing (the caller falls
back to the contiguous highlight). The same plan always gives the same short.
"""

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from fractions import Fraction

from media_house.modules.editing_intelligence.domain.assemble import Piece
from media_house.modules.editing_intelligence.domain.facts import AudioFacts, StoryFacts
from media_house.modules.editing_intelligence.domain.model import CutPoint, Decision, ShortPart
from media_house.modules.editing_intelligence.domain.timing import exact, to_rational
from media_house.modules.editing_intelligence.domain.units import EditUnit
from media_house.modules.editing_intelligence.domain.values import Action

#: A short pause the edit keeps between two sentences (seconds), added to the spoken length.
_GAP = Fraction(15, 100)
#: A longer sentence is an explanation, not a phrase.
_PHRASE = Fraction(8)
_HOOK = Fraction(5)
_CTA_MAX = Fraction(4)
#: A discount code takes longer to say (and is what the viewer acts on).
_CODE_CTA_MAX = Fraction(7)
_SPECS = frozenset({"shots", "effects", "height", "duration", "caliber", "weight"})
_ITEM_FACTS = _SPECS | {"price", "rank"}
_VERDICT = frozenset({"payoff", "turning_point", "conclusion", "resolution"})
_CTA = re.compile(
    r"\b(link|beschreibung|abo|abonn\w*|kommentar\w*|subscribe|description|comment\w*|follow"
    r"|\w*code|gutschein\w*|rabatt\w*)\b",
    re.IGNORECASE,
)
#: A closing sentence that sums the list up.
_SUMS = re.compile(
    r"\b(insgesamt|gesamt\w*|summe|warenwert|zusammen|total|unterm strich)\b", re.IGNORECASE
)
_COUNTS: Mapping[int, tuple[str, ...]] = {
    2: ("zwei", "two"), 3: ("drei", "three"), 4: ("vier", "four"), 5: ("fünf", "five"),
    6: ("sechs", "six"), 7: ("sieben", "seven"), 8: ("acht", "eight"), 9: ("neun", "nine"),
    10: ("zehn", "ten"), 11: ("elf", "eleven"), 12: ("zwölf", "twelve"),
}  # fmt: skip

#: Words that open a sentence pointing back to the one before it.
_POINTING = frozenset(
    [
        "sie",
        "er",
        "es",
        "diese",
        "dieser",
        "dieses",
        "diesen",
        "beide",
        "beides",
        "davon",
        "dafür",
        "damit",
        "darin",
    ]
)
_ARTICLES = frozenset({"die", "der", "das", "den", "dem"})
#: Words a sentence may open with before the word that points back ("Ja, die kosten ...").
_OPENERS = frozenset(
    ["ja", "und", "also", "dann", "aber", "nein", "ok", "okay", "na", "so", "genau", "tja"]
)
#: A sentence this short that only states a figure is a fragment of the one before it.
_FRAGMENT_WORDS = 4
#: How far back (source seconds, sentences) the sentence a fragment relies on may be.
_LOOK_BACK = 20.0
#: With known product names: how far back (sentences in story order, source seconds in one
#: take) the sentence naming a figure's product may be; the edit cuts the pauses between.
_NAME_BACK_SENTENCES = 8
_NAME_LOOK_BACK = 45.0
_NAME_AHEAD_SENTENCES = 2
#: A sentence that names the product may be this long (the recogniser runs a list of names
#: into one sentence when the speaker does not pause).
_NAMING_MAX = Fraction(15)
_BACK_SENTENCES = 4
#: A relied-on sentence longer than this is not pulled into a short (it would eat the time).
_RELIED_ON = Fraction(12)

# Priorities: higher is kept longer when the short is too long.
_MUST = 100.0
#: The closing answer and a discount code: kept before any item's extra lines; when even the
#: items' must phrases do not fit with them, whole items leave (``_fit``).
_ENDING = 60.0
#: A list short keeps at least this many items.
_MIN_ITEMS = 3
_ANSWER, _NAME, _PREMISE, _QUESTION, _CTA_P, _HOOK_MORE, _LEAD_IN, _FILL = (
    5.0, 4.0, 3.0, 2.5, 2.0, 1.8, 1.5, 1.0,
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class _Pick:
    unit: EditUnit
    priority: float
    #: The item it belongs to ("" = hook, premise, verdict ...): an item leaves whole.
    group: str = ""
    #: The item's strength (its strongest phrase), for choosing which item leaves first.
    strength: int = 0


def condensed_cut(
    units: Sequence[EditUnit],
    decisions: Mapping[str, Decision],
    story: StoryFacts,
    low: float,
    high: float,
    *,
    entities: Sequence[str] = (),
) -> tuple[tuple[EditUnit, ...], tuple[ShortPart, ...]]:
    """The hook, premise, every item's strongest phrases and the verdict, ``low``-``high`` s,
    and the story parts the short must carry (each marked present or not after fitting)."""
    kept = [
        u
        for u in sorted(units, key=lambda u: u.order)
        if u.extent is not None and decisions[u.decision_id].action is not Action.CUT
    ]
    sections = list(dict.fromkeys(u.section_id for u in kept))
    phrases = {
        s: [u for u in kept if u.section_id == s and _phrase(u) and not u.pure_filler]
        for s in sections
    }
    items = _items(sections[1:], phrases, kept)
    if not items:
        return (), ()
    picks: dict[str, _Pick] = {}
    #: Each required part: its section and the phrase that carries it (none: nothing can).
    parts: dict[str, tuple[str, EditUnit | None]] = {}

    def pick(
        unit: EditUnit | None, priority: float, part: str = "", group: str = "", strength: int = 0
    ) -> None:
        if unit is None:
            return
        if unit.decision_id not in picks:
            picks[unit.decision_id] = _Pick(unit, priority, group, strength)
        if part:
            parts.setdefault(part, (unit.section_id, unit))

    hook, total = phrases[sections[0]], Fraction(0)
    for i, u in enumerate(hook):
        total += _seconds(u)
        if i and total > _HOOK:
            break
        pick(u, _MUST if i == 0 else _HOOK_MORE, "hook" if i == 0 else "")
    first, last = sections.index(items[0]), sections.index(items[-1])
    pick(
        _premise(len(items), [u for s in sections[1:first] for u in phrases[s]]),
        _PREMISE,
        "premise",
    )
    names = _Names(entities)
    for s in items:
        ranked = sorted(
            (u for u in phrases[s] if _item_facts(u)), key=lambda u: (-_strength(u), u.order)
        )
        if names:
            # a figure whose product the short cannot name tells the viewer nothing
            ranked = [
                u for u in ranked if names.said(u.unit.text) or _naming(u, kept, names) is not None
            ]
            if not ranked:
                continue  # no product of this item can be shown with its name
        if not ranked:
            ranked = phrases[s][:1]
        parts[f"item:{s}"] = (s, ranked[0] if ranked else None)  # every item is required
        power = _strength(ranked[0]) if ranked else 0
        pick(ranked[0] if ranked else None, _MUST, group=s, strength=power)
        lead = phrases[s][0] if phrases[s] else None
        if names and lead is not None and not names.said(lead.unit.text):
            lead = None  # with known products, "the line that names it" must name one
        if lead is not None and lead.decision_id not in picks:
            pick(lead, _NAME, group=s, strength=power)
        else:  # the strongest phrase names the item: add the next one with a new kind of fact
            seen = set(_item_facts(ranked[0])) if ranked else set()
            pick(
                next((u for u in ranked if set(_item_facts(u)) - seen), None),
                _NAME,
                group=s,
                strength=power,
            )
        for u in ranked:
            pick(u, _FILL, group=s, strength=power)
    closing = sections[last + 1 :]
    answer = _verdict(closing, phrases, story, pick)
    tail_of_last = [
        u
        for u in phrases[items[-1]]
        if u.order > max((p.unit.order for p in picks.values()), default=-1)
    ]
    if answer is None:
        # no payoff section: the closing sentence that sums the list up ("Insgesamt 36 Artikel
        # im Warenkorb") answers the hook's question
        sums = [
            u
            for u in [*tail_of_last, *(u for sec in closing for u in phrases[sec])]
            if _SUMS.search(u.unit.text) and re.search(r"\d", u.unit.text)
        ]
        answer = sums[0] if sums else None
        pick(answer, _ENDING, "verdict")
    after = [
        u
        for u in [*tail_of_last, *(u for s in closing for u in phrases[s])]
        if (answer is None or u.order > answer.order) and _CTA.search(u.unit.text)
    ]
    short = [
        u
        for u in after
        if _seconds(u) <= (_CODE_CTA_MAX if "code" in u.unit.text.casefold() else _CTA_MAX)
    ]
    # the code first (what the viewer acts on), else the shortest call to action
    cta = (
        min(short, key=lambda u: ("code" not in u.unit.text.casefold(), _seconds(u), u.order))
        if short
        else None
    )
    # a code is what a sponsored short exists for: it outranks the items' name lines
    pick(cta, _ENDING if cta is not None and "code" in cta.unit.text.casefold() else _CTA_P, "cta")
    leads = {sec: phrases[sec][0] for sec in items if phrases[sec]}
    needs = _close_relations(picks, kept, leads, names)
    chosen = _without_orphans(
        _fit(list(picks.values()), Fraction(str(low)), Fraction(str(high))), needs
    )
    kept_ids = {u.decision_id for u in chosen}
    return chosen, tuple(
        ShortPart(
            part=name,
            section_id=section,
            label=found.label if (found := story.section(section)) else "",
            present=unit is not None and unit.decision_id in kept_ids,
        )
        for name, (section, unit) in parts.items()
    )


def _close_relations(
    picks: dict[str, _Pick],
    kept: Sequence[EditUnit],
    leads: Mapping[str, EditUnit],
    names: "_Names",
) -> dict[str, tuple[str, ...]]:
    """Every picked sentence takes what it relies on: the sentences the content analysis says
    it needs (``requires_context``) or, for a sentence that opens on a pronoun ("Die kosten je
    4,50", "Sie hat 13 Schuss"), the sentence before it in its section. The relied-on sentence
    gets the dependant's priority, so a must-keep price keeps the line that names the product.
    Returns dependant -> what it relies on (for ``_without_orphans``)."""
    by_key = {u.key: u for u in kept}
    needs: dict[str, tuple[str, ...]] = {}
    todo = list(picks)
    while todo:
        dep = picks[todo.pop()]
        found = _antecedents(dep.unit, by_key, kept, leads, names)
        if not found:
            continue
        needs[dep.unit.decision_id] = tuple(t.decision_id for t in found)
        for t in found:
            have = picks.get(t.decision_id)
            if have is None or have.priority < dep.priority:
                picks[t.decision_id] = _Pick(t, dep.priority, dep.group, dep.strength)
                todo.append(t.decision_id)
    return needs


def _antecedents(
    u: EditUnit,
    by_key: Mapping[str, EditUnit],
    kept: Sequence[EditUnit],
    leads: Mapping[str, EditUnit],
    names: "_Names",
) -> tuple[EditUnit, ...]:
    found: list[EditUnit] = []
    if names and (_item_facts(u) or _points_back(u)) and not names.said(u.unit.text):
        named = _naming(u, kept, names)
        return (named,) if named is not None else ()
    if names and names.said(u.unit.text):
        return ()  # it names its product itself: it stands alone
    if u.segment is not None and _points_back(u):
        # the content analysis' "needs context" holds for a passage; within a short only a
        # sentence that itself points back needs what came before
        for uid in u.segment.requires_context:
            t = by_key.get(f"{u.asset_index}:{uid}")
            if t is not None and t.order < u.order and _seconds(t) <= _RELIED_ON:
                found.append(t)
    lead = leads.get(u.section_id)
    if not found and _points_back(u) and lead is not None and lead.order < u.order:
        if not _points_back(lead) and _start(u) - _start(lead) <= _LOOK_BACK:
            found.append(lead)  # in an item, what a figure points back to is its name line
    if not found and _points_back(u):
        # the nearest earlier sentence of the same recording that names something itself
        # (one that also points back is skipped: "Das finde ich nett. Es wiegt 3 Kilo." -> the
        # name line); a section border is no border for "Die kostet 17,95"
        before = sorted(
            (
                k
                for k in kept
                if k.asset_index == u.asset_index
                and k.source_pos < u.source_pos
                and _start(u) - _start(k) <= _LOOK_BACK
            ),
            key=lambda k: k.source_pos,
        )
        named = next((k for k in reversed(before[-_BACK_SENTENCES:]) if not _points_back(k)), None)
        if named is not None and _seconds(named) <= _RELIED_ON:
            found.append(named)
    return tuple(found)


def _naming(u: EditUnit, kept: Sequence[EditUnit], names: "_Names") -> EditUnit | None:
    """The sentence that names the product a figure is about: back in story order (the name
    may end one take and its price open the next) until another figure closes the previous
    product's block; else just after it ("Wir haben 10 Schuss für unter 6 Euro. Die Argento
    Nobile."). ``None``: the figure belongs to no product the short can show."""
    earlier = sorted((k for k in kept if k.order < u.order), key=lambda k: -k.order)
    for k in earlier[:_NAME_BACK_SENTENCES]:
        if k.asset_index == u.asset_index and _start(u) - _start(k) > _NAME_LOOK_BACK:
            break
        if names.said(k.unit.text):
            return k if _seconds(k) <= _NAMING_MAX else None
        if _figure(k):
            break  # a price before it closes another product's block
    later = sorted((k for k in kept if k.order > u.order), key=lambda k: k.order)
    for k in later[:_NAME_AHEAD_SENTENCES]:
        if names.said(k.unit.text):
            return k if _seconds(k) <= _NAMING_MAX else None
        if _figure(k):
            break
    return None


def _figure(u: EditUnit) -> bool:
    return "price" in u.unit.facts or bool(re.search(r"\d+[,.]\d\d\b", u.unit.text))


class _Names:
    """The names a video is about, found in a sentence as said or one letter off per 6 letters
    (the recogniser writes "Ahsoka" for Asoka, "Crackling-Deems" for Crackling Beam)."""

    def __init__(self, names: Sequence[str]) -> None:
        self._keys = [k for k in (_fold(n) for n in names) if len(k) >= 4]
        self._words = {w for n in names for w in (_fold(x) for x in n.split()) if len(w) >= 5}

    def __bool__(self) -> bool:
        return bool(self._keys)

    def said(self, text: str) -> bool:
        joined = _fold(text)
        if any(k in joined for k in self._keys):
            return True
        heard = [_fold(w) for w in re.findall(r"[\wäöüÄÖÜß]+", text)]
        return any(
            abs(len(h) - len(w)) <= 1 and _edits(h, w) <= max(1, len(w) // 6)
            for h in heard
            for w in self._words
        )


def _fold(text: str) -> str:
    return re.sub(r"[^a-z0-9äöüß]+", "", text.casefold())


def _edits(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def _start(u: EditUnit) -> float:
    return float(u.extent.start) if u.extent is not None else 0.0


def _points_back(u: EditUnit) -> bool:
    """The sentence cannot stand alone: it opens on a word that points back ("Sie", "Diese",
    "Ja, die kosten ...": an article before a verb, not before a noun, which German writes in
    capitals), or it is a fragment that only adds a figure ("Für 5,95 Euro.", "19,95 Euro.")."""
    return _anaphoric(u.unit.text) or (
        u.unit.words <= _FRAGMENT_WORDS and bool(_item_facts(u) or re.search(r"\d", u.unit.text))
    )


def _anaphoric(text: str) -> bool:
    words = re.findall(r"[\wäöüÄÖÜß]+", text)
    while words and words[0].casefold() in _OPENERS:
        words = words[1:]  # "Ja, die kosten 2,95": the answer word does not name anything
    if not words:
        return False
    first = words[0].casefold()
    if first in _POINTING:
        return True
    return first in _ARTICLES and len(words) > 1 and words[1][:1].islower()


def _without_orphans(
    chosen: tuple[EditUnit, ...], needs: Mapping[str, tuple[str, ...]]
) -> tuple[EditUnit, ...]:
    """A sentence whose relied-on sentence did not fit is dropped too: "Die kosten 4,50" alone
    tells the viewer nothing."""
    out = list(chosen)
    while True:
        ids = {u.decision_id for u in out}
        orphan = [u for u in out if any(t not in ids for t in needs.get(u.decision_id, ()))]
        if not orphan:
            return tuple(out)
        out = [u for u in out if u not in orphan]


def _items(
    candidates: Sequence[str], phrases: Mapping[str, Sequence[EditUnit]], kept: Sequence[EditUnit]
) -> list[str]:
    ranked = [s for s in candidates if any("rank" in u.unit.facts for u in phrases[s])]
    if len(ranked) >= 2:
        return ranked
    opens = {s: next(u for u in kept if u.section_id == s) for s in candidates}
    best: list[str] = []
    run: list[str] = []
    for s in candidates:
        if opens[s].function != "caveat" and any(_item_facts(u) for u in phrases[s]):
            run.append(s)
            if len(run) > len(best):
                best = list(run)
        else:
            run = []
    return best if len(best) >= 2 else []


def _premise(count: int, setup: Sequence[EditUnit]) -> EditUnit | None:
    """The earliest setup sentence that announces how many items follow ("five new ...")."""
    words = _COUNTS.get(count, ())
    pattern = re.compile(rf"\b({count}|{'|'.join(words) or str(count)})\b", re.IGNORECASE)
    return next(
        (
            u
            for u in setup
            if u.unit.words >= 3 and _seconds(u) <= _HOOK and pattern.search(u.unit.text)
        ),
        None,
    )


def _verdict(
    closing: Sequence[str],
    phrases: Mapping[str, Sequence[EditUnit]],
    story: StoryFacts,
    pick: Callable[[EditUnit | None, float, str], None],
) -> EditUnit | None:
    """The last closing section with a payoff, its first phrase, and the question it answers."""
    section = next(
        (s for s in reversed(closing) if any(u.function in _VERDICT for u in phrases[s])), None
    )
    if section is None:
        return None
    answer = next((u for u in phrases[section] if not _CTA.search(u.unit.text)), None)
    pick(answer, _ANSWER, "verdict")
    for need in story.contexts:
        if need.section_id != section or need.requires_section_id not in phrases:
            continue
        asked = phrases[need.requires_section_id]
        if asked:
            pick(asked[0], _QUESTION, "")
            pick(asked[-1], _LEAD_IN, "")
    return answer


def _fit(picks: list[_Pick], low: Fraction, high: Fraction) -> tuple[EditUnit, ...]:
    """Drop the lowest-priority phrases (the longest first) until the short fits ``high``; fill
    phrases join only while the short is still under ``low``."""
    core = [p for p in picks if p.priority > _FILL]
    fill = sorted((p for p in picks if p.priority <= _FILL), key=lambda p: p.unit.order)
    for p in fill:
        if _length(core) >= low:
            break
        if _length([*core, p]) <= high:
            core.append(p)
    droppable = sorted(
        (p for p in core if p.priority < _ENDING),
        key=lambda p: (p.priority, -_seconds(p.unit), -p.unit.order),
    )
    for p in droppable:
        if _length(core) <= high:
            break
        core.remove(p)
    # still too long: the weakest items leave whole (never half an item, never the hook)
    groups = sorted(
        {p.group: p.strength for p in core if p.group}.items(), key=lambda g: (g[1], g[0])
    )
    for group, _ in groups:
        if _length(core) <= high or len({p.group for p in core if p.group}) <= _MIN_ITEMS:
            break
        core = [p for p in core if p.group != group]
    for p in sorted((p for p in core if _ENDING <= p.priority < _MUST), key=lambda p: p.priority):
        if _length(core) <= high:
            break
        core.remove(p)
    return tuple(sorted((p.unit for p in core), key=lambda u: u.order))


def _length(picks: Sequence[_Pick]) -> Fraction:
    spoken = sum((_seconds(p.unit) for p in picks), Fraction(0))
    return spoken + _GAP * max(len(picks) - 1, 0)


def _seconds(u: EditUnit) -> Fraction:
    return u.extent.seconds if u.extent is not None else Fraction(0)


def _phrase(u: EditUnit) -> bool:
    return u.unit.starts_clean and u.unit.ends_clean and _seconds(u) <= _PHRASE


def _item_facts(u: EditUnit) -> tuple[str, ...]:
    return tuple(f for f in u.unit.facts if f in _ITEM_FACTS)


def _strength(u: EditUnit) -> int:
    """Rank first, then price, then how many kinds of spec the phrase states."""
    kinds = set(_item_facts(u))
    return 4 * ("rank" in kinds) + 2 * ("price" in kinds) + len(kinds & _SPECS)


#: A Short may open on the sound of the action before its first word (an alarm, a bang).
_LEAD = Fraction(4)
#: Sound this close to the first word is the word's own onset, not a lead-in.
_ONSET = Fraction(3, 10)
_AUDIBLE = frozenset({"impulse", "laughter", "scream", "cry", "music", "noise", "energy_spike"})
#: A gap before the first word that is mostly not silence holds something to hear.
_SOUNDING = 0.5


def hook_lead_in(piece: Piece, audio: AudioFacts | None, limit: Fraction = _LEAD) -> Piece:
    """``piece`` opened up to 4 s earlier when audible non-speech precedes its first word.

    Audible: a measured non-speech event (impulse, laughter, music, noise, an energy spike) or a
    gap the audio analysis found mostly not silent. Never reaches back over earlier speech. No
    audio analysis: the piece as it is."""
    first = piece.units[0].extent if piece.units else None
    if audio is None or first is None:
        return piece
    word = first.start
    spoken = [exact(w.end) for w in audio.words if exact(w.end) <= word - _ONSET]
    floor = max(word - min(_LEAD, limit), max(spoken, default=Fraction(0)), Fraction(0))
    sounds = [
        exact(e.start)
        for e in audio.events
        if e.kind in _AUDIBLE and exact(e.end) > floor and exact(e.start) < word - _ONSET
    ] + [
        exact(p.start)
        for p in audio.pauses
        if p.silence_ratio is not None
        and p.silence_ratio < _SOUNDING
        and exact(p.end) > floor
        and exact(p.start) < word - _ONSET
    ]
    start = max(floor, min(sounds, default=piece.start))
    if start >= piece.start:
        return piece
    cut = CutPoint(
        time=to_rational(start),
        precision=piece.start_precision,
        confidence=piece.cut_in.confidence if piece.cut_in else None,
        reason="opens on the sound before the first word (the hook's action)",
    )
    return replace(piece, start=start, cut_in=cut)
