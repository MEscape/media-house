"""Script craft: how a script SOUNDS and HOLDS ATTENTION, checked by explicit rules.

The compliance lint (``compliance.py``) answers "may this be said?". This module answers "is it
worth listening to?": hook, spoken language, rhythm, template repetition, curiosity, momentum,
concreteness, filler and delivery directions, plus the length against the target.

It is a rule-based proxy, not viewer data: every score is the result of a counted, quoted rule
(``Criterion.evidence``), every weak spot names the sentence and a concrete fix, and nothing here
claims to predict retention. The rules come from comparing the creator's own finished scripts
with the generated drafts (``docs/script-craft/research.md``). German only. Pure: no I/O.
"""

import re
import statistics
from collections import Counter
from dataclasses import dataclass
from typing import Final

from media_house.modules.production_project.domain.profiles import MEME_TAGS, VOICES, StoryProfile
from media_house.modules.production_project.domain.script import (
    Direction,
    Exclusion,
    Scene,
    Script,
    ScriptSentence,
)
from media_house.modules.production_project.domain.script_tools import (
    DEFAULT_WPM,
    SceneLength,
    estimate_lengths,
    total_seconds,
    words,
)

CRAFT_VERSION: Final = "craft-1"

#: Overall bands (weighted mean of the criteria, 0-100).
SHIP_FROM: Final = 75
REVISE_FROM: Final = 55
#: A script below this in a gate criterion is never "ship".
GATE_BELOW: Final = 40
#: Longest wanted stretch without something new (seconds).
STRETCH_SECONDS: Final = 45.0
SHORT_STRETCH_SECONDS: Final = 20.0
GATE_KEYS: Final = ("hook", "spoken", "variety", "length")

_PLACEHOLDER = re.compile(r"\{\{fact:[^}]*\}\}|\{[A-Z][A-Z0-9_]*\}")
_VERIFY = re.compile(r"\[VERIFY[^\]]*\]", re.IGNORECASE)
#: A digit or a spoken number word: "vierzig Meter" and "hunderte Soldaten" are as concrete as
#: "40 m" (found on real speech; a model writes numbers as words by instruction).
_NUMBER = re.compile(
    r"\d|\b(zwei|drei|vier|fünf|sechs|sieben|acht|neun|zehn|elf|zwölf|zwanzig|dreißig|vierzig|"
    r"fünfzig|sechzig|siebzig|achtzig|neunzig|hundert\w*|tausend\w*|million\w*|milliard\w*)\b",
    re.IGNORECASE,
)
_MASK_NUMBER = re.compile(r"\d[\d.,]*")
_SHOUT = re.compile(r"\b[A-ZÄÖÜ]{3,}\b")


def _rx(*parts: str) -> re.Pattern[str]:
    return re.compile("|".join(parts), re.IGNORECASE)


