"""Overlay effects (money rain, confetti, sparks ...): which element, where, and why. Pure.

Three steps, each inspectable:

1. **Context** (``moments``): every spoken sentence gets intent scores (``money_high``,
   ``bargain``, ``celebration`` ...) from two independent sources: the semantic similarity of the
   sentence to short prototype sentences of each intent (multilingual sentence vectors, computed
   by the application through a port) and lexical/numeric cues (an amount and its size relative
   to every amount in the video, an exclamation, a rhetorical question, a name of an effect).
   Neither alone decides: a keyword without a matching meaning stays weak, a meaning without any
   cue can still win. A sentence that sounds like a safety or legal notice blocks overlays nearby.
2. **Query** (``candidates``): each element of the catalog is scored against the moment: the
   moment's intents weighted by the element's intent weights, plus the similarity of the
   sentence to the element's own description (semantic retrieval over the catalog).
3. **Decision** (``decide``): every candidate is rated on eight criteria (relevance, visual fit,
   dramaturgy, timing, style, repetition, distraction, feasibility); a weighted sum above a
   threshold is a proposal; a greedy pass in score order keeps proposals inside the budget
   (per minute, a minimum gap, a cap per element, no overlay while a full-screen card or a
   blocked passage runs). Fewer, better effects: the budget is the rule, not the exception.

Everything is deterministic: the same sentences, vectors and catalog give the same decisions.
"""

import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Final

#: Bump when the same inputs would give other decisions.
FX_SELECT_VERSION: Final = 6  # 6: money named in a highlight is a money moment; 5: effects serve the main meaning only; 4: delivery intent, channel quality bar, topic rule; 3: relevance floor 0.35, threshold 0.6; 2: category cap, fragments skipped, amount reference

#: Words that mark the speaker's payoff; with an amount in the sentence it is a money moment.
_HIGHLIGHT_WORDS: Final = ("highlight", "hammer", "absolut", "krass", "wahnsinn", "unglaublich")
_HIGHLIGHT_MONEY: Final = 0.85

#: The intents the context analysis knows (an element names the ones it serves).
INTENTS: Final = (
    "money_high",
    "bargain",
    "celebration",
    "explosion_bang",
    "fireworks_show",
    "surprise",
    "doubt",
    "humor_absurd",
    "energy_lightning",
    "smoke",
    "attention_detail",
    "new_shiny",
    "delivery",
    "safety_legal",
)

#: Short prototype sentences per intent (German first: the channel speaks German; English helps
#: the multilingual model place the meaning). The semantic source of the context analysis.
PROTOTYPES: Final[Mapping[str, tuple[str, ...]]] = {
    "delivery": (
        "Das komplette Paket wird direkt zu mir nach Hause geliefert.",
        "Die Bestellung kommt mit der Post bis vor die Haustür.",
        "Der Paketbote hat geklingelt, die Lieferung ist da.",
        "The parcel is delivered right to my front door.",
    ),
    "money_high": (
        "Das hat richtig viel Geld gekostet.",
        "Insgesamt habe ich fast dreihundert Euro ausgegeben.",
        "Das ist der teuerste Posten im Warenkorb.",
        "So viel Geld für eine einzige Sache.",
        "That cost a lot of money.",
    ),
    "bargain": (
        "Das ist richtig günstig.",
        "Ein echtes Schnäppchen für ein paar Euro.",
        "Mit dem Rabattcode spart ihr Geld.",
        "That is really cheap, a bargain.",
    ),
    "celebration": (
        "Wir haben es geschafft!",
        "Das ist das große Finale.",
        "Der Höhepunkt der ganzen Show.",
        "We made it, this is the grand finale.",
    ),
    "explosion_bang": (
        "Das knallt richtig laut.",
        "Ein riesiger Böller mit gewaltigem Knall.",
        "Die Explosion ist heftig.",
        "A huge loud bang.",
    ),
    "fireworks_show": (
        "Die Batterie schießt bunte Sterne in den Himmel.",
        "Am Himmel gehen goldene Bouquets auf.",
        "Das Feuerwerk füllt den ganzen Himmel.",
        "Fireworks light up the whole sky.",
    ),
    "surprise": (
        "Das hätte ich nicht erwartet!",
        "Krass, was ist das denn?",
        "Das klingt wie ein Tippfehler.",
        "I did not expect that at all.",
    ),
    "doubt": (
        "Ob sich das wirklich lohnt, weiß ich nicht.",
        "Da bin ich eher skeptisch.",
        "Zahlt man hier nur für den Namen?",
        "I am not sure this is worth it.",
    ),
    "humor_absurd": (
        "Was passiert, wenn ein Huhn Feuerwerk macht?",
        "Die Namen sind schon Comedy.",
        "Wer braucht schon normale Sachen?",
        "That name alone is a joke.",
    ),
    "energy_lightning": (
        "Grüne Blitze am Himmel.",
        "Blitzende Sterne und Strobe-Effekte.",
        "Lightning flashes and strobes.",
    ),
    "smoke": (
        "Eine Rauchbombe sorgt für bunten Rauch.",
        "Dichter farbiger Rauch.",
        "Coloured smoke fills the air.",
    ),
    "attention_detail": (
        "Schaut mal genau hier hin.",
        "Genau dieser Preis hier.",
        "Look right here at this detail.",
    ),
    "new_shiny": (
        "Ganz neu im Sortiment.",
        "Ein glänzendes neues Produkt.",
        "Brand new and shiny.",
    ),
    "safety_legal": (
        "Haltet Abstand und tragt eine Schutzbrille.",
        "Nur für Erwachsene, Verkauf nur vom 29. bis 31. Dezember.",
        "Gezündet wird nur an Silvester und Neujahr.",
        "Keep your distance and wear safety glasses.",
    ),
}

