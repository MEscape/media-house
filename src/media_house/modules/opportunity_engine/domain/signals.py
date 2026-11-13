"""Content signals: what is said here that a visual could serve.

Every signal is a catalog *trigger id* (see ``catalog/motion_catalog.json``) attached to word ids,
so the catalog sweep can ask "which entries are triggered here?" without reading text. Detection is
rule based over the whole timeline (sentences, numbers, the ledger, scene structure, repeated
blocks, forward references and their payoffs); it never invents content and always carries its
evidence. A language model may add signals later through the same type.
"""

import re
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from itertools import pairwise

from media_house.modules.opportunity_engine.domain.model import (
    AssetInventory,
    FactIn,
    LedgerEntry,
    Signal,
    Speech,
    SpeechNumber,
    SpeechScene,
    SpeechWord,
)
from media_house.modules.opportunity_engine.domain.text import (
    find_phrase,
    find_stem,
    fold,
    has_stem,
    sentences,
    tokens,
)

_ORDINAL = {
    "eins": 1,
    "ein": 1,
    "zwei": 2,
    "drei": 3,
    "vier": 4,
    "fuenf": 5,
    "sechs": 6,
    "sieben": 7,
    "acht": 8,
    "neun": 9,
    "zehn": 10,
}
_FORWARD = (
    ("gleich", "mehr"),
    ("dazu", "gleich"),
    ("als", "naechstes"),
    ("am", "ende"),
    ("spaeter",),
    ("dazu", "kommen"),
    ("kommt", "noch"),
    ("gleich",),
)
_SUPERLATIVE_STEMS = ("meist", "dichteste", "guenstigste", "groesste", "laengste", "hoechste")
_VERSUS = ("gegen", "dagegen", "gegenteil", "waehrend", "vergleich", "untereinander")
_BEFORE = ("bisher", "frueher", "damals", "jedes", "traditionell")
_AFTER = ("dieses", "jetzt", "neu", "online")
_ESTIMATE = ("rund", "circa", "ca", "gut", "etwa", "knapp", "fast", "ungefaehr", "gerade")
_SOURCE = ("laut", "offiziell", "quelle", "direkt")
_SAVINGS = ("spar", "gratis", "kostenlos", "entfaellt", "frei", "geschenkt", "ersparnis")
_STRIKE = ("entfaellt", "statt", "gestrichen")
_DELIVERY = ("geliefert", "lieferung", "haustuer", "spedition", "nach", "versand")
_STEPS = ("oeffn", "waehl", "warenkorb", "klick", "seite", "bestell", "link", "tipp")
_CLIMAX = ("eskalier", "wahnsinn", "explod", "flaggschiff", "mitternacht", "krass", "irre")
_JOKE = ("wahnsinn", "beten", "hab bestellt", "nein,", "eskalier", "dreimal", "moths")
_ICON_WORDS = {
    "teppich": "carpet",
    "bombette": "bomb",
    "wecker": "alarm_clock",
    "schlange": "queue",
    "konto": "wallet",
    "haustuer": "door",
    "mitternacht": "clock",
    "paket": "parcel",
    "spedition": "truck",
    "warenkorb": "basket",
    "schuss": "burst",
    "effekt": "burst",
    "aufbau": "build",
    "vergleich": "scale",
}
_CLOCK = ("wecker", "uhr", "mitternacht")
_NOTE = ("nachgerechnet", "gerechnet", "rechne", "rechnet")
_SUBSCRIBE = ("abo", "abonnier", "kanal")
_DISCLOSURE = ("werbung", "zusammenarbeit", "gesponsert")
_URL = re.compile(r"[a-z0-9-]+\.(de|com|net|org)(/\S*)?", re.IGNORECASE)
_CONDITIONAL = ("wenn", "bestellst", "falls", "sobald")
_CONTRAST_PAIR = (("teppich", "bombette"), ("dichte", "wucht"), ("bisher", "dieses"))
_SKIP_UNITS = ("date", "time", "x", "ratio")


@dataclass(frozen=True, slots=True)
class Ctx:
    speech: Speech
    facts: Sequence[FactIn]
    ledger: Sequence[LedgerEntry]
    assets: AssetInventory
    sponsored: bool = True

    @property
    def words(self) -> tuple[SpeechWord, ...]:
        return self.speech.words


def _scene_of(scenes: Sequence[SpeechScene], t: float) -> str | None:
    for s in scenes:
        if s.start <= t <= s.end:
            return s.scene_id
    return None


def _sig(
    ctx: Ctx,
    sid: str,
    idx: Sequence[int],
    strength: float,
    evidence: str,
    **params: str,
) -> Signal:
    ws = [ctx.words[i] for i in idx]
    return Signal(
        id=sid,
        word_ids=tuple(w.id for w in ws),
        start=ws[0].start,
        end=ws[-1].end,
        strength=round(strength, 3),
        evidence=evidence,
        scene_id=_scene_of(ctx.speech.scenes, ws[0].start),
        params=tuple(sorted(params.items())),
    )


