"""A narrative short: the story told as a few whole thoughts that follow from one another.

The condensed cut picks the strongest SENTENCES of every item, so a Short can end up as price tags
without products ("Fünf Stück kosten 3,95 Euro.") and a Short is only as good as the places where
two pieces meet. This cut works on THOUGHTS and on the JUNCTIONS between them:

1. **Thoughts.** Consecutive sentences that cannot be told apart from each other form one thought:
   a sentence that points back ("Die kosten 4,50"), a fragment that continues the one before, a
   bridge that leads into the next sentence ("Weiter geht's", "Jetzt kommt der Cheatcode") and
   the line that names a thing together with what is said about it. A thought is never cut inside.
2. **Needs.** A thought that states a figure or points back without naming what it is about needs
   the thought that names it; the cut takes both or neither.
3. **A skeleton.** The hook opens, one thought sets the context, the middle thoughts carry the
   information, the payoff answers the hook and the call to action closes. A story without a
   hook question or a payoff simply has no such part.
4. **Junctions.** Every pair of neighbouring thoughts is judged as it will be heard: does the second
   follow from the first (topic, name, a bridge), does it need something the short never said, does
   it open on a fragment, does the first promise something the second does not keep? A hard
   problem is repaired (the missing thought is added, or the dependent thought leaves); what
   remains is reported with the reason, so a person can see why two pieces sit together.

An outside advisor (a model) may choose the thoughts and name their roles; its answer is only a
proposal: ids must exist, the short must fit, needs are added back, junctions are judged the same
way as for the rules' own choice. Without an advisor, or when its answer is unusable, the rules
choose. The same input always gives the same short.
"""

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from itertools import pairwise

from media_house.modules.editing_intelligence.domain.condense import (
    _CTA,
    _SUMS,
    _figure,
    _Names,
    _points_back,
)
from media_house.modules.editing_intelligence.domain.facts import StoryFacts
from media_house.modules.editing_intelligence.domain.model import Decision, ShortPart
from media_house.modules.editing_intelligence.domain.timing import exact
from media_house.modules.editing_intelligence.domain.units import EditUnit
from media_house.modules.editing_intelligence.domain.values import Action

#: A short pause the edit keeps between two sentences (seconds), added to the spoken length.
_GAP = Fraction(15, 100)
#: A thought longer than this is split where a new thing is named.
_MAX_THOUGHT = Fraction(15)
#: Sentences this many positions apart in one recording still follow one another (a cut filler
#: or a missed word may sit between them).
_ADJACENT = 2
#: A junction scoring below this is a problem to repair or to state.
_WEAK = 0.4
_HOOK_SECONDS = Fraction(9)
_CONTEXT_SECONDS = Fraction(10)
_MIN_ITEMS = 2
#: A junction (pair of neighbouring thoughts) problem that makes the second thought unusable
#: unless the thought it needs comes before it.
HARD = ("dangling", "fragment", "broken_promise")

_BRIDGE = re.compile(
    r"^\W*(und|dann|jetzt|nun|also|weiter|als nächstes|als nächster|zuerst|zunächst|am anfang"
    r"|zum schluss|zum abschluss|schauen wir|kommen wir|gehen wir|aber|doch|übrigens|außerdem"
    r"|and|then|now|next|so|but|first|finally|let's|let us|moving on)\b",
    re.IGNORECASE,
)
#: A bridge that announces what comes next: the next thought must be that thing.
_PROMISE = re.compile(
    r"(jetzt kommt|jetzt schauen|jetzt packen|gleich|als nächstes|weiter geht|kommen wir|"
    r"schauen wir|gehen wir|rechnen wir|here comes|now let|next up|let's)",
    re.IGNORECASE,
)
_EMPHASIS = re.compile(
    r"\b(krass\w*|geil\w*|verrückt\w*|wahnsinn\w*|hammer\w*|irre\w*|teuerste\w*|größte\w*|"
    r"beste\w*|billig\w*|günstig\w*|heftig\w*|riesig\w*|gigantisch\w*|geisteskrank\w*|"
    r"erschrocken|baff|überrasch\w*|unglaublich\w*|finale\w*|cheat\w*|spart\w*|sparen|"
    r"crazy|insane|huge|amazing|biggest|cheapest|best|wow)\b",
    re.IGNORECASE,
)
_META = re.compile(
    r"\b(schaut einfach|videobeschreibung|beschreibung|abonnier\w*|kommentar\w*|link|"
    r"hinweis vorab|erklär\w* euch|zweiten part|unboxen)\b",
    re.IGNORECASE,
)
_QUESTION_HOOK = re.compile(
    r"\b(reichen|schaffen|kann|können|wie viel|wieviel|warum|wie|was|ob|geht|lohnt)\b.*\?|\?$",
    re.IGNORECASE,
)
_CODE_TOKEN = re.compile(r"\b(?=\w*\d)[A-Z0-9]{5,}\b")
_WORD = re.compile(r"[\wäöüÄÖÜß]+")
_STOP = frozenset(
    [
        "ich",
        "wir",
        "ihr",
        "sie",
        "das",
        "die",
        "der",
        "den",
        "dem",
        "des",
        "und",
        "oder",
        "aber",
        "auch",
        "noch",
        "nur",
        "dann",
        "dass",
        "wenn",
        "weil",
        "mit",
        "für",
        "von",
        "aus",
        "bei",
        "nach",
        "vor",
        "über",
        "unter",
        "durch",
        "ohne",
        "gegen",
        "sich",
        "nicht",
        "sehr",
        "schon",
        "mal",
        "mehr",
        "viel",
        "hier",
        "dort",
        "jetzt",
        "nun",
        "also",
        "eine",
        "einen",
        "einem",
        "einer",
        "eines",
        "ist",
        "sind",
        "war",
        "hat",
        "haben",
        "wird",
        "werden",
        "kann",
        "gibt",
        "geht",
        "kommt",
        "macht",
        "euch",
        "uns",
        "mir",
        "mich",
        "dir",
        "dich",
        "ein",
        "the",
        "and",
        "for",
        "with",
        "that",
        "this",
        "have",
        "has",
        "was",
        "were",
        "are",
    ]
)


@dataclass(frozen=True, slots=True)
class Thought:
    """Whole consecutive sentences of one recording that must be heard together."""

    thought_id: str
    units: tuple[EditUnit, ...]
    #: What the sentences say, once (a name the short must not lose).
    value: float
    #: Rule-assigned role: ``hook``, ``context``, ``item``, ``payoff``, ``cta``, ``bridge``.
    role: str
    #: The thought that names what this one is about (a figure or a pointer needs it).
    needs: str | None = None

    @property
    def text(self) -> str:
        return " ".join(u.unit.text.strip() for u in self.units)

    @property
    def first(self) -> EditUnit:
        return self.units[0]

    @property
    def last(self) -> EditUnit:
        return self.units[-1]

    @property
    def seconds(self) -> Fraction:
        spoken = sum((_sec(u) for u in self.units), Fraction(0))
        return spoken + _GAP * (len(self.units) - 1)