_WARM_UP = _rx(
    r"\bheute geht es\b",
    r"\bherzlich willkommen\b",
    r"\bwillkommen\b",
    r"\bin diesem video\b",
    r"^hallo\b",
    r"\bheute (zeige|schauen|gehen|sehen|besprechen|vergleichen)\b",
    r"\bich zeige dir\b",
)
_META = _rx(r"\bbriefing\b", r"\bplatzhalter\b", r"\bslot\b", r"\bkontext\b")
_WRITTEN = _rx(
    r"\blaut briefing\b",
    r"\bbriefing\b",
    r"\bzur einordnung\b",
    r"\bangegebene[nrms]?\b",
    r"\bhinsichtlich\b",
    r"\bbezüglich\b",
    r"\bdiesbezüglich\b",
    r"\bdarüber hinaus\b",
    r"\bdes weiteren\b",
    r"\bdemnach\b",
    r"\bjeweilig\w*\b",
    r"\bgegebenenfalls\b",
    r"\bsomit\b",
    r"\bhierbei\b",
    r"\bist zu beachten\b",
    r"\bes handelt sich (hierbei )?um\b",
    r"\bim folgenden\b",
    r"\bvorliegen\w*\b",
    r"\bliegen \w+ vor\b",
)
_NOMINAL = re.compile(r"\b\w{5,}(ung|keit|heit|ität|tion)(en|s)?\b", re.IGNORECASE)
_STALE_TRANSITION = _rx(
    r"\bkommen wir (nun |jetzt )?(zu|zum|zur)\b",
    r"\bschauen wir (uns )?(auf|mal|nun|jetzt|als nächstes)\b",
    r"\bals n[äa]chstes\b",
    r"\bweiter geht(\W|s| es)",
    r"\bnun zu\b",
    r"\bgehen wir (zu|auf|weiter)\b",
    r"\bim n[äa]chsten abschnitt\b",
    r"\bwerfen wir einen blick\b",
    r"\bder n[äa]chste artikel\b",
)
_AI_FILLER = _rx(
    r"\bin der heutigen\b",
    r"\bes ist wichtig\b",
    r"\bzusammenfassend\b",
    r"\btauchen wir\b",
    r"\blass uns\b",
    r"\bfaszinierend\w*\b",
    r"\bunglaublich\w*\b",
    r"\bgame[- ]?changer\b",
    r"\brevolution[äa]r\w*\b",
    r"\bwie wir alle wissen\b",
    r"\bohne zu übertreiben\b",
    r"\bnicht zuletzt\b",
    r"\beines ist klar\b",
    r"\bam ende des tages\b",
    r"\bin der welt von\b",
    r"\bspannende\w*\b",
    r"\bich gehe .{0,40} mit dir durch\b",
    r"\bwir schauen uns\b",
    r"\bwie wir sehen werden\b",
)
_ABSTRACT = _rx(
    r"\bentscheidend\w*\b",
    r"\binteressant\w*\b",
    r"\bgrundsätzlich\b",
    r"\bgenerell\b",
    r"\baspekt\w*\b",
    r"\bthematik\b",
    r"\bbesonders wichtig\b",
)
_DISCLAIMER = _rx(
    r"\b(bleibt|bleiben)( bis dahin| vorläufig| noch)? offen\b",
    r"\bnoch (offen|nicht vor)\b",
    r"\bliegen? (im briefing )?noch nicht vor\b",
    r"\bnicht (bestätigt|belegt|geprüft)\b",
    r"\bvorläufig\b",
)
_ANALOGY = _rx(
    r"\bso (breit|hoch|lang|groß|schwer|viel|schnell|klein|laut) wie\b",
    r"\bwie (ein|eine|einen|einem|eine[rn]) \w+",
    r"\bals würde\b",
    r"\bals wäre\b",
    r"\b(doppelt|dreimal|viermal|fünfmal|halb|fast) so\b",
    r"\bdas ist, als\b",
    r"\bvergleichbar mit\b",
    r"\bso hoch wie\b",
)
_CONTRAST = _rx(
    r"\baber\b",
    r"\bdoch\b",
    r"\bdabei\b",
    r"\btrotzdem\b",
    r"\bsondern\b",
    r"\bdennoch\b",
    r"\bmoment\b",
    r"\bausgerechnet\b",
    r"\ballerdings\b",
    r"\bstatt\b",
    r"\btatsächlich\b",
    r"\bsieht aus wie\b",
    r"\baussieht wie\b",
)
_LOOP_OPEN = _rx(
    r"\bgleich\b",
    r"\bam ende\b",
    r"\bspäter\b",
    r"\bnachher\b",
    r"\bkommt noch\b",
    r"\bbei (einer|einem|einen) davon\b",
    r"\bwirst du sehen\b",
    r"\bsiehst du\b",
    r"\bverrate ich\b",
    r"\bauflösung\b",
    r"\bzweimal hingeschaut\b",
    r"\bund dann\b",
    r"\bwarte\b",
    r"\bwelche\?",
)
_LOOP_CLOSE = _rx(
    r"\bdie vom anfang\b",
    r"\bvom anfang\b",
    r"\bwie versprochen\b",
    r"\bwie angekündigt\b",
    r"\bzurück zu\b",
    r"\berinnerst du dich\b",
    r"\bauflösung\b",
    r"\bjetzt weißt du\b",
)
#: The viewer is told what they win or lose ("damit du", "bevor du", "sonst", "spart").
_STAKES = _rx(
    r"\bdamit (du|ihr)\b",
    r"\bbevor (du|ihr)\b",
    r"\bsonst\b",
    r"\bverpasst\b",
    r"\bspar\w*\b",
    r"\bfehlkauf\b",
    r"\bwenn (du|ihr)\b",
    r"\bdu (weißt|siehst|erfährst|bekommst)\b",
    r"\blohnt\b",
)
_COUNTER = _rx(
    r"\bzähler\b",
    r"\bplatz \w+\b",
    r"\bnummer \w+\b",
    r"\b\w+ von (zwei|drei|vier|fünf|sechs|sieben|acht|neun|zehn|\d+)\b",
    r"\bstufe\b",
    r"\bzwischenstand\b",
)

#: Delivery directions (how it is said / looks on camera), by what they ask for.
_DELIVERY_KINDS: Final[tuple[tuple[str, re.Pattern[str]], ...]] = (
    ("pause", _rx(r"\bpause\b", r"\bstille\b", r"\bluft holen\b", r"\binnehalten\b")),
    (
        "tempo",
        _rx(
            r"\bschneller\b",
            r"\blangsamer\b",
            r"\btempo\b",
            r"\bzügig\b",
            r"\bruhig\w*\b",
            r"\bschnelldurchlauf\b",
        ),
    ),
    (
        "ton",
        _rx(
            r"\bton\b",
            r"\btrocken\b",
            r"\bernst\w*\b",
            r"\bsachlich\w*\b",
            r"\bironisch\w*\b",
            r"\baugenzwinkernd\b",
            r"\bbeiläufig\b",
            r"\bleise\b",
            r"\bflüster\w*\b",
            r"\bbegeistert\b",
            r"\bnüchtern\b",
            r"\bkein gag\b",
        ),
    ),
    (
        "mimik",
        _rx(
            r"\bblick\b",
            r"\baugenbraue\w*\b",
            r"\bgrinst\b",
            r"\blächel\w*\b",
            r"\bkopfschütteln\w*\b",
            r"\bnicken\w*\b",
            r"\bschulterzucken\b",
            r"\bmimik\b",
            r"\bskeptisch\w*\b",
            r"\büberrascht\b",
            r"\bin die kamera\b",
        ),
    ),
    (
        "geste",
        _rx(
            r"\bgeste\b",
            r"\bzeigegeste\b",
            r"\bzeigt\b",
            r"\bdeutet\b",
            r"\bhält\b",
            r"\bhand\b",
            r"\bbeugt\b",
            r"\blehnt\b",
        ),
    ),
    ("betonung", _rx(r"\bbetont\w*\b", r"\bbetonung\b", r"\bnachdruck\b")),
)