#: Lexical cues per intent (lower-case stems, matched at word starts) and their strength.
_CUES: Final[Mapping[str, tuple[tuple[str, float], ...]]] = {
    "delivery": (
        ("geliefert", 0.7), ("liefer", 0.6), ("zugestellt", 0.7), ("versand", 0.5),
        ("verschickt", 0.6), ("paket", 0.4), ("haustür", 0.6), ("postbote", 0.7),
        ("paketbote", 0.8), ("hause", 0.2),
    ),
    "money_high": (
        ("teuer", 0.6), ("insgesamt", 0.4), ("gesamtbetrag", 0.6), ("ausgegeben", 0.6),
        ("gekostet", 0.5), ("budget", 0.4), ("kostet", 0.25), ("posten", 0.3), ("geld", 0.4),
    ),
    "bargain": (
        ("günstig", 0.6), ("billig", 0.5), ("schnäppchen", 0.8), ("rabatt", 0.6), ("sparen", 0.6),
        ("spart", 0.6), ("prozent", 0.3), ("code", 0.3), ("unter", 0.2),
    ),
    "celebration": (("finale", 0.7), ("höhepunkt", 0.6), ("geschafft", 0.7), ("gewonnen", 0.6)),
    "explosion_bang": (
        ("böller", 0.6), ("knall", 0.7), ("laut", 0.4), ("explos", 0.8), ("kanonenschlag", 0.6),
        ("bomb", 0.5), ("wuchtig", 0.5),
    ),
    "fireworks_show": (
        ("himmel", 0.4), ("schuss", 0.25), ("bouquet", 0.5), ("sterne", 0.4), ("feuert", 0.5),
        ("show", 0.3), ("batterie", 0.15), ("aufstieg", 0.4),
    ),
    "surprise": (("krass", 0.7), ("wahnsinn", 0.7), ("unglaublich", 0.7), ("tippfehler", 0.5)),
    "doubt": (("skeptisch", 0.8), ("lohnt", 0.4), ("wirklich", 0.25), ("ob ", 0.2), ("falle", 0.5)),
    "humor_absurd": (("huhn", 0.6), ("chicken", 0.5), ("comedy", 0.6), ("witzig", 0.5)),
    "energy_lightning": (("blitz", 0.8), ("strobe", 0.7), ("flash", 0.4)),
    "smoke": (("rauch", 0.9),),
    "attention_detail": (("hier", 0.2), ("genau", 0.25), ("schaut", 0.5), ("seht", 0.3)),
    "new_shiny": (("neu", 0.4), ("neuheit", 0.7), ("glänz", 0.6)),
    "safety_legal": (
        ("schutzbrille", 0.9), ("abstand", 0.6), ("erwachsene", 0.7), ("verbotszone", 0.9),
        ("sicherheit", 0.7), ("gezündet", 0.4), ("ernstes wort", 0.8),
    ),
}  # fmt: skip

