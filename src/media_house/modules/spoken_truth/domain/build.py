"""Build a ``SpokenTruth`` from recognised words, optionally a script and a fact table.

Rules (prompt v3, section 4.1):
* the recognised words are never overwritten by the script;
* where the script differs, the difference is classified (minor, substitution, likely mis-hearing,
  omission, insertion, reorder, retake) and every number that differs is a ``NumberConflict``;
* scene boundaries are re-derived from the speech (the script's windows are priors only);
* a scene the recording does not contain is reported as absent, not as hundreds of omissions.
"""

from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from itertools import pairwise

from media_house.modules.spoken_truth.domain.align import Op, Step, Unit, align, to_units
from media_house.modules.spoken_truth.domain.model import (
    Direction,
    DirectionAnchor,
    Divergence,
    DivergenceKind,
    Fact,
    MentionSource,
    NumberConflict,
    NumberMention,
    NumberStatus,
    Pause,
    PauseKind,
    SceneSpan,
    ScriptScene,
    ScriptToken,
    SpokenTruth,
    SpokenWord,
)
from media_house.modules.spoken_truth.domain.numbers import extract_mentions, fold

_FILLERS = frozenset({"aeh", "aehm", "ah", "ahm", "hm", "hmm", "also", "halt", "ja", "na", "ne"})
_BREATH = 0.25
_PAUSE = 0.6
_SCENE_GAP = 1.5
_ABSENT_SCENE = 0.2
_VOICED_GAP = 0.6
_RETAKE_MIN_WORDS = 3
_RETAKE_WINDOW = 8


@dataclass(frozen=True, slots=True)
class RawWord:
    text: str
    start: float
    end: float
    confidence: float | None = None


def word_id(index: int) -> str:
    return f"w{index + 1:04d}"


def build_spoken_truth(
    source_id: str,
    raw: Sequence[RawWord],
    *,
    scenes: Sequence[ScriptScene] = (),
    script_tokens: Sequence[ScriptToken] = (),
    facts: Sequence[Fact] = (),
    directions: Sequence[Direction] = (),
    cut_pause: float = 0.5,
) -> SpokenTruth:
    words = tuple(
        SpokenWord(word_id(i), w.text, round(w.start, 3), round(w.end, 3), w.confidence)
        for i, w in enumerate(raw)
    )
    pauses = _pauses(words)
    cuts = tuple(round((p.start + p.end) / 2, 3) for p in pauses if p.end - p.start >= cut_pause)
    spoken_units = to_units([w.text for w in words])
    mentions = _spoken_mentions(words, spoken_units, facts)
    if not script_tokens:
        return SpokenTruth(
            source_id=source_id,
            words=words,
            numbers=tuple(mentions),
            pauses=pauses,
            cut_points=cuts,
            speech_rate=_rate(words),
            script_present=False,
        )
    script_units = to_units([t.text for t in script_tokens], [t.optional for t in script_tokens])
    steps = align(script_units, spoken_units)
    return _assemble(
        source_id,
        words,
        pauses,
        cuts,
        scenes,
        script_tokens,
        script_units,
        spoken_units,
        steps,
        mentions,
        facts,
        directions,
    )


def _pauses(words: Sequence[SpokenWord]) -> tuple[Pause, ...]:
    out: list[Pause] = []
    for a, b in pairwise(words):
        gap = b.start - a.end
        if gap >= _BREATH:
            kind = (
                PauseKind.SCENE_GAP
                if gap >= _SCENE_GAP
                else PauseKind.PAUSE
                if gap >= _PAUSE
                else PauseKind.BREATH
            )
            out.append(Pause(round(a.end, 3), round(b.start, 3), kind, a.id))
    return tuple(out)


def _rate(words: Sequence[SpokenWord]) -> float:
    if len(words) < 2:
        return 0.0
    voiced = 0.0
    for a, b in pairwise(words):
        voiced += min(b.start - a.start, a.end - a.start + _VOICED_GAP)
    voiced += words[-1].end - words[-1].start
    return round(len(words) / voiced, 3) if voiced > 0 else 0.0