def _word_index(ctx: Ctx) -> dict[str, int]:
    return {w.id: i for i, w in enumerate(ctx.words)}


# --- detectors ---------------------------------------------------------------------------------


def _numbers(ctx: Ctx, idx: dict[str, int]) -> list[Signal]:
    out: list[Signal] = []
    toks = tokens(ctx.words)
    nums = [n for n in ctx.speech.numbers if n.unit not in _SKIP_UNITS]
    for n in nums:
        span = [idx[w] for w in n.word_ids if w in idx]
        if not span:
            continue
        prior = toks[max(0, span[0] - 3) : span[0]]
        base = 0.55 + (0.2 if n.status == "verified" else 0.0)
        out.append(_sig(ctx, "number_stated", span, base, n.text, number_ids=n.id))
        if n.unit == "EUR":
            out.append(_sig(ctx, "price_stated", span, base + 0.1, n.text, number_ids=n.id))
        if (
            n.unit == "pcs" or has_stem(prior, ("maximal", "hoechstens", "nur", "pro"))
        ) and has_stem(prior + toks[span[-1] + 1 : span[-1] + 3], ("maximal", "hoechstens", "pro")):
            out.append(_sig(ctx, "quantity_limit", span, 0.8, n.text, number_ids=n.id))
        follow = toks[span[-1] + 1 : span[-1] + 4]
        if has_stem(follow, ("pro",)) and has_stem(follow, ("sekund", "minut")):
            out.append(_sig(ctx, "rate_value", span, 0.8, n.text, number_ids=n.id))
        if has_stem(prior, _ESTIMATE):
            out.append(_sig(ctx, "estimate_value", span, 0.7, n.text, number_ids=n.id))
        if has_stem(
            follow, ("mehr", "weniger", "laenger", "hoeher", "kuerzer", "mal", "schneller")
        ):
            out.append(_sig(ctx, "delta_comparison", span, 0.7, n.text, number_ids=n.id))
    # price lists: three or more prices within 14 s
    prices = [n for n in nums if n.unit == "EUR"]
    for i in range(len(prices) - 2):
        a, c = prices[i], prices[i + 2]
        if c.end - a.start <= 14.0:
            span = [idx[w] for w in prices[i].word_ids if w in idx]
            out.append(_sig(ctx, "price_list", span, 0.7, "three prices within 14 s"))
    return out


