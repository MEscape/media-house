"""Design (or reuse) the A/B/C thumbnails of one brief as derived library pictures.

1. Style: the video's stored channel style (``VisualStyleCatalog``); without one the current
   identity is resolved in memory (nothing is stored, the look is the same).
2. Cut-outs: the reaction and product pictures go through visual asset generation's clean cut-out
   (cached there: a picture is segmented once, whichever thumbnail asks).
3. Per variant: the library fingerprint (brief + input pictures + style + font + renderer) is the
   cache; a hit is returned with its stored checks, never re-rendered. A new picture is rendered,
   checked, and registered as a derived asset of the video (or of the reaction without one).
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final

from media_house.core.application.ports import Clock
from media_house.modules.media_library.application.contracts import (
    JsonValue,
    MediaAssetDto,
    MediaError,
    MediaLibrary,
)
from media_house.modules.thumbnail_design.application.inputs import (
    PRODUCT_CANVAS,
    REACTION_CANVAS,
    PictureFiles,
    channel_look,
    channel_style,
)
from media_house.modules.thumbnail_design.application.ports import (
    Colours,
    Scene,
    ThumbnailRenderer,
)
from media_house.modules.thumbnail_design.domain.brief import ThumbnailBrief
from media_house.modules.thumbnail_design.domain.errors import ThumbnailFailed
from media_house.modules.thumbnail_design.domain.layout import lay_out, unplaced_products
from media_house.modules.thumbnail_design.domain.qc import QcIssue, blocking, judge
from media_house.modules.thumbnail_design.domain.variants import Variant, variants_of
from media_house.modules.visual_asset_generation.application.contracts import (
    Canvas,
    FrameGrabber,
    ImageAdjuster,
)
from media_house.modules.visual_style_engine.application.contracts import (
    FontFiles,
    ResolvedStyle,
    VisualStyleCatalog,
)
from media_house.shared.concurrency import JobContext
from media_house.shared.errors import Err, ExternalSystemError, Ok, Result
from media_house.shared.filesystem import AppPaths

OPERATION: Final = "thumbnail_design"
VERSION: Final = 1

type DesignError = MediaError | ThumbnailFailed | ExternalSystemError


@dataclass(frozen=True, slots=True, kw_only=True)
class DesignThumbnailsCommand:
    brief: ThumbnailBrief
    #: The video the thumbnail belongs to (its style, and the source of the derived pictures).
    anchor_asset_id: str | None = None
    #: A style already in hand (the pipeline's); ``None`` = the stored one, else the identity.
    style: ResolvedStyle | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class DesignedVariant:
    name: str
    label: str
    #: ``None`` when an ERROR check refused the picture (nothing was registered).
    asset: MediaAssetDto | None
    created: bool
    issues: tuple[QcIssue, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class DesignedThumbnails:
    variants: tuple[DesignedVariant, ...]
    style_fingerprint: str
    warnings: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class _Inputs:
    colours: Colours
    font: Path
    font_sha: str
    style_fingerprint: str
    files: dict[str, Path]


class DesignThumbnails:
    def __init__(
        self,
        *,
        library: MediaLibrary,
        paths: AppPaths,
        clock: Clock,
        adjuster: ImageAdjuster,
        frames: FrameGrabber,
        styles: VisualStyleCatalog,
        fonts: FontFiles,
        renderer: ThumbnailRenderer,
    ) -> None:
        self._library = library
        self._paths = paths
        self._clock = clock
        self._styles = styles
        self._fonts = fonts
        self._renderer = renderer
        self._files = PictureFiles(library, adjuster, frames)

    def execute(
        self, command: DesignThumbnailsCommand, ctx: JobContext
    ) -> Result[DesignedThumbnails, DesignError]:
        brief = command.brief
        source = self._library.get(command.anchor_asset_id or brief.reaction_asset_id)
        if isinstance(source, Err):
            return source
        if command.style is not None:
            style = command.style
        else:
            stored = self._style(source.value.id)
            if isinstance(stored, Err):
                return stored
            style = stored.value
        try:
            inputs = self._inputs(brief, style, ctx)
        except (ThumbnailFailed, ExternalSystemError) as exc:  # a refused input, a missing model
            return Err(exc)
        if isinstance(inputs, Err):
            return inputs
        designed = []
        variants = variants_of(brief)
        for done, variant in enumerate(variants):
            ctx.raise_if_cancelled()
            ctx.progress.report(done, len(variants), f"Thumbnail {variant.label}")
            result = self._variant(source.value, variant, inputs.value, ctx)
            if isinstance(result, Err):
                return result
            designed.append(result.value)
        ctx.progress.report(len(variants), len(variants), "Thumbnails ready")
        skipped = unplaced_products(brief)
        return Ok(
            DesignedThumbnails(
                variants=tuple(designed),
                style_fingerprint=inputs.value.style_fingerprint,
                warnings=(f"{len(skipped)} product(s) not shown",) if skipped else (),
            )
        )

    # --- inputs --------------------------------------------------------------------------------

    def _style(self, anchor: str) -> Result[ResolvedStyle, DesignError]:
        return channel_style(self._styles, self._clock, anchor)

    def _inputs(
        self, brief: ThumbnailBrief, style: ResolvedStyle, ctx: JobContext
    ) -> Result[_Inputs, DesignError]:
        look = channel_look(style, self._fonts)
        files: dict[str, Path] = {}
        wanted: list[tuple[str, str, Canvas | None]] = [
            ("reaction", brief.reaction_asset_id, REACTION_CANVAS),
            *((f"product:{p}", p, PRODUCT_CANVAS) for p in brief.products),
        ]
        if brief.device is not None:
            wanted.append(("device_product", brief.device.product_asset_id, PRODUCT_CANVAS))
            if brief.device.screen_asset_id:
                wanted.append(("device_screen", brief.device.screen_asset_id, None))
        if brief.logo_asset_id:
            wanted.append(("logo", brief.logo_asset_id, None))
        if brief.plate_asset_id:
            wanted.append(("plate", brief.plate_asset_id, None))
        for role, asset_id, canvas in wanted:
            ctx.raise_if_cancelled()
            path = (
                self._files.cutout(role, asset_id, canvas, ctx)
                if canvas is not None
                else self._files.picture(role, asset_id, ctx)
            )
            if isinstance(path, Err):
                return path
            files[role] = path.value
        return Ok(
            _Inputs(
                colours=look.colours,
                font=look.font,
                font_sha=look.font_sha,
                style_fingerprint=look.style_fingerprint,
                files=files,
            )
        )

    # --- one variant ---------------------------------------------------------------------------

    def _config(self, variant: Variant, inputs: _Inputs) -> dict[str, JsonValue]:
        return {
            "brief": variant.brief.to_config(),
            "style": inputs.style_fingerprint,
            "font": inputs.font_sha,
            "renderer": dict(self._renderer.identity()),
        }

    def _variant(
        self, source: MediaAssetDto, variant: Variant, inputs: _Inputs, ctx: JobContext
    ) -> Result[DesignedVariant, DesignError]:
        config = self._config(variant, inputs)
        fingerprint = self._library.fingerprint(source.id, OPERATION, config, VERSION)
        if isinstance(fingerprint, Err):
            return fingerprint
        existing = self._library.find_derived_asset(source.id, fingerprint.value)
        if existing is not None:
            return Ok(
                DesignedVariant(
                    name=variant.name,
                    label=variant.label,
                    asset=existing,
                    created=False,
                    issues=_stored_issues(existing.metadata),
                )
            )
        brief = variant.brief
        layout = lay_out(brief)
        files = inputs.files
        scene = Scene(
            layout=layout,
            font=inputs.font,
            colours=inputs.colours,
            headline=brief.headline,
            reaction=files["reaction"],
            flip_reaction=brief.flip_reaction,
            products={p.asset_id: files[f"product:{p.asset_id}"] for p in layout.products},
            logo=files.get("logo"),
            device=brief.device,
            device_product=files.get("device_product"),
            device_screen=files.get("device_screen"),
            badge=brief.badge,
            plate=files.get("plate"),
        )
        with self._paths.temporary_directory(prefix=f"{OPERATION}-") as tmp:
            output = tmp / f"thumbnail_{variant.name}.png"
            try:
                report = self._renderer.render(scene, output, ctx.cancellation)
            except ThumbnailFailed as exc:
                return Err(exc)
            issues = judge(
                width=report.width,
                height=report.height,
                boxes=report.boxes,
                headline_px=report.headline_px,
                skipped_products=len(brief.products) - len(layout.products),
            )
            if blocking(issues):
                return Ok(
                    DesignedVariant(
                        name=variant.name,
                        label=variant.label,
                        asset=None,
                        created=False,
                        issues=issues,
                    )
                )
            ctx.raise_if_cancelled()
            registered = self._library.register_derived(
                source.id,
                output,
                operation=OPERATION,
                config=config,
                version=VERSION,
                display_name=f"Thumbnail {variant.label} · {source.display_name}"[:255],
                metadata={
                    "processing_type": OPERATION,
                    "source_asset_id": source.id,
                    "variant": variant.name,
                    "qc": [i.to_json() for i in issues],
                },
            )
        if isinstance(registered, Err):
            return registered
        return Ok(
            DesignedVariant(
                name=variant.name,
                label=variant.label,
                asset=registered.value.asset,
                created=registered.value.created,
                issues=issues,
            )
        )


def _stored_issues(metadata: Mapping[str, JsonValue]) -> tuple[QcIssue, ...]:
    stored = metadata.get("qc")
    if not isinstance(stored, list):
        return ()
    return tuple(QcIssue.from_json(i) for i in stored if isinstance(i, dict))