@dataclass(frozen=True, slots=True)
class Junction:
    """How the second of two neighbouring thoughts follows from the first."""

    before: str
    after: str
    #: 0..1, higher is a smoother join.
    score: float
    #: Problem kinds (``dangling``, ``fragment``, ``broken_promise``, ``topic_jump``,
    #: ``unanswered_question``); empty: a clean join.
    problems: tuple[str, ...] = ()
    #: Why the join works (``bridge``, ``same name``, ``same topic``, ``source order``).
    reasons: tuple[str, ...] = ()

    @property
    def hard(self) -> bool:
        return any(p in HARD for p in self.problems)


@dataclass(frozen=True, slots=True)
class NarrativeStep:
    thought_id: str
    role: str
    why: str = ""


@dataclass(frozen=True, slots=True)
class NarrativeQuery:
    """What an advisor sees: the thoughts as text, the room, and what went wrong last time."""

    thoughts: tuple["ThoughtView", ...]
    low: float
    high: float
    #: Text of the story's own summary or title, when it has one.
    topic: str = ""
    #: The codes the brief names: the only ones the short may say.
    codes: tuple[str, ...] = ()
    #: The shop or channel the Short is about: its name must be said in the Short.
    brand: str = ""
    #: About how many thoughts fit between ``low`` and ``high`` (the average thought's length).
    count: int = 0
    #: Problems found in the previous answer (empty on the first ask).
    feedback: tuple[str, ...] = ()
    #: The previous answer's thought ids, when feedback is given.
    previous: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ThoughtView:
    thought_id: str
    text: str
    seconds: float
    role: str
    needs: str | None
    #: Where in the long video (0..1) the thought sits.
    position: float


@dataclass(frozen=True, slots=True)
class NarrativeAnswer:
    structure: str
    steps: tuple[NarrativeStep, ...]
    rationale: str = ""


@dataclass(frozen=True, slots=True)
class NarrativeScore:
    """A proxy score (1-10) for each dimension, from the facts of the chosen thoughts."""

    hook: float
    relevance: float
    coherence: float
    relationships: float
    transitions: float
    context: float
    speech: float
    progression: float
    pacing: float

    @property
    def overall(self) -> float:
        """Continuity outweighs highlights: coherence, relationships, transitions, context and
        speech weigh twice."""
        double = (self.coherence, self.relationships, self.transitions, self.context, self.speech)
        single = (self.hook, self.relevance, self.progression, self.pacing)
        return round((2 * sum(double) + sum(single)) / (2 * len(double) + len(single)), 1)


@dataclass(frozen=True, slots=True)
class ReviewRange:
    """One range of the finished short, with what came right before it in the long video."""

    range_id: str
    role: str
    text: str
    #: The sentences before it in the long video (not in the short), nearest last.
    before: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ReviewQuery:
    ranges: tuple[ReviewRange, ...]
    low: float
    high: float


@dataclass(frozen=True, slots=True)
class ReviewItem:
    range_id: str
    #: ``ok``, ``extend_back`` (the range starts on something that needs the sentences before
    #: it) or ``drop`` (it adds nothing, repeats or breaks the flow).
    action: str
    sentences: int = 0
    why: str = ""


@dataclass(frozen=True, slots=True)
class ReviewAnswer:
    items: tuple[ReviewItem, ...]
    #: Dimension -> 1..10 (the reviewer's own scores).
    scores: tuple[tuple[str, float], ...] = ()
    comment: str = ""


NarrativeReviewFn = Callable[[ReviewQuery], ReviewAnswer | None]


@dataclass(frozen=True, slots=True)
class NarrativeReport:
    structure: str
    source: str
    steps: tuple[NarrativeStep, ...]
    junctions: tuple[Junction, ...]
    score: NarrativeScore
    notes: tuple[str, ...] = ()
    rounds: int = 1
    #: The reviewer's scores of the finished short (empty without a reviewer).
    review: tuple[tuple[str, float], ...] = ()
    review_comment: str = ""


@dataclass(frozen=True, slots=True)
class NarrativeCut:
    units: tuple[EditUnit, ...]
    parts: tuple[ShortPart, ...]
    report: NarrativeReport


NarrativeAdvisorFn = Callable[[NarrativeQuery], NarrativeAnswer | None]


# --- thoughts ------------------------------------------------------------------------------------
def _wrong_code(text: str, codes: Sequence[str]) -> bool:
    """The sentence says a code that is not one the brief names (a slip of the tongue)."""
    if not codes:
        return False
    official = {c.casefold() for c in codes}
    return any(t.casefold() not in official for t in _CODE_TOKEN.findall(text))


def thoughts_of(
    kept: Sequence[EditUnit], entities: Sequence[str] = (), *, language_de: bool = True
) -> tuple[Thought, ...]:
    """The kept sentences (story order) as thoughts, each with its role and what it needs."""
    names = _Names(entities)
    runs: list[list[EditUnit]] = []
    for u in kept:
        if u.pure_filler:
            continue
        if runs and _bound(runs[-1], u, names):
            runs[-1].append(u)
        else:
            runs.append([u])
    runs = _blocks(runs, entities)
    runs = [piece for run in runs for piece in _split_long(run, names)]
    raw = [
        Thought(f"t{i:03d}", tuple(run), _value(run, names), "item") for i, run in enumerate(runs)
    ]
    return _assign(raw, names)


#: A block (one thing told whole: what it is, what is special, what it costs) is at most this
#: long; a longer one is split where a new thing starts.
_BLOCK = Fraction(14)
#: A sentence opening like this starts a new thing ("Weiter geht's", "Dann als nächstes").
_NEXT = re.compile(
    r"^\W*(weiter geht|als nächstes|als nächster|dann als nächstes|danach|jetzt kommen wir|"
    r"jetzt noch|dazu kommt|außerdem|zum schluss|next up|moving on|then comes)\b",
    re.IGNORECASE,
)


def _blocks(runs: list[list[EditUnit]], entities: Sequence[str]) -> list[list[EditUnit]]:
    """Neighbouring runs about one thing become one block: "Albert Alpha, Aion ...", "Die kosten
    je 4,50", "Richtig billige Biester" tell the viewer one thing together. A run that names
    another product, or opens like "Weiter geht's", starts the next block."""
    per_name = [(n, _Names([n])) for n in entities if len(n) >= 4]
    out: list[list[EditUnit]] = []
    for run in runs:
        if len(out) > 1 and _joins(out[-1], run, per_name):  # the hook stays a thought of its own
            out[-1] = [*out[-1], *run]
        else:
            out.append(run)
    return out


def _joins(
    block: Sequence[EditUnit], run: Sequence[EditUnit], per_name: Sequence[tuple[str, _Names]]
) -> bool:
    last, first = block[-1], run[0]
    if last.asset_index != first.asset_index or first.source_pos - last.source_pos > _ADJACENT + 1:
        return False
    if _length([*block, *run]) > _BLOCK:
        return False
    if _NEXT.match(first.unit.text.strip()):
        return False
    if any(_CTA.search(u.unit.text) or _SUMS.search(u.unit.text) for u in [*block, *run]):
        return False  # the call to action and the sum stand alone
    here = _said(" ".join(u.unit.text for u in block), per_name)
    there = _said(" ".join(u.unit.text for u in run), per_name)
    if there and here and not (there & here):
        return False  # another product is named
    # a block that already ended in its price: this is a new thing
    return not (there and not here and any(_figure(u) for u in block))