def _spoken_mentions(
    words: Sequence[SpokenWord], units: Sequence[Unit], facts: Sequence[Fact]
) -> list[NumberMention]:
    by_value: dict[Decimal, str] = {}
    for f in facts:
        by_value.setdefault(f.value.normalize(), f.label)
    out: list[NumberMention] = []
    for k, u in enumerate(u for u in units if u.is_number):
        ws = words[u.start : u.end]
        value = Decimal(u.value)
        label = by_value.get(value.normalize(), "")
        out.append(
            NumberMention(
                id=f"n{k + 1:03d}",
                source=MentionSource.SPEECH,
                text=u.text,
                value=value,
                unit=_unit_of(u.text),
                scene_id=None,
                word_ids=tuple(w.id for w in ws),
                start=ws[0].start,
                end=ws[-1].end,
                status=NumberStatus.VERIFIED if label else NumberStatus.UNVERIFIED,
                fact=label,
            )
        )
    return out


def _unit_of(text: str) -> str:
    ms = extract_mentions(text.split())
    return ms[0].unit if ms else ""


def _assemble(
    source_id: str,
    words: tuple[SpokenWord, ...],
    pauses: tuple[Pause, ...],
    cuts: tuple[float, ...],
    scenes: Sequence[ScriptScene],
    stoks: Sequence[ScriptToken],
    sunits: Sequence[Unit],
    aunits: Sequence[Unit],
    steps: list[Step],
    mentions: list[NumberMention],
    facts: Sequence[Fact],
    directions: Sequence[Direction] = (),
) -> SpokenTruth:
    def scene_of_unit(si: int) -> str:
        return stoks[sunits[si].start].scene_id

    def unit_optional(si: int) -> bool:
        return all(t.optional for t in stoks[sunits[si].start : sunits[si].end])

    # --- scene coverage and spans -----------------------------------------------------------
    matched_by_scene: dict[str, list[int]] = defaultdict(list)  # spoken unit indexes
    kept_by_scene: dict[str, int] = defaultdict(int)
    total_by_scene: dict[str, int] = defaultdict(int)
    all_by_scene: dict[str, int] = defaultdict(int)
    kept_all_by_scene: dict[str, int] = defaultdict(int)
    for si in range(len(sunits)):
        all_by_scene[scene_of_unit(si)] += 1
        if not unit_optional(si):
            total_by_scene[scene_of_unit(si)] += 1
    for st in steps:
        if st.s is not None and st.a is not None and st.op in (Op.MATCH, Op.NEAR, Op.SUB):
            sc = scene_of_unit(st.s)
            matched_by_scene[sc].append(st.a)
            if st.op != Op.SUB:
                kept_all_by_scene[sc] += 1
                if not unit_optional(st.s):
                    kept_by_scene[sc] += 1
    # a scene that is optional as a whole counts every word once it is present
    for sid, n_all in all_by_scene.items():
        if total_by_scene.get(sid, 0) == 0:
            total_by_scene[sid] = n_all
            kept_by_scene[sid] = kept_all_by_scene[sid]
    info = {s.scene_id: s for s in scenes}
    spans: list[SceneSpan] = []
    absent: set[str] = set()
    for sid in dict.fromkeys(t.scene_id for t in stoks):
        idxs = matched_by_scene.get(sid, [])
        total = total_by_scene.get(sid, 0)
        cov = (kept_by_scene.get(sid, 0) / total) if total else 0.0
        if not idxs or cov < _ABSENT_SCENE:
            absent.add(sid)
            continue
        a_units = sorted(idxs)
        first = words[aunits[a_units[0]].start]
        last = words[aunits[a_units[-1]].end - 1]
        sinfo = info.get(sid)
        spans.append(
            SceneSpan(
                scene_id=sid,
                title=sinfo.title if sinfo else "",
                start=first.start,
                end=last.end,
                first_word_id=first.id,
                last_word_id=last.id,
                coverage=round(cov, 3),
                optional=bool(sinfo and sinfo.optional),
                prior_start=sinfo.prior_start if sinfo else None,
                prior_end=sinfo.prior_end if sinfo else None,
            )
        )
    spans.sort(key=lambda s: s.start)

    # --- divergences ---------------------------------------------------------------------------
    divs: list[Divergence] = []
    conflicts: list[NumberConflict] = []
    fact_values = {f.value.normalize() for f in facts}

    def span_of(a_idx: Sequence[int]) -> tuple[float, float, tuple[str, ...]]:
        ids: list[str] = []
        for a in a_idx:
            ids.extend(w.id for w in words[aunits[a].start : aunits[a].end])
        first = words[aunits[a_idx[0]].start]
        last = words[aunits[a_idx[-1]].end - 1]
        return first.start, last.end, tuple(ids)

    def near_time(a_hint: int | None) -> tuple[float, float]:
        if a_hint is None or not aunits:
            return (0.0, 0.0)
        a_hint = min(max(a_hint, 0), len(aunits) - 1)
        w = words[aunits[a_hint].start]
        return w.start, w.end

    last_a = -1
    pending_del: list[Step] = []
    pending_ins: list[Step] = []

    def flush() -> None:
        nonlocal pending_del, pending_ins
        if not pending_del and not pending_ins:
            return
        divs_from_group(pending_del, pending_ins, last_a)
        pending_del, pending_ins = [], []

    def divs_from_group(dels: list[Step], inss: list[Step], anchor: int) -> None:
        # words of scenes this recording does not contain were never meant to be said here
        sids = [d.s for d in dels if d.s is not None and scene_of_unit(d.s) not in absent]
        scene = scene_of_unit(sids[0]) if sids else None
        if not sids and not any(i.a is not None for i in inss):
            return
        dropped = [i for i in sids if unit_optional(i)]
        sids = [i for i in sids if not unit_optional(i)]
        if dropped:
            t0, t1 = near_time(anchor)
            divs.append(
                _div(
                    len(divs),
                    DivergenceKind.OPTIONAL_DROPPED,
                    scene_of_unit(dropped[0]),
                    " ".join(sunits[i].text for i in dropped),
                    "",
                    (),
                    t0,
                    t1,
                    False,
                )
            )
        if not sids and not inss:
            return
        s_text = " ".join(sunits[i].text for i in sids)
        a_idx = [i.a for i in inss if i.a is not None]
        a_text = " ".join(aunits[i].text for i in a_idx)
        number_related = any(sunits[i].is_number for i in sids) or any(
            aunits[i].is_number for i in a_idx
        )
        if sids and not a_idx:
            kind = DivergenceKind.OMISSION
            t0, t1 = near_time(anchor)
            divs.append(_div(len(divs), kind, scene, s_text, "", (), t0, t1, number_related))
            if number_related and kind == DivergenceKind.OMISSION:
                for i in sids:
                    if sunits[i].is_number:
                        conflicts.append(
                            _conflict(
                                len(conflicts),
                                None,
                                sunits[i],
                                scene,
                                "number in the script was not said",
                            )
                        )
            return
        if a_idx and not sids:
            t0, t1, ids = span_of(a_idx)
            keys = [aunits[i].key for i in a_idx]
            if all(k in _FILLERS for k in keys):
                kind = DivergenceKind.MINOR
            elif _is_retake(keys, aunits, a_idx):
                kind = DivergenceKind.RETAKE
            else:
                kind = DivergenceKind.INSERTION
            sc = scene_hint(anchor)
            divs.append(_div(len(divs), kind, sc, "", a_text, ids, t0, t1, number_related))
            if number_related and kind == DivergenceKind.INSERTION:
                for i in a_idx:
                    u = aunits[i]
                    if u.is_number and Decimal(u.value).normalize() not in fact_values:
                        conflicts.append(
                            _conflict(
                                len(conflicts),
                                u,
                                None,
                                sc,
                                "spoken number that is neither in the script nor in the facts",
                                words,
                            )
                        )
            return
        # a mix: if the keys are the same set in another order it is a reorder
        t0, t1, ids = span_of(a_idx)
        if sorted(sunits[i].key for i in sids) == sorted(aunits[i].key for i in a_idx):
            kind = DivergenceKind.REORDER
        else:
            kind = DivergenceKind.SUBSTITUTION
        divs.append(_div(len(divs), kind, scene, s_text, a_text, ids, t0, t1, number_related))
        if number_related:
            snum = [sunits[i] for i in sids if sunits[i].is_number]
            anum = [aunits[i] for i in a_idx if aunits[i].is_number]
            for k in range(max(len(snum), len(anum))):
                s_u = snum[k] if k < len(snum) else None
                a_u = anum[k] if k < len(anum) else None
                if s_u is not None and a_u is not None and s_u.value == a_u.value:
                    continue
                conflicts.append(
                    _conflict(
                        len(conflicts), a_u, s_u, scene, "spoken and written number differ", words
                    )
                )

    def scene_hint(anchor: int) -> str | None:
        for st in reversed(steps):
            if st.s is not None and st.a is not None and st.a <= anchor:
                return scene_of_unit(st.s)
        return None

    for st in _split_optional(steps, unit_optional):
        if st.op == Op.DEL:
            pending_del.append(st)
            continue
        if st.op == Op.INS:
            pending_ins.append(st)
            continue
        if st.op in (Op.SUB, Op.NEAR):
            # a substitution is a del + ins pair; near = likely misheard
            if st.s is None or st.a is None:
                continue
            flush()
            sc = scene_of_unit(st.s)
            if sc in absent:
                last_a = st.a
                continue
            s_u, a_u = sunits[st.s], aunits[st.a]
            t0, t1, ids = span_of([st.a])
            num = s_u.is_number or a_u.is_number
            low_conf = _low_confidence(words, a_u)
            if st.op == Op.NEAR and st.similarity >= 0.8 and not num:
                kind = DivergenceKind.MINOR
            elif st.op == Op.NEAR or (low_conf and st.similarity >= 0.4 and not num):
                kind = DivergenceKind.ASR_UNCERTAIN
            else:
                kind = DivergenceKind.SUBSTITUTION
            divs.append(
                _div(
                    len(divs),
                    kind,
                    sc,
                    s_u.text,
                    a_u.text,
                    ids,
                    t0,
                    t1,
                    num,
                    note="likely a recognition error"
                    if kind == DivergenceKind.ASR_UNCERTAIN
                    else "",
                )
            )
            if num and s_u.value != a_u.value:
                conflicts.append(
                    _conflict(
                        len(conflicts), a_u, s_u, sc, "spoken and written number differ", words
                    )
                )
            last_a = st.a
            continue
        flush()
        last_a = st.a if st.a is not None else last_a
    flush()

    numbers = _link_numbers(mentions, spans, words, stoks, sunits, conflicts)
    anchors = _place_directions(directions, steps, stoks, sunits, aunits, words, absent)
    return SpokenTruth(
        source_id=source_id,
        words=words,
        scenes=tuple(spans),
        divergences=tuple(divs),
        numbers=tuple(numbers),
        conflicts=tuple(conflicts),
        pauses=pauses,
        cut_points=cuts,
        speech_rate=_rate(words),
        script_present=True,
        directions=anchors,
        notes=tuple(f"scene {sid} is not in this recording" for sid in sorted(absent)),
    )


