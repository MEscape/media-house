# Research and design principles

Research date: 2026-11-13. Native PySide6 Widgets remain the product platform.

## Sources and application decisions

| Source | Relevant finding | Decision for Media House |
|---|---|---|
| [Apple: Windows](https://developer.apple.com/design/human-interface-guidelines/windows) | Windows should adapt to resizing and preserve familiar system behavior | Keep native window chrome and dialogs; reflow working panes instead of shrinking primary controls |
| [Apple: Sidebars](https://developer.apple.com/design/human-interface-guidelines/sidebars) | Sidebar hierarchy should support stable orientation | Separate studio destinations from current-project context; do not expose demonstration records as a second project system |
| [NN/g: Progressive disclosure](https://www.nngroup.com/articles/progressive-disclosure/) | Defer specialist controls until requested; staging can make complex tasks manageable | Source, direction and review stages for briefs; optional AI and project details stay secondary |
| [NN/g: Ten usability heuristics](https://www.nngroup.com/articles/ten-usability-heuristics/) | Expose real state, prevent errors, use familiar task language, support recovery | Use saved project evidence for available actions, explain prerequisites, preserve drafts and show operation feedback |
| [W3C: Contrast minimum](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) | Normal text needs at least 4.5:1 contrast; large text at least 3:1 | Verify both token palettes; status always includes words; muted text must remain readable |
| [W3C: Focus visible](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible.html) | Keyboard users need a persistent visible focus indicator | Keep focus borders on buttons, data views and fields; label inputs and expose native keyboard interaction |
| [Qt: Layout management](https://doc.qt.io/qt-6/layout.html) | Layout managers negotiate minimum hints, policies and stretch on resize | Correct minimum hints and split orientation; use native form wrapping, scroll only for coherent content regions |
| [Qt: High DPI](https://doc.qt.io/qt-6/highdpi.html) | Widgets use device-independent coordinates; Qt handles system scaling | Do not disable scaling or multiply widget sizes by device pixel ratio; test enlarged fonts separately |
| [shadcn/ui: Field](https://ui.shadcn.com/docs/components/base/field) | Labels, descriptions and errors belong together; grouped fields convey relationships | Use native labels/buddies and nearby helper text; adopt grouping principles without web runtime or CSS framework |
| [Linear Method](https://linear.app/method/introduction) | Purpose-built tools, familiar names and less busy work support creators | Reuse project settings; ask only decisions not already stored; prioritize one meaningful next task |
| [Material 3: Navigation drawer](https://m3.material.io/components/navigation-drawer/guidelines) | Research target for navigation hierarchy | Page requires JavaScript in available research interface; no unverifiable detailed rule attributed to this source |

These are design judgments derived from the sources, not claims that copying a component
produces usability. They must be checked in the actual Qt application.

## Visual direction: a focused production studio

Use restrained cool studio surfaces, one precise accent and editorial typography. The creative
document is the dominant work surface. Status, technical context and optional tools recede.
Do not wrap every item in a card. Project lists remain lists; evidence remains a tree; comparable
facts remain tables; stage orientation remains a step indicator. No decorative raster assets,
artificial media previews, or unverified progress percentages.

Shared spacing remains 8/12/16/24/32 device-independent pixels. Body text remains 10 pt,
section headings 11 pt and page titles about 20 pt. Controls retain readable native size hints.
Secondary actions size to their labels. Primary actions describe outcomes, not generic Next
when an actual save or validation is required. Status feedback contains words and color.

## Workflow and persistence rules

1. The source brief remains verbatim; optional ideas stay a separate existing field.
2. Reuse title, client, content profile and year. Do not invent channel/audience data absent from the model.
3. Brief extraction saves through `ProductionWorkflow`; review shows persisted evidence and open questions.
4. Existing original-media and inspection reuse stay behind their application contracts.
5. Action projections guide the user; application use cases remain the authority on validity and export.
6. Background work uses `UiJobRunner`; completion must not indiscriminately enable buttons.
7. A failed save preserves inputs and a visible explanation. Backward navigation does not recreate editors.

## Layout acceptance

Test 1000×680 (supported minimum), 1280×720, 1440×900, 1920×1080 and 2560×1440 in both themes.
Record actual as well as requested sizes: an oversized minimum is a failure, not a successful screenshot.
One primary scroll region per content pane is acceptable. Structured tables can scroll horizontally;
ordinary page forms must fit. Word-wrap explanations; retain complete source text and evidence.
Native OS file dialogs, screen-reader output and physical multi-monitor DPI behavior require separate
platform checks; offscreen captures alone cannot certify them.