def _sentence_signals(ctx: Ctx, idx: dict[str, int]) -> list[Signal]:
    out: list[Signal] = []
    toks = tokens(ctx.words)
    sents = sentences(ctx.words)
    for si, (a, b) in enumerate(sents):
        st = toks[a:b]
        nums_here = [
            n
            for n in ctx.speech.numbers
            if n.word_ids and idx.get(n.word_ids[0], -1) in range(a, b)
        ]
        # forward reference
        for phrase in _FORWARD:
            at = find_phrase(st, phrase)
            if at is not None:
                out.append(_sig(ctx, "forward_reference", [a + at], 0.7, " ".join(phrase)))
                break
        # versus / contrast
        v = find_stem(st, _VERSUS)
        oder = [i for i, t in enumerate(st) if t == "oder"]
        if v is not None:
            out.append(_sig(ctx, "versus_comparison", [a + v], 0.6, st[v]))
        for pair in _CONTRAST_PAIR:
            if pair[0] in st and pair[1] in " ".join(st):
                out.append(
                    _sig(
                        ctx, "two_state_contrast", [a + st.index(pair[0])], 0.75, " vs ".join(pair)
                    )
                )
        if oder and (b - a) <= 14 and any(w.text.endswith("?") for w in ctx.words[a:b]):
            out.append(_sig(ctx, "two_state_contrast", [a + oder[0]], 0.6, "A oder B?"))
        # superlative / ranking
        s_idx = next(
            (
                i
                for i, t in enumerate(st)
                if t.startswith(_SUPERLATIVE_STEMS)
                or (
                    len(t) > 7
                    and t.endswith(("ste", "sten"))
                    and st[i - 1 : i]
                    and st[i - 1] in ("die", "der", "das", "am")
                )
            ),
            None,
        )
        if s_idx is not None:
            out.append(_sig(ctx, "superlative", [a + s_idx], 0.75, st[s_idx]))
        # before / after
        if has_stem(st, _BEFORE[:3]):
            out.append(
                _sig(ctx, "before_after", [a + (find_stem(st, _BEFORE[:3]) or 0)], 0.7, "old way")
            )
            out.append(
                _sig(
                    ctx, "stylised_old_way", [a + (find_stem(st, _BEFORE[:3]) or 0)], 0.6, "old way"
                )
            )
        if find_phrase(st, ("dieses", "jahr")) is not None:
            out.append(
                _sig(
                    ctx,
                    "before_after",
                    [a + (find_phrase(st, ("dieses", "jahr")) or 0)],
                    0.7,
                    "this year",
                )
            )
        # claim, savings, strike
        if has_stem(st, _SOURCE[:3]) or find_phrase(st, ("direkt", "von")) is not None:
            out.append(
                _sig(ctx, "claim_sourced", [a + (find_stem(st, _SOURCE) or 0)], 0.7, "source named")
            )
        sv = find_stem(st, _SAVINGS)
        if sv is not None:
            out.append(_sig(ctx, "savings_claim", [a + sv], 0.7, st[sv]))
        sk = find_stem(st, _STRIKE)
        if sk is not None:
            out.append(_sig(ctx, "price_strike", [a + sk], 0.7, st[sk]))
        # delivery
        d = find_stem(st, ("geliefert", "lieferung", "haustuer", "spedition", "versand"))
        if d is not None:
            out.append(_sig(ctx, "delivery_steps", [a + d], 0.55, st[d]))
            if has_stem(st, ("haustuer", "nach", "zu")) and has_stem(st, ("haus", "haustuer")):
                out.append(_sig(ctx, "delivery_route", [a + d], 0.55, "goods travel to the door"))
        # procedure / website
        steps = [i for i, t in enumerate(st) if t.startswith(_STEPS)]
        if len(steps) >= 2:
            out.append(_sig(ctx, "website_procedure", [a + steps[0]], 0.65, "site steps named"))
            out.append(_sig(ctx, "step_procedure", [a + steps[0]], 0.6, "ordered steps"))
        if (
            has_stem(st, _CONDITIONAL)
            and len(st) >= 6
            and (
                has_stem(st, ("zahl", "dann", "nur"))
                or "," in ctx.words[a].text + "".join(w.text for w in ctx.words[a:b])
            )
        ):
            c = find_stem(st, _CONDITIONAL) or 0
            out.append(_sig(ctx, "procedure_logic", [a + c], 0.5, "conditional rule"))
        # url, cta, subscribe, disclosure
        for k in range(a, b):
            if _URL.search(ctx.words[k].text):
                out.append(_sig(ctx, "url_spoken", [k], 0.9, ctx.words[k].text))
                out.append(_sig(ctx, "cta_url", [k], 0.8, ctx.words[k].text))
        sub = find_stem(st, _SUBSCRIBE)
        if sub is not None and has_stem(st, ("abo", "abonnier")):
            out.append(_sig(ctx, "cta_subscribe", [a + sub], 0.8, "subscribe ask"))
        if ctx.sponsored and has_stem(st, _DISCLOSURE):
            out.append(
                _sig(
                    ctx,
                    "disclosure_required",
                    [a + (find_stem(st, _DISCLOSURE) or 0)],
                    0.9,
                    "sponsored",
                )
            )
        # note, rule, quantity, viewer question
        nt = find_stem(st, _NOTE)
        if nt is not None:
            out.append(_sig(ctx, "note_scribble", [a + nt], 0.7, st[nt]))
        if has_stem(st, ("regel",)) or (has_stem(st, ("maximal",)) and nums_here):
            out.append(
                _sig(
                    ctx,
                    "rule_statement",
                    [a + (find_stem(st, ("regel", "maximal")) or 0)],
                    0.7,
                    "rule",
                )
            )
        last_raw = ctx.words[b - 1].text
        if last_raw.endswith("?") and has_stem(st, ("du", "dir", "dich", "nimmst", "welche")):
            out.append(_sig(ctx, "viewer_question", [b - 1], 0.7, "question to the viewer"))
        # climax / joke
        cl = find_stem(st, _CLIMAX)
        if cl is not None:
            out.append(_sig(ctx, "climax", [a + cl], 0.6, st[cl]))
            out.append(_sig(ctx, "impact", [a + cl], 0.5, st[cl]))
        # gag: a very short sentence right after a longer one, or marked words
        prev_len = (sents[si - 1][1] - sents[si - 1][0]) if si > 0 else 0
        if (b - a) <= 5 and prev_len >= 8 and (si > 0):
            out.append(
                _sig(ctx, "joke_punchline", list(range(a, b)), 0.45, "short line after a long one")
            )
        if any(j in " ".join(st) for j in ("hab bestellt", "wahnsinn", "beten", "nein ich")):
            out.append(_sig(ctx, "joke_punchline", [a], 0.6, "gag wording"))
            out.append(_sig(ctx, "gag_beat", [a], 0.5, "gag wording"))
        if has_stem(st, ("eskalier",)):
            out.append(
                _sig(
                    ctx,
                    "peak_punchline",
                    [a + (find_stem(st, ("eskalier",)) or 0)],
                    0.7,
                    "escalation",
                )
            )
        # list enumeration: three comma separated short items
        commas = [k for k in range(a, b) if ctx.words[k].text.endswith(",")]
        if len(commas) >= 2 and (b - a) <= 14:
            out.append(_sig(ctx, "list_enumeration", [a], 0.6, "enumeration"))
            out.append(_sig(ctx, "concept_list", [a], 0.5, "enumeration"))
        # icons for concrete concepts
        for i, t in enumerate(st):
            for stem, icon in _ICON_WORDS.items():
                if t.startswith(stem):
                    out.append(_sig(ctx, "abstract_idea_with_icon", [a + i], 0.45, t, icon=icon))
                    out.append(_sig(ctx, "object_named", [a + i], 0.4, t, icon=icon))
                    break
        # clock motif
        for i, t in enumerate(st):
            if (
                t.startswith(_CLOCK)
                or ctx.words[a + i].text.startswith("4:30")
                or "04:30" in ctx.words[a + i].text
            ):
                out.append(_sig(ctx, "clock_motif", [a + i], 0.7, t))
        # emphasis
        top = max(range(a, b), key=lambda k: ctx.words[k].emphasis)
        if ctx.words[top].emphasis >= 0.7:
            out.append(
                _sig(ctx, "emphasis_word", [top], ctx.words[top].emphasis, "acoustic emphasis")
            )
        # equation / ratio / parts: derived entries inside this sentence
        for n in nums_here:
            led = next((e for e in ctx.ledger if e.word_ids == n.word_ids and e.formula), None)
            if led is None:
                continue
            span = [idx[w] for w in n.word_ids if w in idx]
            if "sum" in led.formula or "+" in led.formula:
                out.append(_sig(ctx, "parts_sum_total", span, 0.85, led.formula, number_ids=n.id))
            if "/" in led.formula:
                out.append(_sig(ctx, "ratio_derived", span, 0.8, led.formula, number_ids=n.id))
                out.append(_sig(ctx, "equation_derived", span, 0.7, led.formula, number_ids=n.id))
            if "x" in led.formula and "/" not in led.formula and "+" not in led.formula:
                out.append(_sig(ctx, "equation_derived", span, 0.6, led.formula, number_ids=n.id))
        if has_stem(st, ("zusammen", "insgesamt", "macht", "gesamt")) and nums_here:
            out.append(
                _sig(
                    ctx,
                    "parts_sum_total",
                    [a + (find_stem(st, ("zusammen", "insgesamt", "macht", "gesamt")) or 0)],
                    0.75,
                    "total stated",
                    number_ids=nums_here[-1].id,
                )
            )
        if has_stem(st, ("zusammen", "gesamt")) and nums_here:
            out.append(_sig(ctx, "running_total", [a], 0.7, "total"))
    return out


