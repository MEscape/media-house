# Native studio refinement captures

## Stress and navigation pass — 2026-11-21

Current evidence: `edge-after` (420 general captures), `stress-after` (43 long-content,
pagination and Jobs captures), and `stress-dpi150` (19 scaled stress captures).
`edge-before` contains 96 baseline captures. All final reports have zero recorded geometry
candidates. The stress harness uses actual persisted project identities and 101 imported
synthetic images, within temporary application/vault homes.

| Current screen/state | Native screenshot |
|---|---|
| Long project identities, minimum size | [Light](stress-after/long-project-identity-light-1000x680.png) |
| Long project identity in production workspace | [Dark](stress-after/long-project-editor-dark-1000x680.png) |
| Large library with long selectable metadata | [Dark](stress-after/large-library-long-name-dark-1000x680.png) |
| Media selection after refresh | [Dark](stress-after/library-after-refresh-dark-1000x680.png) |
| Paginated library | [Dark](stress-after/library-second-page-dark-1000x680.png) |
| Failed import recovery | [Dark](stress-after/library-import-failed-dark-1000x680.png) |
| Rejected production task with retained reason | [Dark](stress-after/jobs-rejected-operation-dark-1000x680.png) |
| Generated thumbnail workspace | [Light](edge-after/thumbnail-generated-light-1440x900.png) |
| Expanded thumbnail controls | [Dark](edge-after/thumbnail-tools-expanded-dark-1000x680.png) |
| Brief review | [Light](edge-after/brief-stage-3-light-1000x680.png) |
| Settings | [Dark](edge-after/core-settings-dark-1280x720.png) |
| Geometry evidence | [General](edge-after/layout-report.json), [stress](stress-after/layout-report.json), [150% stress](stress-dpi150/layout-report.json) |

```powershell
uv run python scripts/audit_studio.py --output docs/ui-refinement/edge-after
uv run python scripts/audit_studio.py --edge-cases-only --output docs/ui-refinement/stress-after
uv run python scripts/audit_studio.py --edge-cases-only --quick --scale-factor 1.5 --output docs/ui-refinement/stress-dpi150
```

Sampled screenshots were inspected visually; delayed navigation and keyboard focus are verified
by functional tests. Captures do not certify external engines, screen readers or physical displays.

## Deeper pass — 2026-11-20

The current screenshots are in `deep-after`; `deep-before` is this pass's starting point.
These captures include real manual script entry/save and a real missing-source thumbnail
failure, verifying that the prior design remains usable and the failure stays visible.
Project and vault storage use temporary homes, and thumbnail pixels come from the existing
local rendering pipeline using synthetic media. No external generation is requested.

| Current interaction | Native screenshot |
|---|---|
| Manual script entry after saving a brief | [Dark, minimum window](deep-after/manual-script-start-dark-1000x680.png) |
| Manually written script saved to the workflow | [Light, minimum window](deep-after/manual-script-saved-light-1000x680.png) |
| Thumbnail comparison and visible output actions | [Light, 1440x900](deep-after/thumbnail-generated-light-1440x900.png) |
| Thumbnail failure with previous design preserved | [Dark, minimum window](deep-after/thumbnail-failure-recovery-dark-1000x680.png) |
| Expanded thumbnail controls | [Dark, minimum window](deep-after/thumbnail-tools-expanded-dark-1000x680.png) |
| Brief save feedback | [Light, minimum window](deep-after/brief-saving-light-1000x680.png) |
| Story and scenes | [Dark, 1280x720](deep-after/project-step-3-dark-1280x720.png) |
| Asset Library | [Dark, minimum window](deep-after/media_library-vault-dark-1000x680.png) |
| Layout evidence | [Full matrix](deep-after/layout-report.json), [150% scaling](deep-dpi150/layout-report.json) |

```powershell
uv run python scripts/audit_studio.py --output docs/ui-refinement/deep-after
uv run python scripts/audit_studio.py --quick --scale-factor 1.5 --output docs/ui-refinement/deep-dpi150
```

