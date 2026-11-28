# Shorts engine: improvement log (Pyroteam Short, 2026-11-20/21)

Rule kept throughout: **no hand edit of a render or of a Resolve timeline.** Every change is in the
production code and reached the Short by re-running the pipeline (`mh-pyro-out/v8short/run.sh`,
new Resolve project per run). Resolve was only read (clip properties, to find a cause).

Files here:

* `eval-baseline-v7.md` : independent evaluation of the Short as it was (fresh agent, read-only).
* `eval-v10.md` : second fresh evaluator, v10 against v7.
* `eval-v13.md` : third fresh evaluator, v13 against v7 (written by the evaluator).
* this file : decisions, what changed, what was measured, what is still open.

## 1. Decision: no new "Editorial Opportunity Engine" module (yet)

The Opportunity Engine (`modules/opportunity_engine`) already is the "what and why" brain
(signals, mining, curation with reason codes, a 180-type catalog, the scene composer); the Motion
Graphics Engine is the "how it is drawn". The Shorts lacked three **connections**, not a module:

1. editing opportunities tied to the *spoken point*: `camera_arcs(emphasis=...)` now snaps a framing
   step to the moment a graphic or figure lands (done);
2. a layout decision per screen recording (done for the page crop, see 3);
3. a measured check of the rendered file (the Short gate now also measures framing).

If editing / presentation opportunities outgrow the compiler they become categories of
`opportunity_engine` (the catalog is data), still not a new module. Revisit after `eval-v13.md`.

## 2. What the first evaluator found (v7)

14 jump-cut fragments with no arc, hook never answered, ending cut mid-sentence ("spart ihr
maximal"), strongest moments missing; a screen-recording strip over the speaker's eyes with browser
bar and taskbar still in it; product cards with 65 % dead plate and a wrong product name; nothing
landing on spoken emphasis; 2.5-3 s dead air; captions starting at 3.5 s. Face framing was
*mostly fine* (80 % of frames within x 0.50-0.60): that corrected my own first assumption.

## 3. Changes (all with unit tests; `ruff` and `mypy --strict` clean on the touched modules)

| area | change | where |
| --- | --- | --- |
| face detection | a small face in a wide shot (head ~57 px at 640 px) was **never found** (0 faces in 532 frames); window-by-window fallback finds it | `video_intelligence/infrastructure/mediapipe_engines.py` |
| face tracks | found faces were never turned into tracks | `video_intelligence/domain/derive.py` (`_with_faces`) |
| reframing | one speaker lost and found again was several face tracks and the window held an old position: merged | `reframing_intelligence/domain/elements.py` (`merged_faces`) |
| reframing | new profile `shorts_talking_head` (dead zone 3 %, 1.78x enlargement allowed), default for a portrait output | `reframing_intelligence/domain/profile.py`, `media_pipeline/application/executors.py` |
| gate | rendered-frame composition judge (centre, headroom, edge cut, size, jumps) as `framing_*` findings, contract `FaceFinder` | `media_pipeline/domain/composition.py`, `short_gate.py`, `short_review.py` |
| story | a thought never ends on a promise ("spart ihr maximal."): the next sentence is heard with it | `editing_intelligence/domain/narrative.py` (`_closed`) |
| story | a Short plays hook, context, items, **payoff, call to action last**; the timeline follows that order, the validator no longer applies the long video's section order to a narrative cut | `narrative.py` (`_skeleton_order`), `engine.py` (`play_rank`), `validation.py` (`narrative`) |
| captions | a transparent effect layer (money rain) counted as a "full-screen card" and hid the captions for 3.5 s | `caption_engine/application/views.py`, `short_review.py` |
| screens | new screen style `page`: the page window is cut out whole (no browser bar, no taskbar), full width, nothing around it; look-closer zooms every ~2 s on a held page | `edit_plan_compiler/domain/punch.py`, `resolve_adapter` (views, translate, Fusion `_float_card(page=True)`) |
| screens | the speaker behind a floating page / card is blurred (`card_blur`) | `edit_plan_compiler/domain/focus.py` |
| editing | framing steps snap to landing graphics | `edit_plan_compiler/domain/punch.py`, `engine.py` |
| robustness | pitch-engine cache identity no longer needs the native library (Windows Smart App Control started blocking `parselmouth` mid-session) | `audio_intelligence/infrastructure/acoustic_extractor.py` |

Cache keys bumped where results changed: face analyzer revision 2, derivation `tracking` 2,
reframing analyzer 9, `EDITOR_VERSION` 34.

## 4. Measurements (same face finder on the delivered files, 2 frames per second)

| render | what changed | faces found | face centre x median (p10 / p90) | gate |
| --- | --- | --- | --- | --- |
| v7 baseline | deterministic policy | 104/118 | 0.545 (0.478 / 0.574) | not measured |
| v8 | face windows, `generic` profile | 104/118 | 0.500 (0.363 / 0.545) | `framing_face_off_centre` 0.42 |
| v9 (AUTO) | + `shorts_talking_head`, merged tracks | 104/118 | stretches that were 0.19-0.34 now 0.50-0.56 | **framing passed** |
| v13 (AUTO) | + ending, captions, page screens, story order | 92/112 | 0.507 (0.455 / 0.564) | framing passed; `longest_still_s` fails (7.0 s, then 4.0 s after the automatic retry) |

v8 was **worse than v7 on the spread**, which only a rendered-frame check could show: the second
take's face track began at 118 s, so the window held a stale position (found by reading the live
Resolve clip properties and the stored reframing keys, not by guessing).