def _dates(ctx: Ctx, idx: dict[str, int]) -> list[Signal]:
    out: list[Signal] = []
    dates = [n for n in ctx.speech.numbers if n.unit == "date"]
    toks = tokens(ctx.words)
    for n in dates:
        span = [idx[w] for w in n.word_ids if w in idx]
        if not span:
            continue
        before = toks[max(0, span[0] - 3) : span[0]]
        if has_stem(before, ("bis", "bestellschluss", "frist", "ende")):
            out.append(_sig(ctx, "date_deadline", span, 0.8, n.text, number_ids=n.id))
    for i in range(len(dates) - 1):
        grp = [d for d in dates[i : i + 3] if d.start - dates[i].start <= 20.0]
        if len(grp) >= 2:
            span = [idx[w] for w in grp[0].word_ids if w in idx]
            out.append(_sig(ctx, "dates_sequence", span, 0.7, f"{len(grp)} dates in sequence"))
    return out


def _blocks(ctx: Ctx, idx: dict[str, int]) -> list[Signal]:
    """Repeated block grammar (P3), product introductions and the block boundaries."""
    out: list[Signal] = []
    scenes = ctx.speech.scenes
    prefixes: dict[str, list[SpeechScene]] = defaultdict(list)
    for s in scenes:
        m = re.match(r"^(\D+?)\s*\d+\s*/\s*\d+", s.title)
        if m:
            prefixes[fold(m.group(1))].append(s)
    toks = tokens(ctx.words)
    sents = sentences(ctx.words)
    starts: dict[str, list[int]] = defaultdict(list)
    for a, b in sents:
        if b - a >= 2 and toks[a + 1] in _ORDINAL:
            starts[toks[a]].append(a)
    blocks: list[tuple[int, float]] = []
    for group in prefixes.values():
        if len(group) >= 3:
            for s in group:
                w = next((i for i, x in enumerate(ctx.words) if x.start >= s.start), None)
                if w is not None:
                    blocks.append((w, s.start))
    if not blocks:
        for group_starts in starts.values():
            if len(group_starts) >= 3:
                blocks.extend((i, ctx.words[i].start) for i in group_starts)
    for k, (w, _t) in enumerate(sorted(blocks)):
        out.append(
            _sig(
                ctx,
                "repeated_block_item_intro",
                [w],
                0.85,
                f"block {k + 1} of {len(blocks)}",
                block=str(k + 1),
                of=str(len(blocks)),
            )
        )
        out.append(_sig(ctx, "block_boundary", [w], 0.7, "block start"))
        out.append(_sig(ctx, "step_procedure", [w], 0.4, "block step"))
    if len(blocks) >= 3:
        first = min(blocks)[0]
        out.append(_sig(ctx, "structure_series", [first], 0.8, f"{len(blocks)} similar blocks"))
    # product introductions: the first time an entity name is spoken in a scene
    entities = sorted({f.entity for f in ctx.facts if f.entity}, key=len, reverse=True)
    seen: set[tuple[str, str | None]] = set()
    for e in entities:
        ph = [fold(p) for p in e.split()]
        for i in range(len(toks) - len(ph) + 1):
            if toks[i : i + len(ph)] == ph:
                scene = _scene_of(scenes, ctx.words[i].start)
                if (e, scene) in seen:
                    continue
                seen.add((e, scene))
                out.append(
                    _sig(ctx, "product_intro", list(range(i, i + len(ph))), 0.8, e, entity=e)
                )
                out.append(_sig(ctx, "object_named", [i], 0.5, e, entity=e))
                if scene is not None and any(s.scene_id == scene for s in scenes):
                    pass
    return out