The full run covers both themes at all five supported test dimensions. It asserts that the
manual-writing route is actually open before capturing it; a stale cached project can no longer
produce a misleading screenshot named as a Script screen. Functional tests separately verify
per-session feedback, partial failures, draft retention, timers and undo/redo recovery.

## Current follow-up — 2026-11-19

The current gallery is `round2-after`; the older `after` gallery below records the earlier
redesign. `round2-before` captures the actual newer regressions before this follow-up.
All screenshots render real Qt widgets. Thumbnail results use real local rendering and
measured review of a synthetic cached background, without remote image/word generation.
The harness explicitly sets both the application home and the existing vault directory to
temporary locations. It preserves production media and databases.

| Current screen/state | Screenshot |
|---|---|
| Home | [Light, 1440x900](round2-after/control_center-home-light-1440x900.png) |
| Projects | [Dark, 1280x720](round2-after/control_center-projects-dark-1280x720.png) |
| Thumbnail start, minimum size | [Dark, 1000x680](round2-after/control_center-thumbnail-dark-1000x680.png) |
| Generated thumbnail concepts | [Light, 1440x900](round2-after/thumbnail-generated-light-1440x900.png) |
| Measured thumbnail review | [Dark, 1280x720](round2-after/thumbnail-review-dark-1280x720.png) |
| Expanded thumbnail tools | [Light, 1000x680](round2-after/thumbnail-tools-expanded-light-1000x680.png) |
| Reaction empty state | [Dark, 1000x680](round2-after/reactions-empty-dark-1000x680.png) |
| Brief source | [Light, 1280x720](round2-after/brief-stage-1-light-1280x720.png) |
| Optional direction | [Dark, 1280x720](round2-after/brief-stage-2-dark-1280x720.png) |
| Brief review and section editing | [Light, 1000x680](round2-after/brief-stage-3-light-1000x680.png) |
| Brief saving | [Light, 1000x680](round2-after/brief-saving-light-1000x680.png) |
| Story and script | [Dark, 1280x720](round2-after/story-tab-2-dark-1280x720.png) |
| Context editor | [Dark, 1000x680](round2-after/story-tab-6-dark-1000x680.png) |
| Material and recordings | [Light, 1280x720](round2-after/project-step-4-light-1280x720.png) |
| Reusable asset collection | [Dark, 1000x680](round2-after/media_library-vault-dark-1000x680.png) |
| Project-folder recommendations | [Dark, 1000x680](round2-after/asset-recommendations-empty-dark-1000x680.png) |
| Media details | [Light, 1280x720](round2-after/media-imported-details-light-1280x720.png) |
| Review and delivery | [Light, 1280x720](round2-after/control_center-review-light-1280x720.png) |
| Settings | [Dark, 1280x720](round2-after/core-settings-dark-1280x720.png) |
| Layout evidence | [Full matrix](round2-after/layout-report.json), [150% scaling](round2-dpi150/layout-report.json) |

Reproduce with:

```powershell
uv run python scripts/audit_studio.py --output docs/ui-refinement/round2-after
uv run python scripts/audit_studio.py --quick --scale-factor 1.5 --output docs/ui-refinement/round2-dpi150
```

The full matrix includes 1000x680, 1280x720, 1440x900, 1920x1080 and 2560x1440 in both themes.
Geometry checks now inspect secondary buttons too; earlier checks only covered primary buttons.
Each inspector/content region scrolls vertically when needed. Structured media tables and
editable text retain their native scroll behavior. Offscreen checks do not certify OS file
pickers, physical monitor scaling, assistive technology or external production engines.

All images come from the running PySide6 desktop against isolated temporary data. They are not
visual mockups. The fixtures deliberately identify synthetic media; no production assets are used.

## Representative final screens

