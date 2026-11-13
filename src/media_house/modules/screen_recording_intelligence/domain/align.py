"""Align narration steps with UI events: monotonic, so step 3 never lands before step 2."""

from collections.abc import Sequence
from difflib import SequenceMatcher

from media_house.modules.screen_recording_intelligence.domain.model import (
    EventKind,
    NarrationStep,
    SyncPoint,
    UiEvent,
)

_KIND_WORDS: tuple[tuple[tuple[str, ...], EventKind], ...] = (
    (("oeffn", "öffn", "gehe", "seite", "link", "url", "adress"), EventKind.NAVIGATE),
    (("klick", "waehl", "wähl", "anklick", "tipp", "leg", "button", "warenkorb"), EventKind.CLICK),
    (("scroll", "runter", "unten", "weiter"), EventKind.SCROLL),
    (("such", "eingeb", "schreib", "tipp"), EventKind.TYPE),
    (("lad",), EventKind.LOAD),
)
_SKIP_STEP = 0.9
_SKIP_EVENT = 0.12
_MIN_SIM = 0.15


def infer_kind(text: str) -> EventKind | None:
    low = text.casefold()
    for stems, kind in _KIND_WORDS:
        if any(s in low for s in stems):
            return kind
    return None


def _text_sim(step: str, event: str) -> float:
    a = {w for w in step.casefold().split() if len(w) > 3}
    b = {w for w in event.casefold().replace("|", " ").split() if len(w) > 3}
    if not a or not b:
        return 0.0
    best = [max(SequenceMatcher(None, x, y).ratio() for y in b) for x in a]
    return sum(1 for r in best if r >= 0.8) / len(a)


def similarity(step: NarrationStep, event: UiEvent) -> float:
    hint = infer_kind(step.kind_hint or step.text)
    kind = 1.0 if hint is not None and hint == event.kind else 0.0
    return round(0.6 * _text_sim(step.text, event.text) + 0.4 * kind, 3)


def align(
    steps: Sequence[NarrationStep], events: Sequence[UiEvent], *, lead_s: float = 0.0
) -> tuple[tuple[SyncPoint, ...], tuple[str, ...]]:
    """Dynamic-programming alignment. Returns sync points and the steps nothing matched."""
    evs = [e for e in events if e.kind != EventKind.DEAD]
    n, m = len(steps), len(evs)
    inf = float("inf")
    cost = [[inf] * (m + 1) for _ in range(n + 1)]
    back = [[""] * (m + 1) for _ in range(n + 1)]
    cost[0][0] = 0.0
    sims = [[similarity(steps[i], evs[j]) for j in range(m)] for i in range(n)]
    for i in range(n + 1):
        for j in range(m + 1):
            c = cost[i][j]
            if c == inf:
                continue
            if i < n and c + _SKIP_STEP < cost[i + 1][j]:
                cost[i + 1][j] = c + _SKIP_STEP
                back[i + 1][j] = "s"
            if j < m and c + _SKIP_EVENT < cost[i][j + 1]:
                cost[i][j + 1] = c + _SKIP_EVENT
                back[i][j + 1] = "e"
            if i < n and j < m:
                step_cost = 1.0 - sims[i][j]
                if c + step_cost < cost[i + 1][j + 1]:
                    cost[i + 1][j + 1] = c + step_cost
                    back[i + 1][j + 1] = "m"
    pairs: list[tuple[int, int]] = []
    i, j = n, m
    while i > 0 or j > 0:
        b = back[i][j]
        if b == "m":
            i, j = i - 1, j - 1
            pairs.append((i, j))
        elif b == "s":
            i -= 1
        elif b == "e":
            j -= 1
        else:
            break
    pairs.reverse()
    sync: list[SyncPoint] = []
    matched: set[int] = set()
    for si, ej in pairs:
        if sims[si][ej] < _MIN_SIM:
            continue
        matched.add(si)
        sync.append(
            SyncPoint(
                step_id=steps[si].id,
                event_id=evs[ej].id,
                rec_t=evs[ej].t0,
                timeline_t=round(steps[si].start + lead_s, 3),
                similarity=sims[si][ej],
            )
        )
    unmatched = tuple(s.id for k, s in enumerate(steps) if k not in matched)
    return tuple(sync), unmatched