def _structure(ctx: Ctx, idx: dict[str, int]) -> list[Signal]:
    """Scene openings, ends, topic shifts, idle-prone pauses and facts-driven group signals."""
    out: list[Signal] = []
    scenes = ctx.speech.scenes
    for k, s in enumerate(scenes):
        first = next((i for i, w in enumerate(ctx.words) if w.start >= s.start), None)
        last = next(
            (i for i in range(len(ctx.words) - 1, -1, -1) if ctx.words[i].end <= s.end), None
        )
        if first is not None:
            out.append(_sig(ctx, "scene_open", [first], 0.8 if k else 0.95, s.title or s.scene_id))
            if k:
                out.append(
                    _sig(
                        ctx,
                        "topic_shift",
                        [first],
                        0.65,
                        f"{scenes[k - 1].scene_id} -> {s.scene_id}",
                    )
                )
            if k == 0:
                out.append(_sig(ctx, "hook_frame", [first], 0.9, "first frame"))
        if last is not None:
            out.append(_sig(ctx, "scene_end", [last], 0.6, s.scene_id))
            if k == len(scenes) - 1:
                out.append(_sig(ctx, "scene_end_cta", [last], 0.8, "end of the video"))
    if ctx.speech.words and not scenes:
        out.append(_sig(ctx, "scene_open", [0], 0.9, "start"))
    # pauses after a sentence: gag silence
    toks_len = len(ctx.words)
    for i in range(toks_len - 1):
        gap = ctx.words[i + 1].start - ctx.words[i].end
        if 0.9 <= gap < 1.6:
            out.append(_sig(ctx, "silence_gag", [i], 0.5, f"{gap:.1f} s of silence"))
    return out


