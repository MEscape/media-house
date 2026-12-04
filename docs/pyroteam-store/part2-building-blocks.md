# Unboxing building blocks (Pyroteam Part 2)

Reusable parts that opened the long-form unboxing. Each is data plus code in the existing modules;
none is specific to one video. **One command makes the whole video:** `scratch/run_pipeline.py`
builds the derived clips itself before it plans (`scratch/derived_clips.py`, driven by the run
config entries `showcase`, `recap`, `montage`, `screen_card`). The `scratch/make_*.py` scripts are
only previews of the same functions.

## Hook: showcase window (`vfx_engine`)

`ShowcaseLayout` and `render_showcase` composite a second recording into a rounded, bordered window
over a talking-head take. The window opens big at centre stage while the main picture is calmed
(blurred and dimmed outside an ellipse around the speaker), then moves into a corner and the calm
lifts. The window is a mosaic that resolves in steps, or a **veil** that never resolves and pulses
between two block sizes (a teaser). With `person_matte` the person stays sharp inside the mosaic
(`visual_asset_generation/infrastructure/static_matte.py`: on a locked-off shot BiRefNet cuts the
person out of a few frames, the rest is the difference from the clean plate). Fixed sound effects
(`sfx`: a riser that ends at the opening, an impact, whooshes) are mixed under the take and limited.
The result is a derived ProRes 422 HQ clip with a provenance JSON; it replaces the take in the
inputs, the original is untouched.

## Recap: `part_recap` (motion catalog `cre_part_recap_sequence`)

A VHS rewind covers the cut, the previous part's thumbnail slams in beside its name and a rewinding
timeline, a rounded window opens onto the recap clip, then the window grows past the frame and the
new part's name slams in. The grid ground with rising sparks stays around the window. The recap clip
is built from the **best lines of the earlier part**: its YouTube captions are scored
(`vfx_engine/domain/highlights.py`: money, numbers, the shop, superlatives, questions, punchy
sentences), the best ones apart from each other become fast cuts in the order said, each cut snapped
to the quietest instant so no word is clipped, each fragment keeping its own sound. The running
timecode follows the true moment of each cut. Cues for the sound design are read from the spec.

## Montage (`vfx_engine` `montage`)

`measure_moments` scores 1.2 s windows of a clean stretch (colour, sharpness, light and, from the
video analysis' `motion_energy` curve, how steady the camera is; the first 1.5 s and the shakiest
stretches are never used, the worst fifth is dropped). `cut_list` turns them into cuts at a tempo
(two beats, one, a half, a quarter, a held last shot; push-in and pull-out alternate, each stage
flashes). `render_montage` renders and grades low-light footage (clean-up, bloom, grain). The
`cinema_bars` letterbox lies over the montage only; its arrival sounds as an impact with a riser.

## Shop recording: `window_card` (motion catalog `cre_window_card`)

The recording is cropped by the screen recording analysis (no tab strip, address bar or taskbar,
starts when the page first shows, not in the recorder) and scaled into a window; `window_card` paints
the channel ground (grid, ember glow, sparks) around it with the logo above, the address (shown as
the brand writes it: `brand_url`) and a title below.

## Placement and stacking

`interludes` (config) are whole clips placed after the sentence that says their phrase, untouched
(a montage, a recording, a recap have no sentences to edit, so they are not `inserts`); a recording
without speech carries a silent track. Full-frame effect overlays lie on the cover track, so the
sponsor label ("Werbung") stays on top of them. A VFX-baked clip on the main track counts as main
picture in quality control.

## Silence and handling noise (`editing_intelligence`)

The `unboxing` profile is the fast creator style (a short beat per pause class, a longer one before
a reveal). A gap with loud, voiceless activity and no voice (packaging, a box put away) is
`OBJECT_HANDLING`: cut like silence, down to a 1.2 s glimpse of the action. A bang the speaker points
at ("hört ihr den Knall") and any gap with a voice stay. Pause cuts rely on forced alignment, not on
the recogniser's word confidence; uncertain gaps stay as footage.

