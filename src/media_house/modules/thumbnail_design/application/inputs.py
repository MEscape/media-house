"""What every thumbnail render needs from other modules: the channel look and local picture files.

Shared by the pipeline's A/B/C designer and the Thumbnail Studio, so both read the same style
and the same cached cut-outs (a picture is segmented once, whichever asks).
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Final

from media_house.core.application.ports import Clock
from media_house.core.domain import Rational
from media_house.modules.media_library.application.contracts import (
    MediaAssetDto,
    MediaError,
    MediaLibrary,
    MediaType,
)
from media_house.modules.thumbnail_design.application.ports import Colours
from media_house.modules.thumbnail_design.domain.errors import (
    InputUnusable,
    StyleUnavailable,
    ThumbnailFailed,
)
from media_house.modules.visual_asset_generation.application.contracts import (
    AdjustImageCommand,
    AdjustmentFailed,
    AdjustmentSettings,
    Canvas,
    FrameGrabber,
    GrabFrameCommand,
    ImageAdjuster,
)
from media_house.modules.visual_style_engine.application.contracts import (
    CURRENT_IDENTITY_VERSION,
    IDENTITIES,
    FontFiles,
    ResolvedStyle,
    StyleConfig,
    VisualStyleCatalog,
    resolve_style,
)
from media_house.shared.concurrency import JobContext
from media_house.shared.errors import Err, ExternalSystemError, Ok, Result

type InputError = MediaError | ThumbnailFailed | ExternalSystemError

#: Cut-out canvases: big enough for a 1920 master (the reaction is drawn ~1330 px wide).
REACTION_CANVAS: Final = Canvas(width=2048, height=2048, padding=16)
PRODUCT_CANVAS: Final = Canvas(width=1280, height=1280, padding=16)
#: A video plate gives the frame at this share of its duration (past any intro darkness).
PLATE_AT: Final = 0.4
OUTPUT: Final = "1920x1080"


@dataclass(frozen=True, slots=True)
class ChannelLook:
    colours: Colours
    font: Path
    font_sha: str
    style_fingerprint: str


def channel_style(
    styles: VisualStyleCatalog, clock: Clock, anchor: str
) -> Result[ResolvedStyle, MediaError]:
    """The video's stored style; without one the current identity, resolved in memory."""
    stored = styles.latest(anchor, output=OUTPUT)
    if isinstance(stored, Err):
        return stored
    if stored.value is not None:
        return Ok(stored.value[0])
    return Ok(
        resolve_style(
            IDENTITIES[CURRENT_IDENTITY_VERSION],
            StyleConfig(),
            created_at=clock.now(),
            width=1920,
            height=1080,
            anchor_asset_id=anchor,
        )
    )


def channel_look(style: ResolvedStyle, fonts: FontFiles) -> ChannelLook:
    """Palette and headline font of a style; raises ``StyleUnavailable`` when one is missing."""
    font = fonts.locate(style.type_style("headline").face)
    if isinstance(font, Err):
        raise StyleUnavailable(font.error.user_message)
    try:
        colours = Colours(
            blue=style.hex("thumbnail_blue"),
            blue_light=style.hex("thumbnail_blue_light"),
            highlight=style.hex("highlight"),
            white=style.hex("white"),
            black=style.hex("black"),
            silver_light=style.hex("silver_light"),
            silver_mid=style.hex("silver_mid"),
            silver_dark=style.hex("silver_dark"),
            strike=style.hex("brand_red_neon"),
        )
    except KeyError as exc:
        raise StyleUnavailable(f"the identity has no {exc}") from exc
    return ChannelLook(colours, font.value.path, font.value.sha256, style.fingerprint)


class PictureFiles:
    """Library pictures as local files: cut-outs (cached by visual asset generation) or as is."""

    def __init__(
        self, library: MediaLibrary, adjuster: ImageAdjuster, frames: FrameGrabber
    ) -> None:
        self._library = library
        self._adjuster = adjuster
        self._frames = frames

    def image(self, role: str, asset_id: str) -> Result[MediaAssetDto, InputError]:
        asset = self._library.get(asset_id)
        if isinstance(asset, Err):
            return asset
        if asset.value.media_type is not MediaType.IMAGE:
            return Err(InputUnusable(role.split(":")[0], "it is not a picture"))
        return asset

    def cutout(
        self, role: str, asset_id: str, canvas: Canvas, ctx: JobContext
    ) -> Result[Path, InputError]:
        asset = self.image(role, asset_id)
        if isinstance(asset, Err):
            return asset
        cut = self._adjuster.execute(
            AdjustImageCommand(asset_id, settings=AdjustmentSettings(canvas=canvas)), ctx
        )
        if isinstance(cut, Err):
            return refused(role, cut.error)
        return self._library.local_path(cut.value.asset.id)

    def picture(self, role: str, asset_id: str, ctx: JobContext) -> Result[Path, InputError]:
        asset = self._library.get(asset_id)
        if isinstance(asset, Err):
            return asset
        if asset.value.media_type is MediaType.VIDEO and role == "plate":
            seconds = (asset.value.duration_seconds or 0.0) * PLATE_AT
            grab = self._frames.execute(
                GrabFrameCommand(
                    video_asset_id=asset_id,
                    source_time=Rational(round(seconds * 1000), 1000),
                ),
                ctx,
            )
            if isinstance(grab, Err):
                return refused(role, grab.error)
            return self._library.local_path(grab.value.asset.id)
        if asset.value.media_type is not MediaType.IMAGE:
            return Err(InputUnusable(role, "it is not a picture"))
        return self._library.local_path(asset_id)


def refused(
    role: str, error: MediaError | AdjustmentFailed | ExternalSystemError
) -> Err[InputError]:
    """A picture visual asset generation refused is an unusable INPUT; anything else passes."""
    if isinstance(error, AdjustmentFailed):
        return Err(InputUnusable(role.split(":")[0], error.user_message))
    return Err(error)
