# Video quality: measured checks and the reviewer's rubric

Two halves that must not be mixed up: a filter can measure loudness, it cannot measure whether a
video is entertaining.

## 1. Measured (objective) — `scripts/video_scorecard.py VIDEO --md out.md --out out.json`

| Check | Target | Verdict rule |
| --- | --- | --- |
| Resolution | 1920x1080 or more | warn below 1080 lines |
| Frame rate | constant, >= 23.976 | warn on VFR or below |
| Integrated loudness | -14 LUFS ± 1 (YouTube) | warn outside |
| True peak | <= -1 dBTP | fail above |
| Sample peak | < -0.1 dBFS (no clipping) | fail at 0 dBFS |
| Black stretches | none (except fades at the very start/end) | fail |
| Frozen picture >= 4 s | none | warn (a held full-screen card can be intended: look) |
| Dead air >= 1.2 s under -45 dB | none | warn |
| Hard cuts / min, picture events / min, longest stretch without any picture event | information (`reference_metrics.py`) | compared with the channel's references (SELTIX band 18-40 events/min) |

Run it on every iteration's delivered file; keep the JSON next to the render.

## 2. Reviewed (subjective) — 1 (poor) to 10 (excellent), each with one sentence of evidence

| Category | Question the reviewer answers | Evidence to cite |
| --- | --- | --- |
| Hook | Do the first 5 s make a stranger stay? Is the question of the video clear by 0:10? | time codes, first line |
| Storytelling | Is the red thread clear (question -> walk through -> answer)? Any jump without a bridge? | section order, bridges |
| Pacing | Dead spots? Too hectic? | longest calm stretch, cut rate |
| VFX | Does each effect fit what is said? Any that distract or repeat? | list of overlays with time |
| Motion graphics | Readable on a phone? Numbers correct? Consistent style? | frame grabs |
| Product presentation | Is each product recognisable, named and priced correctly? | product list vs cart |
| Audio | Voice clear and level? Music under speech? SFX in sync and fitting? | loudness, listen notes |
| Picture | Exposure, white balance, sharpness consistent? | frame grabs |
| Consistency | One look from start to end? | |
| YouTube fit | Would a viewer without context watch to the end? | |

Perspectives to rotate per iteration: professional YouTube editor, motion designer, VFX artist,
viewer without context, critical viewer with high standards.
