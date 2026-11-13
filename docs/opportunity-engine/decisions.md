# Decisions (Opportunity Engine pass, 2026-11-13/14)

Format: decision / alternatives / why / how to reverse.

**D1 Docs live in `docs/opportunity-engine/`**, not `docs/layer6/` (that folder is the review layer).
**D2 Everything local.** Lidl footage is under an NDA (`docs/layer5/decisions.md` D3) and the prompt (10.3) forbids sending
unblurred or unreleased material out. No hosted video model (the prompt's "jev", probably Gemini) was used or evaluated.
Reverse: owner approves an API for the project and PII is blurred locally first.
**D3 Planner = rules + data, not an LLM.** The sandbox has no GPU (AMD iGPU, 15 GB RAM) and a local LLM over the
whole timeline on CPU is too slow to iterate; the `Signal` type lets a model add signals later. Reverse: add a model pass.
**D4 Density profile `ranking_sponsored_dense`** (identity v3, additive): 1-2 event graphics at once, 2 accents, 3
persistent elements, value floor 0.55 (about 33 placed visuals per minute of video, measured reference 18.6-40), idle
stretch at most 2.5 s of speech. Client styling limits were already declared outdated by the owner (layer5 D9);
gated entries allowed: whip pan, glitch hit, film burn; still gated: swipes/wipes, liquid morph, shape wipe.
**D5 JSON, not YAML,** for `compliance/lidl_kw46.json`: no YAML dependency is declared.
**D6 Fit scenes are an input.** The brief fit (Use/Adapt/Avoid and scenes) steers generic signals; the gold plan contains
the same catalog Use rows, so recall against it is partly circular (reported, not hidden).
**D7 Hold-out.** The prompt asks for an independent second gold plan written by an independent agent; none was written
(no spawned agents). The planner was run on the ALDI transcript without a fit file only to check it generalises
(215 placed items, no crash, no brief-specific code path); its quality is not judged.
**D8 RapidOCR installed into the venv** (`uv pip install rapidocr`, the project's declared `vision` extra component) for
the screen recording engine; the baseline analysis was running when it appeared, so later assets in that run may have
had OCR where earlier ones had none.
**D9 Clean skins are added, comic skins stay** (`craft.feel` = `comic` default). Switching the default changes every
existing render; the owner decides after looking at `skin/` previews.
**D10 Number status.** `verified` = speech equals a fact (two sources) or a sum/product/quotient of facts reproduces it;
fact-table numbers stay unverified against the live page (`[ZAHLEN_PRÜFEN]` is still open).
