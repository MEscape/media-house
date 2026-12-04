# How a Short gets its motion, and how a missing scene part is added

The owner's rule (2026-12-01): every Short is made with **maximum interactivity and motion design**,
through the pipeline (Resolve timeline, catalog look, black grid), never with a side script. When the
catalog has nothing for a moment, **build the part, do not skip the moment.**

## The loop for every Short

1. Run `scratch/run_pipeline.py` (Aldi example: `--opportunities --format-profile shorts_haul`,
   Resolve render). A take without a script gets its brief from the speech
   (`opportunity_engine/application/speech_brief.py`); a project folder (`NN_cam` + `NN_pck`, `NN_gfx`,
   `NN_arc`) supplies pictures, logos and the brochure page.
2. Read the run log for **`Motion gap [start, end, said]`**: a stretch of 2.5 s or more with no graphic,
   and the words said in it. Also look at a contact sheet of the render
   (`ffmpeg -i out.mp4 -vf "fps=1/0.8,scale=150:267,tile=14x3" sheet.jpg`).
3. For each gap pick the closest part of the catalog (`scene_parts.py`, 130+ parts; the Shorts family in
   `scene_parts_catalog/shorts.py`). A part exists but nothing picks it: add a **rule** (below).
   Nothing fits the moment: **build a new part** (below).
4. Re-run; repeat until no gap and every spoken fact, name, price, date and question has a visual.

## Build a new scene part (about an hour of work, all reusable)

1. **Skin** `src/media_house/modules/motion_graphics_engine/infrastructure/skins/sc_<name>.js`: reads
   `P.content.scene` (the spec), uses `K` (kit.js) and `SH` (short_kit.js: `SH.pop`, `SH.shake`, `SH.box`,
   `SH.chip`, `SH.burst`, `SH.fit`, `SH.beats`), the palette `P.colors`, faces `K.font(role)`,
   `K.ground(...)` for a full-screen part on the black grid. Rules of the render: workers seek any frame, so
   build everything synchronously, give every tween its own `fromTo` (use `SH.pop`), no clock, no random
   (`K.rng`), pictures as CSS backgrounds (`SH.pic`).
2. **Part definition** in `scene_parts_catalog/shorts.py` (`part(name, stage, required, note, images=,
   use=, fields=)`). `use` is what the beat planner (a model) reads: say WHEN, in the speaker's terms.
   Parts that need a picture (`images != (0, 0)`) are not offered to the model: give them a rule.
3. **Preview** in seconds: `.venv/Scripts/python scratch/preview_skin.py sc_<name> '<spec json>'
   --duration 3 --times 0.4,1,2 --out C:/tmp/x.png [--variant full|overlay|band] [--image p.png] [--back frame.png]`.
   Look at it; fix it. (`--variant overlay` + `--back` shows it over the speaker.)
4. **Sound**: add the part to `layer4_inputs._SCENE_SOUNDS` (what the part DOES: `reveal`, `drop`, `fly_in`,
   `pop_in`, `register` ...). Money named in a Short is always the till (`for_shorts`).
5. **Planning**: a quiet part that has a loud sibling goes into `SHORTS_LOOK` (same spec fields). A new
   moment gets a composer rule in `opportunity_engine/domain/scenes.py` (`_cta`, `_ribbon` are examples;
   rules read the speech, the number ledger and the pictured products) or a still rule in `stills.py`.
6. **Test**: a sample spec in `tests/unit/motion_graphics_engine/test_catalog_shorts.py`; a composer test
   in `tests/unit/opportunity_engine/` for a rule.
7. Bump `SKINS_VERSION` in `domain/skins.py` (the graphics cache key includes it).

## What every Short should have (the checklist the prototypes set)

date -> `calendar_flip`; shop/brochure named -> `brochure_page` with the offer circled + the logo sticker;
count of products -> `ribbon_minis`; each named product -> hero card with rank slam, floating product,
tumbling name letters, starburst price counting up (+ till); facts -> `facts_board`; a rule/limit ->
`stamp_slam`; the punchline -> `keyword_slam`; "no X needed" -> `doc_cross`; a big money moment -> dollar
rain (vfx_engine, `creator_fun`); the closing question -> `cta_vote`; a wipe before every full-screen
scene; pop on every pop-up, whoosh on every fly-in, till on every price; third-party clip -> credit chip.

## Zones of a 9:16 frame (parts must respect them)

| Zone | Height | Use |
| --- | --- | --- |
| above the head | 4-20 % | banners (`UI.room`/`K.fit` portrait), ribbons, keyword slams, logo stickers |
| face | 20-46 % | nothing |
| chest | 46-60 % | stamps |
| captions | 60-74 % | reserved for the captions |
| below the captions | 75-88 % | mini cards |
| platform buttons | 88-100 % | nothing |

Full-screen parts (`K.ground`) own the frame but leave the caption band free.

## Fix a finished Short without a full rerun (`--patch`, `--cover-clip`, `--cut-word`)

A run is never right at every second. Do not re-plan the Short: say what is wrong at a **timeline second of
the last render** and run the same command again with `--gate-iterations 1 --patch patch.json`. Only the
named graphics change; every other graphic keeps its cache key (only new parts are drawn), and the stages
before the graphics (analysis, story, edit) are reused as they are.

```json
{"graphics": [
  {"at": 30.0, "drop": true},                           // every graphic that starts within 0.6 s of 30 s
  {"at": 30.0, "window": 1.5, "drop": "keyword_slam"},  // only that part
  {"at": 31.2, "add": {"component": "stamp_slam", "spec": {"text": "AB 18"}, "duration": 2.4}}
]}
```

* `drop` + `add` at the same second is a replacement; wipes follow the scenes that remain.
* `--cover-clip "vault name|phrase said|footage start|seconds"` lays a kept vault clip over the sentence that
  says the phrase (the voice plays on, the creator credit chip shows); fetch clips with `scripts/asset_vault.py`.
* `--cut-word "erwerblich,"` cuts a spoken false start (the first time that word is said).
* `--transcription-prompt "Pyrounion, Röder"` names the brands; near misses in the transcript are written as given.
* A clip that is not a take (an outro, a cover) is inspected by the runner: its frame rate decides how it is cut.
