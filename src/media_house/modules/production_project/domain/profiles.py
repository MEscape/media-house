# ruff: noqa: E501  (the profile tables are prose for a prompt, one sentence per line)
"""Story profiles: what kind of video this is, in whose voice, how long.

A script for an order haul, a prospectus show, a ranking and a vlog must not share one
skeleton. A profile is three independent choices:

* **type**: the story the material tells (check, ranking, brochure, unboxing, test, order, vlog);
  it fixes the hook, the repeating mechanic, the order of scenes and how claims are made;
* **voice**: how it is told (the channel's own, SELTIX-like storytelling, or that with comedy
  and room for memes);
* **form**: ``long`` or ``short`` (under a minute spoken: one hook, one proof, one payoff).

The app suggests a profile from the brief and says why; the creator confirms or switches it
before the story plan is written. Pure: no I/O, no model.
"""

import json
import re
from dataclasses import dataclass
from typing import Final

from media_house.core.domain import json_codec

#: The reaction tags a future meme module can search for. The text only names the feeling and the
#: situation; it never names a meme or an image.
MEME_TAGS: Final = (
    "schock",
    "ungläubig",
    "skepsis",
    "panik",
    "peinlich",
    "stolz",
    "triumph",
    "enttäuscht",
    "überfordert",
    "verwirrt",
    "gier",
    "erleichterung",
    "facepalm",
    "applaus",
)


@dataclass(frozen=True, slots=True)
class TypeSpec:
    label: str
    hook: str
    mechanic: str
    structure: str
    pacing: str
    claims: str


@dataclass(frozen=True, slots=True)
class VoiceSpec:
    label: str
    rules: str
    humor: int
    memes: bool
    #: Largest share of scenes that carry a comparison (comparisons are controlled, not everywhere).
    comparison_share: float