def _fact_groups(ctx: Ctx, idx: dict[str, int]) -> list[Signal]:
    """Signals that depend on the fact table: charts over items, matrices, two measures."""
    out: list[Signal] = []
    toks = tokens(ctx.words)
    entities = {f.entity for f in ctx.facts if f.entity}
    attrs: dict[str, set[str]] = defaultdict(set)
    for f in ctx.facts:
        if f.entity:
            attrs[f.entity].add(f.attribute)
    if len(entities) >= 3:
        full = [e for e, a in attrs.items() if len(a) >= 3]
        two = [
            e
            for e, a in attrs.items()
            if any("pro" in x.lower() for x in a) and len({x for x in a if "pro" in x.lower()}) >= 2
        ]
        entity_first: dict[str, int] = {}
        for e in entities:
            ph = [fold(p) for p in e.split()]
            for i in range(len(toks) - len(ph) + 1):
                if toks[i : i + len(ph)] == ph:
                    entity_first[e] = i
                    break
        spoken_all = len(entity_first) >= len(entities)
        last_first = max(entity_first.values()) if entity_first else 0
        for a, b in sentences(ctx.words):
            st = toks[a:b]
            if a <= last_first:
                continue
            if (
                has_stem(st, ("nebeneinander", "vergleich", "fuenf"))
                and has_stem(st, ("nebeneinander", "alle", "zusammen", "legst"))
                and len(full) >= 4
                and spoken_all
            ):
                out.append(
                    _sig(ctx, "multi_attribute_items", [a], 0.85, f"{len(full)} items x attributes")
                )
            if len(two) >= 3 and (
                has_stem(st, ("teppich", "bombette", "philosoph", "dichte", "wucht"))
            ):
                out.append(
                    _sig(
                        ctx,
                        "two_measures_per_item",
                        [
                            a
                            + (
                                find_stem(
                                    st, ("teppich", "bombette", "philosoph", "dichte", "wucht")
                                )
                                or 0
                            )
                        ],
                        0.8,
                        "two derived measures per item",
                    )
                )
        # one measure per item: an attribute spoken for >= 3 entities, then named again
        attr_names = {f.attribute for f in ctx.facts if f.entity}
        for attr in attr_names:
            vals = {f.value.normalize() for f in ctx.facts if f.attribute == attr}
            hits = [
                n
                for n in ctx.speech.numbers
                if n.value.normalize() in vals and n.unit not in _SKIP_UNITS
            ]
            if len(hits) >= 3 and attr.lower().startswith(("effekth", "preis", "brenn")):
                key = fold(attr)[:5]
                mention = next(
                    (
                        i
                        for i in range(idx[hits[2].word_ids[0]], len(toks))
                        if toks[i].startswith(key)
                    ),
                    None,
                )
                at = hits[-1]
                span = [idx[at.word_ids[0]]]
                out.append(
                    _sig(
                        ctx,
                        "one_measure_per_item_list",
                        span if mention is None else [mention],
                        0.6,
                        f"{attr} for {len(hits)} items",
                        attribute=attr,
                    )
                )
        # events over time: shots and seconds spoken next to each other
        shots = [n for n in ctx.speech.numbers if n.unit == "shots"]
        secs = [n for n in ctx.speech.numbers if n.unit == "s"]
        for sh in shots:
            near = [s for s in secs if abs(s.start - sh.start) <= 12.0]
            if near:
                span = [idx[w] for w in sh.word_ids if w in idx]
                out.append(
                    _sig(
                        ctx,
                        "events_over_time_rate",
                        span,
                        0.8,
                        f"{sh.text} over {near[0].text}",
                        number_ids=f"{sh.id},{near[0].id}",
                    )
                )
    return out


def _callbacks(ctx: Ctx, idx: dict[str, int], found: Sequence[Signal]) -> list[Signal]:
    """Motifs that return (callback) and forward references that pay off (P4, P5)."""
    out: list[Signal] = []
    toks = tokens(ctx.words)
    # motif: a rare content word or time that appears in scenes at least 60 s apart
    pos: dict[str, list[int]] = defaultdict(list)
    for i, t in enumerate(toks):
        if len(t) >= 6 and t not in ("batterie", "batterien", "dieses", "jahr", "lidl"):
            pos[t].append(i)
    for i, w in enumerate(ctx.words):
        if "4:30" in w.text or "04:30" in w.text:
            pos["#clock430"].append(i)
    for key, at in pos.items():
        if len(at) < 2:
            continue
        for a, b in pairwise(at):
            gap_s = ctx.words[b].start - ctx.words[a].end
            is_motif = key.startswith("#") or key in (
                "wecker",
                "spedition",
                "mitternacht",
                "schlange",
            )
            if gap_s >= 60.0 and is_motif:
                out.append(
                    _sig(
                        ctx,
                        "callback_payoff",
                        [b],
                        0.8,
                        f"'{key}' returns after {gap_s:.0f} s",
                        motif=key,
                    )
                )
    clocks = [x for x in found if x.id == "clock_motif"]
    for clk in clocks:
        if any(clk.start - c.end >= 60.0 for c in clocks):
            clk_i = idx.get(clk.word_ids[0])
            if clk_i is not None:
                out.append(
                    _sig(
                        ctx, "callback_payoff", [clk_i], 0.8, "clock motif returns", motif="#clock"
                    )
                )
    # forward-reference payoff: the content word after "gleich mehr" returns later
    for s in (s for s in found if s.id == "forward_reference"):
        i0 = idx.get(s.word_ids[0], 0)
        sent = next(((a, b) for a, b in sentences(ctx.words) if a <= i0 < b), None)
        if sent is None:
            continue
        cands = [
            toks[k]
            for k in range(sent[0], sent[1])
            if len(toks[k]) >= 6 and ctx.words[k].text[:1].isupper()
        ]
        for c in cands:
            returns = [
                k
                for k in range(sent[1], len(toks))
                if toks[k] == c and ctx.words[k].start - s.end >= 15.0
            ]
            if returns:
                out.append(
                    _sig(
                        ctx,
                        "callback_payoff",
                        [returns[0]],
                        0.8,
                        f"payoff of '{c}' announced at {s.start:.0f} s",
                        motif=c,
                        origin=s.word_ids[0],
                    )
                )
                break
    return out


