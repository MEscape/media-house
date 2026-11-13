# Craft rubric (judge instructions)

One scale for every pass: **1-5 per dimension**, anchors below. A reviewer (Claude or a person)
looks at frames, filmstrips and cue sheets (`scripts/layer5/see.py`), never at code or metrics
alone. Metrics (`reference_metrics.py`, per-graphic stats) are evidence, not scores.

Rules for the judge:

1. Score what is visible. A feature in the plan that is not in the frame scores nothing.
2. Every score has a one-line evidence note with a time code.
3. List the **10 worst moments** with time codes on every pass, even when the video is good.
4. Prefer **pairwise** calls (A vs B, which is better and why) over absolute scores when deciding
   whether a pass improved. Absolute scores are for the scoreboard.
5. The judge must separate the calibration set: reference frames score **>= 4.5** on average, v0
   baseline frames **<= 3.0**. If not, the anchors are too soft: tighten them before iterating.

## Dimensions and anchors

| # | Dimension | 1 | 3 | 5 |
| --- | --- | --- | --- | --- |
| 1 | Motion quality | element pops in and sits still; linear or default easing | eased entry, a settle, but a dead hold | anticipation, overshoot and settle, follow-through, alive hold (idle motion), varied exit |
| 2 | Layering and depth | one flat panel + text | panel, text and one accent | 4+ layers moving at different speeds, texture, shadow/glow, parallax |
| 3 | Integration with footage | pasted over the shot | placed to avoid the subject | tracked/occluded/continues across a cut, reacts to the camera |
| 4 | Visual-helping value | decoration or absent while the narrator says a number/place/claim | the figure is shown | the point is proved or made memorable (comparison, measure against reference, running structure) |
| 5 | Typography and hierarchy | one size, centred, hard to read at phone size | clear hierarchy, readable | dominant element >= 3x secondary, kinetic fit to the voice, readable at 1/4 size |
| 6 | Rhythm and sync | events at arbitrary times, silence between | events near word onsets | peaks land on word onsets, hits locked to sound, dense waves with breathing room |
| 7 | Variety and signature | the same card every time | two or three looks | one recognisable set of moves that recurs as motif, no consecutive repeats of entrance/exit/layout |
| 8 | Brand fit | wrong palette/type | palette right, flavour generic | palette, type, comic/fire flavour, sticker language, rules respected |
| 9 | Cleanliness | covers the subject, clutter, wrong German text | safe zones kept | nothing covers the speaker's face, nothing collides, text exact |
| 10 | Not-AI-ness | rounded panel + centred text + drop shadow, every time | some hand-made detail | reads as hand-designed: wobble, halftone, offset, rotation noise, imperfection with intent |

## Anti-pattern flags (any one in a moment: the moment is not finished)

Rounded panel with centred text and a drop shadow repeated; one entrance reused; static hold longer
than about 0.5 s; everything arrives at once; perfect symmetry; glass/gradient "SaaS" look; emoji or
icon spam; graphic ignores the footage; linear easing; hard fade as the only exit; equal timing
everywhere; text that appears after the voice moved on.

## Calibration set (kept outside the repo)

* Reference frames: public videos analysed in `seltix-discovery.md` plus the MEsc favourites in
  `docs/layer4/channel-evidence.json` (frames only, scratch folder, never committed).
* Baseline frames: the v0 render (owner's v6) at the same story function (hook, number callout,
  rank card, comparison, end).
* Calibration run: `docs/layer5/calibration.md` records the scores per frame set and the verdict.
