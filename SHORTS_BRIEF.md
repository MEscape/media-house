# SHORTS_BRIEF.md: give this to Claude Code with every new Short (appendix to the task)

You make a Short for the MEsc channel with **Media House itself**: the real pipeline, a Resolve timeline the owner
can fine-tune, the channel's catalog look. Never a side script, never a flattened render as the product.

## The bar (non-negotiable)

* **Density: no room for nothing.** The owner's two hand-cut prototypes are the minimum. Something new
  (graphic, slam word, card, wipe, punch-in, sticker, effect) every 1-2 s; no stretch of 2.5 s without a graphic;
  captions and emoji always on. If the picture is only the speaker for 3 s, that is a bug in the plan.
* **Silence is cut.** Pauses of the speaker are removed (a Short has none). Check the delivered length against the
  speech: a Short of a 50 s recording with 15 s of pauses must come out about 30 s.
* **Every spoken fact has a visual:** date -> calendar flip, shop/brochure -> brochure page with the offer circled
  (sized to the block of products, not a guess) + logo sticker, count -> ribbon with minis, each product -> hero card
  with rank slam, floating product, name letters, price starburst counting up (+ till sound), facts -> facts board,
  rule/limit -> stamp slam, punchline -> keyword slam, "no X needed" -> crossed-out form, money highlight ->
  dollar rain, closing question -> vote cards, a wipe + whoosh before every full-screen scene.
* **Screen zones (9:16): never into the face, never over the captions.** Face about 20-46 % of the height, caption band
  60-74 % (reserved), above the head 4-20 % (banners, ribbons, keyword slams, logo stickers), chest 46-60 %
  (stamps), below the captions 75-88 % (mini cards), the bottom 12 % belongs to the platform's buttons. A part that
  has no full-screen design must sit in one of those zones; check every contact sheet for overlaps.
* **Black grid** behind every full-screen scene. The channel's palette, faces, identity only.
* **Voice first** in the mix (see Audio).

## How to run

```
.venv/Scripts/python scratch/run_pipeline.py --home <home> --project \
  --input <project>/01_cam --product-images <project>/03_pck --show-images <project>/06_gfx \
  --language de --cpu-only --story-format short --format-profile shorts_haul \
  --output-format 9:16 --edit-profile short --pacing-profile shorts_reels --reframe-target 9:16 \
  --opportunities --graphics-feel comic --timeline-fit cover --mix-delivery shorts \
  --output <out> --report-json <out>/report.json \
  --stages inspect,audio_analysis,video_analysis,content_analysis,alignment,story,pacing,broll,edit_plan,layer4,timeline_build,audio_mix,resolve_execute,deliver,quality_control \
  --resolve-project "MH <name> Short" --resolve-allow-switch --resolve-policy full_rebuild_with_backup --resolve-render youtube
```

Project folder layout: `01_cam` recording, `03_pck` product pictures (file name = product name), `04_arc` brochure
pages / screenshots (a page is shown when the sentence says what its file name says), `06_gfx` logos. A take
needs no script: its own words become the brief (`speech_brief.py`). `--stages ...layer4` renders graphics only.
Resolve must be running and not hung: if `resolve_execute` says "could not queue the render", restart Resolve.

## The loop (until it is as dense as the prototypes)

1. Run. Read the log: `Motion gap [start, end, said]` lines = stretches with no graphic and what is said there.
2. Make a contact sheet and LOOK at it: `ffmpeg -i out.mp4 -vf "fps=1/0.8,scale=104:185,tile=24x2" sheet.jpg`.
   Measure the sound: `.venv/Scripts/python scratch/audit_audio.py out.mp4` (loudness, per-second balance, sync).