Story, v7 -> v13 (frames and captions): hook captioned from the first second (was 3.5 s); the
ending is a whole sentence ("spart ihr maximal. Ihr bekommt 5% Rabatt."); the total ("genau 487,02")
now comes after the items and the code last; length 56.2 s (was 58.9 s).

## 5. Open, honestly

* **Gate still fails** on `longest_still_s` (4 s after the retry). Cause not pinned: my own
  pixel-difference probe sees frequent change, the gate's measure ignores caption changes. Needs the
  gate's `compare_frames` on the delivered file, per stretch.
* **Recall:** the strongest raw moments (Cheatcode reveal GX012002 ~201-232 s, King-of-Bling
  finale GX012003 ~194-272 s, "Fehlkauf oder Jackpot" GX022002 ~139-170 s, "Tippfehler"
  GX022002 ~364-379 s) are still not in the Short. The advisor chooses from all sentences; a
  deterministic *moment inventory* (superlatives, price shocks, reveals, reactions) that tags the
  sentences it is shown is the next step (brief section 4), not built.
* **Wrong or thin graphics:** the full-screen "ALPHA" card (planned layout is right: packshot
  large in the middle, title low; the render shows it small at the top, cause not found) and a
  packshot that names Alpha while the speaker says Ahsoka/Asoka.
* **Joins that read wrong:** "Super Böller 2 ... Kaliber 38 mm ... kosten 18,95" joins two products.
  The reviewer (a model) names such joins; nothing repairs them yet.
* **Swaying speaker:** the adapter holds one Pan per clip; a lean inside a clip is not followed
  (design: key the Fusion `Center`, needs a live check of its units).
* **Dead air** (~1.4 s around 38 s) and the opening 0.75 s of a blurred lean-in (`hook_lead_in`
  suspected, not proven).
* The brief's long-form side: the face fix, the composition judge, the page crop and the emphasis
  snap are format independent; the long-form run was **not** re-rendered. The editing density and
  story order work is Short-only by design.

## 6. Independent evaluations

* v7 baseline: `eval-baseline-v7.md`.
* v10 vs v7 (`eval-v10.md`): "slightly better, not clearly better"; gains: hook captioned (1.5 s vs
  3.5 s), whole ending, plate time 5.0 s -> 2.4 s, faces within x 0.45-0.60 in 89 % of frames (84 %).
  Not fixed or new: strip with browser chrome (this is what led to the `page` style), same story,
  dead air. It named the module for each of its top 10.
* v13 vs v7 (`eval-v13.md`): "better than A, but not clearly; would not publish as is". Better:
  orphan sentence gone, first caption 1.6 s (3.6 s), page windows without browser bar / taskbar and
  no longer over the speaker's eyes, complete last sentence. Still wrong: 30.0-35.1 s "Mit einem
  Kaliber von 38 mm. Die kosten 18,95" never names the Shellrockets and reads as the Superboeller's
  data (the "FUNKE" caption is still up); the payoff "genau 487,02" does not answer the 500 euro
  question and may be an older cart state (`fakten.md` says 503,12 EUR final: **check with the
  owner**); counter "mit Rabattcode" shown before the code is introduced; code card sits in the
  bottom 20 % platform zone; ends on a head turn, no comment prompt; face centre x median 0.525
  (A 0.556) but outliers 0.75-0.81 at 36.0-36.5 s and 56.1 s; cut density unchanged (4.4 vs 4.1
  visible changes per 10 s). Strongest footage still missing (King of Bling finale GX012003 194-273 s
  with its preview video in 02_scr ~1081-1106 s, Fehlkauf-oder-Jackpot GX022002 139-170 s, real CTA
  GX012003 405-427 s). Note: on disk GX012003 is 431 s, GX022002 532 s, GX032002 138 s.

