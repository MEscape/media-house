"""Module registration: how Thumbnail Design plugs into the application.

It owns no storage: thumbnails are derived pictures of the video in the Media Library, cut-outs
and frames come from visual asset generation, the look from the visual style engine and the
reaction moments from stored video analyses. Its UI is a Control Center page.
"""

from dataclasses import replace
from uuid import uuid4

from media_house.core.application.ports import Clock
from media_house.core.modules import Container
from media_house.modules.media_library.application.contracts import MediaLibrary
from media_house.modules.thumbnail_design.application.advisor import ThumbnailAdvisorSlot
from media_house.modules.thumbnail_design.application.contracts import (
    DesignedThumbnails,
    DesignError,
    DesignThumbnailsCommand,
    ReactionCollection,
    ReactionSuggester,
    ThumbnailDesigner,
    ThumbnailExporter,
)
from media_house.modules.thumbnail_design.application.design_thumbnails import DesignThumbnails
from media_house.modules.thumbnail_design.application.export import ExportThumbnail
from media_house.modules.thumbnail_design.application.inputs import PictureFiles
from media_house.modules.thumbnail_design.application.ports import (
    StudioRenderer,
    ThumbnailRenderer,
)
from media_house.modules.thumbnail_design.application.reaction_library import ReactionLibrary
from media_house.modules.thumbnail_design.application.reactions import (
    SuggestReactions,
    TaggedReactions,
)
from media_house.modules.thumbnail_design.application.review import ThumbnailReviewService
from media_house.modules.thumbnail_design.application.studio import ThumbnailStudioService
from media_house.modules.thumbnail_design.application.studio_plates import StudioPlates
from media_house.modules.thumbnail_design.infrastructure.pillow_renderer import (
    PillowThumbnailRenderer,
)
from media_house.modules.thumbnail_design.infrastructure.reference_pictures import (
    PillowReferencePictures,
)
from media_house.modules.thumbnail_design.infrastructure.studio_renderer import (
    StudioThumbnailRenderer,
)
from media_house.modules.video_intelligence.application.contracts import VideoCatalog
from media_house.modules.visual_asset_generation.application.contracts import (
    FrameGrabber,
    ImageAdjuster,
    ImageGenerationService,
)
from media_house.modules.visual_style_engine.application.contracts import (
    FontFiles,
    VisualStyleCatalog,
)
from media_house.shared.concurrency import JobContext
from media_house.shared.errors import Ok, Result
from media_house.shared.filesystem import AppPaths


class _AdvisedThumbnailDesigner:
    def __init__(self, inner: DesignThumbnails, slot: ThumbnailAdvisorSlot) -> None:
        self._inner = inner
        self._slot = slot

    def execute(
        self, command: DesignThumbnailsCommand, ctx: JobContext
    ) -> Result[DesignedThumbnails, DesignError]:
        result = self._inner.execute(command, ctx)
        if not isinstance(result, Ok) or self._slot.advisor is None:
            return result
        headlines = tuple(command.brief.headline.lines)
        products = tuple(command.brief.device.product_name for _ in (0,) if command.brief.device)
        notes = self._slot.advisor.critique_brief(headlines, products)
        if not notes:
            return result
        return Ok(replace(result.value, warnings=(*result.value.warnings, *notes)))


class ThumbnailDesignModule:
    name: str = "thumbnail_design"

    def register(self, container: Container) -> None:
        container.register_factory(ThumbnailAdvisorSlot, lambda _c: ThumbnailAdvisorSlot())
        container.register_factory(ThumbnailRenderer, lambda _c: PillowThumbnailRenderer())
        container.register_factory(
            DesignThumbnails,
            lambda c: DesignThumbnails(
                library=c.resolve(MediaLibrary),
                paths=c.resolve(AppPaths),
                clock=c.resolve(Clock),
                adjuster=c.resolve(ImageAdjuster),
                frames=c.resolve(FrameGrabber),
                styles=c.resolve(VisualStyleCatalog),
                fonts=c.resolve(FontFiles),
                renderer=c.resolve(ThumbnailRenderer),
            ),
        )
        container.register_factory(
            ThumbnailDesigner,
            lambda c: _AdvisedThumbnailDesigner(
                c.resolve(DesignThumbnails), c.resolve(ThumbnailAdvisorSlot)
            ),
        )
        container.register_factory(
            ReactionSuggester,
            lambda c: SuggestReactions(
                c.resolve(MediaLibrary), c.resolve(VideoCatalog), c.resolve(FrameGrabber)
            ),
        )
        container.register_factory(
            ReactionCollection, lambda c: TaggedReactions(c.resolve(MediaLibrary))
        )
        container.register_factory(StudioRenderer, lambda _c: StudioThumbnailRenderer())
        container.register_factory(
            ReactionLibrary,
            lambda c: ReactionLibrary(
                c.resolve(MediaLibrary),
                c.resolve(ImageGenerationService),
                c.resolve(ThumbnailAdvisorSlot),
                lambda: uuid4().hex[:8],
                files=PictureFiles(
                    c.resolve(MediaLibrary), c.resolve(ImageAdjuster), c.resolve(FrameGrabber)
                ),
                references=PillowReferencePictures(),
                paths=c.resolve(AppPaths),
            ),
        )
        container.register_factory(
            ThumbnailStudioService,
            lambda c: ThumbnailStudioService(
                library=c.resolve(MediaLibrary),
                paths=c.resolve(AppPaths),
                clock=c.resolve(Clock),
                adjuster=c.resolve(ImageAdjuster),
                frames=c.resolve(FrameGrabber),
                styles=c.resolve(VisualStyleCatalog),
                fonts=c.resolve(FontFiles),
                renderer=c.resolve(StudioRenderer),
                reactions=c.resolve(ReactionLibrary),
                advisors=c.resolve(ThumbnailAdvisorSlot),
                plates=StudioPlates(c.resolve(MediaLibrary), c.resolve(ImageGenerationService)),
            ),
        )
        container.register_factory(
            ThumbnailReviewService,
            lambda c: ThumbnailReviewService(
                studio=c.resolve(ThumbnailStudioService),
                reactions=c.resolve(ReactionLibrary),
                library=c.resolve(MediaLibrary),
                renderer=c.resolve(StudioRenderer),
                advisors=c.resolve(ThumbnailAdvisorSlot),
            ),
        )
        container.register_factory(
            ThumbnailExporter,
            lambda c: ExportThumbnail(c.resolve(MediaLibrary), c.resolve(ThumbnailRenderer)),
        )