def _said(text: str, per_name: Sequence[tuple[str, _Names]]) -> set[str]:
    return {n for n, names in per_name if names.said(text)}


def _bound(run: Sequence[EditUnit], u: EditUnit, names: _Names) -> bool:
    """``u`` cannot be heard apart from the run it follows."""
    last = run[-1]
    if last.asset_index != u.asset_index or u.source_pos - last.source_pos > _ADJACENT:
        return False
    text = u.unit.text.strip()
    if _points_back(u) or text[:1].islower():
        return True
    if not u.unit.starts_clean or not last.unit.ends_clean:
        return True
    return _is_bridge(last) and len(run) == 1


def _is_bridge(u: EditUnit) -> bool:
    """A short sentence that only leads into the next ("Weiter geht's.", "Jetzt kommt der Cheat
    ...")."""
    text = u.unit.text
    return bool(_BRIDGE.match(text)) and (u.unit.words <= 9 or bool(_PROMISE.search(text)))


def _split_long(run: list[EditUnit], names: _Names) -> list[list[EditUnit]]:
    if _length(run) <= _MAX_THOUGHT or len(run) < 2:
        return [run]
    cut = next(
        (
            i
            for i in range(len(run) - 1, 0, -1)
            if not _points_back(run[i])
            and not run[i].unit.text.strip()[:1].islower()
            and _length(run[:i]) <= _MAX_THOUGHT
            and (names.said(run[i].unit.text) or _is_bridge(run[i]) or _length(run[:i]) > 6)
        ),
        None,
    )
    if cut is None:
        return [run]
    return [*_split_long(run[:cut], names), *_split_long(run[cut:], names)]


def _length(run: Sequence[EditUnit]) -> Fraction:
    return sum((_sec(u) for u in run), Fraction(0)) + _GAP * (len(run) - 1)


#: A pause between two words longer than this is tightened to ``_PAUSE_KEEP`` by the edit
#: (the default profile's own pause limits), so the sentence is shorter than its extent.
_PAUSE_MAX = Fraction(9, 10)
_PAUSE_KEEP = Fraction(4, 10)


def _sec(u: EditUnit) -> Fraction:
    """How long the sentence plays once the edit has tightened its long pauses."""
    if u.extent is None:
        return Fraction(0)
    total = u.extent.seconds
    for a, b in zip(u.extent.words, u.extent.words[1:], strict=False):
        gap = exact(b.start) - exact(a.end)
        if gap > _PAUSE_MAX:
            total -= gap - _PAUSE_KEEP
    return total


def _value(run: Sequence[EditUnit], names: _Names) -> float:
    """What the thought is worth to a viewer, per its own measures and its words."""
    total = 0.0
    for u in run:
        seg = u.segment
        if seg is not None:
            total += 0.8 * (seg.highlight or 0.0) + 0.4 * (seg.importance or 0.0)
            total += 0.5 * (seg.hook or 0.0)
        text = u.unit.text
        facts = set(u.unit.facts)
        total += 1.0 * ("price" in facts) + 1.5 * ("rank" in facts)
        total += 0.4 * len(facts & {"shots", "effects", "height", "duration", "caliber", "weight"})
        total += 0.9 * bool(names) * names.said(text)
        total += 0.6 * bool(_EMPHASIS.search(text))
        total += 0.3 * bool(re.search(r"\d", text))
        total -= 0.8 * bool(_META.search(text))
    return round(total, 3)


# --- roles and needs -----------------------------------------------------------------------------
def _assign(thoughts: list[Thought], names: _Names) -> tuple[Thought, ...]:
    out: list[Thought] = []
    named_by: Thought | None = None
    for i, t in enumerate(thoughts):
        text = t.text
        said = bool(names) and names.said(text)
        role = "item"
        if i == 0:
            role = "hook"
        elif _CTA.search(text) and re.search(r"\bcode\b|\w*code\b|gutschein", text, re.IGNORECASE):
            role = "cta"
        elif _SUMS.search(text) and re.search(r"\d", text):
            role = "payoff"
        elif all(_is_bridge(u) for u in t.units):
            role = "bridge"
        elif _META.search(text) and not said:
            role = "meta"
        needs: str | None = None
        if role == "item" and not said and (_has_figure(t) or _points_back(t.first)):
            needs = named_by.thought_id if named_by is not None else None
        if said and role in ("item", "hook"):
            named_by = t
        out.append(Thought(t.thought_id, t.units, t.value, role, needs))
    return tuple(_context_roles(out, names))


def _has_figure(t: Thought) -> bool:
    return any(_figure(u) for u in t.units)


def _context_roles(thoughts: list[Thought], names: _Names) -> list[Thought]:
    """The early thoughts that set the scene (the premise, the budget, the shop) before the first
    thing is named."""
    out = list(thoughts)
    for i, t in enumerate(out[1:6], start=1):
        if t.role != "item" or (bool(names) and names.said(t.text)):
            continue
        if re.search(r"\d", t.text) or re.search(
            r"warenkorb|budget|shop|bestell\w*|artikel|paket|euro|silvester", t.text, re.IGNORECASE
        ):
            out[i] = Thought(t.thought_id, t.units, t.value, "context", t.needs)
    return out


# --- junctions -----------------------------------------------------------------------------------
def judge_junction(before: Thought, after: Thought, *, names: _Names | None = None) -> Junction:
    """How ``after`` is heard directly after ``before``."""
    score, problems, reasons = 0.5, [], []
    a, b = before.last, after.first
    b_text = b.unit.text.strip()
    same_take = a.asset_index == b.asset_index
    close = same_take and 0 < b.source_pos - a.source_pos <= _ADJACENT + 1
    if close:
        score += 0.2
        reasons.append("source order")
    if _BRIDGE.match(b_text) and not _is_bridge(b):
        score += 0.15
        reasons.append("bridge")
    if _is_bridge(a) and _PROMISE.search(a.unit.text):
        # the bridge is a promise: the next thought must be what it announced
        if close or after.thought_id == _next_id(before):
            score += 0.15
            reasons.append("promise kept")
        else:
            score -= 0.4
            problems.append("broken_promise")
    shared = _shared(before.text, after.text, names)
    if shared:
        score += 0.2
        reasons.append("same topic: " + ", ".join(sorted(shared)[:2]))
    if _points_back(b) and not shared:
        score -= 0.5
        problems.append("dangling")
    if b_text[:1].islower():
        score -= 0.3
        problems.append("fragment")
    if after.needs is not None and after.needs != before.thought_id and not shared:
        score -= 0.25
        problems.append("dangling")
    if a.unit.text.rstrip().endswith("?") and not close and not _BRIDGE.match(b_text):
        score -= 0.15
        problems.append("unanswered_question")
    if not close and not shared and not _BRIDGE.match(b_text):
        score -= 0.1
        problems.append("topic_jump")
    return Junction(
        before.thought_id,
        after.thought_id,
        round(max(0.0, min(1.0, score)), 2),
        tuple(dict.fromkeys(problems)),
        tuple(reasons),
    )


def _next_id(t: Thought) -> str:
    return f"t{int(t.thought_id[1:]) + 1:03d}"


