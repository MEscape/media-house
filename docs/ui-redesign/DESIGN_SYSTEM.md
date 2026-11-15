# Studio design system

The desktop remains native PySide6 Widgets. The design system extends the existing theme and
contribution seams rather than adding another UI framework or a second feature architecture.

## Foundations

`presentation/styling/theme.py` owns light and dark semantic palettes. System appearance resolves
to one of those palettes and follows runtime system changes. The native application palette also
sets disabled text, placeholder text, selections and tooltips. The font is Qt's general system
font at 10 pt. Page titles use 21 pt semibold, headings 11 pt semibold and section eyebrows 8 pt.
Qt handles display scaling; no raster UI assets or fixed-pixel fonts are required.

Token roles cover background, surface, alternate surface, sidebar, text, muted/disabled text,
border, accent, accent text, accent hover/pressed/soft states, success, warning and danger.
Color always accompanies a textual status. Per-feature accent palettes are not supported.

The spacing scale is 4, 8, 12, 16, 24 and 32 logical pixels. Shared `Spacing` constants cover the
common control, section and page values. Standard page margins are 24. Controls use six-pixel
corners and cards eight-pixel corners. No shadows or gradients are needed.

## Components and styling ownership

`presentation/components/studio.py` provides `PageHeader`, `Surface`, `EmptyState`, `Disclosure`,
text labels and semantic action buttons. `PageHeader.action_layout` holds contextual actions.
Labels use plain text by default, including project titles supplied by the user. Existing
control-center helpers delegate page headings to the shared component and retain their status
and read-only table helpers. Media-specific pickers and previews remain with their owners.

`presentation/resources/styles/base.qss` is the only stylesheet. Widgets select semantic `role`
and `status` properties. Dynamic status changes re-polish the widget. Supported roles include
primary/secondary/tertiary/danger actions; title/heading/eyebrow/muted/note/alert text; cards;
page headers; sidebar navigation; previews; drop zones; and workflow steps. The same stylesheet
defines focus, hover, pressed, checked, selected and disabled states for native inputs, tabs,
tables, lists, menus, scrollbars, group boxes and progress bars.

Do not add local stylesheet strings. Do not copy a control to change its color. Use a shared
role when the behavior already exists. Add components only when a real feature consumes them.

## Navigation and project context

View contributions declare `group`, `order`, `description` and `advanced`. Existing contributors
without that metadata still work. `ViewNavigator` remains generic and creates each page once.
The sidebar groups destinations by user goals; advanced tools are disclosed explicitly and
remain discoverable through search. Search opens destinations without constructing every page.

`StudioContext` carries presentation-only project identity and navigation signals. It does not
store projects or infer media associations. The current-project button returns to the existing
editor instance, preserving local drafts. Review and Thumbnail offer an explicit action to use
the current project's known recording; independent recording selection remains available.

Keyboard access includes Ctrl+K for destination search, Enter to open a search result, Escape
to clear search, Alt+1…9 for destinations, Ctrl+N for a new video project, and existing operation
shortcuts. Media retains F5; the example workspace refresh uses Ctrl+Alt+R to avoid ambiguity.

## Workflow and feedback rules

Home and Projects display persisted summaries and an application-level overview. Saved data,
outstanding requirements, outdated existing artifacts and real gate blockers drive the next
action. Missing future artifacts are not presented as outdated documents. A built timeline,
package readiness and a rendered video are distinct states. No percentage estimates production
completion, and an unrecorded risk review is not invented as completed.

New-project creation starts with a title. Optional client, content profile, year and sponsorship
settings live in a disclosure. Brief to Cut retains its five real steps, canonical script,
versions, lint, scene/material views and backend gates. Project creation and rewriting no longer
consume the default editing space. Changing projects follows the existing unsaved-draft guard.

Activity uses an indeterminate bar when no exact progress exists. The shared job monitor shows
actual state, reported counts and operation text. The status-bar button shows the real active
job count. Cancellation is described as a request until the worker acknowledges it. Errors use
safe user messages; diagnostic details remain in the existing error boundary and logs.

An empty state explains the situation and provides a relevant action. Filtered-empty states
explain how to clear or change the query. Loading errors retain a retry route. Style-rule deletion
requires confirmation because the current backend has no undo for that deletion.

## Validation and limits

`scripts/preview_studio.py` renders real widgets backed by an isolated SQLite application home.
It seeds projects through production use cases, opens the actual editor and visits all routes.
Light/dark captures include Home, Projects, project workspace, Media, Thumbnail, Review and
Settings, plus a compact Home capture. Windows' offscreen Qt plugin exposes no installed font
database, so the preview script explicitly loads installed Segoe UI fonts. This adjustment is
limited to developer previews; production uses the platform's normal font database.

Offscreen captures do not certify native screen-reader behavior, multi-monitor placement,
hardware capture, external Resolve operations or final media quality. Those checks need the
corresponding native environment and real integrations.