## 7. Environment notes for the next person

* `mediapipe` is installed with `uv pip install --no-deps` (a second OpenCV would clash); it is in
  the `vision` extra of `pyproject.toml`. Model files: `%LOCALAPPDATA%\media-house\Cache\video_intelligence\models`.
* Smart App Control (enforcing) blocks unsigned native libraries unpredictably; do not bypass it.
* `tests/unit/video_intelligence::test_running_out_of_gpu_memory_...` fails without an NVIDIA driver.
* Source files are CRLF; scripted edits must read with `newline=''`.

## 8. Second pass (v14-v19, 2026-11-21): the owner said "shockingly bad"

Owner complaints after v13: not all importances covered, VFX not full height, screen recordings not
full height, motion graphics (product "battery" cards, counters) not centred, the Short never says it
is about Pyroteam Store. Each had a measured cause (read from the plan documents and, read-only,
from the live Resolve clip's Fusion tools):

| complaint | cause found | change |
| --- | --- | --- |
| VFX not full height | every VFX skin drew on a 1920x1080 design canvas that `UI.full()` scaled into the frame: a 16:9 strip (608 px) of the 1920 px tall frame | `fx_kit.js`: a portrait frame gets its own tall canvas; money rain also seeds its first wave over the whole height |
| screen recording not full height | the Fusion comp renders at the clip's own 1280x720 canvas, Resolve then fits that into the portrait width: every "page" was a 608 px strip | new screen style `fill`: a 9:16 window of the page (full page height) panning from the picture to the title and price, drawn as high as the comp canvas, the clip enlarged by its Resolve zoom (`translate.py`), pan = keyed Fusion Crop `XOffset` (`punch._fill`, `views._card`, `scripting._float_card`) |
| graphics not centred | `room_for_skin` gave every scene part (product card, counter) the landscape "free band beside the speaker"; the 9:16 identity had a small left/right callout box and a card zone of 79 % x 75 % | identity v3: one centred stage under the chin (`callout_left/right` aliases, validator accepts identical aliases), captions a little lower; portrait scene parts draw in the planner's zone, centred, up to 2.4x; the hero card is laid out tall (`product_sticker.js`) |
| not about Pyroteam Store | nothing knew the shop's name | `brand` / `brand_url` settings: a brand title over the opening and the last 2.5 s (`short_form._brand_card`); `narrative._named` makes the sentence naming the shop join the call to action (else follow the hook); the advisor is told the subject and a six-point importances checklist (stake, where bought, biggest item, cheap/surprising items, total, code) |
| not all importances | the advisor had no subject and no checklist | see above (prompt v9); a deterministic moment inventory is still not built |

Gotchas that cost renders: graphics are cached by `PLANNER_VERSION` / `SKINS_VERSION` / `RENDER_VERSION`
(a JS change alone reuses the old picture: v16 was identical to v15); the project style is pinned to the
identity version it was resolved with, so a Short now asks for the newest identity (`identity_version`
in `executors.py`); identity versions are digest-pinned (v3 added, v1/v2 untouched).

v19 contact sheets in the scratchpad were checked by eye; the independent evaluation is `eval-v19.md`.

## 9. Cutting faults the owner named (v20-v24): cut-off cents, dead time while looking away, no link after the hook

Both faults are in the shared cutter (`editing_intelligence`), so they hit long-form videos too.

**Cut-off cents ("512" without "65 Cent").** Measured on the real take (GX012003, 308-337 s) with an
audio energy trace: the speaker says "... bei", looks at the laptop for 9.5 s, then says "512 Euro"
(322.1-323.1 s), breathes, and says "65 Cent" (325.3-326.1 s). The transcript puts "512,65 Cent" at
322.3-322.8 s (the aligner squeezes the words after a long silence into half a second), so the cut
landed at ~323 s and the cents were gone. Fixes: `cutpoints._heard_end` keeps measured speech the
transcript has no words for right after a sentence (longer reach after a figure or a unit);
`views._speech_runs` now also looks in mostly silent gaps (it skipped everything over 80 % silent).

**Silence while looking away.** The aligner also stretched "bei" over the 9.5 s silence (312.3-322.2 s),
so the gap between words was 0.1 s and no editor rule ever saw the silence. Fix: `speech.clipped_words`
cuts a word back to the spoken side when a measured silence (the pause list is independent of the
words) lies inside it. New signal: `video_intelligence` writes an `eye_contact` curve (1 facing the
camera, 0 head turned/down or no face; measured on landmarks: at the camera yaw < 9 deg, at the laptop
58-90 deg or no face), `VideoFacts.away`. Rule (`AWAY_SHARE/GAP/KEEP`): a silent gap with at least 60 %
looking away and 0.35 s or more is cut to 0.08 s, overriding `pause_keep`, `lead_in`, `tail_out`, the
"dramatic pause" and "pacing says meaningful" holds. A silence is never cut while speech is heard in it
(looking away but still talking stays).

**Link after the hook.** The advisor filed the shop-link+code sentence as "context" so it played
second. Now: a sentence that says the code always plays last as the call to action (`_with_code`), the
sentences that name the shop (plus the "Bestellt ..." sentence before them) follow the hook
(`_named`, searched among all sentences, also those judged cut) and are never trimmed.

Verified on the audio of the delivered Short (ASR of v22/v23): "... liegt bei 512,65 Euro" complete, no
stretch of silence over 0.5 s. Not verified: the new eye-contact rule on a take that looks away while
silent in the final cut (the plans log "looks away" notes, 4-6 per plan, v20).
Caveat for the owner: the creator says "512,65 Cent" in the raw take (a slip); the caption and counter
copy it. `fakten.md`: 512,65 EUR is the Zwischensumme before the code.

## 10. Rapid fire of full-screen article cards (v28-v30, owner request)

Owner: motion graphics full screen; keep the old look (black grid, fire embers, the article with its
name popping up); show literally every article, very fast.

* `showcase.plan_showcases(rapid=True)` (a portrait Short): every named article with a picture is a
  hero card (black grid + embers, packshot large, name) of at most 1.1 s, cut in as the name is said
  and out as the next article's card comes (shortest 0.5 s); not twice within 8 s; never over a screen
  recording or another full-screen card.
* A Short's scene parts (counter, product card with price, code, budget) are full-screen too:
  `layer4_inputs._full_screen` (variant full, at most 2.2 s); in a tall frame `scene_kit.room` draws
  the dark grid + ember ground and scales the part up to 4.2x in the middle of the frame.
* The story advisor is asked for 10-16 different articles, each as short as it can be told
  (`llm_advisors` prompt v10).

What the three renders showed: the Short is now a montage of full-screen black-grid cards (Asoka,
Crackling Beam, Mephisto, King of Bling, the 500 EUR budget card), screens full height, rapid cuts.
Not every article: (1) a card needs the article's name to be matched in the transcript AND a picture
(13 packshots in 03_pck + shop stills); whisper hears "Ion", "Eidos" for Aeon, Aidos, so those never
match; (2) the article's own screen recording takes the slot (no card over a cover shot); (3) the
Short is 58 s: about 12 articles fit with their prices. Open: name matching by sound (aliases from
the shop list), a name-only card for an article without a picture, the gate's `caption_coverage` 0.80
and `longest_still_s` findings.

## 11. Screen recordings that match what is said (v31-v34)

Cause (checked on the plan): three separate places choose a shop-recording clip and none looked at
which article the Short says at that moment. (a) The auto brief makes one cover wish per raw sentence
and a sentence naming several articles got only the first one's page ("Agathia, Mephisto" showed
Agathia while the Short said "Mephisto"). (b) Section inserts took the footage a wish or the B-roll
search offered for the section. (c) The coverage planner ranks pictures by loose text match.

Fix: `product_pages.py` (the capture's `page_seen` windows, a spoken word within 0.8 similarity of an
article's distinctive words names it: "Ahsoka" is Asoka). A cover over speech shows the page of the
article named in the run of sentences it sits in (`wishes._page_for`, `inserts._on_the_named_page`,
`coverage._on_the_page`); a shop clip over speech that names no article of that page is left out.
Config: `shop_capture` (path of `shop-capture.json`) in `cfg.json`, `EditConfig.product_pages`.
Checked on v34: every screen clip is the named article's page (Asoka, Crackling Beam, Mephisto, King of
Bling). Not covered: a sentence that gives only the price ("Die kosten 9,95") after the name sentence
is cut away; it gets no screen.