def _place_directions(
    directions: Sequence[Direction],
    steps: Sequence[Step],
    stoks: Sequence[ScriptToken],
    sunits: Sequence[Unit],
    aunits: Sequence[Unit],
    words: Sequence[SpokenWord],
    absent: set[str],
) -> tuple[DirectionAnchor, ...]:
    """Put each direction right after the last script word that was really heard before it."""
    heard: list[tuple[int, int]] = []  # (script token end index, last spoken word index)
    for st in steps:
        if st.s is not None and st.a is not None and st.op in (Op.MATCH, Op.NEAR):
            heard.append((sunits[st.s].end, aunits[st.a].end - 1))
    out: list[DirectionAnchor] = []
    for d in directions:
        if d.scene_id in absent:
            continue
        prior = [h for h in heard if h[0] <= d.at_token]
        if prior:
            w = words[prior[-1][1]]
            out.append(DirectionAnchor(d.scene_id, d.text, w.id, w.end))
    return tuple(out)


def _split_optional(steps: Sequence[Step], optional: Callable[[int], bool]) -> list[Step]:
    """A droppable script unit is never substituted: it was left out, something else was said."""
    out: list[Step] = []
    for st in steps:
        if st.op in (Op.SUB, Op.NEAR) and st.s is not None and st.a is not None and optional(st.s):
            out.append(Step(Op.DEL, st.s, None))
            out.append(Step(Op.INS, None, st.a))
        else:
            out.append(st)
    return out


