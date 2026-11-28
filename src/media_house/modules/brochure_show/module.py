"""Module registration: the brochure show maker (PDFium reader, FFmpeg render)."""

from media_house.core.modules import Container
from media_house.modules.brochure_show.application.contracts import BrochureShowMaker
from media_house.modules.brochure_show.application.make_show import MakeShow
from media_house.modules.brochure_show.infrastructure.pdfium_reader import PdfiumBrochureReader
from media_house.modules.brochure_show.infrastructure.stage_renderer import FfmpegStageRenderer


class BrochureShowModule:
    name: str = "brochure_show"

    def register(self, container: Container) -> None:
        container.register_factory(
            BrochureShowMaker, lambda c: MakeShow(PdfiumBrochureReader(), FfmpegStageRenderer())
        )
