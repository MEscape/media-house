# Thumbnail Design

The channel's YouTube thumbnails, made the way the owner-approved Lidl × Nico thumbnail was made
(2026-11-10), as **A/B/C variants** for YouTube's "Test & Compare". It composes, it does not
analyse: cut-outs and frames come from `visual_asset_generation`, the palette and font from
`visual_style_engine`, reaction moments from **stored** `video_intelligence` analyses, and every
picture is a library asset.

```text
brief (owner's words + library pictures)
  │  headline 1-2 lines · reaction · ≤3 products · logo · shop phone (product, price, button,
  │  shop page) · story badge (struck through) · fireworks plate · alternate headline
  ▼
variants_of(brief)            a: clean · b: + badge · c: alternate headline   (one change each)
  ▼  per variant
lay_out (fixed slots)  ──►  PillowThumbnailRenderer (1920x1080 PNG)  ──►  judge (QC)
  ▼
derived picture of the video (operation "thumbnail_design"), cached by fingerprint
  ▼  optional
ExportThumbnail: 1280x720 JPEG ≤ 2 MB (the upload copy; the stored picture is untouched)
```

## The look (from the channel, `docs/layer4/channel-discovery.md` 6.8)

Blue glow + grid + speed rays (thumbnail blues, thumbnails only), a real fireworks plate
screened in behind the products, product stickers with a white glow and tilt, the creator
reaction lifted, saturated and rim-lit, the two silver bars (banner chrome) in the bottom-left
and top-right corners, one font for every word (the identity's `headline` face, Poppins
ExtraBold) with a black stroke and a hard comic shadow, the accent line in `highlight` yellow.
Colours and the font are read from the resolved style; the composition constants live in
`domain/layout.py` (the identity has no thumbnail zones yet).

## Reaction pictures: three ways

1. **Upload** (Control Center → Thumbnail → Upload…): imported and tagged `reaction`.
2. **Collection**: every library picture tagged `reaction` (uploads and picked footage frames
   join it), newest first. The pipeline takes the newest when none is given.
3. **From footage**: shots ranked by stored face cues (face size, sharpness, open eyes,
   expression cue; recordings named "reaktion"/"reaction" preferred), taken as exact frames.
   Videos without a stored analysis offer none.

## Contracts (`application/contracts.py`)

```python
ThumbnailDesigner.execute(DesignThumbnailsCommand(brief, anchor_asset_id=None, style=None), ctx)
    -> Result[DesignedThumbnails(variants: (DesignedVariant(name, label, asset, created, issues)),
                                 style_fingerprint, warnings), DesignError]
ReactionSuggester.execute(video_asset_ids, ctx, limit=6) -> Result[tuple[ReactionCandidate, ...], ...]
ReactionCollection.list() / add(path) / mark(asset_id)
ThumbnailExporter.execute(asset_id, destination) -> Result[Path, MediaError]
```

