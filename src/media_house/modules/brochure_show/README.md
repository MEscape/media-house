# Brochure Show

The stage picture of a brochure video ("Prospekt-Show"): the brochure floats beside a framed
face cam over a background plate, follows what is said, slides spreads in, pushes onto the
product being talked about and lifts products out of the page in a focus moment. One rendered
video covers the edit's talking clips; the timeline places it on the cover track.

## Flow

```text
PDF ──PdfiumBrochureReader──▶ PagePrimitives (text runs + embedded pictures, visible bbox, alpha)
     ──layout.read_page──▶ BrochurePage / BrochureItem (name, price, pack, article, picture, focus box)
timeline words ──mentions.find_mentions──▶ Mention (item | page | brochure named, score, evidence)
mentions ──stage.plan_stage──▶ StagePlan (shots: HOST / SHEET / ITEM, focuses)
plan ──motion.frame_state(t)──▶ FrameState (sheet layers, camera, face cam rect, focus amount)
FrameState ──FfmpegStageRenderer──▶ stage video (parallel chunks, float32 compositing, x264)
plan ──qc.assess──▶ findings with timestamps (report JSON)
```

## Rules worth knowing

* **Reading a page** (`domain/layout.py`): a name is a line followed by a footnote marker
  ("Orc (3)") or ending in ®/™, set larger than the body text, or a name the brief knows. A
  price is set large ("19,99", "280,-", or euros/comma/cents as three runs). Names, prices and
  pictures are paired by an optimal assignment per page (`domain/assign.py`), so an unusual
  setting (name top right, price top left) does not steal a neighbour's price. A price tag
  never starts above its name. A name set alike twice is two variants ("Superböller 1 Tiger
  Bomb"); a much smaller repeat (an order-form line) is not a product.
* **Following speech** (`domain/mentions.py`): squashed fuzzy names (ASR spellings), shortened
  names, aliases, spoken prices ("neunzehn neunundneunzig") as confirmation, "Seite N", brochure
  cues (region / market towns) that move the context. A jump to another brochure or a far page
  needs a clearer match or the price; everyday words ("wunderbar", "Crackling") need the page
  context or the price; a comparison ("wie bei Powder King") is kept but does not move the stage.
* **Editing** (`domain/stage.py`): HOST layout before the first product and after long talk;
  a new spread is shown whole before the push; the camera never moves twice within `min_hold`;
  products named in quick succession on one spread are framed together; FOCUS only for a
  product talked about long enough, with a gap between focuses and a share limit.
* **One design** (`domain/look.py`): one glow, one shadow, one radius family, one motion
  vocabulary for face cam, sheet, cut-out and card. Retailer/channel looks change tokens only.

## Product pictures and the library

`ProductArtSource` (implemented by the media pipeline, `media_pipeline/application/brochure_stage.py`)
receives every product picture of the PDF (`save_picture`: RGBA, the designer's soft mask applied,
transparent margin trimmed, 64-bit dHash). The designer's own cut-out is used as is; an opaque
picture stays the original crop (never an unchecked automatic cut-out). Each picture is kept in the
asset vault (kind `packshot`, tags `brochure`, `source:<tag>`, `page:<n>`, `dhash:<hex>`,
`variant:<kind>`, `article:<nr>`). A later brochure reuses a kept picture only when the picture
hash is close (≤ 6 bits) AND the article number or the name matches; unsure means a new entry.

## Reuse and identity

The render is named after a fingerprint of every input that changes its pixels (PDF content,
words, clips and face windows, look tokens, rules, plate, fonts, version). The pipeline stores it
as a derived asset of the anchor recording (`brochure_show.stage`); the same inputs reuse it.

## Pipeline

Stage `brochure_stage` (`--stages brochure_stage`, `--brochure PATH|TAG|TITLE|CUE,CUE` or the run
config's `brochures`, `brochure_plate`, `brochure_logo`, `brochure_known_names`,
`brochure_aliases`). The timeline places the stage over the talking clips (cover track) and keeps
only full-frame graphics over it; sound design hears sheet slides (whoosh) and focus pops (pop).

## Not in scope / limits

* No person matting for the face cam (no segmentation model on this machine): the cam is framed.
* No OCR path yet for brochures without a text layer (scanned flyers).
* Embedded product pictures are ~100 dpi in these PDFs: focus cut-outs are upscaled at most 2.2x.
