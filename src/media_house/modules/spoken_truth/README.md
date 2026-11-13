# spoken_truth: what was really said (Opportunity Engine, prompt v3 section 4.1)

The recognised speech of a take is the truth; the script is a hypothesis. This module compares the
two without ever overwriting the speech, and gives every later anchor a word id (`w0001`).

* **In:** recognised words with times (from `audio_intelligence`), optionally the script (Brief-to-Cut
  markdown: `## S07 · ca. 2:18-2:58 · ...` scenes, `SPRECHTEXT:`, `[direction]`, `{SLOT: "..."}`,
  `[OPTIONAL]`, `[NUR_MIT_LIDL_FREIGABE]`, fact tables).
* **Out (`SpokenTruth`):** words, scene spans re-derived from the speech (the script's windows are
  priors), divergences (`substitution`, `asr_uncertain`, `omission`, `insertion`, `reorder`, `retake`,
  `optional_dropped`, `minor`), number mentions with status (`verified` against the fact table,
  `unverified`, `conflict`), number conflicts, pauses (breath / pause / scene gap) and cut points,
  speech rate. `to_json` gives `spoken_truth.json`, `divergence_report` the owner's markdown.
* **Numbers** are values, not strings: `neunundsiebzig neunundneunzig Euro` = `79,99 Euro`; a dot
  before exactly three digits is a thousands separator. A differing number is a `NumberConflict`
  with the options "keep the graphic correct and flag the spoken error / ask for a pickup / cut the
  sentence". Nothing is picked silently.
* A scene the recording does not contain (coverage under 20 %) is reported as absent, not as a flood
  of omissions (a take can hold one scene).

Pure (no I/O, no model, no clock). Public API: `application/contracts.py` (`SpokenTruthBuilder`).
Limits: German only for number words; recogniser misses are told from real changes by similarity and
word confidence, so a confident different word counts as said. The script is never used to change a
word the recogniser heard with confidence. `media_pipeline/application/script_grounding.py` still
repairs on-screen figure text from the script (a known recogniser slip); use `asr_uncertain` there.
