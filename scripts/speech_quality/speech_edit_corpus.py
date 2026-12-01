"""Labelled spoken-edit cases: what a human editor removes from a recording, as word indexes.

Each case is an annotated transcript. Markup (whitespace separated tokens):

* ``[[ ... ]]``  words an editor MUST remove (a wrong take, a retake, an abandoned sentence, a
  filler, a stutter). The scorer counts missing ones as misses.
* ``(( ... ))``  words an editor MAY remove (a second editor could go either way). Removing or
  keeping them is never an error.
* ``~word``      the recogniser was unsure of this word (confidence 0.42): garbled product names,
  numbers and slips are the words recognisers are least sure of.
* ``|`` / ``||``  0.7 s / 1.5 s of silence after the previous word; ``@A`` / ``@B`` switch speaker.
* a token that is only dots (``...``) is glued to the previous word as trailing punctuation.

Everything outside the markers is a word the edit must keep: removing one is a false positive.
Timing is synthetic (duration grows with the word, a clause pause after punctuation), the
transcript has no audio behind it: this corpus measures decision quality (which words go), never
cut timing. Cases with no ``[[ ]]`` are guards: opinion changes, contradicting sources, idioms
that contain a correction word, deliberate repetition, quotes of a mistake, other speakers.
"""

from dataclasses import dataclass
from enum import StrEnum

from media_house.modules.editing_intelligence.domain.facts import WordFact


class Kind(StrEnum):
    CORRECTION = "correction"
    ABANDONED = "abandoned"
    FAILED_TAKE = "failed_take"
    RETAKES = "multiple_retakes"
    STUMBLE = "stumble"
    FILLER = "filler"
    NUMBER = "number_or_name"
    GUARD = "guard"


@dataclass(frozen=True, slots=True)
class Case:
    id: str
    kind: Kind
    markup: str
    language: str = "de"


@dataclass(frozen=True, slots=True)
class Labelled:
    case: Case
    words: tuple[WordFact, ...]
    must: frozenset[int]
    may: frozenset[int]

    @property
    def keep(self) -> frozenset[int]:
        return frozenset(w.index for w in self.words) - self.must - self.may


_LOW = 0.42
_PAUSES = {"|": 0.7, "||": 1.5}


def parse(case: Case) -> Labelled:
    words: list[WordFact] = []
    must: set[int] = set()
    may: set[int] = set()
    mode = ""
    clock, speaker, owed = 0.0, None, 0.0
    marked = case.markup
    for marker in ("[[", "]]", "((", "))"):
        marked = marked.replace(marker, f" {marker} ")
    for token in marked.split():
        if token in ("[[", "(("):
            mode = token
            continue
        if token in ("]]", "))"):
            mode = ""
            continue
        if token in _PAUSES:
            owed += _PAUSES[token]
            continue
        if token.startswith("@"):
            speaker = token[1:]
            continue
        if token.strip(".") == "" and words:
            last = words[-1]
            words[-1] = WordFact(
                index=last.index,
                start=last.start,
                end=last.end,
                text=last.text,
                confidence=last.confidence,
                raw=last.raw + token,
                speaker=last.speaker,
            )
            owed += 0.45
            continue
        low = token.startswith("~")
        raw = token.removeprefix("~")
        text = "".join(ch for ch in raw if ch.isalnum() or ch in "äöüÄÖÜß")
        letters = max(1, len(text))
        index = len(words)
        start = clock + owed
        end = start + 0.16 + 0.045 * letters
        words.append(
            WordFact(
                index=index,
                start=round(start, 3),
                end=round(end, 3),
                text=text,
                confidence=_LOW if low else round(0.9 + 0.01 * (index % 6), 2),
                raw=raw,
                speaker=speaker,
            )
        )
        clock = end
        owed = 0.38 if raw[-1:] in ".!?" else 0.22 if raw[-1:] == "," else 0.08
        if mode == "[[":
            must.add(index)
        elif mode == "((":
            may.add(index)
    return Labelled(case, tuple(words), frozenset(must), frozenset(may))