def _shared(a: str, b: str, names: _Names | None) -> set[str]:
    """Content words (and names) both thoughts use."""
    wa = {w.casefold() for w in _WORD.findall(a) if len(w) >= 5 and w.casefold() not in _STOP}
    wb = {w.casefold() for w in _WORD.findall(b) if len(w) >= 5 and w.casefold() not in _STOP}
    return wa & wb


# --- the cut -------------------------------------------------------------------------------------
def narrative_cut(
    units: Sequence[EditUnit],
    decisions: Mapping[str, Decision],
    story: StoryFacts,
    low: float,
    high: float,
    *,
    entities: Sequence[str] = (),
    codes: Sequence[str] = (),
    brand: str = "",
    advisor: NarrativeAdvisorFn | None = None,
    reviewer: NarrativeReviewFn | None = None,
    topic: str = "",
) -> NarrativeCut | None:
    """The short's thoughts in story order, or ``None`` when the story has too little speech."""
    kept = [
        u
        for u in sorted(units, key=lambda u: u.order)
        if u.extent is not None
        and decisions[u.decision_id].action is not Action.CUT
        and not _wrong_code(u.unit.text, codes)
    ]
    thoughts = thoughts_of(kept, entities)
    if len(thoughts) < 3:
        return None
    names = _Names(entities)
    by_id = {t.thought_id: t for t in thoughts}
    lo, hi = Fraction(str(low)), Fraction(str(high))
    chosen: list[Thought] | None = None
    source, structure = "rules", "hook, context, items, payoff, call to action"
    steps: tuple[NarrativeStep, ...] = ()
    notes: list[str] = []
    rounds = 1
    if advisor is not None:
        proposal = _advised(advisor, sentences_of(kept), names, lo, hi, topic, codes, notes, brand)
        if proposal is not None:
            chosen, steps, structure, rounds = proposal
            source = "advisor"
    if chosen is None:
        chosen = _by_rules(thoughts, by_id, names, lo, hi)
        steps = tuple(NarrativeStep(t.thought_id, t.role) for t in chosen)
    by_chosen = {t.thought_id: t for t in chosen}
    chosen, junctions = _repaired(chosen, thoughts, {**by_id, **by_chosen}, names, hi)
    judged: tuple[tuple[str, float], ...] = ()
    comment = ""
    if reviewer is not None and source == "advisor":
        chosen, judged, comment = _reviewed(
            chosen, sentences_of(kept), steps, reviewer, names, lo, hi, notes
        )
        by_chosen = {t.thought_id: t for t in chosen}
        chosen, junctions = _repaired(chosen, thoughts, {**by_id, **by_chosen}, names, hi)
    chosen = _with_code(chosen, thoughts, codes, notes)
    chosen = _closed(chosen, kept, notes)
    # the sentence that names the shop may have been judged cut ("Bestellt wird bei ...": a setup
    # line); a Short about the shop looks at every sentence with a time
    everything = [
        u
        for u in sorted(units, key=lambda u: u.order)
        if u.extent is not None and not _wrong_code(u.unit.text, codes)
    ]
    chosen = _named(chosen, everything, brand, notes)
    # the parts play in story order, not in the order of the long video; the junctions are the
    # ones of the order the viewer hears
    played = _skeleton_order(chosen)
    if [t.thought_id for t in played] != [t.thought_id for t in chosen]:
        chosen = played
        junctions = [judge_junction(a, b, names=names) for a, b in pairwise(chosen)]
        notes.append("the payoff and the call to action play last, after the items")
    if _total(chosen) > hi:
        key = _compact(brand)
        pinned = frozenset(
            t.thought_id for t in chosen if key and key in _compact(t.text)
        )  # a Short about a shop keeps the sentence that says it
        chosen = _trim_to_fit(chosen, {**by_id, **{t.thought_id: t for t in chosen}}, hi, pinned)
    steps = _renamed(steps, chosen)
    notes.append(
        "the short, thought by thought: "
        + " || ".join(f"{t.thought_id} {t.role}: {t.text[:90]}" for t in chosen)
    )
    units_out = tuple(u for t in chosen for u in t.units)
    report = NarrativeReport(
        structure,
        source,
        steps,
        tuple(junctions),
        _score(chosen, junctions, thoughts, lo, hi),
        tuple(notes),
        rounds,
        judged,
        comment,
    )
    return NarrativeCut(units_out, _parts(chosen, story), report)


#: A sentence that ends on one of these has not said what it promised ("spart ihr maximal." and
#: the amount is the next sentence): the next sentence of the take is heard with it.
_DANGLING = re.compile(
    r"\b(maximal|höchstens|mindestens|insgesamt|ungefähr|etwa|circa|rund|knapp|nur|bis zu|über"
    r"|unter|und|oder|aber|weil|dass|mit|für|von|um|ca)\W*$",
    re.IGNORECASE,
)
#: The next sentence belongs to the dangling one only when it follows within this many seconds.
_CLOSING_REACH = Fraction(15)
_CLOSING_MAX = Fraction(4)


def _closed(chosen: list[Thought], kept: Sequence[EditUnit], notes: list[str]) -> list[Thought]:
    """A thought never ends on a promise: when its last sentence stops short, the next sentence
    of the same take is added (once, and only if it is close and short)."""
    out: list[Thought] = []
    for t in chosen:
        last = t.last
        if not _DANGLING.search(last.unit.text.strip()):
            out.append(t)
            continue
        position = next((i for i, u in enumerate(kept) if u is last), None)
        follow = kept[position + 1] if position is not None and position + 1 < len(kept) else None
        if (
            follow is None
            or follow.asset_index != last.asset_index
            or follow.pure_filler
            or follow.extent is None
            or last.extent is None
            or follow.extent.start - last.extent.end > _CLOSING_REACH
            or _sec(follow) > _CLOSING_MAX
            or follow in t.units
        ):
            out.append(t)
            continue
        tail = last.unit.text.strip()[-24:]
        notes.append(f"{t.thought_id} ended on '{tail}': the next sentence completes it")
        out.append(Thought(t.thought_id, (*t.units, follow), t.value, t.role, t.needs))
    return out


def _with_code(
    chosen: list[Thought], thoughts: Sequence[Thought], codes: Sequence[str], notes: list[str]
) -> list[Thought]:
    """A Short for a brief with a discount code says that code: when no chosen sentence does, the
    shortest sentence that says it is the call to action."""
    keys = [k for k in (_compact(c) for c in codes) if k]
    if not keys:
        return chosen

    def says(t: Thought) -> bool:
        text = _compact(t.text)
        return any(k in text for k in keys)

    if any(says(t) for t in chosen):
        # the code is the call to action wherever the advisor filed it: it plays last
        return [
            Thought(t.thought_id, t.units, t.value, "cta", t.needs)
            if says(t) and t.role not in ("hook", "payoff")
            else t
            for t in chosen
        ]
    pool = [t for t in thoughts if says(t)]
    if not pool:
        return chosen
    best = min(pool, key=lambda t: (t.seconds, t.first.order))
    notes.append(f"{best.thought_id} says the code: it is the call to action")
    chosen = [t for t in chosen if t.role != "cta"]
    return [*chosen, Thought(best.thought_id, best.units, best.value, "cta", best.needs)]