def _asset_signals(ctx: Ctx) -> list[Signal]:
    """Whole-timeline facts about the material (one signal per scene where it can matter)."""
    out: list[Signal] = []
    a = ctx.assets
    if not ctx.words:
        return out
    scenes = ctx.speech.scenes or ()
    spans: list[tuple[float, float, str | None]] = [
        (s.start, s.end, s.scene_id) for s in scenes
    ] or [(ctx.words[0].start, ctx.words[-1].end, None)]
    for start, end, sid in spans:
        first = next((i for i, w in enumerate(ctx.words) if w.start >= start), None)
        if first is None:
            continue
        flags = (
            ("screen_recording_present", a.screen_recording),
            ("packshot_available", bool(a.packshots)),
            ("flyer_available", a.flyer or a.archive),
            ("reaction_clip_available", bool(a.reactions)),
            ("pointing_gesture", any(r.direction for r in a.reactions)),
        )
        for sig_id, ok in flags:
            if ok:
                ws = ctx.words[first]
                out.append(
                    Signal(
                        id=sig_id,
                        word_ids=(ws.id,),
                        start=start,
                        end=end,
                        strength=0.5,
                        evidence="asset inventory",
                        scene_id=sid,
                    )
                )
    return out


_PUNCH_MARKERS = ("nein", "hab bestellt")
_KEY_PHRASE = (
    "nur einmal",
    "gleiche",
    "genau",
    "wichtig",
    "achtung",
    "nicht mehr",
    "einzige",
    "ersten",
)
_FLAGSHIP = ("flaggschiff", "krone", "krönung", "topmodell", "spitzenreiter")
_HOME = (("nach", "hause"), ("an", "haustuer"), ("bis", "zur", "haustuer"), ("zu", "dir"))
_COMPOSITION = ("verbund", "rohre", "4er", "3er", "2er", "tubes")
_CONDITION_MET = (
    ("jede", "einzelne"),
    ("alle", "liegen"),
    ("schon", "darueber"),
    ("liegt", "darueber"),
)
_DIRECTION_RULES: tuple[tuple[tuple[str, ...], tuple[tuple[str, float], ...]], ...] = (
    (("wecker",), (("clock_motif", 0.8), ("gag_beat", 0.7))),
    (("scratch",), (("gag_beat", 0.9), ("silence_gag", 0.6), ("scene_open", 0.5))),
    (
        ("blick", "grins", "reaktion", "nick", "schulterzuck"),
        (("joke_punchline", 0.8), ("gag_beat", 0.7)),
    ),
    (("konto",), (("loading_gag", 0.8), ("joke_punchline", 0.6))),
    (("schnitt",), (("topic_shift", 0.6),)),
)