3. For every gap or weak moment: pick the closest catalog part (`scene_parts.py`, ~135 parts; the Shorts family
   in `scene_parts_catalog/shorts.py`). A part exists but nothing picks it -> add a planner rule. **Nothing fits ->
   build a new part**: skin `sc_<name>.js` (+ `short_kit.js` helpers), definition, preview with
   `scratch/preview_skin.py`, sound mapping, rule, test, bump `SKINS_VERSION`. Full recipe:
   `docs/shorts-engine/new-scene-part.md`. Extend the catalog on your own; do not ask.
4. Re-run. Report what is still open, honestly: you cannot listen, you can measure and look.

## Audio (Shorts AND long videos; the owner's rules)

* Voice is the loudest, always. Music under it (-18..-24 LU while speaking, up in pauses/montage), effects by
  class: emoji/keyword pops -24..-32 rel. voice, ticks/clicks -20..-28, transitions -12..-18, landings/impacts
  -8..-14. Mandatory SFX on every pop (pop), fly-in/wipe (whoosh), price (till), landing (impact), exact to the visual
  event; creative SFX (honk, fail, riser, boom) only when the meaning asks for it; a riser only before a real reveal.
* Music only from the YungBrooke collection (owner's permission); pick by mood/energy of the content (a hype haul
  never gets lofi), start where the track plays (no quiet intro under a Short), switch rarely, breaks with purpose.
* Measure: final mix about -14 LUFS, true peak <= -1 dBTP, music stem audible (not 25 LU under the voice).
* Tools and findings: `docs/audio/audit-2026-12-01.md`, `scratch/audit_audio.py`.

## Editing

* A supplied brochure/page (`04_arc`) must show with the offer circled (the ring sized to the block of the
  named products, from the page's OCR, not a guess); if a render lacks it, read the `Scene left out` log line.

* Cut silence; keep sentences whole; tight pauses with protected dramatic ones.
* Third-party footage: `scripts/asset_vault.py fetch <url> --entity ... --start --end` keeps the clip with its
  creator as `credit`; show a small credit chip; never Pyronord as a source.

## What the Gaoo Hammer Short taught (2026-12-01; the owner's rules, apply to every Short)

* **Print, do not spell:** a card shows `4`, `30 mm`, `25 g`, `16 €`, never "vier", "Millimeter", "Gramm".
  One glossary: `opportunity_engine/domain/written.py` (extend it, do not special-case a part).
* **A slam word is one telling run of words from one place** (a noun, capitalised in German), never words
  glued from different spots ("JAHREN VERKAUFT GEZÜNDET" is wrong). No telling word, no slam.
* **A named price is a hero card** (floating product, name letters, starburst price), never a small sticker.
* **The prototype opening:** a superlative claim ("der lauteste Single-Shot in Deutschland") slams the
  product in with the claim line by line (`hero_lines`); a form the viewer does not need is crossed out
  (`doc_cross`); category (F2) is a stamp, the day (Silvester) a calendar, the measures one facts board
  ("Das steckt drin") on the spoken numbers, the punchline noun a slam, the price a hero + money rain.
* **A third-party clip with no speech plays whole after the last sentence** (`--clip "URL|start|end|name|end"`;
  a vault name is reused, no URL fetch) with a credit chip (`credit_tag`, "Video: <creator>").
* **Smooth cuts:** one verb serves both halves ("verkauft werden und gezündet werden" -> "verkauft und
  gezündet werden"): `editing_intelligence.domain.semantic.coordinated_ellipsis`. Look for more such
  German repairs and add them there, deterministic, no model.
* **Effects are felt, not heard:** the owner turned them down three times. Shorts bed: effects 22 LU under
  the voice, emoji -54 dB and keyword -40 dB class gain. Never raise them to pass a gate.
* A dark clip (night sky) is not a letterbox: the gate ignores frames that are black all over.

## Do not

* write standalone scripts for one video; touch other contributors' uncommitted work (`git status` first);
  claim "done" from unit tests (render, look, measure); make a finished Short with a bare speaker stretch;
  invent text on screen (only spoken words, names, numbers from the brief); kill processes broadly.
