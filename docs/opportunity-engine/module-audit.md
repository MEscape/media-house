# Module audit: static or intelligent (prompt v3 3.2)

Read from the module READMEs and `content_intelligence/domain/opportunities.py`, `motion_graphics_engine/domain/{brief,presets,planner}.py`.
"Shared timeline" = does the module decide on one word-anchored timeline together with the others.

| module | analyses | with what | resolution | outputs | consumer | shared timeline? |
| --- | --- | --- | --- | --- | --- | --- |
| audio_intelligence | speech, acoustics | WhisperX large-v3 + forced alignment, parselmouth | word | transcript, signals | content, editing | words yes |
| content_intelligence | meaning, "opportunities" | rules over a sentence/segment, figure/question/statistic detectors; at most 2 B-roll and 3 graphics opportunities per segment | segment | advisory opportunities | story, editing | no |
| story_architecture | order, roles | plan over content results | passage | story plan | editing | no |
| broll_intelligence | footage for passages | library retrieval and scoring per passage | passage | recommendations, gaps | editing | no (separate from graphics) |
| editing_intelligence | the edit | rules over story plan + analyses | unit | edit plan with graphic requests | compiler | partly (requests) |
| motion_graphics_engine | HOW a graphic looks | presets (about 30 kinds), facts from commerce detectors, `GraphicOrder` surface | request | rendered graphics | compiler | no: decides inside its own brief |
| screen recordings | none | treated as ordinary footage | clip | placed from t=0, uncropped | - | no (fixed by screen_recording_intelligence) |

Finding (static, not confirmed by a run): opportunity detection is per segment and capped, B-roll and graphics are decided in
separate modules, the graphic engine knows a fixed set of kinds, a screen recording has no event model. The Opportunity Engine
adds the missing whole-timeline, word-anchored step. Wiring into `media_pipeline` is NOT done (see final report).
