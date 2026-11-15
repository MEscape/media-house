# Desktop redesign

Start with [the redesign summary](REDESIGN_SUMMARY.md) for implemented behavior, verification
and limitations. [The implementation plan](IMPLEMENTATION_PLAN.md) records the remaining
production, Shorts and controlled-render workflow slices.

| Document | Purpose |
|---|---|
| [Product capabilities](PRODUCT_CAPABILITIES.md) | Source-backed inventory of the 40 feature modules and their integration/access limits |
| [Current architecture](CURRENT_ARCHITECTURE.md) | Discovery baseline, data ownership, runtime paths and boundaries to preserve |
| [Current UX audit](CURRENT_UX_AUDIT.md) | Evidence-backed audit of the original desktop before redesign |
| [Design system](DESIGN_SYSTEM.md) | Theme, component, navigation, interaction and feedback conventions |
| [Implementation plan](IMPLEMENTATION_PLAN.md) | Completed migration and ordered continuation slices |
| [Redesign summary](REDESIGN_SUMMARY.md) | Delivered changes, testing and remaining limitations |

Launch the desktop with `uv run media-house`. Generate isolated review captures with
`uv run python scripts/preview_studio.py`. The preview seeds its own temporary SQLite home;
it does not open production data. Existing captures are in [screenshots](screenshots/).
