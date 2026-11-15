# Native studio refinement captures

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