def _low_confidence(words: Sequence[SpokenWord], u: Unit) -> bool:
    cs = [w.confidence for w in words[u.start : u.end] if w.confidence is not None]
    return bool(cs) and min(cs) < 0.5


def _is_retake(keys: Sequence[str], aunits: Sequence[Unit], idx: Sequence[int]) -> bool:
    if len(keys) < _RETAKE_MIN_WORDS:
        return False
    lo, hi = idx[0], idx[-1]
    window = [
        u.key
        for u in aunits[
            max(0, lo - _RETAKE_WINDOW - len(keys)) : hi + 1 + _RETAKE_WINDOW + len(keys)
        ]
    ]
    joined = " ".join(window)
    return joined.count(" ".join(keys)) >= 2


def _div(
    n: int,
    kind: DivergenceKind,
    scene: str | None,
    script_text: str,
    spoken_text: str,
    ids: tuple[str, ...],
    start: float,
    end: float,
    number: bool,
    note: str = "",
) -> Divergence:
    return Divergence(
        id=f"d{n + 1:03d}",
        kind=kind,
        scene_id=scene,
        script_text=script_text,
        spoken_text=spoken_text,
        word_ids=ids,
        start=start,
        end=end,
        number_related=number,
        note=note,
    )


def _mention_of(
    u: Unit, source: MentionSource, scene: str | None, words: Sequence[SpokenWord] | None
) -> NumberMention:
    ws = words[u.start : u.end] if words is not None else ()
    return NumberMention(
        id=f"c{source.value[:2]}{u.start}",
        source=source,
        text=u.text,
        value=Decimal(u.value),
        unit=_unit_of(u.text),
        scene_id=scene,
        word_ids=tuple(w.id for w in ws),
        start=ws[0].start if ws else None,
        end=ws[-1].end if ws else None,
        status=NumberStatus.CONFLICT,
    )