| Screen/state | Light | Dark |
|---|---|---|
| Studio | [1440×900](after/control_center-home-light-1440x900.png) | [1440×900](after/control_center-home-dark-1440x900.png) |
| Project catalogue | [1440×900](after/control_center-projects-light-1440x900.png) | [1440×900](after/control_center-projects-dark-1440x900.png) |
| Brief source at minimum size | [1000×680](after/brief-stage-1-light-1000x680.png) | [1000×680](after/brief-stage-1-dark-1000x680.png) |
| Optional direction | [1280×720](after/brief-stage-2-light-1280x720.png) | [1280×720](after/brief-stage-2-dark-1280x720.png) |
| Brief review | [1000×680](after/brief-stage-3-light-1000x680.png) | [1000×680](after/brief-stage-3-dark-1000x680.png) |
| Sourced evidence | [1280×720](after/brief-evidence-light-1280x720.png) | [1280×720](after/brief-evidence-dark-1280x720.png) |
| Script at minimum size | [1000×680](after/story-tab-2-light-1000x680.png) | [1000×680](after/story-tab-2-dark-1000x680.png) |
| Context editor | [1000×680](after/story-tab-6-light-1000x680.png) | [1000×680](after/story-tab-6-dark-1000x680.png) |
| Version/history dialog | [1280×720 window](after/script-versions-checks-light-1280x720.png) | [1280×720 window](after/script-versions-checks-dark-1280x720.png) |
| Trial comparison dialog | [1280×720 window](after/context-trials-light-1280x720.png) | [1280×720 window](after/context-trials-dark-1280x720.png) |
| Rewrite tools | [1280×720 window](after/scene-rewrite-light-1280x720.png) | [1280×720 window](after/scene-rewrite-dark-1280x720.png) |
| Material/recording plan | [1280×720](after/project-step-4-light-1280x720.png) | [1280×720](after/project-step-4-dark-1280x720.png) |
| Populated asset details | [1000×680](after/media-imported-details-light-1000x680.png) | [1000×680](after/media-imported-details-dark-1000x680.png) |
| Thumbnail empty state | [1000×680](after/control_center-thumbnail-light-1000x680.png) | [1000×680](after/control_center-thumbnail-dark-1000x680.png) |
| Sound Library | [1280×720](after/control_center-sounds-light-1280x720.png) | [1280×720](after/control_center-sounds-dark-1280x720.png) |
| Style rules | [1280×720](after/control_center-style_review-light-1280x720.png) | [1280×720](after/control_center-style_review-dark-1280x720.png) |
| Review & delivery | [1280×720](after/control_center-review-light-1280x720.png) | [1280×720](after/control_center-review-dark-1280x720.png) |
| Settings | [1280×720](after/core-settings-light-1280x720.png) | [1280×720](after/core-settings-dark-1280x720.png) |
| Missing requirements | — | [1280×720](after/missing-requirements-dark-1280x720.png) |
| Processing start | — | [1280×720](after/processing-started-dark-1280x720.png) |
| Failure recovery | — | [1280×720](after/operation-failed-dark-1280x720.png) |
| Navigate during import | — | [1280×720](after/navigate-during-import-dark-1280x720.png) |
| Unsaved-changes dialog | [Cancel/Discard](close-guard/unsaved-close-light-1280x720.png) | [Cancel/Discard](close-guard/unsaved-close-dark-1280x720.png) |

Dialog files show the dialog itself; the filename records the surrounding application window size.
Each current [layout report](after/layout-report.json) is the authoritative capture manifest.
The final matrix has 341 captures. [150% DPI](dpi-150/layout-report.json) adds 59, and
[close/recovery checks](close-guard/layout-report.json) add eight. All three manifests have no
flagged geometry defects. Geometry checks and representative manual review complement each other.
The [baseline manifest](before/layout-report.json) contains 183 pre-refinement captures. Earlier
iterations may leave additional images in these directories; use the manifest for current evidence.

## Reproduce

```powershell
uv run python scripts/audit_studio.py --output docs/ui-refinement/after
uv run python scripts/audit_studio.py --quick --scale-factor 1.5 --output docs/ui-refinement/dpi-150
uv run python scripts/audit_studio.py --close-guard-only --output docs/ui-refinement/close-guard
```

The default platform is Qt offscreen. The full run covers both themes and every required window
size, including the supported 1000×680 minimum in device-independent coordinates. The quick DPI
run checks major routes at the minimum and 1440×900. Both record actual geometry; native OS chrome,
file dialogs and physical displays remain separate platform checks.

See [the summary](../../UI_UX_REFINEMENT_SUMMARY.md) for implemented behavior, tests and limitations.