def delivery_kind(direction: str) -> str:
    """What a bracketed direction asks of the speaker: pause, tempo, ton, mimik, geste,
    betonung, or "" when it is a picture/editing hint or something else."""
    if direction.lstrip().casefold().startswith("meme"):
        return ""
    for kind, pattern in _DELIVERY_KINDS:
        if pattern.search(direction):
            return kind
    return ""


@dataclass(frozen=True, slots=True)
class Passage:
    """One weak spot: where, what is wrong, and a concrete way to fix it."""

    scene_id: str
    text: str
    problem: str
    fix: str


@dataclass(frozen=True, slots=True)
class Criterion:
    key: str
    label: str
    weight: int
    score: int
    #: The counted facts the score rests on (always shown with the score).
    evidence: str
    passages: tuple[Passage, ...] = ()


@dataclass(frozen=True, slots=True)
class CraftMeasures:
    scenes: int
    sentences: int
    words: int
    minutes: float
    questions: int
    directions: int
    delivery_directions: int
    median_sentence_words: float


@dataclass(frozen=True, slots=True)
class CraftReport:
    version: str
    score: int
    #: ``ship`` (usable as is), ``revise`` (fix the listed passages) or ``rewrite``.
    verdict: str
    criteria: tuple[Criterion, ...]
    measures: CraftMeasures
    #: What this score is and is not.
    basis: str = (
        "Regelprüfung des Textes (gezählt, zitiert). Keine Zuschauerdaten, keine Retention-"
        "Vorhersage; Geschmack und Faktentreue prüft ein Mensch."
    )

    def criterion(self, key: str) -> Criterion | None:
        return next((c for c in self.criteria if c.key == key), None)

    def weakest(self, below: int = 70) -> tuple[Criterion, ...]:
        return tuple(sorted((c for c in self.criteria if c.score < below), key=lambda c: c.score))


@dataclass(frozen=True, slots=True)
class _S:
    scene: Scene
    sentence: ScriptSentence
    clean: str
    n_words: int


def evaluate_script(
    script: Script,
    *,
    wpm: float = DEFAULT_WPM,
    target_minutes: tuple[float, float] = (0.0, 0.0),
    profile: StoryProfile | None = None,
) -> CraftReport:
    """Score a script on the craft criteria. Works on the script as written: placeholders count
    as one word, approval-gated lines are ignored."""
    items = _items(script)
    lengths = estimate_lengths(script, wpm=wpm)
    minutes = total_seconds(lengths) / 60.0
    directions = [(s, d) for s in script.scenes for d in s.directions]
    delivery = [(s, d) for s, d in directions if delivery_kind(d.text)]
    questions = sum(1 for i in items if "?" in i.sentence.text)
    counts = [i.n_words for i in items]
    measures = CraftMeasures(
        scenes=len(script.scenes),
        sentences=len(items),
        words=sum(counts),
        minutes=round(minutes, 2),
        questions=questions,
        directions=len(directions),
        delivery_directions=len(delivery),
        median_sentence_words=float(statistics.median(counts)) if counts else 0.0,
    )
    if not items:
        empty = Criterion("hook", "Einstieg", 3, 0, "Kein Sprechtext.")
        return CraftReport(CRAFT_VERSION, 0, "rewrite", (empty,), measures)
    criteria = [
        _hook(script, items),
        _spoken(items),
        _variety(script, items),
        _rhythm(items),
        _curiosity(script, items, minutes),
        _momentum(
            script,
            items,
            wpm,
            SHORT_STRETCH_SECONDS if profile and profile.short else STRETCH_SECONDS,
        ),
        _concreteness(script, items, VOICES[profile.voice].comparison_share if profile else 0.35),
        _filler(items),
        _delivery(script, items, delivery),
    ]
    if profile is not None and profile.memes:
        criteria.append(_memes(script, items, minutes, wpm))
    if target_minutes[1] > 0:
        criteria.append(_length(minutes, target_minutes, lengths, script, wpm))
    total_weight = sum(c.weight for c in criteria)
    score = round(sum(c.score * c.weight for c in criteria) / total_weight)
    verdict = "ship" if score >= SHIP_FROM else "revise" if score >= REVISE_FROM else "rewrite"
    gated = any(c.score < GATE_BELOW for c in criteria if c.key in GATE_KEYS)
    if gated and verdict == "ship":
        verdict = "revise"
    return CraftReport(CRAFT_VERSION, score, verdict, tuple(criteria), measures)


def feedback_for_model(report: CraftReport, *, per_criterion: int = 3) -> str:
    """The findings as instructions a writer can act on: weakest criteria first, each with the
    quoted sentences and the fix. Empty when nothing is below ``ship``."""
    lines: list[str] = []
    for c in report.weakest():
        lines.append(f"- {c.label} ({c.score}/100): {c.evidence}")
        for p in c.passages[:per_criterion]:
            lines.append(f"  · {p.scene_id} „{p.text}“: {p.problem} → {p.fix}")
    return "\n".join(lines)