def _conflict(
    n: int,
    spoken: Unit | None,
    script: Unit | None,
    scene: str | None,
    reason: str,
    words: Sequence[SpokenWord] | None = None,
) -> NumberConflict:
    return NumberConflict(
        id=f"nc{n + 1:03d}",
        spoken=(
            _mention_of(spoken, MentionSource.SPEECH, scene, words)
            if spoken is not None and spoken.is_number
            else None
        ),
        script=(
            _mention_of(script, MentionSource.SCRIPT, scene, None)
            if script is not None and script.is_number
            else None
        ),
        reason=reason,
        scene_id=scene,
    )


def _link_numbers(
    mentions: list[NumberMention],
    spans: Sequence[SceneSpan],
    words: Sequence[SpokenWord],
    stoks: Sequence[ScriptToken],
    sunits: Sequence[Unit],
    conflicts: Sequence[NumberConflict],
) -> list[NumberMention]:
    conflict_words = {w for c in conflicts if c.spoken is not None for w in c.spoken.word_ids}
    out: list[NumberMention] = []
    for m in mentions:
        scene = next(
            (s.scene_id for s in spans if m.start is not None and s.start <= m.start <= s.end), None
        )
        status = NumberStatus.CONFLICT if set(m.word_ids) & conflict_words else m.status
        out.append(
            NumberMention(
                id=m.id,
                source=m.source,
                text=m.text,
                value=m.value,
                unit=m.unit,
                scene_id=scene,
                word_ids=m.word_ids,
                start=m.start,
                end=m.end,
                status=status,
                fact=m.fact,
            )
        )
    return out


def filler(word: str) -> bool:
    return fold(word) in _FILLERS