Style: `style` given (the pipeline's) → the stored style of the video → the current identity
resolved in memory (nothing stored). The source of the derived pictures is the video, or the
reaction picture without one.

## Pipeline

Stage `thumbnail_design` (CPU, Layer 4, part of `--stages layer4`): NEEDS `visual_style` and
`inspect`, WANTS `edit_plan` and `video_analysis`. Settings `thumbnail_*` on `StageSettings`;
in `scratch/run_pipeline.py` a `[thumbnail]` table (`headline`, `alt_headline`, `reaction`,
`products`, `logo`, `device_product`, `device_price`, `device_screen`, `badge`, `plate`).
Without a headline the stage is `skipped_unavailable`: the words are the owner's, never invented.
Nothing waits for it; the timeline neither shows nor needs thumbnails.

## Quality checks (`domain/qc.py`)

Size 1920x1080 (error: nothing registered); headline at least 20 px tall in the 320 px feed;
headline, price, button and badge clear of YouTube's duration chip and inside the frame; the
reaction at least 18 % of the picture; headline not into the logo; products without a free slot.
Warnings are stored with the picture and shown on the page.

## Limits

* One fixed layout (creator left looking right, logo top right). A reaction looking left is
  mirrored (`flip_reaction`), not re-laid out.
* Reaction moments are per shot (the analysis keeps no per-frame face rows): the shot middle is
  taken; the person picks among the candidates.
* `pixels.py` mirrors a few of `visual_asset_generation`'s private image operations (another
  module's infrastructure may not be imported).

## Thumbnail Studio (2026-11-15)

The Control Center "Thumbnail" page is now **Thumbnail Studio** with three tabs: *Create*,
*My reactions*, and the classic A/B/C designer above (kept for the shop-phone card and the
pipeline stage).

```text
video idea (title, products, logo, price)
  ▼ domain/formats.py      format detection (ranking, mystery, product, haul, comparison,
  │                        brochure, test, news) + a strategy per format; owner can override
  ▼ domain/concepts.py     3 distinct concepts: A reaction + hero (owner's reference look),
  │                        B one big object + one word, C the format twist (TOP N + secret box,
  │                        silhouette + ?, VS, warning, the deal); optional AI words (FAST
  │                        profile) only where they pass the caption rules (<= 3 words)
  ▼ domain/composer.py     design -> separate placed layers (face side, hero zone, logo corner,
  │                        elements, words; nothing under the duration chip)
  ▼ infrastructure/studio_renderer.py   black grid + SUBTLE blue glow, silver corner bars
  │                        (always), glowing stickers, rim-lit reaction, italic caps words with
  │                        one accent part on a dry-brush band
  ▼ domain/scoring.py      100-point design score from measurements (not a CTR prediction)
  ▼ derived library picture (operation "thumbnail_studio"), cached by design fingerprint,
    metadata carries the design (re-openable) and the score
```

Refinements (`Refinement`) change one thing (stronger/other reaction, bigger object, more
mystery, less clutter, more impact, calmer, swap sides, words top/bottom); variations A-E are a
set of refinements. Undo/redo lives in the view model. A reference thumbnail is read (palette
measured, layout by a vision model when enabled) and applied with low/medium/high influence.

### My Reaction Library (`application/reaction_library.py`)

Library pictures tagged `reaction`; what they show and their review state live in the
`reaction.*` metadata (`domain/reaction_library.py`). Poses (`POSES`, 12) are generated by
visual asset generation's `GenerationKind.CREATOR_REACTION`, which is only allowed WITH the
owner's own photos as identity references.

How (second version, 2026-11-15, after the owner said the first batch did not look like him):
each original is cut out (visual asset generation's cached cut-out), put on flat grey, and a
head close-up is cropped from it (`infrastructure/reference_pictures.py`). The model then EDITS
one real photo (the one facing the pose's direction, never a profile shot: tag your photos'
gaze and mark profiles with the label `profile`) with all head close-ups as identity. Model:
`ai.image_reference_model` (default `google/gemini-nano-banana-2.1` via OpenRouter). Needs
`MEDIA_HOUSE_AI__IMAGE_GENERATION_ENABLED=true`. Generated poses start `pending` and are used
only after the owner approves them.

### Background plates (`application/studio_plates.py`)

A fireworks night-sky plate per look (`fireworks_gold`, `fireworks_blue`) is generated ONCE
(flux.2-klein-4b, measured 0.015 USD) and reused by every thumbnail (tag `studio_plate:<kind>`).
It fills the frame behind a darkening, the grid and the blue glow, so nothing reads as empty.

### Cost and limits (recorded)

| What | Cost (measured 2026-11-15) | When |
|---|---|---|
| Reaction pose (Nano Banana 2.1, 1 photo + 5 close-ups) | 0.045-0.048 USD | only when you press Generate |
| Background plate (flux.2-klein-4b) | 0.015 USD | once per plate kind, then reused |
| Concept words (FAST_STRUCTURED text model) | free tier / < 0.001 USD | per "Generate 3 concepts" |
| Rendering, scoring, refinements, variations | 0 (local) | every time |

* All paid pictures go through the SAME AI budget as the text AI: `PaidSpendSlot` in visual
  asset generation is wired by `bootstrap/ai_bridges.py` to the router's spend ledger
  (`ai.daily_budget_usd`, default 2.00; `ai.per_run_budget_usd`, default 0.50 per app session).
  Every picture is booked with its real cost from the provider's reply and persisted in the
  spend ledger; generation is refused once a limit has no room. A pose batch stops at the
  first refusal (the rest is reported as "not attempted", never retried).
* The pose dialog shows today's and this session's spend and never pre-selects more poses than
  the budget allows; OK is disabled when the selection is over budget.
* Rendered thumbnails are cached by design + renderer version + composer version: the
  identical design is never rendered twice; a changed look re-renders.

### Canvas, own elements, presets, word check (2026-11-16)

* **Canvas** (`LayerEdit`, `ThumbnailDesign.placed/hidden/reset`): the preview is a canvas.
  Drag a layer to move it, drag its corner or use the wheel to resize, `[` / `]` or the buttons
  to turn, Delete to hide, arrows to nudge; "Reset" puts one layer (or all) back on the
  automatic layout. The edit sits ON TOP of the rule-based layout, by layer name, in the
  face-left frame (so "Swap sides" mirrors the arrangement); the words' edit is in the frame as
  shown. Each finished gesture is one undoable re-render (about 3 s); the outline moves live.
  Edits are part of the design, so of the cache key and the provenance; designs without edits
  keep their old fingerprints. Still enforced: layers stay inside the frame and price, badge,
  warning and VS are lifted off the duration chip.
* **My elements**: pictures tagged `thumbnail_element` (Import… in "My elements"), at most 3
  per thumbnail as `sticker:<id>` layers, drawn as they are with a white sticker edge. Hiding
  one removes it.
* **My presets**: "Save look" tags the current rendered picture `thumbnail_preset` and names it
  (`preset_name` metadata); its stored design IS the look. Applying takes accent, glow, punch,
  word position, face side, emphasis and the hand placements of shared layers (the n-th product's
  placement goes to the n-th product); pictures and words stay. Deleting only drops the tag.
* **Word check** (`unsupported_words`): concept words the title and description never say are
  flagged on the concept ("Check the words: …"); emotion words (WOW, KRASS, TOP, …) pass.
  The owner's own words are never checked.

### Not done / limits

* No inpainting / AI edits of a region: product photos and logos are never generated or edited
  (policy), the reaction has its own approved pose generation and the plate is regenerable, so
  a region edit would only bypass those rules. Everything is re-composited instead.
* Every canvas gesture registers a derived picture (like every refinement): long sessions leave
  many studio pictures in the library.
* Identity: the edit method is much closer than the first batch, but an image model can still
  drift (smile shape, eye size). The owner approves every pose; nothing is used unapproved.
* Products are the owner's pictures (product photos are never generated).
* Performance data (CTR) is not available to calibrate the score; the score is a measured
  design check, not a click prediction.

## AI Quality Review (2026-11-17)

Owner brief: "never confuse successful image generation with successful thumbnail design". The
studio now reviews its own FINAL rendered picture with seven independent specialists and
corrects what they find.

```text
rendered PNG (+ its measures: 4x3 density grid, head box, light, colour, 160 px check, bars)
  ├─ domain/critics.py     7 measured specialists (always on, free, deterministic)
  │    creative director · composition · density · typography · light/colour · mobile · packaging
  ├─ application/review_prompts.py + advisor.look()   7 vision reviewers (optional), each its own
  │    instructions, in parallel, none sees another's verdict; the mobile one gets the picture at
  │    1280/320/160 px, director + density also get the benchmark picture
  ▼
domain/review.py   orchestrator: merge (same fix+layer = one issue), measured or >= 2 reviewers
  │                = objective, a lone model's CRITICAL becomes HIGH, conflicts settled
  │                (richness vs clutter by the weaker side, punch vs calm, face vs object),
  │                <= 3 fixes per round, tried fixes not repeated, the owner's elements protected
  ▼
domain/fixes.py    targeted corrections as design edits (re-composited, never regenerated):
  │                enlarge face/object/words (by the measured gap), words back inside the frame,
  │                shrink logo, bring inside,
  │                clear the corner bar, uncover, move words, brush band, bursts, fill an empty
  │                region, punch/calm, simplify (only what the review added), stronger/other
  │                reaction, face into the picture, arrow, format signature, silhouette mystery
  ▼
application/review.py  refine_automatically: review -> plan -> fix -> render -> review, up to
                   3 rounds (configurable), stops at the gate; the BEST round wins, not the last
```

* **Score** (100, not a CTR prediction): concept 15, composition 15, richness 15, face 10, object
  10, typography 10, light 10, colour 5, mobile 5, relevance 5. Measured specialists set each
  dimension; vision may lift it at most 0.15 above the measurement. Without vision: concept and
  relevance stay <= 75 %, the total <= 94. A CRITICAL defect caps the total at 64. Bands: < 65
  major, 65-79 noticeable, 80-89 strong, 90-94 professional, 95+ exceptional. Gate: >= 85 (option)
  and no critical / no objective high issue. Every concept card shows this score (measured part).
* **Benchmark** (`domain/benchmark.py`): the owner's FEUERWERK x Lidl reference, statistics
  measured with `StudioRenderer.inspect` (luma 0.50, colourfulness 0.425, near-black 7 %, grid
  per cell) and layout facts read by hand (head 43 % of the height, hero 17 %, logo 7 %, caps
  16 %). "Use the reference picture as benchmark" measures another picture (tag
  `thumbnail_benchmark`, metadata `benchmark`). The comparison is design quality, not likeness.
* **Storage**: no new store. Every round is a derived library picture (`Review N`); its
  metadata carries `review` (summary) and `review_vision` (the vision verdicts, reused for the
  same picture + benchmark + title, so a re-review costs nothing).
* **Vision permission**: `ai.allow_thumbnail_upload` (owner said yes, 2026-11-17; `.env`
  `MEDIA_HOUSE_AI__ALLOW_THUMBNAIL_UPLOAD=true`). It is passed per call (`media_consent`) to the
  router; the global `allow_remote_media_upload` (video frames of other modules) stays off.
  Vision routes: Gemini 3.8/3.7/3.6/3.5 flash, 3-flash-preview, Gemma 4 (OpenRouter free),
  3.5-flash-lite - all free tier, ~20 requests per model per day; when all are used up the
  review runs measured only (said in the panel).
* **UI** (Thumbnail Studio -> Create -> "4 · AI Quality Review"): Run AI review, the issue list
  (tick to fix; findings drawn on the canvas, the selected one highlighted), Fix selected issues,
  Fix all critical / Improve density / composition / face / typography / Match reference
  quality, Autonomous refinement (3 rounds) on/off, vision on/off, the reviewers' verdicts, the
  reference comparison and the rounds (click to reopen any; undo works as before).

### Look changes made with the review (renderer 6, composer 6)

From comparing renders with the reference: the logo stands upright, whole, left of the corner
bar (it was cut by the frame and crossed by the bar); the hero overlaps only 30 % of the logo;
colourful bursts (gold core, magenta/violet/amber tips) and a brighter plate; products get a thin
light edge plus a wide warm gold back light instead of a thick white sticker outline; the set is a
deep navy instead of dead black (near-black share 17-21 % -> about 9-12 %; reference 7 %); concept A always frames its
hero with bursts; the "?" sits on the object's corner.

### Limits (honest)

* The vision reviewers ran on Gemini 3.5 Flash-Lite in the test (the bigger free flash models
  answered 429: daily quota). Flash-Lite is a mild critic; the measured specialists carry the
  hard checks.
* Fixes move, scale and switch layers. They cannot repaint a pose, relight a photo or invent a
  new background; such notes stay advice ("No automatic fix").
* Owner words are never rewritten; words the title does not support are flagged HIGH (honesty)
  but never auto-changed.
* Nobody (owner) has judged the new look yet; the numbers are measurements against one reference.

### Brochure page, mosaic, reference look (2026-11-23, renderer 9, composer 7)

From the owner's "500 EUR" reference and the Albert Neuheiten thumbnail:

* `ThumbnailDesign.page_id`: a brochure page (flat picture, NEVER cut out - background removal
  destroys a page) drawn behind the hero, tilted 5 degrees with a light perspective (`_keystone`).
  With a page the logo is a badge on the page's lower edge, clear of the duration chip.
* `Concealment.MOSAIC`: the hero is pixelated (20 blocks along the longer side, alpha-weighted so
  the cut-out edge stays clean). "Censored for attention"; counts as a mystery gap.
* `glow` above 0.5 lifts the set to the reference's royal blue with a wide white-blue halo around
  the face (default 0.45 looks as before). Words with a page or no logo start below the top-right
  bar (`text_box` y 88-340). The bottom-left bar is drawn over the face and cuts the figure.
* Face cut-outs: `_clear_hair_spill` removes the grey backdrop left between curls.
* Assets from a Prospekt PDF: product pictures are embedded RGBA images (pypdfium2
  `get_bitmap(render=True)`), logos are vector (render at scale 10, key out the blue).