# --- helpers ---------------------------------------------------------------------------------


def _clean(text: str) -> str:
    return " ".join(_PLACEHOLDER.sub("7", _VERIFY.sub("", text)).split())


def _items(script: Script) -> list[_S]:
    found: list[_S] = []
    for scene in script.scenes:
        for sentence in scene.sentences:
            if sentence.exclusion is Exclusion.APPROVAL_REQUIRED:
                continue
            if not _PLACEHOLDER.sub("", sentence.text).strip(" .!?,;:"):
                continue  # only a slot: the creator fills it in
            clean = _clean(sentence.text)
            found.append(_S(scene, sentence, clean, words(clean)))
    return found


def _quote(text: str, limit: int = 110) -> str:
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _clamp(value: float) -> int:
    return max(0, min(100, round(value)))


def _passage(item: _S, problem: str, fix: str) -> Passage:
    return Passage(item.scene.scene_id, _quote(item.clean), problem, fix)


# --- the criteria -----------------------------------------------------------------------------


def _hook(script: Script, items: list[_S]) -> Criterion:
    first_scene = script.scenes[0].scene_id
    window: list[_S] = []
    total = 0
    for item in items:
        window.append(item)
        total += item.n_words
        if total >= 40:
            break
    text = " ".join(i.clean for i in window)
    points = 0
    notes: list[str] = []
    passages: list[Passage] = []
    first = window[0]
    if _NUMBER.search(text):
        points += 20
        notes.append("konkretes Detail")
    else:
        notes.append("kein konkretes Detail (Zahl, Maß, Name)")
    if "?" in text or _CONTRAST.search(text):
        points += 25
        notes.append("Spannung (Frage/Gegensatz)")
    else:
        notes.append("keine Spannung (weder Frage noch Gegensatz)")
        passages.append(
            _passage(
                first,
                "Der Einstieg stellt nur fest und baut keine Spannung auf.",
                "Beginne mit dem überraschendsten konkreten Detail und stelle es gegen "
                "die Erwartung (Widerspruch, Frage, Größenvergleich).",
            )
        )
    if first.n_words <= 14:
        points += 15
        notes.append(f"erster Satz {first.n_words} Wörter")
    elif first.n_words <= 20:
        points += 8
        notes.append(f"erster Satz {first.n_words} Wörter (lang)")
    else:
        notes.append(f"erster Satz {first.n_words} Wörter (zu lang)")
        passages.append(
            _passage(
                first,
                "Der erste Satz ist zu lang für einen Einstieg.",
                "Zerlege ihn: ein kurzer Satz mit dem Detail, dann der Kontext.",
            )
        )
    warm = next((i for i in window if _WARM_UP.search(i.clean)), None)
    if warm is None:
        points += 20
    else:
        notes.append("Begrüßung/Vorrede statt Einstieg")
        passages.append(
            _passage(
                warm,
                "Vorrede im Einstieg: der Zuschauer erfährt nichts Neues.",
                "Streiche sie oder schiebe sie hinter den Einstieg (nach dem ersten Bogen).",
            )
        )
    meta = next((i for i in window if _META.search(i.clean)), None)
    if meta is None:
        points += 10
    else:
        notes.append("Quellen-/Briefing-Sprache im Einstieg")
        passages.append(
            _passage(
                meta,
                "Interne Wörter (Briefing, Platzhalter) im gesprochenen Text.",
                "Sag, was du selbst gesehen oder geprüft hast, nicht woher der Auftrag kam.",
            )
        )
    if "?" in text or _LOOP_OPEN.search(text):
        points += 10
        notes.append("offene Frage/Versprechen")
    else:
        notes.append("kein offenes Versprechen")
    return Criterion(
        "hook",
        "Einstieg",
        3,
        _clamp(points),
        f"Szene {first_scene}, erste {total} Wörter: " + "; ".join(notes) + ".",
        tuple(passages),
    )


def _spoken(items: list[_S]) -> Criterion:
    total_words = sum(i.n_words for i in items)
    hits: list[tuple[_S, str]] = []
    for item in items:
        marker = _WRITTEN.search(item.clean)
        if marker:
            hits.append((item, f"Schriftsprache „{marker.group(0)}“"))
        elif len(_NOMINAL.findall(item.clean)) >= 3:
            hits.append((item, "Nominalstil (drei -ung/-keit/-heit-Wörter)"))
    weight = sum(2 if "briefing" in why.casefold() else 1 for _, why in hits)
    per_100 = weight * 100 / max(1, total_words)
    score = _clamp(100 - 16 * per_100)
    passages = tuple(
        _passage(
            item,
            why,
            "Sag es, wie du es einem Freund erzählst: Subjekt, Verb, Ding; kein Amtsdeutsch, "
            "keine Quellenangabe im Satz (die steht in der Grafik).",
        )
        for item, why in hits[:6]
    )
    return Criterion(
        "spoken",
        "Gesprochene Sprache",
        3,
        score,
        f"{len(hits)} Sätze mit Schrift-/Amtsdeutsch bei {total_words} Wörtern "
        f"({per_100:.1f} je 100 Wörter).",
        passages,
    )


