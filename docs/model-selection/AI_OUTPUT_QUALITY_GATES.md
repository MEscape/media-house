# AI output quality gates (2026-11-17)

Five levels, checked in this order. A later gate never runs on output that failed an earlier one.

| Level | Question | Who decides | Exists today |
|---|---|---|---|
| 1 Technically valid | parses, required keys, ids exist, length limits | code (router `validator`, `json_object_validator`) | yes |
| 2 Instruction-compliant | scene count, per-scene word targets, every product covered, no banned phrases | code (`craft.py`, `_script_problem`, `_cover_missing`) | yes |
| 3 Factually correct | numbers, prices, years match the brief; no invented claim; no detail moved between products; hedges kept | code for numbers/superlatives (`numbers.py`, `claims.py`) **+ an independent model check per sentence (new)** | partly: numbers and superlatives only |
| 4 Creatively good | hook, loops, rhythm, voice of the channel | craft scorer for the measurable part; the owner for the rest | scorer yes, owner review not recorded |
| 5 Production-ready | the owner accepts it | person | not recorded anywhere |

## Rules

1. **The writer is not its own judge.** The fact check (level 3) uses a different model family
   from the script writer. Measured candidates: Claude Haiku 5.5 (0.975 on the hard set) when
   the script is written by Gemini/DeepSeek/Nemotron; DeepSeek v4.1 Flash or Jev when Claude wrote it.
2. **Probabilities route, they do not accept.** A decision model's probability (Jev etc.) may send
   a sentence to a stronger check or to a person; it never marks a sentence "verified".
3. **Cheap checks first.** Rules (numbers, superlatives, schema) run before any model call; a
   sentence that fails a rule is not sent to a model.
4. **Escalate to a person, not to an ever larger model.** One escalation step at most (e.g. Jev →
   Haiku). If they disagree, the sentence goes on the owner's review list with both reasons.
5. **Record acceptance.** Every generated artefact gets an `accepted | edited | rejected` field set
   by the owner's action (approve gate, manual edit, regenerate). Without it, cost per accepted
   result cannot be computed (see `MODEL_COST_PERFORMANCE_ANALYSIS.md`).

## Fact gate design (level 3), measured basis

```
script sentence
  ├─ rule gates (numbers, superlatives)  ── fail ──> owner list (exact reason)
  └─ pass
       └─ model check: "supported by the brief?" (Haiku 5.5, JSON, temperature 0, cached brief prefix)
            ├─ supported   ──> pass (provenance: model id, prompt version, brief hash)
            └─ unsupported ──> owner list (model's one-line reason) ; optional rewrite proposal
```

Measured on 40 hard ALDI sentences: Haiku 5.5 caught 23/23 unsupported sentences, 1 false alarm
of 17, identical answers on a repeat run, ~0.25 USD per 1000 sentences without prompt caching.
"Supported" still does not mean "true in the world": it means "stated in the brief". The brief
itself can be wrong (it says so for prices).
