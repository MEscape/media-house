# style_gate: the clean-professional style gate (prompt v3 section 17.3)

Counts what a graphic's scene code does (boiling outlines, halftone, squash and stretch, comic
bursts, elastic/bounce, shake, sparks, `back` overshoot, thick outlines, sticker edge, display face,
emoji) and fails any information graphic that uses them. Brand moments (wordmark, wolf, end screen,
membership plug) are exempt. `calibrate` requires the references to pass and the baseline to fail.

Limits: this is the rule-detector part only. The embedding classifier against a reference board and
the VLM judge with cartoon-ness / template-ness anchors are NOT built (no reference frames are in this
environment, and the earlier judge calibration on stills failed, `docs/layer5/calibration.md`).
Overshoot is read from the ease parameter, not measured on rendered frames.