def _skeleton(text: str) -> str:
    tokens = _MASK_NUMBER.sub("#", text).replace("#", " # ").split()
    out: list[str] = []
    for k, token in enumerate(tokens):
        bare = token.strip(".,!?;:„“\"'()")
        if k > 0 and bare[:1].isupper():
            out.append("N")
        else:
            out.append(bare.casefold())
    return " ".join(out)


def _variety(script: Script, items: list[_S]) -> Criterion:
    skeletons = [_skeleton(i.clean) for i in items]
    scenes_of: dict[str, set[str]] = {}
    for item, skeleton in zip(items, skeletons, strict=True):
        scenes_of.setdefault(skeleton, set()).add(item.scene.scene_id)
    repeated = [
        (item, s) for item, s in zip(items, skeletons, strict=True) if len(scenes_of[s]) >= 3
    ]
    share = len(repeated) / len(items)
    openers = Counter(
        " ".join(_skeleton(first.clean).split()[:2])
        for scene in script.scenes
        if (first := next((i for i in items if i.scene is scene), None)) is not None
    )
    top_opener, top_count = openers.most_common(1)[0] if openers else ("", 0)
    score = _clamp(100 - min(60.0, 150 * share) - min(40.0, 12 * max(0, top_count - 2)))
    passages: list[Passage] = []
    seen: set[str] = set()
    for item, skeleton in repeated:
        if skeleton in seen:
            continue
        seen.add(skeleton)
        passages.append(
            _passage(
                item,
                f"Dasselbe Satzgerüst steht in {len(scenes_of[skeleton])} Szenen.",
                "Gib jedem Abschnitt eine eigene Form: andere Reihenfolge, anderer Einstieg, "
                "die Besonderheit dieses Dings an den Anfang statt das Schema.",
            )
        )
    note = (
        f" Szenenanfang „{top_opener}…“ in {top_count} Szenen." if top_count >= 3 else ""
    ).strip()
    return Criterion(
        "variety",
        "Abwechslung (keine Schablone)",
        3,
        score,
        f"{len(repeated)} von {len(items)} Sätzen ({share:.0%}) folgen einem Gerüst, das in "
        f"mindestens 3 Szenen vorkommt. {note}".strip(),
        tuple(passages[:6]),
    )


def _rhythm(items: list[_S]) -> Criterion:
    counts = [i.n_words for i in items]
    n = len(counts)
    short = sum(1 for c in counts if c <= 6) / n
    long_ = sum(1 for c in counts if c >= 22) / n
    deviation = statistics.pstdev(counts) if n > 1 else 0.0
    score = 100.0
    notes = [
        f"kurz (≤6 Wörter) {short:.0%}",
        f"lang (≥22) {long_:.0%}",
        f"Streuung {deviation:.1f}",
    ]
    if short < 0.08:
        score -= 25
    elif short < 0.15:
        score -= 10
    if long_ > 0.25:
        score -= 35
    elif long_ > 0.15:
        score -= 20
    if deviation < 4:
        score -= 25
    passages: list[Passage] = []
    run: list[_S] = []
    runs = 0
    for item in items:
        if (
            run
            and item.n_words >= 6
            and abs(item.n_words - run[-1].n_words) <= 2
            and item.scene is run[-1].scene
        ):
            run.append(item)
        else:
            if len(run) >= 4:
                runs += 1
                passages.append(
                    _passage(
                        run[0],
                        f"{len(run)} Sätze gleich lang hintereinander: klingt wie eine Liste.",
                        "Setze nach zwei langen Sätzen einen ganz kurzen (2-5 Wörter) als Punkt.",
                    )
                )
            run = [item]
    if len(run) >= 4:
        runs += 1
        passages.append(
            _passage(
                run[0],
                f"{len(run)} Sätze hintereinander gleich lang.",
                "Setze nach zwei langen Sätzen einen ganz kurzen (2-5 Wörter) als Punkt.",
            )
        )
    score -= min(30, 10 * runs)
    too_long = [i for i in items if i.n_words > 30]
    score -= min(24, 8 * len(too_long))
    for item in too_long[:3]:
        passages.append(
            _passage(
                item,
                f"{item.n_words} Wörter in einem Satz: nicht in einem Atemzug sprechbar.",
                "Teile ihn an der Stelle, an der eine Pause natürlich wäre.",
            )
        )
    notes.append(f"{runs} gleichförmige Läufe")
    return Criterion(
        "rhythm", "Satzrhythmus", 2, _clamp(score), "; ".join(notes) + ".", tuple(passages)
    )