TYPES: Final[dict[str, TypeSpec]] = {
    "check": TypeSpec(
        "Check: neu oder umbenannt?",
        "Das auffälligste Detail, das seinem eigenen Etikett widerspricht, als Einstieg.",
        "Prüfregeln früh erklären, ein Zähler oder Stempel pro Artikel, ein Zwischenstand je Abschnitt.",
        "Einstieg mit Widerspruch -> Regeln -> Artikel (Held-Artikel mit Szene, der Rest im "
        "Schnelldurchlauf) -> Auflösung der Schleife in der zweiten Hälfte -> Abrechnung -> Schluss.",
        "Heldenartikel bekommen Raum, Nebensächliches läuft schnell; die Auflösung nach der Hälfte.",
        "Herkunftsaussagen nur als 'sieht aus wie', 'laut Forum', 'vermutlich'; nie als Vorwurf.",
    ),
    "ranking": TypeSpec(
        "Ranking / Countdown",
        "Die Frage, was auf Platz eins steht, oder das Auffälligste vom letzten Platz.",
        "Kriterien vorab nennen, Rangzähler, pro Platz ein Urteil in einem Satz, Steigerung zum Sieger.",
        "Einstieg -> Kriterien -> Plätze von hinten nach vorn, Intensität steigt -> Sieger -> "
        "Überraschung oder Gegenprobe -> Schluss.",
        "Untere Plätze kurz, obere ausführlich; der Sieger bekommt die längste Szene.",
        "Jedes Urteil begründet (Zahl oder Beobachtung), keine Superlative ohne Beleg.",
    ),
    "brochure": TypeSpec(
        "Prospekt-Show / Sortiment",
        "Die größte Neuigkeit des Prospekts im ersten Satz, ohne Begrüßung davor.",
        "Seite für Seite, Bekanntes überspringen, ein Urteil pro Artikel, Verfügbarkeit und Preis nennen.",
        "Einstieg mit der Nachricht -> Regeln der Auswahl ('was ich kenne, überspringe ich') -> "
        "Artikel in Prospektreihenfolge, Highlights vorziehen -> Verfügbarkeit -> Fazit.",
        "Schnell, Veröffentlichungstag-Tempo: ein bis drei Sätze je Standardartikel.",
        "Preise, Filialen und Zeiträume nur aus dem Prospekt; Offenes sagen, nicht raten.",
    ),
    "unboxing": TypeSpec(
        "Unboxing",
        "Das Paket und die Frage, was drinsteckt, oder das größte Stück zuerst.",
        "Erwartung gegen Wirklichkeit, ein Reveal pro Karton, am Ende das eine Stück, auf das alles hinläuft.",
        "Einstieg mit Paket -> Reihenfolge der Öffnung (klein nach groß) -> je Karton Reveal, "
        "Erstcheck, Reaktion -> Finale -> Prognose.",
        "Reveals langsam und mit Pause, Aufzählungen schnell; Reaktionen tragen die Szene.",
        "Aussagen über Wirkung nur als Erwartung, bis sie gesehen wurde.",
    ),
    "test": TypeSpec(
        "Produkttest",
        "Die Frage, die der Test beantwortet, mit dem Einsatz (was passiert, wenn es versagt).",
        "Testaufbau und Kriterien vorab, gleiche Messung für jeden Kandidaten, Messwerte als Zahlen.",
        "Frage -> Aufbau und Kriterien -> Kandidaten nacheinander mit Messwert und Eindruck -> "
        "Vergleich -> Urteil mit Einschränkung.",
        "Jeder Kandidat gleich lang aufgebaut, damit der Vergleich fair ist; Auffälliges bekommt mehr.",
        "Messwerte aus dem Panel, Eindrücke als Eindrücke kennzeichnen.",
    ),
    "order": TypeSpec(
        "Bestellung / Haul",
        "Der Checkout-Moment, die Gesamtzahl oder die Frage, ob das Budget reicht.",
        "Budget-Zähler und Entscheidungsmomente ('passt das noch rein?'), ein Risiko-Artikel, "
        "ein Finale-Artikel, Rabattcode als Mehrwert.",
        "Einstieg -> Regeln und Budget -> Warenkorb in Rollen (Opener, Aufbau, Höhepunkt, Finale) "
        "-> Rechnung -> Prognose oder Cliffhanger zum nächsten Teil.",
        "Teure und auffällige Posten bekommen Szenen, Kleinkram läuft in Gruppen.",
        "Summen und Preise nur aus dem Briefing; netto und brutto nie vermischen; "
        "Werbekennzeichnung vorsehen.",
    ),
    "vlog": TypeSpec(
        "Vlog",
        "Ein Ziel mit einem Hindernis oder einem Einsatz, in der ersten Szene am Ort.",
        "Stationen mit je einer kleinen Frage, ein roter Faden (Ziel), ein laufender Gag.",
        "Ziel am Ort -> Stationen mit Begegnung oder Hindernis -> Wendepunkt -> Ziel erreicht "
        "oder gescheitert -> persönlicher Schluss.",
        "Persönlich und beweglich, Fakten sparsam und beiläufig.",
        "Erlebtes als Erlebtes sagen; Fakten nur, wenn sie im Material stehen.",
    ),
}

VOICES: Final[dict[str, VoiceSpec]] = {
    "mesc": VoiceSpec(
        "Kanalton",
        "Der gelernte Kanalton: direkt, fachlich auf Pyro-Niveau, trocken. Kein Pathos.",
        1,
        False,
        0.35,
    ),
    "story": VoiceSpec(
        "Erzählt (SELTIX-Art)",
        "Du erzählst, du zählst nicht auf. Der Einstieg stellt eine große Behauptung hin, dreht "
        "sie mit einem 'doch' oder 'tatsächlich', stellt zwei bis drei Fragen, die sich steigern, "
        "und verspricht, wie du es herausfindest. Danach läuft jede Szene als Entdeckung: "
        "Ausgangslage, Hindernis oder Überraschung, Erkenntnis. Szenen enden mit einer Frage "
        "oder einer Wendung, nicht mit einer Zusammenfassung. Bild vor Begriff: der konkrete Ort, "
        "das Ding in der Hand. Fragen sind das Gerüst (jeder zehnte Satz etwa).",
        1,
        False,
        0.3,
    ),
    "story_funny": VoiceSpec(
        "Erzählt und witzig",
        "Wie 'Erzählt', plus Humor, der aus dem Material kommt. Werkzeuge: Untertreibung, "
        "ernst vorgetragene Übertreibung, Dreierliste mit Wendung im dritten Glied, ein "
        "laufender Gag (höchstens zwei, jeder kehrt zurück), ernste Analyse von etwas Albernem "
        "(Produktnamen sind oft schon der Witz), Selbstironie über Budget und Entscheidungen. "
        "Ein Witz pro 20 bis 30 Sekunden, nicht pro Satz. Die Pointe steht am Satzende in "
        "höchstens neun Wörtern und wird nie erklärt. Sicherheits-, Rechts- und Werbezeilen "
        "bleiben ernst; Humor greift nie jemanden an, den es gibt. Fakten bleiben exakt: der "
        "Witz steht neben der Zahl, nicht an ihrer Stelle. Nach einer Pointe darf eine "
        "Reaktion als [MEME: Gefühl | Situation] folgen (siehe MEME-REGELN).",
        2,
        True,
        0.3,
    ),
}

