"""Deterministic JSON for ``SpokenTruth`` (``spoken_truth.json``)."""

import json
from decimal import Decimal
from typing import Any

from media_house.modules.spoken_truth.domain.model import (
    Divergence,
    DivergenceKind,
    MentionSource,
    NumberConflict,
    NumberMention,
    NumberStatus,
    Pause,
    PauseKind,
    SceneSpan,
    SpokenTruth,
    SpokenWord,
)

DOCUMENT_TYPE = "spoken_truth"
SCHEMA_VERSION = 1


def _mention(m: NumberMention | None) -> dict[str, Any] | None:
    if m is None:
        return None
    return {
        "id": m.id,
        "source": m.source.value,
        "text": m.text,
        "value": f"{m.value.normalize():f}",
        "unit": m.unit,
        "scene_id": m.scene_id,
        "word_ids": list(m.word_ids),
        "start": m.start,
        "end": m.end,
        "status": m.status.value,
        "fact": m.fact,
    }


def to_json(t: SpokenTruth) -> str:
    doc: dict[str, Any] = {
        "document_type": DOCUMENT_TYPE,
        "schema_version": SCHEMA_VERSION,
        "source_id": t.source_id,
        "script_present": t.script_present,
        "speech_rate": t.speech_rate,
        "notes": list(t.notes),
        "words": [[w.id, w.text, w.start, w.end, w.confidence] for w in t.words],
        "scenes": [
            {
                "scene_id": s.scene_id,
                "title": s.title,
                "start": s.start,
                "end": s.end,
                "first_word_id": s.first_word_id,
                "last_word_id": s.last_word_id,
                "coverage": s.coverage,
                "optional": s.optional,
                "prior_start": s.prior_start,
                "prior_end": s.prior_end,
            }
            for s in t.scenes
        ],
        "divergences": [
            {
                "id": d.id,
                "kind": d.kind.value,
                "scene_id": d.scene_id,
                "script_text": d.script_text,
                "spoken_text": d.spoken_text,
                "word_ids": list(d.word_ids),
                "start": d.start,
                "end": d.end,
                "number_related": d.number_related,
                "note": d.note,
            }
            for d in t.divergences
        ],
        "numbers": [_mention(m) for m in t.numbers],
        "conflicts": [
            {
                "id": c.id,
                "reason": c.reason,
                "scene_id": c.scene_id,
                "spoken": _mention(c.spoken),
                "script": _mention(c.script),
                "options": list(c.options),
            }
            for c in t.conflicts
        ],
        "pauses": [[p.start, p.end, p.kind.value, p.after_word_id] for p in t.pauses],
        "cut_points": list(t.cut_points),
    }
    return json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=False)


def _m(d: dict[str, Any] | None) -> NumberMention | None:
    if d is None:
        return None
    return NumberMention(
        id=d["id"],
        source=MentionSource(d["source"]),
        text=d["text"],
        value=Decimal(d["value"]),
        unit=d["unit"],
        scene_id=d["scene_id"],
        word_ids=tuple(d["word_ids"]),
        start=d["start"],
        end=d["end"],
        status=NumberStatus(d["status"]),
        fact=d["fact"],
    )


def from_json(text: str) -> SpokenTruth:
    d = json.loads(text)
    if d.get("document_type") != DOCUMENT_TYPE:
        raise ValueError("not a spoken_truth document")
    if d["schema_version"] > SCHEMA_VERSION:
        raise ValueError("spoken_truth schema is newer than this reader")
    return SpokenTruth(
        source_id=d["source_id"],
        words=tuple(SpokenWord(w[0], w[1], w[2], w[3], w[4]) for w in d["words"]),
        scenes=tuple(SceneSpan(**s) for s in d["scenes"]),
        divergences=tuple(
            Divergence(
                id=x["id"],
                kind=DivergenceKind(x["kind"]),
                scene_id=x["scene_id"],
                script_text=x["script_text"],
                spoken_text=x["spoken_text"],
                word_ids=tuple(x["word_ids"]),
                start=x["start"],
                end=x["end"],
                number_related=x["number_related"],
                note=x["note"],
            )
            for x in d["divergences"]
        ),
        numbers=tuple(m for m in (_m(x) for x in d["numbers"]) if m is not None),
        conflicts=tuple(
            NumberConflict(
                id=c["id"],
                spoken=_m(c["spoken"]),
                script=_m(c["script"]),
                reason=c["reason"],
                scene_id=c["scene_id"],
                options=tuple(c["options"]),
            )
            for c in d["conflicts"]
        ),
        pauses=tuple(Pause(p[0], p[1], PauseKind(p[2]), p[3]) for p in d["pauses"]),
        cut_points=tuple(d["cut_points"]),
        speech_rate=d["speech_rate"],
        script_present=d["script_present"],
        notes=tuple(d["notes"]),
    )