#: Fewer amounts than this in a video: "high" is judged against the reference amount instead.
_MIN_AMOUNTS = 4
#: A sentence needs this many words to carry an effect.
_MIN_WORDS = 4
#: Below this relevance an element is not even a candidate.
_MIN_RELEVANCE = 0.35
_REFERENCE_AMOUNT = 300.0
_AMOUNT = re.compile(r"(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{1,2}))?\s*(?:€|euro\b)", re.IGNORECASE)
#: "495 und 52 Cent": a total read aloud in euros and cents, the word "Euro" left out.
_EURO_CENT = re.compile(r"\b(\d{1,3}(?:\.\d{3})+|\d+)\s+und\s+(\d{1,2})\s*cent\b", re.IGNORECASE)
_WORD_NUMBERS: Final = {
    "hundert": 100.0,
    "tausend": 1000.0,
    "fünfhundert": 500.0,
    "dreihundert": 300.0,
}


@dataclass(frozen=True, slots=True)
class FxElement:
    """One overlay effect of the catalog (data, see ``catalog/vfx_elements.json``)."""

    element_id: str
    #: The scene part that draws it (``fx_money_rain``); empty for a file element.
    part: str
    category: str
    name: str
    description: str
    #: intent -> weight 0..1 (how well the element serves that intent)
    intents: Mapping[str, float]
    #: 1 subtle .. 3 loud (visual weight; louder costs more budget and attention)
    weight: int = 2
    #: "clean" | "cinematic" | "comic": which styles may use it
    style: str = "comic"
    duration: tuple[float, float] = (1.8, 3.2)
    #: default spec of the part (anchor, amount ...)
    spec: Mapping[str, object] = field(default_factory=dict)
    #: sound event kind its arrival makes (music_and_sound_design vocabulary), "" = silent
    sfx: str = ""
    alpha: bool = True
    #: needs a target on screen (spotlight, arrow): never chosen without one
    needs_target: bool = False
    licence: str = "own work (procedural, Media House)"
    quality: float = 0.8
    #: a vault file for keyed / alpha footage elements (empty for procedural parts)
    file: str = ""


@dataclass(frozen=True, slots=True)
class FxSentence:
    """A spoken sentence on the timeline (seconds) and its strongest word time."""

    text: str
    start: float
    end: float
    #: the moment an effect should land (a figure, the stressed word); default: 40 % in
    key_at: float | None = None


@dataclass(frozen=True, slots=True)
class FxMoment:
    sentence: FxSentence
    intents: Mapping[str, float]
    #: 0..1 how much the moment matters (amount size, emphasis, rhetoric)
    salience: float
    amount: float | None
    evidence: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class FxStyle:
    """Budget and taste of a video type."""

    name: str
    allowed: frozenset[str]
    per_minute: float
    min_gap: float
    max_per_element: int
    threshold: float
    #: weights of the eight criteria (relevance first)
    weights: Mapping[str, float]
    #: max loudness (``FxElement.weight``) allowed
    max_weight: int = 3
    #: at most this many of one category (fireworks five times is one idea five times)
    max_per_category: int = 3
    #: the channel's quality bar: an element rated lower is never chosen (it would look cheap)
    min_quality: float = 0.7


_W: Final = {
    "relevance": 0.34,
    "visual_fit": 0.1,
    "dramaturgy": 0.16,
    "timing": 0.08,
    "style": 0.06,
    "repetition": 0.1,
    "distraction": 0.1,
    "feasibility": 0.06,
}

FX_STYLES: Final[Mapping[str, FxStyle]] = {
    "off": FxStyle("off", frozenset(), 0.0, 1e9, 0, 1.0, _W),
    "clean": FxStyle("clean", frozenset({"clean"}), 0.6, 45.0, 1, 0.62, _W, max_weight=1),
    "cinematic": FxStyle(
        "cinematic", frozenset({"clean", "cinematic"}), 0.9, 30.0, 2, 0.58, _W, max_weight=2
    ),
    "creator_fun": FxStyle(
        "creator_fun", frozenset({"clean", "cinematic", "comic"}), 1.4, 18.0, 2, 0.6, _W
    ),
}