FORMS: Final[dict[str, str]] = {
    "long": "Langform: Der Stoff bestimmt die Länge, nichts wird gestreckt oder gekürzt.",
    "short": (
        "Kurzform (unter 60 Sekunden gesprochen, etwa 130 bis 160 Wörter, hochkant): ein "
        "Einstiegssatz in den ersten zwei Sekunden, GENAU eine Frage, ein Beweis, eine "
        "Pointe oder ein Cliffhanger zum Schluss. Keine Begrüßung, keine Mechanik-Erklärung "
        "über einen Satz hinaus, keine Vorbehalts-Liste, höchstens drei Artikel oder Zahlen. "
        "Jeder Satz höchstens 12 Wörter."
    ),
}

MEME_RULES: Final = (
    "MEME-REGELN: Ein Meme-Hinweis steht auf eigener Zeile als [MEME: Gefühl | Situation] "
    "direkt NACH einer Pointe. Gefühl ist eines von " + ", ".join(MEME_TAGS) + "; Situation "
    "beschreibt in höchstens acht Wörtern, was gerade passiert (zum Beispiel was der Zuschauer "
    "sehen soll), ohne ein bestimmtes Meme oder Bild zu nennen. Die Zeile davor ist ein "
    "kurzer Satz (höchstens neun Wörter), der auch ohne Bild funktioniert. Höchstens ein "
    "Hinweis alle 25 Sekunden, nie in ernsten Szenen (Sicherheit, Recht, Werbung), nie auf "
    "einer Zahl, die gelesen werden soll."
)


@dataclass(frozen=True, slots=True)
class StoryProfile:
    type: str
    voice: str
    form: str

    @property
    def memes(self) -> bool:
        return VOICES[self.voice].memes

    @property
    def short(self) -> bool:
        return self.form == "short"


DEFAULT: Final = StoryProfile("check", "mesc", "long")


def valid(profile: StoryProfile) -> bool:
    return profile.type in TYPES and profile.voice in VOICES and profile.form in FORMS


def render_profile(profile: StoryProfile) -> str:
    """The profile as a block of the plan and script prompts."""
    spec, voice = TYPES[profile.type], VOICES[profile.voice]
    lines = [
        f"PROFIL: {spec.label} | Stimme: {voice.label} | Form: {profile.form}",
        f"- Einstieg: {spec.hook}",
        f"- Mechanik: {spec.mechanic}",
        f"- Aufbau: {spec.structure}",
        f"- Tempo: {spec.pacing}",
        f"- Aussagen: {spec.claims}",
        f"- Stimme: {voice.rules}",
        f"- Form: {FORMS[profile.form]}",
        "- Vergleiche sind kontrolliert: höchstens ein Vergleich je Szene und nur in etwa "
        f"{round(voice.comparison_share * 100)} % der Szenen; nur aus dem VERGLEICHSANGEBOT "
        "(vom Code nachgerechnet) oder mit einer Sache, deren Größe jeder kennt und die zur "
        "Zahl passt. Ein Vergleich, der nicht stimmt, wird gestrichen.",
    ]
    if voice.memes:
        lines.append("- " + MEME_RULES)
    return "\n".join(lines) + "\n"


def profile_to_json(profile: StoryProfile) -> str:
    return json.dumps(json_codec.encode(profile), ensure_ascii=False)


