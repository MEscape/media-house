"""The semantic beat planner: a language model reads what is said and proposes scene parts; the
domain (``domain/beats.py``) accepts only grounded proposals.

The model sees, chunk by chunk, the numbered sentences, the catalog of scene parts (name, stage,
when to use, fields), the names of the video's products and brands and the brief's own texts. It
answers JSON. Nothing it writes reaches the screen unless every word and number is said or known.
Without a model (none configured, offline, NDA run without consent) the planner adds nothing:
the deterministic composer still works.
"""

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from media_house.modules.content_intelligence.application.contracts import (
    TaskProfile,
    TaskTextGenerator,
)
from media_house.modules.opportunity_engine.domain.beats import (
    Beat,
    Json,
    Known,
    PartInfo,
    Sentence,
    ground,
)
from media_house.shared.concurrency import CancellationToken
from media_house.shared.logging import get_logger

_log = get_logger(__name__)
PROMPT_VERSION = "2"
#: A chunk of speech the model reads at once.
_CHUNK_SECONDS = 32.0
_CHUNK_SENTENCES = 10

_SYSTEM = """You are the motion designer of a German YouTube creator channel (fast, clean).
You read the presenter's sentences and decide, for each sentence that deserves it, ONE scene part
from the catalog that makes what is SAID visual: lists become checklists, dates become calendars or
date chips, comparisons become versus/split or bars, a talked-about picture becomes a photo focus,
a process becomes steps, an opinion or quote becomes a quote card, a warning becomes a stamp,
a price rise becomes a price/line graphic, a count becomes a stat ...
Hard rules:
- Use ONLY parts from the catalog and ONLY their fields.
- Every text in a spec must be words the presenter SAYS in that sentence or the one before or
  after, or an exact name from NAMES, or an exact text from BRIEF.
  Never invent words, labels or numbers.
- Numbers only as spoken (German decimal comma).
- "anchor" = 1-4 consecutive words exactly as spoken in that sentence where the part should appear.
- Skip sentences that are filler, greetings or already obvious. At most one part per sentence,
  and leave breathing room: not every sentence needs a part.
Answer ONLY JSON: {"beats":[{"sentence":<int>,"part":"<name>","anchor":"<words>",
"spec":{...},"why":"<short>"}]}"""


#: A Short (``Profile.dense_beats``): the same grounding rules, a part for nearly every sentence.
_SYSTEM_SHORT = _SYSTEM.replace(
    """- Skip sentences that are filler, greetings or already obvious. At most one part per sentence,
  and leave breathing room: not every sentence needs a part.""",  # noqa: E501 (must equal _SYSTEM)
    """- This is a 9:16 Short that lives on a visual change every 1-2 seconds: give nearly EVERY
  sentence a part (skip only a bare filler word), prefer a different part than the sentence
  before, use full-screen parts for the main fact of a scene and side or band parts for
  support. At most one part per sentence.""",
)


@dataclass(frozen=True, slots=True)
class BeatRequest:
    sentences: Sequence[Sentence]
    parts: Mapping[str, PartInfo]
    known: Known
    forbidden: frozenset[str] = frozenset()
    source_id: str = ""
    dense: bool = False


def _catalog_text(parts: Mapping[str, PartInfo]) -> str:
    lines = []
    for p in sorted(parts.values(), key=lambda p: p.name):
        fields = "; ".join(f"{k}: {d}" for k, d in p.fields) or ", ".join(p.required)
        lines.append(f"- {p.name} [{p.stage}] {p.use} | fields: {fields}")
    return "\n".join(lines)


def _chunks(said: Sequence[Sentence]) -> list[list[Sentence]]:
    out: list[list[Sentence]] = []
    cur: list[Sentence] = []
    for s in said:
        if cur and (s.end - cur[0].start > _CHUNK_SECONDS or len(cur) >= _CHUNK_SENTENCES):
            out.append(cur)
            cur = []
        cur.append(s)
    if cur:
        out.append(cur)
    return out


def _parse(text: str) -> list[Mapping[str, Json]] | None:
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        data = json.loads(text[start : end + 1])
    except ValueError:
        return None
    beats = data.get("beats") if isinstance(data, dict) else None
    if not isinstance(beats, list):
        return None
    return [b for b in beats if isinstance(b, dict)]


class BeatCache(Protocol):
    """The model's answer per chunk, kept across runs: the same speech gets the same beats
    (a stable edit, no re-render of graphics that did not change, no repeated model calls)."""

    def get(self, key: str) -> str | None: ...

    def put(self, key: str, text: str) -> None: ...


class SemanticBeatPlanner:
    def __init__(self, generator: TaskTextGenerator | None, cache: BeatCache | None = None) -> None:
        self._generator = generator
        self._cache = cache

    def available(self) -> bool:
        g = self._generator
        return g is not None and g.unavailable(TaskProfile.FAST_STRUCTURED) is None

    def plan(self, request: BeatRequest, cancellation: CancellationToken) -> list[Beat]:
        if self._generator is None or (self._cache is None and not self.available()):
            return []
        catalog = _catalog_text(request.parts)
        names = ", ".join(request.known.names) or "-"
        brief = "\n".join(f"- {t}" for t in request.known.texts) or "-"
        accepted: list[Beat] = []
        for chunk in _chunks(request.sentences):
            listing = "\n".join(f"[{s.index}] {s.text}" for s in chunk)
            user = (
                f"CATALOG:\n{catalog}\n\nNAMES: {names}\n\nBRIEF:\n{brief}\n\nSENTENCES:\n{listing}"
            )
            key = hashlib.sha256(
                f"{PROMPT_VERSION}|{request.dense}|{catalog}|{names}|{brief}|{listing}".encode()
            ).hexdigest()
            text = self._cache.get(key) if self._cache is not None else None
            if text is None:
                if not self.available():
                    continue
                try:
                    outcome = self._generator.generate_for_task(
                        TaskProfile.FAST_STRUCTURED,
                        _SYSTEM_SHORT if request.dense else _SYSTEM,
                        user,
                        cancellation,
                        validator=lambda t: (
                            None if _parse(t) is not None else "answer is not the JSON asked for"
                        ),
                        cache_key=f"semantic_beats:{key}",
                        source_asset_id=request.source_id or None,
                        prompt_version=PROMPT_VERSION,
                    )
                except Exception as exc:  # noqa: BLE001 - a model failure must never stop the edit
                    _log.warning("Semantic beats: model failed", error=str(exc)[:200])
                    continue
                text = outcome.text
                if self._cache is not None and _parse(text) is not None:
                    self._cache.put(key, text)
            for raw in _parse(text) or []:
                beat = ground(
                    raw, request.sentences, request.parts, request.known,
                    forbidden=request.forbidden,
                )  # fmt: skip
                if isinstance(beat, Beat):
                    accepted.append(beat)
                    _log.info("Semantic beat", part=beat.part, at=beat.at, why=beat.reason[:80])
                else:
                    _log.info("Semantic beat refused", reason=beat[:160])
        return accepted
