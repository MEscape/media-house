"""Use case: choose overlay effects for the spoken sentences of an edit (``domain/fx_select``).

The application only adds what the pure domain cannot do itself: the sentence vectors (through
the ``TextEmbedder`` port, structurally the Content Intelligence ``TextEncoder``) and the catalog
(through ``FxCatalogSource``). Without an embedder the context analysis runs on the lexical and
numeric cues alone (graceful degradation, said in the result).
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from media_house.modules.vfx_engine.domain.fx_select import (
    FX_STYLES,
    PROTOTYPES,
    FxContext,
    FxDecision,
    FxElement,
    FxRejected,
    FxSentence,
    decide,
    moments,
)
from media_house.shared.concurrency import CancellationToken


class TextEmbedder(Protocol):
    """Short texts to sentence vectors (the Content Intelligence ``TextEncoder`` fits)."""

    def unavailable(self) -> str | None: ...

    def embed(self, texts: list[str], cancellation: CancellationToken) -> list[list[float]]: ...


class FxCatalogSource(Protocol):
    def elements(self) -> tuple[FxElement, ...]: ...


@dataclass(frozen=True, slots=True)
class PlanFxCommand:
    sentences: tuple[FxSentence, ...]
    style: str
    context: FxContext
    available_parts: frozenset[str]
    total_seconds: float


@dataclass(frozen=True, slots=True)
class FxPlan:
    decisions: tuple[FxDecision, ...]
    rejected: tuple[FxRejected, ...]
    #: "semantic+cues" or "cues only (<why>)"
    analysis: str


def _unit(v: Sequence[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def _cos(a: Sequence[float], b: Sequence[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=False))


class PlanFx:
    def __init__(self, catalog: FxCatalogSource, embedder: TextEmbedder | None) -> None:
        self._catalog = catalog
        self._embedder = embedder

    def execute(self, cmd: PlanFxCommand, cancellation: CancellationToken) -> FxPlan:
        style = FX_STYLES.get(cmd.style, FX_STYLES["off"])
        elements = self._catalog.elements()
        texts = [s.text for s in cmd.sentences]
        similarity: list[Mapping[str, float]] = [{} for _ in texts]
        element_sim: dict[tuple[int, str], float] = {}
        why = self._embedder.unavailable() if self._embedder is not None else "no embedder"
        if why is None and texts and self._embedder is not None:
            protos = [(intent, p) for intent, ps in PROTOTYPES.items() for p in ps]
            vecs = [
                _unit(v)
                for v in self._embedder.embed(
                    texts + [p for _, p in protos] + [e.description for e in elements],
                    cancellation,
                )
            ]
            sent, proto, desc = (
                vecs[: len(texts)],
                vecs[len(texts) : len(texts) + len(protos)],
                vecs[len(texts) + len(protos) :],
            )
            for i, v in enumerate(sent):
                best: dict[str, float] = {}
                for (intent, _), pv in zip(protos, proto, strict=True):
                    best[intent] = max(best.get(intent, -1.0), _cos(v, pv))
                similarity[i] = best
                for e, dv in zip(elements, desc, strict=True):
                    element_sim[(i, e.element_id)] = _cos(v, dv)
        found = moments(cmd.sentences, similarity)
        kept, rejected = decide(
            found,
            elements,
            element_sim,
            style,
            cmd.context,
            available_parts=cmd.available_parts,
            total_seconds=cmd.total_seconds,
        )
        analysis = "semantic+cues" if why is None else f"cues only ({why})"
        return FxPlan(kept, rejected, analysis)