def profile_from_json(text: str) -> StoryProfile | None:
    if not text.strip():
        return None
    try:
        found = json_codec.decode(StoryProfile, json.loads(text))
    except (ValueError, TypeError):
        return None
    return found if valid(found) else None


# --- suggestion ------------------------------------------------------------------------------

_SIGNALS: Final[dict[str, tuple[tuple[str, int], ...]]] = {
    "order": (
        (r"bestell\w*", 2),
        (r"warenkorb", 3),
        (r"\bhaul\b", 3),
        (r"rabattcode|gutschein", 2),
        (r"checkout", 2),
        (r"\bshop\b|\bstore\b", 1),
        (r"abholung", 1),
    ),
    "brochure": (
        (r"prospekt", 3),
        (r"vitrine", 3),
        (r"sortiment", 2),
        (r"handzettel|flyer", 2),
        (r"filiale\w*|märkte|markt\b", 1),
        (r"\bkw ?\d+", 1),
    ),
    "check": (
        (r"umlabel\w*|umbenannt\w*|rebrand\w*", 3),
        (r"neu oder", 3),
        (r"\bzwilling|cousin", 2),
        (r"etikett\w*", 1),
    ),
    "ranking": (
        (r"ranking|rangliste|tier ?list", 3),
        (r"\btop[ -]?\d+", 3),
        (r"\bplatz \d+", 2),
        (r"countdown|bester|beste[nr]?\b", 1),
    ),
    "unboxing": (
        (r"unboxing|auspack\w*", 3),
        (r"paket|päckchen", 1),
        (r"zugeschickt|geschenkt", 1),
    ),
    "test": (
        (r"\btest\w*", 2),
        (r"effektvideo|abbrenn\w*|abgebrannt", 2),
        (r"messung|gemessen|stoppuhr", 2),
    ),
    "vlog": (
        (r"vlog", 3),
        (r"tag im leben|unterwegs|\btour\b", 2),
        (r"begleit\w*", 1),
    ),
}
_FUNNY = re.compile(r"lustig|witzig|funny|comedy|meme|humor|ironisch|clickbait|übertrieben", re.I)
_SHORT = re.compile(r"\bshorts?\b|\breels?\b|tiktok|hochkant|unter 60|60 sek", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class Suggestion:
    profile: StoryProfile
    #: Why: the words in the brief that decided it.
    reasons: tuple[str, ...]
    alternatives: tuple[StoryProfile, ...]


def suggest_profile(text: str, *, ideas: str = "", format_hint: str = "") -> Suggestion:
    """A proposal from the words of the brief. Always a proposal: the creator confirms it."""
    haystack = f"{text}\n{ideas}\n{format_hint}"
    scores: dict[str, int] = {}
    found: dict[str, list[str]] = {}
    for kind, signals in _SIGNALS.items():
        for pattern, weight in signals:
            hits = re.findall(pattern, haystack, re.IGNORECASE)
            if hits:
                scores[kind] = scores.get(kind, 0) + weight * min(3, len(hits))
                found.setdefault(kind, []).append(str(re.search(pattern, haystack, re.I).group(0)))  # type: ignore[union-attr]
    ranked = sorted(scores, key=lambda k: -scores[k])
    chosen = ranked[0] if ranked else DEFAULT.type
    form = "short" if _SHORT.search(haystack) else "long"
    voice = "story_funny"
    reasons = [
        f"Typ „{TYPES[chosen].label}“: "
        + ", ".join(dict.fromkeys(found.get(chosen) or ["Standard"])),
        "Stimme „Erzählt und witzig“ (dein Wunsch: SELTIX-Art mit Humor und Meme-Platz)"
        + (" und das Briefing nennt Humor" if _FUNNY.search(haystack) else ""),
        f"Form: {form}" + (" (das Briefing nennt Kurzformat)" if form == "short" else ""),
    ]
    alternatives = (
        *(StoryProfile(kind, voice, form) for kind in ranked[1:3]),
        StoryProfile(chosen, "mesc", form),
    )
    return Suggestion(StoryProfile(chosen, voice, form), tuple(reasons), alternatives)