def _curiosity(script: Script, items: list[_S], minutes: float) -> Criterion:
    quarter = max(3, len(items) // 4)
    early = " ".join(i.clean for i in items[:quarter])
    late = " ".join(i.clean for i in items[-max(3, len(items) // 3) :])
    questions = sum(1 for i in items if "?" in i.sentence.text)
    opened = bool(_LOOP_OPEN.search(early) or "?" in early)
    closed = bool(_LOOP_CLOSE.search(late)) or any(s.function == "callback" for s in script.scenes)
    ladder = bool(_COUNTER.search(" ".join(i.clean for i in items)))
    stakes = bool(_STAKES.search(early))
    score = (30 if opened else 0) + (20 if closed else 0) + (10 if ladder else 0)
    score += 15 if stakes else 0
    share = questions / len(items)
    # Real videos (captions): SELTIX 10 %, PyroPhoenix 8.5 %, MESC 3.4 % of sentences are questions.
    score += (
        25
        if share >= 0.08
        else 18
        if share >= 0.05
        else 10
        if share >= 0.02
        else 5
        if questions
        else 0
    )
    notes = [
        "Schleife früh geöffnet" if opened else "keine Schleife in den ersten 25 %",
        "am Ende aufgelöst" if closed else "am Ende nichts aufgelöst",
        "Zähler/Leiter" if ladder else "kein Zähler/keine Leiter",
        "Einsatz früh genannt" if stakes else "früh kein Einsatz (was gewinne/verpasse ich?)",
        f"{questions} Fragen ({share:.1%} der Sätze) in {minutes:.1f} min",
    ]
    passages: list[Passage] = []
    if not opened:
        passages.append(
            _passage(
                items[min(len(items) - 1, 2)],
                "Nichts im ersten Viertel gibt einen Grund, bis zum Ende zu bleiben.",
                "Öffne früh eine Frage, die erst später beantwortet wird (kündige an, dass etwas "
                "dich stutzig gemacht hat, ohne es zu nennen) und löse sie auf.",
            )
        )
    if opened and not closed:
        passages.append(
            _passage(
                items[-1],
                "Eine Frage wird geöffnet, aber am Ende nicht beantwortet.",
                "Greife sie im Schluss ausdrücklich wieder auf.",
            )
        )
    return Criterion(
        "curiosity",
        "Neugier und Auflösung",
        2,
        _clamp(score),
        "; ".join(notes) + ".",
        tuple(passages),
    )


def _momentum(script: Script, items: list[_S], wpm: float, stretch: float) -> Criterion:
    stale: list[Passage] = []
    for scene in script.scenes:
        first = next((i for i in items if i.scene is scene), None)
        if first is not None and _STALE_TRANSITION.search(first.clean):
            stale.append(
                _passage(
                    first,
                    "Ankündigung statt Inhalt: der Übergang sagt nur, dass es weitergeht.",
                    "Beginne mit dem Neuen selbst (Zahl, Widerspruch, Frage) und verbinde es "
                    "mit dem Satz davor, statt den Wechsel anzukündigen.",
                )
            )
    dead: list[Passage] = []
    for scene in script.scenes:
        own = [i for i in items if i.scene is scene]
        if len(own) < 4:
            continue
        eventful = any(
            _NUMBER.search(i.clean)
            or "?" in i.clean
            or _CONTRAST.search(i.clean)
            or _ANALOGY.search(i.clean)
            for i in own
        )
        if not eventful and not scene.directions:
            dead.append(
                _passage(
                    own[0],
                    f"Szene mit {len(own)} Sätzen ohne Zahl, Frage, Gegensatz oder Vergleich.",
                    "Streiche, was nichts Neues sagt, oder gib der Szene einen Anker "
                    "(ein überraschendes Detail, eine Frage an den Zuschauer).",
                )
            )
    longest, gap_at = _longest_stretch(items, wpm)
    slow: list[Passage] = []
    if longest > stretch:
        slow.append(
            _passage(
                gap_at,
                f"{longest:.0f} s ohne etwas Neues (Frage, Wendung, Zahl, Bild, Hinweis).",
                "Alle 30 bis 45 Sekunden muss etwas Neues geschehen: eine Wendung, eine neue "
                "Frage, ein Zwischenstand oder eine Überraschung.",
            )
        )
    score = 100 - min(54, 18 * len(stale)) - min(36, 12 * len(dead))
    score -= min(30, 10 * max(0, round((longest - stretch) / 15)))
    return Criterion(
        "momentum",
        "Übergänge und Tempo",
        2,
        _clamp(score),
        f"{len(stale)} Ankündigungs-Übergänge, {len(dead)} Szenen ohne Ereignis, längste Strecke "
        f"ohne etwas Neues {longest:.0f} s (Richtwert {stretch:.0f} s).",
        tuple([*stale, *dead, *slow][:6]),
    )


def _longest_stretch(items: list[_S], wpm: float) -> tuple[float, _S]:
    """Seconds between two "attention events" (question, turn, number, comparison, promise or a
    very short punch line); practitioner heuristic, not a measured retention figure."""
    longest, start, run = 0.0, items[0], 0.0
    for item in items:
        run += item.n_words / wpm * 60.0 + 0.25
        event = bool(
            "?" in item.sentence.text
            or _CONTRAST.search(item.clean)
            or _NUMBER.search(item.clean)
            or _ANALOGY.search(item.clean)
            or _LOOP_OPEN.search(item.clean)
            or item.n_words <= 3
        )
        if event:
            if run > longest:
                longest, start = run, items[max(0, items.index(item) - 1)]
            run = 0.0
    return longest, start


def _concreteness(script: Script, items: list[_S], comparison_share: float) -> Criterion:
    total_words = sum(i.n_words for i in items)
    concrete = sum(1 for i in items if _NUMBER.search(i.clean) or _ANALOGY.search(i.clean))
    analogies = sum(len(_ANALOGY.findall(i.clean)) for i in items)
    abstract = [i for i in items if _ABSTRACT.search(i.clean)]
    share = concrete / len(items)
    per_100 = analogies * 100 / max(1, total_words)
    abstract_100 = len(abstract) * 100 / max(1, total_words)
    # Comparisons are the creator's own habit (v4: 0.7 per 100 words); SELTIX and PyroPhoenix use
    # almost none (0.0-0.1), so they carry only a small part of this score.
    score = 50 * min(1.0, share / 0.4) + 20 * min(1.0, per_100 / 0.8) + 30 - 12 * abstract_100
    passages = [
        _passage(
            item,
            "Abstraktes Wort statt einer Sache, die man sich vorstellen kann.",
            "Ersetze es durch das konkrete Ding oder die Zahl; ein Vergleich nur, wenn er im "
            "VERGLEICHSANGEBOT steht.",
        )
        for item in abstract[:4]
    ]
    # Comparisons are controlled: at most one per scene, and not in every scene.
    per_scene = {
        scene.scene_id: [i for i in items if i.scene is scene and _ANALOGY.search(i.clean)]
        for scene in script.scenes
    }
    crowded = [(sid, hits) for sid, hits in per_scene.items() if len(hits) > 1]
    scenes_with = sum(1 for hits in per_scene.values() if hits)
    over = scenes_with / max(1, len(script.scenes)) > comparison_share + 0.15
    score -= min(20, 6 * len(crowded)) + (8 if over else 0)
    for _sid, hits in crowded[:3]:
        passages.append(
            _passage(
                hits[1],
                "Zweiter Vergleich in derselben Szene: Vergleiche sind eine Würze, keine Soße.",
                "Behalte den treffendsten, streiche den anderen.",
            )
        )
    if over:
        passages.append(
            _passage(
                items[0],
                f"{scenes_with} von {len(script.scenes)} Szenen tragen einen Vergleich "
                f"(Ziel höchstens {round(comparison_share * 100)} %).",
                "Nur dort vergleichen, wo die Zahl sonst nichts sagt.",
            )
        )
    return Criterion(
        "concreteness",
        "Anschaulichkeit",
        2,
        _clamp(score),
        f"{share:.0%} der Sätze mit Zahl oder Vergleich; {per_100:.1f} Vergleiche je 100 Wörter; "
        f"{len(abstract)} abstrakte Füllwörter; Vergleiche in {scenes_with} von "
        f"{len(script.scenes)} Szenen.",
        tuple(passages),
    )


def _filler(items: list[_S]) -> Criterion:
    passages: list[Passage] = []
    penalty = 0
    generic = 0
    for item in items:
        match = _AI_FILLER.search(item.clean)
        if match:
            generic += 1
            penalty += 12
            passages.append(
                _passage(
                    item,
                    f"Floskel „{match.group(0)}“: könnte in jedem Video stehen.",
                    "Streiche den Satz oder ersetze ihn durch die konkrete Aussage dieses Videos.",
                )
            )
    disclaimers = [i for i in items if _DISCLAIMER.search(i.clean)]
    extra = max(0, len(disclaimers) - 2)
    penalty += 8 * extra
    for item in disclaimers[2:5]:
        passages.append(
            _passage(
                item,
                "Derselbe Vorbehalt wurde schon gesagt.",
                "Sag ihn einmal deutlich, danach nur noch, wo er etwas ändert.",
            )
        )
    # Short replies ("Ja.", "Okay.") are not repetition; only whole statements count.
    repeats = Counter(i.clean.casefold() for i in items if i.n_words > 3)
    duplicates = sum(count - 1 for count in repeats.values() if count > 1)
    penalty += 15 * duplicates
    return Criterion(
        "filler",
        "Floskeln und Wiederholung",
        2,
        _clamp(100 - penalty),
        f"{generic} Floskeln, {len(disclaimers)} Vorbehalts-Sätze (ab dem dritten zählt er), "
        f"{duplicates} wörtliche Wiederholungen.",
        tuple(passages[:6]),
    )


def _delivery(
    script: Script, items: list[_S], delivery: list[tuple[Scene, Direction]]
) -> Criterion:
    kinds = Counter(delivery_kind(d.text) for _, d in delivery)
    if not delivery:
        return Criterion(
            "delivery",
            "Vortragshinweise",
            1,
            0,
            "Keine Hinweise zu Pausen, Tempo, Ton oder Mimik im Text.",
            (
                Passage(
                    script.scenes[0].scene_id,
                    "",
                    "Der Text sagt nur, was gesagt wird, nicht wie.",
                    "Setze Hinweise nur an die Stellen, die sie brauchen: Pause vor der Auflösung, "
                    "ruhiger Ton beim Ernsten, Blick in die Kamera bei der Pointe.",
                ),
            ),
        )
    scenes_with = len({s.scene_id for s, _ in delivery}) / len(script.scenes)
    score: float = {1: 30, 2: 45}.get(len(kinds), 60) + (15 if kinds["pause"] else 0)
    score += 25 * min(1.0, scenes_with / 0.5)
    density = len(delivery) / len(items)
    passages: list[Passage] = []
    if density > 0.4:
        score -= 25
        passages.append(
            Passage(
                script.scenes[0].scene_id,
                "",
                f"{density:.0%} der Sätze tragen einen Hinweis: nichts ist mehr besonders.",
                "Behalte nur die, die die Bedeutung stützen (Auflösung, Wendung, Ernst).",
            )
        )
    return Criterion(
        "delivery",
        "Vortragshinweise",
        1,
        _clamp(score),
        f"{len(delivery)} Hinweise ({', '.join(f'{k} {n}' for k, n in sorted(kinds.items()))}) in "
        f"{scenes_with:.0%} der Szenen.",
        tuple(passages),
    )


_SERIOUS_SCENE = re.compile(r"sicherheit|recht|werbung|hinweis|vorbehalt|jugend", re.IGNORECASE)


def _meme_cue(direction: str) -> tuple[str, str] | None:
    """``MEME: panik | Kontostand nach dem Checkout`` -> (``panik``, ``Kontostand ...``)."""
    head, _, rest = direction.lstrip().partition(":")
    if head.strip().casefold() != "meme":
        return None
    tag, _, note = rest.partition("|")
    return tag.strip().casefold(), note.strip()


def _memes(script: Script, items: list[_S], minutes: float, wpm: float) -> Criterion:
    """Meme cues for the future meme module: rare, after a short punchline, never when serious."""
    position: dict[tuple[str, int], float] = {}
    clock = 0.0
    for scene in script.scenes:
        for index, sentence in enumerate(scene.sentences):
            clock += words(sentence.text) / wpm * 60.0 + 0.25
            position[(scene.scene_id, index)] = clock
    cues = [(s, d, c) for s in script.scenes for d in s.directions if (c := _meme_cue(d.text))]
    expected = max(2, round(minutes * 60 / 40))
    passages: list[Passage] = []
    good = 0
    last = -1000.0
    for scene, direction, (tag, note) in cues:
        before = (
            scene.sentences[direction.index - 1]
            if 0 < direction.index <= len(scene.sentences)
            else None
        )
        at = position.get((scene.scene_id, max(0, direction.index - 1)), 0.0)
        problem = ""
        if tag not in MEME_TAGS:
            problem = f"Gefühl „{tag}“ ist keins von {', '.join(MEME_TAGS)}."
        elif not note or len(note.split()) > 8:
            problem = "Die Situation fehlt oder ist länger als acht Wörter."
        elif before is None or words(before.text) > 9:
            problem = "Davor steht keine kurze Pointe (höchstens neun Wörter)."
        elif _SERIOUS_SCENE.search(f"{scene.heading} {scene.intent}"):
            problem = "Meme in einer ernsten Szene (Sicherheit, Recht, Werbung)."
        elif at - last < 15:
            problem = "Zu dicht nach dem vorigen Meme-Hinweis (unter 15 Sekunden)."
        if problem:
            passages.append(
                Passage(scene.scene_id, direction.text, problem, "Verschieben oder streichen.")
            )
        else:
            good += 1
        last = at
    coverage = min(1.0, len(cues) / expected)
    quality = good / len(cues) if cues else 0.0
    if not cues:
        passages.append(
            Passage(
                script.scenes[0].scene_id,
                "",
                "Die Stimme erlaubt Meme-Hinweise, es gibt keinen.",
                "Nach starken Pointen [MEME: Gefühl | Situation] auf eigener Zeile setzen.",
            )
        )
    return Criterion(
        "memes",
        "Meme-Hinweise",
        2,
        _clamp(50 * coverage + 50 * quality),
        f"{len(cues)} Hinweise (erwartet etwa {expected}), {good} davon einwandfrei.",
        tuple(passages[:6]),
    )


#: How much of the wanted length a scene should carry, by its function (hook and outro are short).
_SCENE_SHARE = {"hook": 0.5, "cta": 0.4, "outro": 0.4, "callback": 0.6, "pick": 0.6}


def _length(
    minutes: float,
    target: tuple[float, float],
    lengths: tuple[SceneLength, ...],
    script: Script,
    wpm: float,
) -> Criterion:
    low, high = target
    if low <= minutes <= high:
        score = 100.0
    elif minutes < low:
        score = 100 * (minutes / low) ** 2
    else:
        score = 100 * (high / minutes) ** 2
    advice: list[Passage] = []
    if minutes < low:
        wanted = low * wpm
        weights = [_SCENE_SHARE.get(s.function, 1.0) for s in script.scenes]
        total = sum(weights) or 1.0
        gaps = sorted(
            (
                (round(wanted * w / total) - item.words, s.scene_id, round(wanted * w / total))
                for s, w, item in zip(script.scenes, weights, lengths, strict=True)
            ),
            reverse=True,
        )
        advice.append(
            Passage(
                "",
                "",
                f"Der Text trägt etwa {minutes:.1f} min, Ziel {low:g} bis {high:g}.",
                "Nicht strecken: das Besondere jedes Artikels ausführen (Zahl mit Bild, die "
                "eigene Reaktion, der Zwischenstand), keine Wiederholung und keine Vorbehalte.",
            )
        )
        by_id = {item.scene_id: item.words for item in lengths}
        advice.extend(
            Passage(
                scene_id,
                "",
                f"nur {by_id[scene_id]} Wörter, gewünscht etwa {goal}",
                f"Auf etwa {goal} Wörter ausbauen.",
            )
            for gap, scene_id, goal in gaps[:6]
            if gap > 15
        )
    return Criterion(
        "length",
        "Länge gegen Ziel",
        1,
        _clamp(score),
        f"geschätzt {minutes:.1f} min, Ziel {low:g} bis {high:g} min.",
        tuple(advice),
    )