@dataclass(frozen=True, slots=True)
class FxScores:
    relevance: float
    visual_fit: float
    dramaturgy: float
    timing: float
    style: float
    repetition: float
    distraction: float
    feasibility: float

    def total(self, weights: Mapping[str, float]) -> float:
        got = sum(float(getattr(self, k)) * w for k, w in weights.items())
        return got / sum(weights.values())


@dataclass(frozen=True, slots=True)
class FxDecision:
    element: FxElement
    at: float
    duration: float
    spec: Mapping[str, object]
    scores: FxScores
    total: float
    moment: FxMoment
    reason: str


@dataclass(frozen=True, slots=True)
class FxRejected:
    element_id: str
    at: float
    total: float
    why: str


def _words(text: str) -> list[str]:
    return re.findall(r"[\wäöüß]+", text.casefold())


def _amount(text: str) -> float | None:
    found = [
        float(m.group(1).replace(".", "") + "." + (m.group(2) or "0"))
        for m in _AMOUNT.finditer(text)
    ]
    found += [
        float(m.group(1).replace(".", "") + "." + m.group(2).zfill(2))
        for m in _EURO_CENT.finditer(text)
    ]
    low = text.casefold()
    found += [v for w, v in _WORD_NUMBERS.items() if f"{w} euro" in low]
    return max(found) if found else None


def cue_scores(text: str) -> tuple[dict[str, float], list[str]]:
    """Lexical cues per intent (0..1) and what was seen."""
    low = " " + text.casefold()
    words = _words(text)
    out: dict[str, float] = {}
    seen: list[str] = []
    for intent, cues in _CUES.items():
        total = 0.0
        for stem, strength in cues:
            hit = (stem in low) if " " in stem else any(w.startswith(stem) for w in words)
            if hit:
                total += strength
                seen.append(f"{intent}:{stem.strip()}")
        if total:
            out[intent] = min(1.0, total)
    return out, seen


def moments(
    sentences: Sequence[FxSentence], similarity: Sequence[Mapping[str, float]]
) -> tuple[FxMoment, ...]:
    """Each sentence with its intents and salience. ``similarity[i]`` holds the semantic
    similarity (cosine, -1..1) of sentence i to each intent's prototypes (max over them)."""
    amounts = [a for a in (_amount(s.text) for s in sentences) if a]
    # "high" is relative to this video's own amounts, but only when it states enough of them;
    # with one or two amounts (a short clip) a fixed reference stands in, so 17,95 € alone is
    # never "a lot of money"
    top = max(amounts, default=0.0) if len(amounts) >= _MIN_AMOUNTS else _REFERENCE_AMOUNT
    out: list[FxMoment] = []
    for i, s in enumerate(sentences):
        cues, seen = cue_scores(s.text)
        sem = similarity[i] if i < len(similarity) else {}
        intents: dict[str, float] = {}
        for intent in INTENTS:
            # cosine of a matching paraphrase is ~0.55-0.8 for MiniLM; below 0.3 is noise
            meaning = max(0.0, min(1.0, (sem.get(intent, 0.0) - 0.3) / 0.45))
            cue = cues.get(intent, 0.0)
            score = 0.55 * meaning + 0.45 * cue + (0.1 if meaning > 0.3 and cue > 0 else 0.0)
            if score > 0.05:
                intents[intent] = round(min(1.0, score), 4)
        amount = _amount(s.text)
        evidence = list(seen)
        if amount is not None and top > 0:
            # an amount is "high" by its rank in this video (log scale), not by a fixed figure
            rel = min(1.0, math.log1p(amount) / math.log1p(top))
            intents["money_high"] = round(min(1.0, max(intents.get("money_high", 0.0), rel**3)), 4)
            evidence.append(f"amount {amount:g} ({rel:.2f} of the video's largest)")
        if amount is not None and any(h in s.text.casefold() for h in _HIGHLIGHT_WORDS):
            # money named in the speaker's highlight ("mein Highlight, für gerade mal 1,99 Euro"):
            # a payoff worth a money rain whatever the figure's rank
            intents["money_high"] = max(intents.get("money_high", 0.0), _HIGHLIGHT_MONEY)
            evidence.append("money named in a highlight")
        salience = 0.35
        if amount is not None and top > 0:
            salience += 0.35 * min(1.0, math.log1p(amount) / math.log1p(top)) ** 2
        if "!" in s.text:
            salience += 0.15
            evidence.append("exclamation")
        if s.text.rstrip().endswith("?"):
            salience += 0.1
            evidence.append("question")
        best = max(intents.values(), default=0.0)
        salience += 0.25 * best
        out.append(FxMoment(s, intents, round(min(1.0, salience), 4), amount, tuple(evidence)))
    return tuple(out)


