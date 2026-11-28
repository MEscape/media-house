# Pyroteam-Store: iterations

Every iteration is a full pipeline run (`docs/pyroteam-store/production.md`, section 3); between
them only the code or the run's inputs changed, never the video.

## v1 (17.11., 13:12-14:57, 1 h 30 min machine time)

Delivered: `~/mh-pyro-out/v1/pyroteam_v1.mp4`, 10:12 (incl. channel intro/outro), 1920x1080
29.97 CFR, H.264 + AAC.

Measured (`scripts/video_scorecard.py`): -14.0 LUFS, -1.1 dBTP, sample peak -1.4 dBFS; black
only inside the channel intro (0:15, 0:21); dead air 4x 1.2-2.8 s at 4:49-5:13; 2.8 hard
cuts/min, 22 picture events/min, longest stretch without any picture event 8.7 s.

Overlays: 14 decisions (money rain at the hook "Reichen 500 Euro ..." and at "genau gesagt
487,02 Euro", coin bursts at "Rabatte" / "spart ihr maximal", confetti at "das Finale",
doubt question marks at "Lohnt sich da der Aufpreis?", firework shells at "der Himmel brennt"
...), each logged with scores and reason.

Review (editor / motion designer / critical viewer), worst first:

| # | Finding | Cause | Fix for v2 |
| --- | --- | --- | --- |
| 1 | 8:45-9:36 the screen recording shows the shop's account page and the code editor (VS Code with the script) | the walkthrough knew nothing of ranges that must not be shown | `screen_skip` from the shop capture (21 ranges), the walkthrough never plays inside them |
| 2 | 1:00-1:45, 2:27-2:57, 4:48-6:03, 7:30-8:12: speaker turns to the laptop, long plain stretches | the walkthrough started only at the first "schaut euch" (in the last take) and covered that take only | starts at "schauen wir ... in den Warenkorb", runs over all takes, covers only lines the page shows (+1 hold) |
| 3 | "24 / 28 Asoka", "22 / 28 King Of Bling" | the composer gave every product block a rank card | rank cards only for rankings (rank column or numbered intros) |
| 4 | "GUTHABEN 0" at 3:57 | the semantic beat planner (language model) proposed "Guthaben: fast ein Drittel"; the stat part draws a number | a stat without a figure is refused |
| 5 | 1:48 full-screen scatter + table of 4 random products | three products named in passing counted as a comparison | comparison only with comparing words |
| 6 | 5 firework-type overlays, one "!" on the fragment "dabei." | no category cap, fragments allowed | max 3 per category, sentences < 4 words carry nothing |
| 7 | dead air at 4:49-5:13 (speaker reading on the laptop) | pauses that the pause policy keeps | not changed (owner's pause policy); now covered by product pages if the page shows the product |

Good: hook with money rain on the question; product packshots with names (shine sticker) on
first mention; hero cards (Schrreckschrauben, Veronica); burn-time stopwatch; price per shot
0,80 € for King of Bling (spoken "um die 80 Cent"); legal stamp "Nur an Silvester"; loudness.

## v2 (stopped before Resolve) and the walkthrough rework

v2 ran with the v1 fixes. Its decisions showed two new problems before any render:

* The OCR walkthrough (each line plays from the moment the page shows a word of it) raced
  ahead: shop pages share most words ("Feuerwerk", "Batterie", "Schuss"), so weak hits moved the
  cursor; take 2 (Nobile, Smaragd ...) showed pages of take 4's products and the cart; takes 3-4
  got nothing. Ignoring words seen in >25 % of the recording's stretches did not fix it.
* Some overlays were weak fits (glints at "Rabatte", smoke at "brennen 5 Sekunden", shockwave
  at "Kaliber 38 mm").

v2 was stopped before `resolve_execute` because another session was rendering in Resolve.

Fixes (v3):

* **Product-page covers.** The shop capture knows each product's own page in the recording.
  A line that names a product (each word as said or one letter off; "Super Böller" for
  "Superböller") shows that product's page, from 1.5 s after it opens (loaded), for the line
  (at most 6 s), once per product, never inside a range that must not be shown. Other lines
  stay on the speaker. Without shop data the OCR walkthrough remains. Result on the real takes:
  27 of 28 products get their page, in order, across all four takes (Crackling Beam is heard as
  "Crackling-Deems").
* Overlays: relevance floor 0.35, threshold 0.6 (`FX_SELECT_VERSION` 3).

## v3 (17.11., Resolve render 18:15-18:54)

Delivered: `~/mh-pyro-out/v3/pyroteam_v3.mp4`, 10:12. Measured: -14.0 LUFS, -1.1 dBTP, sample
peak -1.4 dBFS, CFR 29.97, black only inside the channel intro; hard cuts 2.8 -> **6.1/min**,
picture events 21.1/min; longest stretch without a picture event 68.2 s (8:46-9:54, the summary:
talking head with small stat cards the scene detector does not count).

Seen (contact sheets every 3 s, all 204 frames): no account page, no editor window anywhere;
27 product pages appear while their product is named (Aeon, Asoka, Nobile, Smaragd, Agathia,
Harlekin, Orchid, Medusa, Hysteria, Cosmic Chicken, Nexus, Veronica, Marina, Nebula, King of
Bling ...); no rank cards, no "Guthaben 0", no random comparison; 11 overlays (hook money rain,
"bam, riesige Crackling-Wolke" shockwave, finale confetti, "Lohnt sich der Aufpreis?" question
marks ...).

Still wrong or weak:

| Finding | Decision |
| --- | --- |
| "Warenkorb 27,70 €" / "109,35 €": a running sum of only the prices said so far, reads like the order total (512,65 €) | fixed for v4: a running basket is shown only if it reaches 80 % of the table's prices |
| "Netto-Warenwert 512,65 €": the speaker says "Netto", the 512,65 € are gross | the card uses the speaker's word; owner to decide (re-record the line or accept) |
| 4:51-5:21 and 7:30-7:51 the speaker reads on the laptop (dead air kept by the owner's pause policy) | not changed (policy) |
| summary 8:46-9:54 talking head | v4: the cart page is a known page too (shown when "Warenkorb" is first named) |

## v4 = final (17.11., render 22:53)

Delivered: `~/mh-pyro-out/FINAL_pyroteam_store_v4.mp4` (= `v4/pyroteam_v4.mp4`), 10:12.
Changes: running basket only when it reaches 80 % of the table (dropped here: 109,35 of 512,65),
the cart page as a known page, and the whole run **without any remote AI** (no keys in the
environment, started outside the repo so `.env` is not read, `MEDIA_HOUSE_AI__POLICY_MODE=
deterministic`). The local Qwen 1.5B still refines content and advises the edit (in-process).

Measured: -14.1 LUFS, -1.4 dBTP, sample peak -1.4 dBFS, CFR 29.97, **dead air 0** (was 4 in
v1/v3: the local edit plan cut the reading pauses), black only inside the channel intro, hard
cuts 6.1/min, picture events 21.4/min, longest stretch without a picture event 68.2 s (summary).

Seen: no misleading basket cards, no private page, 27 product pages + cart page at "schauen wir
gemeinsam in den Warenkorb", 11 overlays. Lost against v3: the semantic beats of the language
model router (e.g. "0,80 € pro Schuss", the F2 rule stamp, "36" in the summary) — with the router
off they are not planned; the summary 8:45-9:54 is talking head. Recording artefacts shown as
they are: a private YouTube embed on the Tape Match page (3:12), the cart drawer over Blauer
Berber (4:24).

Next steps (not done): beats with a local model through the router (allow the local fallback but
no remote keys), a summary card built from the facts table (subtotal, code, total) when the
speaker states them, cut or cover the remaining laptop-reading stretches.

## Improvement cycle 2 (18.11.): baseline review of v4 and the systemic fixes for v5

Baseline: v4 (above) reviewed against the owner's notes (Crackling Beam wrong, Schrreckschrauben
without its price, Orchid cut-out, code 5MESCYT without graphic, prices missing, silence left in,
7:07 too many comparison graphics, click sound for "add to cart") and a new systems audit
(`scripts/render_audit.py`, own rules, reads what the run put on the timeline):

| v4 finding (time) | Symptom | Root cause (module) | Fix |
| --- | --- | --- | --- |
| 2:40 | "Asoka 4,50 €" while the speaker prices the Crackling Beam ("Crackling-Deems") | `opportunity_engine` block model: one product per scene; Asoka's block span held the next product's price (same value) | figures that follow another product's name never belong to the block; new mention pass (`product_prices`): name (or one distinctive word, confirmed by the price) -> spoken price before the next product (12 s) -> table price -> price card |
| whole video | only 3 of 27 products get a price card | same block model (built for rankings) | every priced product gets one card; the running basket adds table price x quantity and shows every 50 € |
| 7:05, 7:19 | "Schuss vs the other products" (label Harlekin while Hysteria is meant), "Menge" chart of 28 products | count facts drew compare charts in any video | compare charts only in rankings or with comparing words |
| 4:48 (35 s), 7:30 (20 s), 8:04, 1:23 | speaker reads silently on the laptop | `editing_intelligence`: any energy in a pause counted as "speech the transcript missed" (clicks, typing) and protected the whole pause | missed speech must be voiced or at speech level (measured: speech 56-65 % voiced at +4 dB, laptop noise 0 % at -27 dB) |
| 3:51-4:01 | no music | `music_and_sound_design`: a track that runs out without loop region left a hole | the cue ends there and the next best other track continues (crossfade) |
| 1:08, 9:36 | code said, nothing shown | no coupon part, the brief's "Einblendung Code" unused | new scene part `coupon` (ticket, typed code, -5 % stamp); the code's spelling from the brief, never from the ASR ("5MESKYOUTUBE") |
| 0:30 | "wird direkt nach Hause geliefert" unsupported | no delivery element | new overlay `fx_delivery` (van, parcel, doorbell) + intent `delivery`; vehicle and doorbell sounds (Mixkit, licensed) as two timed events |
| 1:56, 2:28 | coin burst, firework overlay on "fliegen in den Himmel" look cheap / off-topic | no channel quality bar, no topic rule | `min_quality` per style (coins 0.6 < 0.7); config `fx_topic: ["pyro"]`: own-topic effects need relevance 0.8 |
| packshots | Pyrodrohne lid and Schrreckschrauben box cut away, Orchid print with holes, Orchid/Nebula/Crackling Beam/Tape Match pictures cut by the page | segmentation on white pages; picture finder took scrolled frames | cut-out option `solid` for packshots (fill holes, recover a lost part on a flat page when solidity < 0.75); picture finder rejects boxes cut by the column or a sticky header and searches the visit edges when needed |
| 0:26 | search scene on a white ground; result title "De" | light ground, title from the TLD | dark channel ground with ember glow (light window on it); title from the site name |
| screen | adds to the cart are silent | clicks not known | shop capture reads when the cart drawer opens (26 adds); a click sound where the edit shows that second |

Cache versions bumped so v5 really replans: `EDITOR_VERSION` 22, music `PLANNER_VERSION` 12,
`SKINS_VERSION` 3, `FX_SELECT_VERSION` 4.

## v5 (18.11.): planned, render lost

Full pipeline run with the cycle-2 fixes plus a second round found in its own plans (prices said
for a list "je 4,50", "Kaliber" bars without comparison, effects on a side meaning, coupon on the
band lane, add-to-cart clicks resolved from the shop capture). Systems audit of its plans: 1
failure (7.9 s pause at 1:23), v4: 6. The render was lost twice: Resolve stopped responding
(Windows ended it, 19:48), then the finished render could not be stored (the library's format
check failed while the machine was out of memory; the render folder was temporary).

## v6 (18.11., render 22:45) = long video of cycle 2

Delivered: `~/mh-pyro-out/v6/pyroteam_v6.mp4`, **8:56** (v4: 10:12; 76 s of silent laptop
reading removed). Measured: -14.0 LUFS, -1.4 dBTP, dead air 0, black only in the channel intro,
hard cuts 6.0/min, picture events **25.0/min** (v4 21.4), longest stretch without a picture event
**6.5 s** (v4 68.2 s). Systems audit (`scripts/render_audit.py`): 0 failures, 0 warnings.
New in the picture: 20 price cards + 3 shared prices, the coupon ticket twice, the delivery van
with doorbell, 26 add-to-cart clicks, running basket, search on the channel ground, 8 overlays.
Thumbnails (pipeline stage `thumbnail_design`, `cfg_thumb.json`): `~/mh-pyro-out/v6/thumbs/`.

Independent review (separate agent, six perspectives, scores editor 6, motion 5, VFX 4, audio 6,
viewer 6, audit 3). Its findings, checked against the plans:

| Finding | Cause | Fix (for v7) |
| --- | --- | --- |
| running basket ends at 451,70 € while 512,65 € is said | Tweet Tweet Boom not priced ("Cracklingwolke" counted as a Crackling Beam mention and closed its window), Superböller's price said before its name; and the facts table's quantities add up to 529,60 € (the order after one more Medusa), a state the speaker never states | a weak mention closes another product's window only when its own price follows; a price up to 6 s before the name counts when no other product was named in between; the running basket is shown only when the table adds up to a total the brief states (else dropped with the reason) |
| "über 36 Artikel" card (true: 36 packs, 28 articles) | the count card took the speaker's wording | count cards show the brief's figure and noun ("36 Packungen") |
| Pyrodrohne card over the Tape Match page, Honey Badger card over Blauer Berber | price card held its full 2.8 s across the next product | a price card leaves 1.2 s after the next product is named (its page appears at 1.5 s) |
| no card for 512 / 487,02 / the summary | those totals came only from the (now off) language-model beats | new detector: a total or count the brief states, said exactly or rounded, gets its card |
| second Asoka sticker without price (2:04), confetti at the finale, audio notch at jump cuts 0:25 / 4:35, private-video embed on the Tape Match page | showcase does not see the opportunity's price cards; effect catalogue; crossfades; recording artefact | open (backlog) |

## Short (19.11.): relations first

The first Short (old selection) told prices without products ("Die kosten 2,95 Euro", "Für 5,95
Euro", "Die kostet 17,95 Euro"), filler lines, no answer, no code, and it was letterboxed (16:9 in
9:16: the reframing stage was not in the run and the gate's "reframe" remedy changed nothing).
Fixed in `editing_intelligence/domain/condense.py` (EDITOR_VERSION 24-30), checked each round
with a plan-only run (`--stages reframing,edit_plan`, about 4 min) and the planned sentences:

* the edit knows the video's product names (`EditConfig.entities`, from the product pictures);
* a figure (price, spec) never stands without the sentence that names its product: back in
  story order across takes (the name may end one take, its price open the next) until another
  figure closes the previous product's block, else just after it ("10 Schuss für unter 6 Euro.
  Die Argento Nobile."); a figure whose product cannot be named leaves;
* pointing back is read after "Ja,", "Und", "Also", and short fragments with a figure ("19,95
  Euro.") point back; an item's "name line" must name a product;
* when the musts do not fit, whole items leave (weakest first, never half an item); the closing
  sum and a discount code outrank the items' extra lines; the code is the call to action;
* reframing: the output format is the reframing target, a portrait output adds the reframing
  stage, the gate's "reframe" remedy sets the target.

Planned Short (50 s): "Reichen 500 Euro ...?" -> Schrreckschrauben 3,95 -> Tweet Tweet Boom 2,95
-> Honey Badger 5,95 -> Nobile -> Orchid 16,95 -> Hysteria 19,95 -> King of Bling 79,95 ->
"Insgesamt 36 Artikel im Warenkorb" -> "mit dem Gutscheincode 5MESCYT spart ihr maximal".
