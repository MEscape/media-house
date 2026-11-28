# Research and design principles

## Stable context and truthful completion — 2026-11-21

| Primary source | Relevant finding | Applied native decision |
|---|---|---|
| [Qt: Model reset](https://doc.qt.io/qt-6/qabstractitemmodel.html#beginResetModel) | Reset invalidates current and selected items | Preserve Media Library selection by stable asset ID, never by row number |
| [Qt: QListView](https://doc.qt.io/qt-6/qlistview.html#wordWrap-prop) | Wrapped item text does not automatically expand its cell | Explicit two-line project-row sizing and independent native elision; verify with real fonts |
| [Qt: QTextOption wrapping](https://doc.qt.io/qt-6/qtextoption.html#WrapMode-enum) | Word-boundary-or-anywhere wrapping can fit long unbroken identifiers | Use read-only plain text documents for selectable metadata; document height belongs to the outer details scroller |
| [W3C: Status messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html) | Results and errors need perceptible feedback without requiring focus changes | Keep safe failure reasons in Jobs and follow the newest work when the user is already following it |
| [NN/g: User control and freedom](https://www.nngroup.com/articles/user-control-and-freedom/) | People need reliable escape and control over navigation | A deferred project-opening request expires when its page is hidden; background completion cannot redirect the user afterward |

These are implementation principles adapted to Qt, not a web accessibility certification.
Scheduler success means that a callable returned; an application `Err` means that the requested
operation failed. The presentation model communicates the latter while preserving the scheduler
and feature callback contracts. Search Enter restores useful native focus rather than putting
keyboard users on a container with no action.

## Recovery and ownership — 2026-11-20

- [NN/g: User control and freedom](https://www.nngroup.com/articles/user-control-and-freedom/)
  emphasizes reversing actions and returning to earlier work. Applied here: failed jobs retain
  their undo/redo branch, imported briefs undo in one action, and navigation retains the draft
  belonging to each reaction/review instead of mixing contexts.
- [Qt: QTextCursor editing blocks](https://doc.qt.io/qtforpython-6/PySide6/QtGui/QTextCursor.html)
  documents grouping edits into a single undo operation. The brief importer uses the existing
  editor document and one edit block; it no longer resets the document's undo history.
- The existing visibility-of-status research also applies to failures. Errors, current progress,
  comparison and export stay above the thumbnail scroll region. Quality gate failure says that
  changes are required, rather than implying that a completed operation is still running.

The resulting implementation rule is concrete: commit visible output context and history after
success; associate drafts and acknowledgements with their actual owner; disable editors whose
values cannot safely be committed while work is running. These rules stay in native presentation
state and existing application contracts, without a new persistence layer.

## Follow-up research — 2026-11-19

| Primary source | Finding | Native implementation decision |
|---|---|---|
| [Apple: Layout](https://developer.apple.com/design/human-interface-guidelines/layout) | Adapt composition consistently to available space | Replace competing fixed thumbnail sidebars with canvas plus one tabbed inspector |
| [Apple: Design principles](https://developer.apple.com/design/human-interface-guidelines/design-principles/) | Feedback and reversibility encourage confident use | Retain undo/redo and drafts; identify running, failed and cancelled operations |
| [NN/g: Progressive disclosure](https://www.nngroup.com/articles/progressive-disclosure/) | Put frequent starting tasks first; keep advanced features discoverable | Show inputs first, improvements after results, advanced tools in named disclosures |
| [NN/g: System status](https://www.nngroup.com/articles/visibility-system-status/) | Visible state helps people choose the next action | Persistent guidance, wrapped operation messages and honest indeterminate progress |
| [Qt: Layout management](https://doc.qt.io/qtforpython-6/overviews/qtwidgets-layout.html) | Minimum sizes, policies and stretch govern allocation | Content-sized actions, grouped toolbars, flexible canvas and real geometry checks |
| [Qt: QScrollArea](https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QScrollArea.html) | Resizable content must cooperate with its layout | Intentional bounded inspector scrolling; never mask oversized forms with hidden horizontal bars |
| [W3C: Target size](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html) | Controls need sufficient size or separation | Preserve 36px native buttons and label widths |
| [W3C: Focus appearance](https://www.w3.org/WAI/WCAG22/Understanding/focus-appearance.html) | Focus requires visible area and contrast | Preserve keyboard access and focus borders; add named section-edit actions |
| [Linear: Interface refresh](https://linear.app/now/behind-the-latest-design-refresh) | Predictable actions and quieter inactive content aid scanning | Generation stays beside inputs; export stays beside output; fewer competing primary actions |
| [shadcn/ui: Empty](https://ui.shadcn.com/docs/components/base/empty) | Empty states combine purpose, explanation and action | Native QWidget empty state explains the thumbnail creation sequence |

[Material 3 panes](https://m3.material.io/foundations/layout/scaffold/panes) was consulted,
but the retrieved page requires JavaScript; no finding relies on its unread content.
These principles guide PySide6 interaction, not a web replacement. WCAG informs design;
this work does not claim desktop accessibility certification.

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
