# screen_recording_intelligence: a recording is structured UI media (prompt v3 section 5)

Fixes the owner's symptom 4: a screen recording must **start when the narration reaches that
step** (not at its first frame) and be **cropped to the page**.

```text
FfmpegRecordingProbe (FFmpeg gray frames at 4/s + numpy)  -> Measurements
   change, vertical scroll, cursor blob, brightness, "page layout present", static bands
RapidOcrTextReader (after every page change + every 4 s)  -> TextBox list (merged over time)
domain: events (click, scroll, navigate, load, type, dead) -> crop segments + start of the page
        -> align narration steps with events (monotonic DP: text + kind) -> sync points
        -> retiming (cut dead time, compress scroll/load, hold before an event, jump cut when
           the steps are not consecutive in the capture; never faster than 1.25x on what is read)
        -> virtual camera keys + re-timed cursor path -> blur masks, hard fails
```

* **Crop:** static pixels (taskbar, tab strip, address bar) are the ones that stay at their median in
  90 % of the samples; the page is the rest. A recorder window or the desktop at the start does not
  match the layout, so `start_rec_t` is when the page first shows. On the Lidl capture (1280x720,
  3:35): page starts at 3.5 s (OBS before), crop y 0.078-0.933, a 1920 px output needs 1.5x upscaling
  (flagged: soft).
* **PII and payment:** OCR lines are classified (email, IBAN, card with Luhn, address, greeting+name,
  order number, phone with a marker, account menus, low-confidence data-like text = blur). Every hit
  is a mask re-measured every 0.2 s (0.1 s on a UI change). A payment word on screen is a **hard
  fail**; with no OCR run the plan carries a `pii_unchecked` hard fail: it never claims "clean".
* Pure domain (no numpy there); adapters in `infrastructure`. Public API: `application/contracts.py`.

## Limits (honest)

* Sync accuracy is not measured against hand-labelled recordings (none exist); the probe is tested on
  a synthetic capture with known layout, navigation and scroll. The Lidl capture has no labelled
  events, and the narration of S05 (44 s) covers a 3.5 min capture, so alignment relies on OCR text.
* The cursor is the compact blob that moves while the page is still (4 samples/s): good enough to
  place a ripple, not a precise track. No click is observed, only inferred (dwell then change).
* Typing detection needs OCR growth of one text line; not exercised on real data.
* Blur masks are planned, not rendered; the renderer must re-measure them and treat doubt as blur.

## Shop sessions (2026-11-17)

`ReadShopCapture` (`application/read_shop.py`, domain `domain/shop.py`) reads a recorded online
shop back into facts: the address bar every few seconds (which page when; account and checkout
pages are marked private and reported as unusable spans), every second of the cart pages (rows:
name, unit price, quantity, line total, each kept only if unit x quantity = total; rows of all
frames merged, OCR slips and cut-off names joined) and the cart summary (subtotal, VAT ...). The
lines must add up to the cart's subtotal (`lines_match_subtotal`). The OCR port reads a region
(`TextReader.read(..., region=)`) and decodes many whole-second frames in one FFmpeg pass.
Orchestration: `scripts/extract_shop_capture.py`, `scripts/extract_shop_pictures.py`,
`scripts/shop_facts_table.py`. Tested on synthetic boxes (`tests/unit/screen_recording_intelligence/test_shop.py`);
on the Pyroteam capture: 28 products, 35 packs, lines = subtotal 512,65 €.
