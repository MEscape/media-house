"""Align the script's words with the recognised words.

Both sides become *units*: a number (however it is written or spoken) is one unit keyed by its
value, so ``neunundsiebzig neunundneunzig Euro`` meets ``79,99 Euro``. Exact runs are anchored with
a sequence matcher, the gaps between anchors are aligned by a small edit-distance pass in which a
spelling close to the script's counts as a near match (a likely mis-hearing). Pure, deterministic.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher
from enum import StrEnum

from media_house.modules.spoken_truth.domain.numbers import extract_mentions, fold

#: The longest gap (script units x spoken units) given a full edit-distance pass.
_MAX_GAP_CELLS = 160_000
_NEAR = 0.5
_GAP_COST = 1.0
_FAR_SUB_COST = 1.4
_OPTIONAL_GAP_COST = 0.2
_OPTIONAL_SUB_PENALTY = 0.8


@dataclass(frozen=True, slots=True)
class Unit:
    """One comparable unit: a word, or a whole number."""

    key: str
    #: Token indexes ``[start, end)`` in the original token list.
    start: int
    end: int
    text: str
    is_number: bool = False
    value: str = ""
    #: The script marks it droppable (slot, optional block): cheap to leave out, dear to match.
    optional: bool = False


class Op(StrEnum):
    MATCH = "match"
    NEAR = "near"
    SUB = "sub"
    DEL = "del"
    INS = "ins"


@dataclass(frozen=True, slots=True)
class Step:
    op: Op
    #: Index into the script units (``None`` for an insertion).
    s: int | None
    #: Index into the spoken units (``None`` for a deletion).
    a: int | None
    similarity: float = 0.0


def to_units(tokens: Sequence[str], optional: Sequence[bool] | None = None) -> list[Unit]:
    mentions = {m.start: m for m in extract_mentions(tokens)}
    units: list[Unit] = []
    i = 0
    while i < len(tokens):
        m = mentions.get(i)
        if m is not None:
            units.append(
                Unit(
                    key=f"#{m.value.normalize():f}",
                    start=m.start,
                    end=m.end,
                    text=" ".join(tokens[m.start : m.end]),
                    is_number=True,
                    value=f"{m.value.normalize():f}",
                    optional=_all_optional(optional, m.start, m.end),
                )
            )
            i = m.end
            continue
        f = fold(tokens[i])
        if f:
            units.append(
                Unit(
                    key=f,
                    start=i,
                    end=i + 1,
                    text=tokens[i],
                    optional=_all_optional(optional, i, i + 1),
                )
            )
        i += 1
    return units


def _all_optional(optional: Sequence[bool] | None, start: int, end: int) -> bool:
    return optional is not None and all(optional[start:end])


def _sim(a: Unit, b: Unit) -> float:
    if a.key == b.key:
        return 1.0
    if a.is_number or b.is_number:
        return 0.0
    return SequenceMatcher(None, a.key, b.key).ratio()


def _align_gap(script: Sequence[Unit], spoken: Sequence[Unit], s0: int, a0: int) -> list[Step]:
    n, m = len(script), len(spoken)
    if n == 0:
        return [Step(Op.INS, None, a0 + j) for j in range(m)]
    if m == 0:
        return [Step(Op.DEL, s0 + i, None) for i in range(n)]
    if n * m > _MAX_GAP_CELLS:
        return [Step(Op.DEL, s0 + i, None) for i in range(n)] + [
            Step(Op.INS, None, a0 + j) for j in range(m)
        ]
    sims = [[_sim(script[i], spoken[j]) for j in range(m)] for i in range(n)]
    inf = float("inf")
    cost = [[inf] * (m + 1) for _ in range(n + 1)]
    back: list[list[str]] = [[""] * (m + 1) for _ in range(n + 1)]
    cost[0][0] = 0.0
    for i in range(n + 1):
        for j in range(m + 1):
            c = cost[i][j]
            if c == inf:
                continue
            del_cost = _OPTIONAL_GAP_COST if i < n and script[i].optional else _GAP_COST
            if i < n and c + del_cost < cost[i + 1][j]:
                cost[i + 1][j] = c + del_cost
                back[i + 1][j] = "d"
            if j < m and c + _GAP_COST < cost[i][j + 1]:
                cost[i][j + 1] = c + _GAP_COST
                back[i][j + 1] = "i"
            if i < n and j < m:
                sim = sims[i][j]
                sub = (1.0 - sim) if sim >= _NEAR else _FAR_SUB_COST
                if script[i].optional:
                    sub += _OPTIONAL_SUB_PENALTY
                if c + sub < cost[i + 1][j + 1]:
                    cost[i + 1][j + 1] = c + sub
                    back[i + 1][j + 1] = "s"
    steps: list[Step] = []
    i, j = n, m
    while i > 0 or j > 0:
        b = back[i][j]
        if b == "s":
            i, j = i - 1, j - 1
            sim = sims[i][j]
            op = Op.MATCH if sim >= 1.0 else Op.NEAR if sim >= _NEAR else Op.SUB
            steps.append(Step(op, s0 + i, a0 + j, sim))
        elif b == "d":
            i -= 1
            steps.append(Step(Op.DEL, s0 + i, None))
        else:
            j -= 1
            steps.append(Step(Op.INS, None, a0 + j))
    steps.reverse()
    return steps


def align(script: Sequence[Unit], spoken: Sequence[Unit]) -> list[Step]:
    blocks = SequenceMatcher(
        None, [u.key for u in script], [u.key for u in spoken], autojunk=False
    ).get_matching_blocks()
    steps: list[Step] = []
    si = ai = 0
    for blk in blocks:
        steps.extend(_align_gap(script[si : blk.a], spoken[ai : blk.b], si, ai))
        for k in range(blk.size):
            steps.append(Step(Op.MATCH, blk.a + k, blk.b + k, 1.0))
        si, ai = blk.a + blk.size, blk.b + blk.size
    return steps