def relevance(element: FxElement, moment: FxMoment, element_similarity: float) -> float:
    """How well the element serves what is said: intents x weights, plus the semantic match of
    the sentence to the element's own description (retrieval over the catalog)."""
    served = max((moment.intents.get(i, 0.0) * w for i, w in element.intents.items()), default=0.0)
    desc = max(0.0, min(1.0, (element_similarity - 0.25) / 0.45))
    return round(min(1.0, 0.75 * served + 0.25 * desc * (1.0 if served > 0.2 else 0.3)), 4)


@dataclass(frozen=True, slots=True)
class FxContext:
    """What else is on screen and where overlays are not wanted."""

    #: (start, end) of full-screen cards and other moments the frame is already busy
    busy: tuple[tuple[float, float], ...] = ()
    #: (start, end) where overlays are not allowed (brief rule, safety passage)
    blocked: tuple[tuple[float, float], ...] = ()
    #: (start, end, target spec) for elements that need a target (a price on the page)
    targets: tuple[tuple[float, float, Mapping[str, object]], ...] = ()
    #: words per second of each sentence (index-aligned), for the distraction rating
    speech_rate: tuple[float, ...] = ()
    #: element categories that are the channel's own topic (a fireworks channel: "pyro"). Such
    #: an effect decorates every sentence of the video; it is used only where the sentence is
    #: about exactly that picture (relevance at least ``_TOPIC_RELEVANCE``).
    topic: frozenset[str] = frozenset()


#: An effect must serve the sentence's main meaning: its intent within this of the strongest.
_MAIN_MARGIN: Final = 0.1


def _serves_main(element: FxElement, moment: FxMoment) -> bool:
    """When "die in den Himmel fliegen" is mainly about fireworks (and the topic rule takes the
    firework away), lightning must not step in on its weak second meaning."""
    top = max(moment.intents.values(), default=0.0)
    return any(
        w > 0 and moment.intents.get(i, 0.0) >= top - _MAIN_MARGIN
        for i, w in element.intents.items()
    )


#: Relevance an effect of the channel's own topic needs.
_TOPIC_RELEVANCE: Final = 0.8


def _overlaps(a0: float, a1: float, spans: Sequence[tuple[float, float]]) -> bool:
    return any(a0 < b1 and b0 < a1 for b0, b1 in spans)


def _target(at: float, ctx: FxContext) -> Mapping[str, object] | None:
    return next((spec for t0, t1, spec in ctx.targets if t0 <= at <= t1), None)