_NOT_NAME = re.compile(r"[^a-z0-9äöüß]+")
#: The sentence naming the shop joins a call to action that follows it within this many sentences.
_NAMING_REACH = 2


def _compact(text: str) -> str:
    return _NOT_NAME.sub("", text.casefold())


def _named(
    chosen: list[Thought], kept: Sequence[EditUnit], brand: str, notes: list[str]
) -> list[Thought]:
    """A Short about a shop says where it is bought right after its hook: when neither the hook
    nor a context sentence names the shop, the first sentences of the recording that do ("Bestellt
    wird bei Pyro Team Store. ... im Netz unter pyro-team-store.de erreichbar") follow the hook as
    context, so the opening question leads to the shop."""
    key = _compact(brand)
    if not key:
        return chosen
    opening = [u for t in chosen if t.role in ("hook", "context") for u in t.units]
    named_early = any(key in _compact(u.unit.text) for u in opening)
    if named_early:
        return _ordered_from(chosen, kept, key, notes)
    naming = [
        (i, u)
        for i, u in enumerate(kept)
        if key in _compact(u.unit.text) and not u.pure_filler and u.extent is not None
    ]
    if not naming:
        return chosen
    taken = {id(u) for t in chosen for u in t.units}
    first_at, first = next(((i, u) for i, u in naming if id(u) not in taken), naming[0])
    group = [first]
    for i, u in naming:
        last = group[-1]
        if (
            id(u) not in taken
            and i > first_at
            and u.asset_index == first.asset_index
            and last.extent is not None
            and u.extent is not None
            and 0 <= u.extent.start - last.extent.end <= _SETUP_REACH
            and len(group) < _NAMING_SENTENCES
        ):
            group.append(u)
    # the sentence right before the first ("... bestellt"): the order is placed where?
    before = kept[first_at - 1] if first_at > 0 else None
    if (
        before is not None
        and id(before) not in taken
        and before.asset_index == first.asset_index
        and not before.pure_filler
        and _ORDERING.search(before.unit.text)
    ):
        group.insert(0, before)
    notes.append(f"the sentences naming {brand} follow the hook: that is where it is bought")
    thought = Thought(f"brand{first_at}", tuple(group), _BRAND_VALUE, "context", None)
    at = next((k + 1 for k, c in enumerate(chosen) if c.role == "hook"), 0)
    return [*chosen[:at], thought, *chosen[at:]]


#: The sentences that name the shop are heard right after the hook (at most this many).
_NAMING_SENTENCES = 2
#: What they say matters more than any item: the trimmer takes everything else first.
_BRAND_VALUE = 50.0
_ORDERING = re.compile(r"\bbestell", re.IGNORECASE)
#: The sentence that sets up the shop's address ("Bestellt wird bei Pyro Team Store.") is at most
#: this many seconds before the sentence that gives it ("... im Netz unter pyro-team-store.de").
_SETUP_REACH = Fraction(20)


def _ordered_from(
    chosen: list[Thought], kept: Sequence[EditUnit], key: str, notes: list[str]
) -> list[Thought]:
    """A sentence that gives the shop's address ("... im Netz unter pyro-team-store.de erreichbar")
    only makes sense after the sentence that says the order is placed there ("Bestellt wird bei
    Pyro Team Store."): that one is heard first, so the hook flows into where it is bought."""
    index = {id(u): i for i, u in enumerate(kept)}
    present = {id(u) for t in chosen for u in t.units}
    out = list(chosen)
    for k, t in enumerate(out):
        units: list[EditUnit] = []
        for u in t.units:
            i = index.get(id(u))
            if i is not None and i > 0 and key in _compact(u.unit.text):
                before = kept[i - 1]
                if (
                    id(before) not in present
                    and before.asset_index == u.asset_index
                    and not before.pure_filler
                    and before.extent is not None
                    and u.extent is not None
                    and u.extent.start - before.extent.end <= _SETUP_REACH
                    and (key in _compact(before.unit.text) or _ORDERING.search(before.unit.text))
                ):
                    notes.append(
                        f"{t.thought_id} gives the shop's address: the ordering sentence joins it"
                    )
                    units.append(before)
                    present.add(id(before))
            units.append(u)
        if len(units) != len(t.units):
            out[k] = Thought(t.thought_id, tuple(units), t.value, t.role, t.needs)
    return out


#: The order a Short plays its parts in, whatever order the long video said them in: the hook,
#: what a stranger needs, the items, the answer to the hook, the call to action last.
_PLAY_ORDER = {"hook": 0, "context": 1, "payoff": 3, "cta": 4}


def _skeleton_order(chosen: list[Thought]) -> list[Thought]:
    """Hook, context, items (in the order of the video), then the payoff and the call to action.
    A total that the long video says early ("487,02") is only understood after what it adds up,
    and a code line belongs at the end where the viewer acts on it. A code that the take says
    right before the total it explains stays in front of it."""
    payoffs = [t for t in chosen if t.role == "payoff"]

    def explains_a_payoff(t: Thought) -> bool:
        return any(
            p.first.asset_index == t.last.asset_index
            and 0 <= p.first.source_pos - t.last.source_pos <= _EXPLAINS
            for p in payoffs
        )

    def key(t: Thought) -> tuple[int, int]:
        rank = _PLAY_ORDER.get(t.role, 2)
        if t.role == "cta" and explains_a_payoff(t):
            rank = _PLAY_ORDER["payoff"]
        return rank, t.first.order

    return sorted(chosen, key=key)


#: A call to action this many sentences before a payoff in the same take is what explains it.
_EXPLAINS = 8


def _renamed(
    steps: Sequence[NarrativeStep], chosen: Sequence[Thought]
) -> tuple[NarrativeStep, ...]:
    known = {s.thought_id: s for s in steps}
    return tuple(
        known.get(t.thought_id, NarrativeStep(t.thought_id, t.role, "needed")) for t in chosen
    )


def _parts(chosen: Sequence[Thought], story: StoryFacts) -> tuple[ShortPart, ...]:
    parts: list[ShortPart] = []
    seen: set[str] = set()
    for t in chosen:
        sid = t.first.section_id
        name = {"hook": "hook", "context": "premise", "payoff": "verdict", "cta": "cta"}.get(
            t.role, f"item:{sid}"
        )
        if name in seen or t.role in ("bridge", "meta"):
            continue
        seen.add(name)
        found = story.section(sid)
        parts.append(
            ShortPart(part=name, section_id=sid, label=found.label if found else "", present=True)
        )
    return tuple(parts)


