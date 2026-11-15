# Final video quality assessment: baseline v0 (ALDI benchmark)

File: `C:\Users\L14\mh-aldi-out\v0\ALDI_baseline_v0.mp4`. Evidence: measurements and contact sheets in `v0\measure\`
(first minute every 2.5 s, the rest every 10 s), run logs. Judged by the orchestrator from stills and numbers.
**Not watched at speed and not listened to by anyone.** Sound judgements below are therefore limited to measured values.

| Area | Finding | Basis |
| --- | --- | --- |
| Opening | Fails. Plain wide shot of the presenter for the first minute. The script's cold open (label close-up, ruler, stamps over five packshots, title from frame 1) is absent. Title card at about 2:10 | sheet_first60, sheet_all_a |
| Story | Fails on length and purity. 14:17 against 7:30-9:30. Three passages are another creator's video with his narration. Whether each script sentence appears once and in order was not checked | metrics, sheets, run.log conform section |
| Visuals | Weak. One fixed wide GoPro angle, dark and flat, window behind the speaker. Variety comes almost only from the foreign clips. 24 graphics; long stretches without any | sheets |
| Graphics | The cards that exist are product cards, galleries, one date chip, one title, one CTA. None of: counter, stamps, evidence sheet, ruler, source credit, age rule, comparison matrix, timeline | run.log, parts/L4 |
| Audio | Loudness correct (-14.0 LUFS, -1.4 dBTP). Loudness range 2.3 LU (narrow). Music from four tracks of three genres; 6 effects. Balance and taste unknown | metrics, report |
| Editing | 2.2 visible hard cuts per minute; movement comes from slow zooms (22 soft events per minute). Median shot 4.5 s, longest 184 s. Four cover shots under one second | metrics, auto_brief.json |
| Consistency | Three different drawing systems can appear in one video (flat templates, comic skins, clean parts). Seen here: flat title and galleries, comic chip, showcase cards | parts/L4 Q4 |
| Technical | Correct: 1920x1080, 29.97 fps, H.264, bt709. 3.19 GB (29.8 Mbit/s) | ffprobe |
| End | End screen is two words on black for about 20 s | sheet_all_b |
| Rules of the brief | Broken: other creators visible; no source credit on any third-party picture; `[PRÜFEN]` sentences are not gated | sheets, parts/L3 |
| Format fit | The profile set `ranking` was made for a top-10 with voice-over pacing; this video is an evidence check. The fit was not examined (format audit not done) | |

**Overall:** not publishable. The faults are structural (what the pipeline reads from the script and how it builds the cut),
not fine-tuning. The biggest single fault a viewer would see: a minute of someone else's video in the middle.

**What only the complete video shows** (invisible in any single stage's report): every stage reported success or "partial",
the run ended "OK", and quality control listed no blocking finding.