## Montage: perspectives (`vfx_engine` `montage`, `cut_list(order="progress")`)

The montage moves on: each recording's moments are taken in the order of the footage, so no slice
replays a stretch an earlier slice showed. Every slice looks at the footage differently from the
one before (`PERSPECTIVES`: wide, close left, low, close right, mid), and with `also` entries in the
config the montage switches between several recordings of the same subject.

## Short options

* `--overlap-voices [SECONDS]` (default 0.3): overlapping voices. The next sentence starts while
  the last word of the one before still rings out (`editing_intelligence.domain.assemble.voice_overlaps`).
  Bounds: the silence after the last word, the silence before the next first word, and 0.4 of the
  last word's own length; only measured (forced-aligned) word times; the earlier sound fades out
  across the overlap, the picture follows the sound (L-cut). The plan check allows exactly that
  (sound may run past its picture, never end before it; a declared overlap with a matching fade).
* `short_bookends` (run config): the channel intro/outro as 9:16 clips with a mosaic at their
  opening and closing (`vfx_engine/infrastructure/bookend_render.py`): intro logo enlarged, outro
  whole (its handles sit at the edges), blurred filler around.
* The code and the address come from the brief: `opportunity_script` (e.g. "Gutscheincode
  5MESCYT ... pyroteam-store.de") and `brand_url`; the planner then shows the coupon ticket when
  the code is said and the address as typed search / address bar.

## Short from a long video: voice-over take, all products, tall montage

The take is only a voice (the owner reads his receipt aloud). Its picture never shows: with
`voice_track` the run edits a copy with a black picture (same sound, same time), and the picture
comes from covers and one derived clip. Run config entries (`scratch/run_pipeline.py`, built by
`scratch/derived_clips.py`):

* Opening (over the take's first sentence): `overview` (the collection as a mosaic that stays
  pixelated) then `montage` (tall, short stages, no bars).
* `product_reel`: the take's product lines (`vfx_engine/domain/product_reel.py`) are looked up by
  their distinctive words in the transcripts of the long recordings (the make, counts and links
  at the name's edges are dropped; `aliases` repair a name the recogniser garbled). For every
  product the two to four best recordings are searched by `vfx_engine/infrastructure/
  product_finder.py`: the frames around the moment it is named are read with RapidOCR (a name
  read on the box settles which article it is and that it is large and in focus) and, where the
  lettering cannot be read, with CLIP (the video analysis' model) against a description of a
  box held up; the best 9:16 crop wins. All products become ONE clip (`out`): a fast reel with a
  caption per name under a voice-over cut from the take to the names alone, each name starting
  `overlap` seconds before the one before ends (overlapping voices, mixed by
  `vfx_engine/infrastructure/voiceover_render.py`). It plays after the take's first sentence
  (an interlude); the take's list in between is cut (`excluded_speech`).
* Closing: `montage_end` (the collection again) and `screen_card` with `tall: true` (the shop
  recording in a window) are laid over the kept closing words only (`_group_covers`: a clip is
  used up by speech, not by cut pauses); the code (coupon ticket), the total (money rain, cash
  sound; "495 und 52 Cent" counts as an amount) and the facts board follow from the speech.
* An interlude's own words are never edited as content (`editing_intelligence` `_interludes`
  source filter); `carry_overrides: false` keeps cuts of earlier runs out of the plan; `cover: []`
  keeps the automatic brief from replacing the covers.
* Limits: a product the long recordings never name is not shown (the log says which); where no
  name can be read the crop is CLIP's guess and can show a neighbouring box; the footage is dim
  (a mild lift is applied); word-level cuts of the take (`speech_cuts`) exist in the editor but
  only the cuts the video can follow apply, so the list is cut whole and told by the clip.