def _by_rules(
    thoughts: Sequence[Thought],
    by_id: Mapping[str, Thought],
    names: _Names,
    lo: Fraction,
    hi: Fraction,
) -> list[Thought]:
    """The skeleton, then the best information per second until the short is long enough."""
    picked: dict[str, Thought] = {}

    def take(t: Thought | None) -> None:
        if t is None or t.thought_id in picked:
            return
        if t.needs is not None and t.needs in by_id:
            take(by_id[t.needs])
        picked[t.thought_id] = t

    hook = thoughts[0]
    take(hook)
    # a hook may open with two lines (the question and the setup behind it)
    if hook.seconds > _HOOK_SECONDS:
        picked[hook.thought_id] = _trim_to(hook, _HOOK_SECONDS)
    context = next(
        (t for t in thoughts if t.role == "context" and t.seconds <= _CONTEXT_SECONDS), None
    )
    take(context)
    for role in ("payoff", "cta"):
        pool = [t for t in thoughts if t.role == role]
        if role == "cta":
            # the thought that says the code itself, else the shortest call to action
            pool.sort(key=lambda t: (not _CODE_TOKEN.search(t.text), t.seconds, t.first.order))
            pool = pool[:1]
        else:
            pool = pool[-1:]
        for t in pool:
            take(t)
    middle = [
        t for t in thoughts if t.role == "item" and t.thought_id not in picked and t.value > 0
    ]
    middle.sort(key=lambda t: (-t.value / max(float(t.seconds), 1.0), t.first.order))
    for t in middle:
        if _total(picked.values()) >= lo and len(_items(picked.values())) >= _MIN_ITEMS + 2:
            break
        trial = dict(picked)
        before = len(trial)
        _take_into(trial, t, by_id)
        if len(trial) > before and _total(trial.values()) <= hi:
            picked = trial
    return _trim_to_fit(sorted(picked.values(), key=lambda t: t.first.order), by_id, hi)


def _trim_to(t: Thought, limit: Fraction) -> Thought:
    """The leading sentences of ``t`` that fit ``limit`` (a hook keeps its first line whole)."""
    kept: list[EditUnit] = []
    for u in t.units:
        if kept and _length([*kept, u]) > limit:
            break
        kept.append(u)
    return Thought(t.thought_id, tuple(kept), t.value, t.role, t.needs)


def _take_into(picked: dict[str, Thought], t: Thought, by_id: Mapping[str, Thought]) -> None:
    if t.thought_id in picked:
        return
    if t.needs is not None and t.needs in by_id:
        _take_into(picked, by_id[t.needs], by_id)
    picked[t.thought_id] = t


def _items(thoughts: Iterable[Thought]) -> list[Thought]:
    return [t for t in thoughts if t.role == "item"]


def _total(thoughts: Iterable[Thought]) -> Fraction:
    ts = list(thoughts)
    return sum((t.seconds for t in ts), Fraction(0)) + _GAP * max(len(ts) - 1, 0)


def _trim_to_fit(
    ordered: list[Thought],
    by_id: Mapping[str, Thought],
    hi: Fraction,
    pinned: frozenset[str] = frozenset(),
) -> list[Thought]:
    """Over the limit: the thoughts that carry the least per second leave (never the hook, the
    payoff, the call to action, a thought another one needs or a ``pinned`` one: the one that
    names the shop)."""
    out = list(ordered)
    while _total(out) > hi:
        needed = {t.needs for t in out if t.needs} | pinned
        pool = [
            t for t in out if t.role in ("item", "context", "bridge") and t.thought_id not in needed
        ]
        if not pool:
            break
        weakest = min(pool, key=lambda t: (t.value / max(float(t.seconds), 1.0), -t.first.order))
        out.remove(weakest)
    return out


# --- the advisor ---------------------------------------------------------------------------------
_ROUNDS = 2


_RANGE = re.compile(r"^\s*(s\d+)\s*(?:[-:]+|\.\.+|\bto\b)\s*(s\d+)\s*$", re.IGNORECASE)
#: The most sentences one chosen range may hold (a longer stretch is not one thought).
_MAX_RANGE = 8
#: How far a range is opened backwards to start on a sentence that stands, and forwards to end
#: on one that ends.
_BACK = 2
_FORWARD = 1


def sentences_of(kept: Sequence[EditUnit]) -> tuple[Thought, ...]:
    """Every kept sentence as a thought of its own (``s000`` ...), for an advisor that picks
    ranges of them."""
    names = _Names(())
    return tuple(
        Thought(f"s{i:03d}", (u,), _value([u], names), "item")
        for i, u in enumerate(x for x in kept if not x.pure_filler)
    )


def _advised(
    advisor: NarrativeAdvisorFn,
    sentences: Sequence[Thought],
    names: _Names,
    lo: Fraction,
    hi: Fraction,
    topic: str,
    codes: Sequence[str],
    notes: list[str],
    brand: str = "",
) -> tuple[list[Thought], tuple[NarrativeStep, ...], str, int] | None:
    """Ask the advisor for ranges of sentences, judge its answer like the rules' own, and ask
    again only when the answer cannot make a short of the wanted length."""
    index = {t.thought_id: i for i, t in enumerate(sentences)}
    total = max(len(sentences) - 1, 1)
    views = tuple(
        ThoughtView(
            t.thought_id,
            t.text,
            round(float(t.seconds), 1),
            "",
            None,
            round(index[t.thought_id] / total, 3),
        )
        for t in sentences
    )
    feedback: tuple[str, ...] = ()
    previous: tuple[str, ...] = ()
    average = float(sum((t.seconds for t in sentences), Fraction(0))) / max(len(sentences), 1)
    count = max(3, round(float(lo + hi) / 2 / max(average, 2.0)))
    best: tuple[float, list[Thought], tuple[NarrativeStep, ...], str, int] | None = None
    for round_no in range(1, _ROUNDS + 1):
        answer = advisor(
            NarrativeQuery(
                views,
                float(lo),
                float(hi),
                topic=topic,
                codes=tuple(codes),
                brand=brand,
                count=count,
                feedback=feedback,
                previous=previous,
            )
        )
        if answer is None:
            notes.append(f"the advisor gave no usable answer (round {round_no})")
            break
        notes.append(
            f"round {round_no} plan ({answer.structure}): "
            + ", ".join(f"{x.thought_id}:{x.role}" for x in answer.steps)
            + (f" | flow: {answer.rationale}" if answer.rationale else "")
        )
        chosen, problems = _validated(answer, sentences, index, lo, hi, names)
        if not chosen:
            notes.append(f"the advisor's answer named no sentence of this story (round {round_no})")
            break
        by_id = {t.thought_id: t for t in chosen}
        repaired, junctions = _repaired(chosen, sentences, by_id, names, hi)
        value = _score(repaired, junctions, sentences, lo, hi).overall - len(problems) * 0.2
        if best is None or value > best[0]:
            best = (value, repaired, answer.steps, answer.structure, round_no)
        if not problems:
            break
        feedback = tuple(problems)
        previous = tuple(x.thought_id for x in answer.steps)
        notes.append(f"round {round_no}: " + "; ".join(problems))
    if best is None:
        return None
    fitted = _trim_to_fit(best[1], {t.thought_id: t for t in best[1]}, hi)
    if len(fitted) < len(best[1]):
        notes.append(f"trimmed {len(best[1]) - len(fitted)} range(s) to fit {float(hi):.0f} s")
    return fitted, best[2], best[3] or "advised", best[4]


#: The share of the short's longest length each part of the skeleton may take: the hook, the
#: context, the payoff and the call to action must not eat the room of the thoughts that tell.
_SHARE = {"hook": 0.12, "context": 0.14, "payoff": 0.12, "cta": 0.16}
#: A range is only cut down to fit when at least this much room is left for it.
_ROOM = Fraction(4)