CASES: tuple[Case, ...] = (
    # ---- an earlier take is rejected and replaced -------------------------------------------
    Case(
        "aldi_wrong_price_falsch",
        Kind.CORRECTION,
        "[[Ja, im Aldi gibt's für 3,99 ~kubische ~Kanonenschläge. Falsch, falsch, falsch.]] "
        "Ja, im Aldi gibt's Kubis für 1,99 Euro.",
    ),
    Case(
        "battery_hours_wording_changes",
        Kind.CORRECTION,
        "Der Akku ist wirklich stark. [[Er hält zwölf Stunden. Nee, das stimmt nicht.]] "
        "Im Test hat er nur acht Stunden durchgehalten.",
    ),
    Case(
        "number_moment_nein",
        Kind.NUMBER,
        "Das Set kostet [[49 Euro. Moment, nein,]] 39 Euro.",
    ),
    Case(
        "number_words_quatsch",
        Kind.NUMBER,
        "Der Preis liegt bei [[neunzehn Euro, Quatsch,]] neunundzwanzig Euro.",
    ),
    Case(
        "product_name_ups",
        Kind.NUMBER,
        "Ich filme seit Jahren mit der [[~Kanon ~Ar fünf. Ups, falsch,]] Sony Alpha sieben.",
    ),
    Case(
        "person_name_slip",
        Kind.NUMBER,
        "Das hat mir [[Peter, äh, nein,]] Paul beim Aufbau gezeigt.",
    ),
    Case(
        "correction_far_ahead_new_words",
        Kind.CORRECTION,
        "[[Wir sind mit dem Zug nach Hamburg gefahren, also nein, das war Quatsch,]] "
        "wir sind nach Hamburg geflogen, und dann ging es weiter zum Hafen.",
    ),
    Case(
        "explicit_rejection_after_pause",
        Kind.CORRECTION,
        "[[Das Gerät hat zwei Anschlüsse. ||  Das war falsch, es hat drei.]] "
        "Das Gerät hat drei Anschlüsse.",
    ),
    # ---- abandoned sentences ----------------------------------------------------------------
    Case(
        "abandoned_berlin",
        Kind.ABANDONED,
        "[[Ich glaube, dass wir morgen nach Berlin fahren können ... | Nein, das stimmt gar "
        "nicht.]] Wir fahren erst am Freitag.",
    ),
    Case(
        "abandoned_mid_clause",
        Kind.ABANDONED,
        "Zuerst schließen wir das Netzteil an, [[dann drücken wir den ... | ach, warte,]] "
        "dann stecken wir den Akku ein.",
    ),
    # ---- failed takes and retakes -----------------------------------------------------------
    Case(
        "failed_intro_nochmal",
        Kind.FAILED_TAKE,
        "[[Willkommen zurück auf meinem Kanal. Heute schauen wir uns ... || Nein, nochmal. ||]] "
        "Hey Leute, willkommen zurück auf meinem Kanal. Heute schauen wir uns den neuen "
        "Staubsauger an.",
    ),
    Case(
        "three_takes",
        Kind.RETAKES,
        "[[Hallo zusammen und willkommen zu ... || Moment, nochmal. || Hallo und herzlich "
        "willkommen zu ... || Nee, das war schlecht. ||]] Hallo zusammen, heute geht es um "
        "Silvesterfeuerwerk.",
    ),
    Case(
        "retake_after_flub_without_marker",
        Kind.FAILED_TAKE,
        "[[Und der nächste Platz geht an ein ~Produckt das ich ~nerlich ~gefreut ~gefunden "
        "habe ||]] Und der nächste Platz geht an ein Produkt, das mich wirklich überrascht hat.",
    ),
    Case(
        "english_failed_intro",
        Kind.FAILED_TAKE,
        "[[Welcome back to the channel. Today we are looking at ... || Cut, again. ||]] "
        "Hey everyone, welcome back to the channel. Today we are looking at the new vacuum.",
        language="en",
    ),
    Case(
        "english_number_correction",
        Kind.NUMBER,
        "The kit costs [[forty nine dollars, no wait, I mean]] thirty nine dollars.",
        language="en",
    ),
    # ---- local stumbles and fillers ---------------------------------------------------------
    Case(
        "triple_sehr_aeh",
        Kind.STUMBLE,
        "Das ist eine sehr, [[sehr, sehr]] gute [[... äh ...]] ((eine)) wirklich hervorragende "
        "Lösung.",
    ),
    Case(
        "filler_aeh_aehm",
        Kind.FILLER,
        "Also, [[äh,]] wir starten [[ähm]] mit dem Auspacken und [[äh]] schauen dann auf den "
        "Inhalt.",
    ),
    Case(
        "stutter_phrase_repeat",
        Kind.STUMBLE,
        "[[Wir]] wir haben [[das Gerät]] das Gerät zwei Wochen lang getestet.",
    ),
    Case(
        "false_start_same_words",
        Kind.STUMBLE,
        "[[Heute zeige ich euch die ... |]] Heute zeige ich euch die fünf besten Böller des "
        "Jahres.",
    ),
    # ---- guards: nothing may be removed -----------------------------------------------------
    Case(
        "guard_opinion_changed",
        Kind.GUARD,
        "Früher fand ich das Handy schlecht. Inzwischen finde ich es richtig gut.",
    ),
    Case(
        "guard_contradicting_sources",
        Kind.GUARD,
        "Manche sagen, das Set kostet 49 Euro. Andere behaupten, es kostet nur 39 Euro.",
    ),
    Case(
        "guard_falsch_liegen",
        Kind.GUARD,
        "Wenn ich da falsch liege, sagt es mir bitte in den Kommentaren.",
    ),
    Case(
        "guard_quoted_mistake",
        Kind.GUARD,
        "Auf dem Schild stand 3,99 Euro, aber das ist falsch, denn der Preis ist 1,99 Euro.",
    ),
    Case(
        "guard_deliberate_repetition",
        Kind.GUARD,
        "Er rannte und rannte und rannte, bis er den Bahnhof erreichte.",
    ),
    Case(
        "guard_dramatic_pause",
        Kind.GUARD,
        "Und der Gewinner ist || Mathias!",
    ),
    Case(
        "guard_other_speaker_disagrees",
        Kind.GUARD,
        "@A Das Set kostet 49 Euro. @B Nein, das stimmt nicht, es kostet 39 Euro.",
    ),
    Case(
        "guard_rhetorical_contrast",
        Kind.GUARD,
        "Das ist nicht der Preis, das ist der Wert, und genau darum geht es hier.",
    ),
    Case(
        "guard_ranking_numbers",
        Kind.GUARD,
        "Platz fünf kostet 20 Euro, Platz vier kostet 30 Euro, Platz drei kostet 40 Euro.",
    ),
    Case(
        "guard_nein_as_answer",
        Kind.GUARD,
        "Hat der Akku die ganze Reise gehalten? Nein, leider nicht, nach zwei Tagen war er leer.",
    ),
    Case(
        "guard_thinking_pause",
        Kind.GUARD,
        "Die Frage ist, ob sich der Aufpreis lohnt. | Ich würde sagen, ja.",
    ),
    Case(
        "guard_english_opinion",
        Kind.GUARD,
        "I used to hate this phone. Now I honestly love it.",
        language="en",
    ),
)


def labelled_cases() -> tuple[Labelled, ...]:
    return tuple(parse(case) for case in CASES)