def _extras(ctx: Ctx, idx: dict[str, int]) -> list[Signal]:
    """Signals that follow from the other signals or from the script's stage directions."""
    out: list[Signal] = []
    toks = tokens(ctx.words)
    sents = sentences(ctx.words)
    for a, b in sents:
        st = toks[a:b]
        joined = " ".join(st)
        if any(m in joined for m in _KEY_PHRASE):
            out.append(_sig(ctx, "key_phrase_emphasis", [a], 0.5, "stressed phrase"))
        if has_stem(st, _FLAGSHIP):
            i = find_stem(st, _FLAGSHIP) or 0
            out.append(_sig(ctx, "flagship_title", [a + i], 0.85, st[i]))
            out.append(_sig(ctx, "speaker_title_phrase_with_matte", [a + i], 0.6, "title phrase"))
        for phrase in _HOME:
            at = find_phrase(st, phrase)
            if at is not None:
                out.append(_sig(ctx, "delivery_route", [a + at], 0.6, " ".join(phrase)))
                break
        if has_stem(st, _COMPOSITION):
            i = find_stem(st, _COMPOSITION) or 0
            out.append(_sig(ctx, "composition_claim", [a + i], 0.7, st[i]))
        for phrase in _CONDITION_MET:
            at = find_phrase(st, phrase)
            if at is not None:
                out.append(_sig(ctx, "condition_met", [a + at], 0.6, " ".join(phrase)))
                break
        if has_stem(st, ("gewinn",)):
            i = find_stem(st, ("gewinn",)) or 0
            out.append(_sig(ctx, "superlative", [a + i], 0.8, "winner named"))
            out.append(_sig(ctx, "ranking", [a + i], 0.8, "winner named"))
        if has_stem(st, ("dazwischen", "mittendrin", "mitte")):
            out.append(
                _sig(
                    ctx,
                    "ranking",
                    [a + (find_stem(st, ("dazwischen", "mittendrin", "mitte")) or 0)],
                    0.6,
                    "position named",
                )
            )
        first = st[0] if st else ""
        if first == "nein" and 3 <= len(st) <= 8:
            out.append(_sig(ctx, "inner_thought", [a], 0.55, "first-person aside"))
            out.append(_sig(ctx, "punchline", [a], 0.6, "gag line"))
        if has_stem(st, ("konto", "kontostand")):
            out.append(
                _sig(
                    ctx,
                    "loading_gag",
                    [a + (find_stem(st, ("konto", "kontostand")) or 0)],
                    0.6,
                    "account gag",
                )
            )
        if (
            has_stem(st, ("lidl", "nico"))
            and ctx.assets.logos
            and (has_stem(st, ("bei", "direkt", "zusammenarbeit", "von")) or a == sents[-1][0])
        ):
            out.append(
                _sig(
                    ctx,
                    "brand_logo_moment",
                    [a + (find_stem(st, ("lidl", "nico")) or 0)],
                    0.6,
                    "brand named",
                )
            )
        for k, t in enumerate(st):
            if t in ("fuenf", "vier", "drei", "sechs", "sieben") and a + k + 1 < len(toks):
                noun = toks[a + k + 1]
                ents = {f.entity for f in ctx.facts if f.entity}
                n = {"drei": 3, "vier": 4, "fuenf": 5, "sechs": 6, "sieben": 7}[t]
                if (
                    noun.startswith(("batterie", "produkt", "artikel", "neuheit"))
                    and len(ents) == n
                ):
                    out.append(
                        _sig(
                            ctx,
                            "product_intro",
                            [a + k, a + k + 1],
                            0.75,
                            f"{n} items announced",
                            entity="*",
                        )
                    )
                    out.append(_sig(ctx, "list_enumeration", [a + k], 0.7, f"{n} items announced"))
    # the first sentence of a scene is a title phrase when it is short
    for sc in ctx.speech.scenes:
        first_sent = next(((a, b) for a, b in sents if ctx.words[a].start >= sc.start), None)
        if first_sent is None:
            continue
        a, b = first_sent
        if b - a <= 9:
            out.append(_sig(ctx, "title_phrase", [a], 0.6, "short opening line"))
        out.append(_sig(ctx, "speaker_title_phrase_with_matte", [a], 0.45, "opening line"))
        if ctx.assets.fireworks_background:
            out.append(_sig(ctx, "footage_plus_title_word", [a], 0.45, "background footage exists"))
    # directions of the script: reaction and gag cues placed on the speech
    idx_by_id = idx
    for d in ctx.speech.directions:
        if d.after_word_id is None or d.after_word_id not in idx_by_id:
            continue
        i = idx_by_id[d.after_word_id]
        low = fold(d.text)
        for keys, sigs in _DIRECTION_RULES:
            if any(k in low for k in keys):
                for sid, strength in sigs:
                    out.append(_sig(ctx, sid, [i], strength, f"direction: {d.text}"))
    return out


def _implied(found: Sequence[Signal]) -> list[Signal]:
    rules: dict[str, tuple[str, ...]] = {
        "two_state_contrast": ("versus_comparison",),
        "joke_punchline": ("punchline",),
        "multi_attribute_items": ("list_enumeration", "price_list"),
        "savings_claim": (),
    }
    have = {(s.id, s.word_ids) for s in found}
    out: list[Signal] = []
    for s in found:
        for target in rules.get(s.id, ()):
            if (target, s.word_ids) not in have:
                out.append(
                    Signal(
                        id=target,
                        word_ids=s.word_ids,
                        start=s.start,
                        end=s.end,
                        strength=round(s.strength * 0.9, 3),
                        evidence=f"implied by {s.id}: {s.evidence}",
                        scene_id=s.scene_id,
                        params=s.params,
                    )
                )
    return out


Detector = Callable[[Ctx, dict[str, int]], list[Signal]]
_DETECTORS: tuple[Detector, ...] = (
    _numbers,
    _sentence_signals,
    _dates,
    _blocks,
    _structure,
    _fact_groups,
    _extras,
)


def detect_signals(ctx: Ctx) -> list[Signal]:
    idx = _word_index(ctx)
    found: list[Signal] = []
    for det in _DETECTORS:
        found.extend(det(ctx, idx))
    found.extend(_callbacks(ctx, idx, found))
    found.extend(_asset_signals(ctx))
    found.extend(_implied(found))
    found.sort(key=lambda s: (s.start, s.id))
    return found


def numbers_by_id(numbers: Sequence[SpeechNumber]) -> dict[str, SpeechNumber]:
    return {n.id: n for n in numbers}


def decimal_of(value: str) -> Decimal:
    return Decimal(value)