def _essence(t: Thought, limit: Fraction, names: _Names | None = None) -> Thought | None:
    """The sentences of ``t`` that carry it, in their order, within ``limit``: its first line,
    the lines with a figure, a code or a name, what a pointing line points back to, then the
    rest while it fits. ``None``: not even its first line fits."""
    units = list(t.units)

    def weight(i: int) -> float:
        u = units[i]
        text = u.unit.text
        return (
            3.0 * (_figure(u) or bool(_CODE_TOKEN.search(text)))
            + 2.0 * (names is not None and bool(names) and names.said(text))
            + 1.5 * (i == 0)
            + 0.8 * bool(_EMPHASIS.search(text))
            - 0.5 * bool(_META.search(text))
        )

    keep: set[int] = set()
    for i in sorted(range(len(units)), key=lambda i: (-weight(i), i)):
        trial = {*keep, i}
        while True:  # a line that points back brings the line it points to
            need = {j - 1 for j in trial if j > 0 and _points_back(units[j]) and j - 1 not in trial}
            if not need:
                break
            trial |= need
        if _length([units[j] for j in sorted(trial)]) <= limit:
            keep = trial
    if not keep or (0 not in keep and _points_back(units[min(keep)])):
        return None
    return Thought(t.thought_id, tuple(units[j] for j in sorted(keep)), t.value, t.role, t.needs)


def _range_of(
    entry: str, sentences: Sequence[Thought], index: Mapping[str, int], role: str
) -> Thought | None:
    """The sentences an entry names (``s012`` or ``s012-s015``), opened so that the range starts
    on a sentence that stands and ends on one that ends; ``None`` for an unknown id."""
    match = _RANGE.match(entry)
    first, last = (match.group(1), match.group(2)) if match else (entry.strip(), entry.strip())
    first, last = first.lower(), last.lower()
    if first not in index or last not in index:
        return None
    lo_i, hi_i = sorted((index[first], index[last]))
    hi_i = min(hi_i, lo_i + _MAX_RANGE - 1)
    pos = list(range(lo_i, hi_i + 1))
    take = sentences[lo_i].first.asset_index
    pos = [i for i in pos if sentences[i].first.asset_index == take]
    for _ in range(_BACK):  # a sentence that points back, or continues one, needs its neighbour
        head = sentences[pos[0]].first
        if pos[0] == 0 or not (
            _points_back(head) or head.unit.text.strip()[:1].islower() or not head.unit.starts_clean
        ):
            break
        before = sentences[pos[0] - 1].first
        if before.asset_index != take or head.source_pos - before.source_pos > _ADJACENT:
            break
        pos.insert(0, pos[0] - 1)
    for _ in range(_FORWARD):
        tail = sentences[pos[-1]].first
        if tail.unit.ends_clean or pos[-1] + 1 >= len(sentences):
            break
        after = sentences[pos[-1] + 1].first
        if after.asset_index != take or after.source_pos - tail.source_pos > _ADJACENT:
            break
        pos.append(pos[-1] + 1)
    units = tuple(u for i in pos for u in sentences[i].units)
    ids = sentences[pos[0]].thought_id
    if len(pos) > 1:
        ids = f"{ids}-{sentences[pos[-1]].thought_id}"
    return Thought(ids, units, sum(sentences[i].value for i in pos), role, None)


def _validated(
    answer: NarrativeAnswer,
    sentences: Sequence[Thought],
    index: Mapping[str, int],
    lo: Fraction,
    hi: Fraction,
    names: _Names | None = None,
) -> tuple[list[Thought], list[str]]:
    """The answer's ranges in PRIORITY order (the order it listed them), taken while they fit
    ``hi``; the advisor never has to add up seconds. A part of the skeleton keeps to its share
    and a range that does not fit whole is cut down to its essence. The result is back in story
    order, overlapping or touching ranges joined."""
    problems: list[str] = []
    chosen: list[Thought] = []
    taken: set[str] = set()
    for step in answer.steps:
        t = _range_of(step.thought_id, sentences, index, step.role)
        if t is None:
            problems.append(f"{step.thought_id} is not a sentence of this story")
            continue
        if any(u.decision_id in taken for u in t.units):
            continue  # it overlaps what an earlier entry took
        share = _SHARE.get(step.role)
        if share is not None and t.seconds > hi * Fraction(str(share)):
            t = _essence(t, hi * Fraction(str(share)), names) or t
            if t.seconds > hi * Fraction(str(share)) * 2:
                continue
        room = hi - _total(chosen)
        if _total([*chosen, t]) > hi:
            fitted = _essence(t, room - _GAP, names) if room >= _ROOM else None
            if fitted is None:
                continue
            t = fitted
        chosen.append(t)
        taken |= {u.decision_id for u in t.units}
    ordered = _joined(sorted(chosen, key=lambda t: t.first.order))
    if ordered and _total(ordered) < lo:
        problems.append(
            f"too short: {float(_total(ordered)):.0f} s, at least {float(lo):.0f} s: list more "
            "ranges after the ones you listed"
        )
    return ordered, problems


def _joined(ordered: list[Thought]) -> list[Thought]:
    """Ranges that touch (the next sentence of the same take follows at once) are one."""
    out: list[Thought] = []
    for t in ordered:
        if out and _touches(out[-1], t):
            prev = out[-1]
            out[-1] = Thought(
                f"{prev.thought_id}+{t.thought_id}",
                (*prev.units, *t.units),
                prev.value + t.value,
                prev.role,
                None,
            )
        else:
            out.append(t)
    return out


def _touches(a: Thought, b: Thought) -> bool:
    return a.last.asset_index == b.first.asset_index and b.first.source_pos - a.last.source_pos <= 1


_REVIEWS = 2
_MAX_EXTEND = 3


def _reviewed(
    chosen: list[Thought],
    sentences: Sequence[Thought],
    steps: Sequence[NarrativeStep],
    reviewer: NarrativeReviewFn,
    names: _Names,
    lo: Fraction,
    hi: Fraction,
    notes: list[str],
) -> tuple[list[Thought], tuple[tuple[str, float], ...], str]:
    """Let the reviewer read the finished short as a viewer and apply what it finds, as far as
    the room allows: a range that needs the sentences before it is opened backwards, one that
    adds nothing leaves (never the hook, the payoff or the call to action), and the room that
    frees is given back to the advisor's next ranges. Reviews its own result once more when
    something changed."""
    index = {u.decision_id: i for i, t in enumerate(sentences) for u in t.units}
    scores: tuple[tuple[str, float], ...] = ()
    comment = ""
    blocked: set[str] = set()
    for round_no in range(1, _REVIEWS + 1):
        ranges = tuple(
            ReviewRange(
                t.thought_id,
                t.role,
                " ".join(u.unit.text.strip() for u in t.units),
                _before(t, sentences, index),
            )
            for t in chosen
        )
        answer = reviewer(ReviewQuery(ranges, float(lo), float(hi)))
        if answer is None:
            notes.append(f"the reviewer gave no usable answer (review {round_no})")
            break
        scores, comment = answer.scores, answer.comment
        changed = False
        for item in answer.items:
            at = next((i for i, t in enumerate(chosen) if t.thought_id == item.range_id), None)
            if at is None or item.action == "ok":
                continue
            t = chosen[at]
            if item.action == "drop" and t.role in ("item", "context", "bridge", "meta"):
                blocked |= {u.decision_id for u in t.units}
                chosen.pop(at)
                changed = True
                notes.append(f"review: {t.thought_id} dropped ({item.why[:120]})")
            elif item.action == "extend_back" and item.sentences > 0:
                for n in range(min(item.sentences, _MAX_EXTEND), 0, -1):
                    longer = _extended(t, n, sentences, index)
                    if longer is None or longer is t:
                        break
                    trial = [*chosen[:at], longer, *chosen[at + 1 :]]
                    if _total(trial) <= hi:
                        chosen = trial
                        changed = True
                        notes.append(f"review: {t.thought_id} opened {n} back ({item.why[:120]})")
                        break
        if not changed:
            break
        chosen = _refilled(chosen, steps, sentences, index, hi, names, blocked)
    return _joined_sorted(chosen), scores, comment