def decide(
    found: Sequence[FxMoment],
    catalog: Sequence[FxElement],
    element_similarity: Mapping[tuple[int, str], float],
    style: FxStyle,
    ctx: FxContext,
    *,
    available_parts: frozenset[str],
    total_seconds: float,
) -> tuple[tuple[FxDecision, ...], tuple[FxRejected, ...]]:
    """The overlays to use, and every serious candidate that was not used with the reason."""
    if style.per_minute <= 0 or not catalog:
        return (), ()
    safety = [
        (m.sentence.start - 8.0, m.sentence.end + 8.0)
        for m in found
        if m.intents.get("safety_legal", 0.0) >= 0.4  # a veto: strong cues alone suffice
    ]
    blocked = (*ctx.blocked, *safety)
    proposals: list[FxDecision] = []
    rejected: list[FxRejected] = []
    for idx, m in enumerate(found):
        s = m.sentence
        at = s.key_at if s.key_at is not None else s.start + 0.4 * (s.end - s.start)
        rate = ctx.speech_rate[idx] if idx < len(ctx.speech_rate) else 2.5
        if len(s.text.split()) < _MIN_WORDS:
            continue  # a fragment ("dabei.") is not a statement an effect could underline
        for el in catalog:
            sim = element_similarity.get((idx, el.element_id), 0.0)
            rel = relevance(el, m, sim)
            if rel < _MIN_RELEVANCE:
                continue  # good timing and a free frame never make up for a weak fit
            if el.quality < style.min_quality:
                rejected.append(
                    FxRejected(el.element_id, at, 0.0, f"quality {el.quality:.2f} under the bar")
                )
                continue
            if not _serves_main(el, m):
                rejected.append(
                    FxRejected(el.element_id, at, 0.0, "a side meaning of the sentence")
                )
                continue
            if el.category in ctx.topic and rel < _TOPIC_RELEVANCE:
                rejected.append(
                    FxRejected(el.element_id, at, 0.0, f"channel topic: relevance {rel:.2f}")
                )
                continue
            dur = max(el.duration[0], min(el.duration[1], s.end - at + 0.8))
            target = _target(at, ctx) if el.needs_target else None
            feasible = (not el.part or el.part in available_parts) and (
                not el.needs_target or target is not None
            )
            scores = FxScores(
                relevance=rel,
                visual_fit=0.2 if _overlaps(at - 0.3, at + dur, ctx.busy) else 1.0,
                dramaturgy=m.salience,
                timing=1.0 if s.end - s.start >= 1.2 else 0.6,
                style=1.0 if el.style in style.allowed and el.weight <= style.max_weight else 0.0,
                repetition=1.0,  # set in the greedy pass, where the history is known
                distraction=max(0.0, 1.0 - max(0.0, rate - 2.8) * 0.25 * el.weight / 2),
                feasibility=1.0 if feasible else 0.0,
            )
            total = scores.total(style.weights)
            if not feasible or scores.style == 0.0:
                why = "no renderer or target" if not feasible else f"style {style.name} excludes it"
                rejected.append(FxRejected(el.element_id, at, round(total, 4), why))
                continue
            if _overlaps(at - 0.3, at + dur, blocked):
                rejected.append(FxRejected(el.element_id, at, round(total, 4), "blocked passage"))
                continue
            spec = dict(el.spec)
            if target is not None:
                spec.update(target)
            top = sorted(m.intents.items(), key=lambda kv: -kv[1])[:2]
            reason = (
                f"{el.name}: '{s.text[:70]}' -> "
                + ", ".join(f"{k} {v:.2f}" for k, v in top)
                + (f"; {'; '.join(m.evidence[:3])}" if m.evidence else "")
            )
            proposals.append(
                FxDecision(
                    el, round(at, 3), round(dur, 3), spec, scores, round(total, 4), m, reason
                )
            )
    budget = max(1, round(style.per_minute * total_seconds / 60.0))
    kept: list[FxDecision] = []
    used: dict[str, int] = {}
    per_category: dict[str, int] = {}
    for p in sorted(proposals, key=lambda p: (-p.total, p.at, p.element.element_id)):
        repeat = used.get(p.element.element_id, 0)
        rep_score = 1.0 if repeat == 0 else 0.4
        total = round(
            p.total + (rep_score - 1.0) * style.weights["repetition"] / sum(style.weights.values()),
            4,
        )
        why = ""
        if total < style.threshold:
            why = f"score {total:.2f} under {style.threshold:.2f}"
        elif len(kept) >= budget:
            why = f"budget {budget} reached"
        elif repeat >= style.max_per_element:
            why = f"{p.element.element_id} used {repeat}x already"
        elif per_category.get(p.element.category, 0) >= style.max_per_category:
            why = f"category {p.element.category} used {style.max_per_category}x already"
        elif any(abs(k.at - p.at) < style.min_gap for k in kept):
            why = f"within {style.min_gap:g} s of another overlay"
        if why:
            if total >= style.threshold * 0.8:
                rejected.append(FxRejected(p.element.element_id, p.at, total, why))
            continue
        kept.append(
            FxDecision(
                p.element, p.at, p.duration, p.spec,
                FxScores(**{**{k: getattr(p.scores, k) for k in _W}, "repetition": rep_score}),
                total, p.moment, p.reason,
            )
        )  # fmt: skip
        used[p.element.element_id] = repeat + 1
        per_category[p.element.category] = per_category.get(p.element.category, 0) + 1
    return tuple(sorted(kept, key=lambda d: d.at)), tuple(rejected)
