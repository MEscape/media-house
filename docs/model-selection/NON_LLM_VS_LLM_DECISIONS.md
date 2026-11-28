# Non-LLM vs LLM decisions (2026-11-17)

Rule used: an LLM only where the task needs language understanding or creative judgement that a
rule, a parser, signal processing or a small specialist model cannot do as well. Most of the
pipeline already follows this; the table records the decision per task so it is not re-litigated.

| Task | Use | Why | Status |
|---|---|---|---|
| Silence and pause detection, loudness, true peak | signal processing | exact, deterministic, free; an LLM cannot hear | in place |
| Transcription | local faster-whisper large-v3 (+ WhisperX alignment) | 0 USD, 8/8 spoken prices right (`docs/model_audit/BASELINE_BENCHMARKS.md`); hosted STT sends the voice out and bills per audio token | in place |
| Word timing | forced alignment (WhisperX) | an LLM has no timing | in place |
| Numbers, prices, years in a script vs the brief | parser + rules (`production_project/domain/numbers.py`, `claims.py`) | exact; the measured LLMs still missed number swaps sometimes | in place, keep in front of any model check |
| Superlatives ("der beste", "die stärkste") | word list rule | cheap and exact for the common forms; LLM check catches the rest | in place |
| Mixed-up product details, invented claims, dropped hedges | **LLM check (new)** | needs reading; rules cannot know that "Doppelknall" belongs to Camelot. Measured: Haiku 5.5 0.975 on the hard set | proposed |
| Arithmetic claims ("doppelt so viele Schuss pro Sekunde") | compute in code from the fact table, LLM only to find the claim | decision models missed 2 of 4 such traps; code is exact | proposed |
| JSON shape, required keys, id existence | schema validation (router validators) | never ask a model if its own JSON is valid | in place |
| Story footage vs third-party clips | folder convention (`01_cam` vs `04_arc`) | E0 cut other creators' clips into the story; a rule on provenance is exact, a model guessing from pixels is not | rule exists; pipeline must use it (E0 finding) |
| Script craft score (length, sentence rhythm, hook present) | deterministic scorer (`craft.py`) | stable, explainable | in place |
| Shot boundaries, faces, on-screen text | specialist models (PySceneDetect-style cuts, MediaPipe, RapidOCR) | local, fast, measurable | in place |
| B-roll text → picture | CLIP embeddings | measured in `docs/model_audit`; LLM query expansion (L11) only as an optional add-on | in place |
| Product cut-outs | rembg BiRefNet | local segmentation | in place |
| Retake / blooper per sentence | decision model candidate (Jev) or rules on repeated n-grams | first try the rule (a retake repeats the start of the sentence); measure the decision model against it | to test |
| Caption emphasis words | rule (numbers, product names, negations) first | the LLM advice bridge (L16) returns free text tips that nothing consumes | candidate for removal |
| Graphic opportunity tips, thumbnail critique, revision tips (L15, L17, L19) | LLM, advisory only | output is shown to a person; low volume; keep cheap model | keep, route to the cheapest JSON-reliable model |
| Script, concepts, rewrites | LLM | creative language; no alternative | in place |
| Embeddings / vector search for style memory | not needed yet | style memory is small and keyed; lexical match suffices until it grows | keep lexical |