def _refilled(
    chosen: list[Thought],
    steps: Sequence[NarrativeStep],
    sentences: Sequence[Thought],
    index: Mapping[str, int],
    hi: Fraction,
    names: _Names,
    blocked: set[str],
) -> list[Thought]:
    """The room a drop freed goes to the advisor's next ranges that fit and overlap nothing."""
    out = list(chosen)
    taken = {u.decision_id for t in out for u in t.units} | blocked
    for step in steps:
        t = _range_of(step.thought_id, sentences, index, step.role)
        if t is None or any(u.decision_id in taken for u in t.units):
            continue
        room = hi - _total(out)
        if room < _ROOM:
            break
        if t.seconds + _GAP > room:
            t = _essence(t, room - _GAP, names) or t
            if t.seconds + _GAP > room:
                continue
        out.append(t)
        taken |= {u.decision_id for u in t.units}
    return _joined_sorted(out)


def _joined_sorted(chosen: list[Thought]) -> list[Thought]:
    return _joined(sorted(chosen, key=lambda t: t.first.order))


def _before(t: Thought, sentences: Sequence[Thought], index: Mapping[str, int]) -> tuple[str, ...]:
    at = index.get(t.first.decision_id)
    if at is None:
        return ()
    out: list[str] = []
    for i in range(max(0, at - _MAX_EXTEND), at):
        s = sentences[i]
        if s.first.asset_index == t.first.asset_index:
            out.append(f"{s.thought_id}: {s.text}")
    return tuple(out)


def _extended(
    t: Thought, count: int, sentences: Sequence[Thought], index: Mapping[str, int]
) -> Thought | None:
    """``t`` opened backwards by ``count`` sentences of the same take (``None``: it cannot)."""
    at = index.get(t.first.decision_id)
    if at is None:
        return None
    start = at
    for _ in range(count):
        if start == 0:
            break
        before, head = sentences[start - 1].first, sentences[start].first
        if (
            before.asset_index != head.asset_index
            or head.source_pos - before.source_pos > _ADJACENT
        ):
            break
        start -= 1
    if start == at:
        return t
    added = tuple(u for i in range(start, at) for u in sentences[i].units)
    return Thought(
        f"{sentences[start].thought_id}-{t.thought_id}", (*added, *t.units), t.value, t.role, None
    )


def _junction_problems(junctions: Sequence[Junction]) -> list[str]:
    return [f"{j.before} -> {j.after}: {', '.join(j.problems)}" for j in junctions if j.hard]


# --- repair and judgement ------------------------------------------------------------------------
def _repaired(
    chosen: Sequence[Thought],
    thoughts: Sequence[Thought],
    by_id: Mapping[str, Thought],
    names: _Names,
    hi: Fraction,
) -> tuple[list[Thought], list[Junction]]:
    """Add the thought each chosen one needs when it is missing; drop one that cannot be served.
    Then judge every junction as the short is heard."""
    picked = {t.thought_id: t for t in chosen}
    for t in list(chosen):
        if t.needs is not None and t.needs not in picked and t.needs in by_id:
            need = by_id[t.needs]
            if _total([*picked.values(), need]) <= hi + Fraction(3):
                picked[need.thought_id] = need
            else:
                picked.pop(t.thought_id, None)
    out = sorted(picked.values(), key=lambda t: t.first.order)
    # a thought opening on a fragment or a broken promise cannot stand where it is: it leaves
    for _ in range(len(out)):
        junctions = [judge_junction(a, b, names=names) for a, b in pairwise(out)]
        bad = next((j for j in junctions if j.hard and _droppable(by_id[j.after])), None)
        if bad is None:
            return out, junctions
        out = [t for t in out if t.thought_id != bad.after]
    return out, [judge_junction(a, b, names=names) for a, b in pairwise(out)]


def _droppable(t: Thought) -> bool:
    return t.role in ("item", "bridge", "meta", "context")


def _score(
    chosen: Sequence[Thought],
    junctions: Sequence[Junction],
    everything: Sequence[Thought],
    lo: Fraction,
    hi: Fraction,
) -> NarrativeScore:
    """Proxy scores from facts: not a verdict on watchability, a way to compare two cuts."""

    def ten(x: float) -> float:
        return round(max(1.0, min(10.0, 1.0 + 9.0 * x)), 1)

    joins = [j.score for j in junctions] or [1.0]
    hard = sum(1 for j in junctions if j.hard)
    weak = sum(1 for j in junctions if j.score < _WEAK)
    pairs = max(len(junctions), 1)
    clean_starts = sum(1 for t in chosen if t.first.unit.starts_clean) / max(len(chosen), 1)
    clean_ends = sum(1 for t in chosen if t.last.unit.ends_clean) / max(len(chosen), 1)
    dangling = sum(1 for t in chosen if t.needs and t.needs not in {c.thought_id for c in chosen})
    hook = chosen[0] if chosen else None
    value_all = sum(max(t.value, 0.0) for t in everything) or 1.0
    value_kept = sum(max(t.value, 0.0) for t in chosen)
    seconds = [float(t.seconds) for t in chosen] or [1.0]
    mean_len = sum(seconds) / len(seconds)
    spread = max(seconds) / max(min(seconds), 0.5)
    progress = len({t.first.section_id for t in chosen}) / max(len(chosen), 1)
    total = float(_total(chosen))
    return NarrativeScore(
        hook=ten(
            0.0
            if hook is None
            else (0.55 if _QUESTION_HOOK.search(hook.text) else 0.35) + 0.1 * min(hook.value, 3.0)
        ),
        relevance=ten(min(1.0, 3.0 * value_kept / value_all)),
        coherence=ten(sum(joins) / len(joins) - 0.25 * hard / pairs),
        relationships=ten(1.0 - (hard + 0.5 * weak) / pairs),
        transitions=ten(
            sum(1 for j in junctions if "bridge" in " ".join(j.reasons) or j.score >= 0.7) / pairs
        ),
        context=ten(1.0 - dangling / max(len(chosen), 1) - 0.3 * hard / pairs),
        speech=ten(0.5 * clean_starts + 0.5 * clean_ends - 0.2 * hard / pairs),
        progression=ten(0.3 + 0.7 * progress),
        pacing=ten(
            1.0
            - min(1.0, abs(mean_len - 6.0) / 8.0)
            - (0.2 if spread > 6 else 0.0)
            - (0.3 if not (float(lo) - 3 <= total <= float(hi) + 3) else 0.0)
        ),
    )
