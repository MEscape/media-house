"""Module registration: how Video Intelligence plugs into the application.

It owns no storage: signals and results are JSON documents derived from their source asset in the
Media Library. Technical facts come from ``MediaInspector`` (never probed here) and prior
processing from the video improver's public provenance. No UI yet; pipelines and the GUI call the
``VideoAnalyzer`` contract from a job.

Model files live in the application's cache directory (``video_intelligence/models``); torchvision
weights are also looked up in the torch hub cache and Hugging Face models in the standard Hugging
Face cache, so a model already downloaded for another purpose is reused. Nothing is downloaded
unless a run allows it.
"""

from pathlib import Path

from media_house.core.application.ports import ProcessRunner
from media_house.core.modules import Container
from media_house.modules.media_inspection.application.contracts import MediaInspector
from media_house.modules.media_library.application.contracts import MediaLibrary
from media_house.modules.video_intelligence.application.analyze_video import AnalyzeVideo
from media_house.modules.video_intelligence.application.contracts import (
    FaceFinder,
    ProductSpotter,
    RemoteVisionRegistry,
    ShotIndexCatalog,
    VideoAnalyzer,
    VideoCatalog,
    VisionLanguageAnalyzer,
    VisualTextEncoder,
)
from media_house.modules.video_intelligence.application.ports import (
    FrameSource,
    SignalAnalyzer,
)
from media_house.modules.video_intelligence.application.read_still import ReadStillText
from media_house.modules.video_intelligence.application.resolver import UpstreamResolver
from media_house.modules.video_intelligence.application.results import VideoResults
from media_house.modules.video_intelligence.application.shot_index import ShotIndexes
from media_house.modules.video_intelligence.domain.values import AnalyzerId
from media_house.modules.video_intelligence.infrastructure.clip_engines import (
    ClipAppearanceAnalyzer,
    ClipEmbedder,
    ClipRuntime,
    ClipTextEncoder,
)
from media_house.modules.video_intelligence.infrastructure.ffmpeg_frames import FfmpegFrameSource
from media_house.modules.video_intelligence.infrastructure.mediapipe_engines import (
    MediaPipeBodyAnalyzer,
    MediaPipeFaceAnalyzer,
    MediaPipeFaceFinder,
)
from media_house.modules.video_intelligence.infrastructure.model_files import ModelStore
from media_house.modules.video_intelligence.infrastructure.numpy_motion import NumpyMotionAnalyzer
from media_house.modules.video_intelligence.infrastructure.numpy_picture import (
    NumpyGeometryAnalyzer,
    NumpySaliencyAnalyzer,
)
from media_house.modules.video_intelligence.infrastructure.numpy_signals import (
    NumpyQualityAnalyzer,
    NumpyShotAnalyzer,
)
from media_house.modules.video_intelligence.infrastructure.product_spotter import (
    ClipProductSpotter,
)
from media_house.modules.video_intelligence.infrastructure.rapidocr_text import (
    RapidOcrAnalyzer,
    RapidOcrStillEngine,
)
from media_house.modules.video_intelligence.infrastructure.torchvision_detector import (
    TorchvisionDetector,
)
from media_house.modules.video_intelligence.infrastructure.vlm_descriptions import (
    RemoteVisionGateway,
    TransformersVlm,
)
from media_house.shared.filesystem import AppPaths


def classical_analyzers() -> dict[AnalyzerId, SignalAnalyzer]:
    """The engines that need no model and no optional library (NumPy and SciPy only)."""
    engines: tuple[SignalAnalyzer, ...] = (
        NumpyShotAnalyzer(),
        NumpyMotionAnalyzer(),
        NumpyQualityAnalyzer(),
        NumpySaliencyAnalyzer(),
        NumpyGeometryAnalyzer(),
    )
    return {engine.analyzer: engine for engine in engines}


def signal_analyzers(
    model_dir: Path | None = None,
    clip: ClipRuntime | None = None,
    remote_vision: RemoteVisionGateway | None = None,
) -> dict[AnalyzerId, SignalAnalyzer]:
    """The engines of every analyzer, keyed by analyzer id.

    ``clip`` lets the caller share the one CLIP model with the text encoder.

    The model-based ones are always registered: one whose library or model file is missing
    reports ``not_available`` for itself (and what depends on it) when a run asks for it.
    """
    torch_hub = Path.home() / ".cache" / "torch" / "hub" / "checkpoints"
    store = ModelStore(model_dir or Path("models"), torch_hub)
    clip = clip or ClipRuntime()
    models: tuple[SignalAnalyzer, ...] = (
        TorchvisionDetector(store),
        MediaPipeFaceAnalyzer(store),
        MediaPipeBodyAnalyzer(store),
        RapidOcrAnalyzer(),
        ClipEmbedder(clip),
        ClipAppearanceAnalyzer(clip),
        TransformersVlm(remote_gateway=remote_vision),
    )
    return {**classical_analyzers(), **{engine.analyzer: engine for engine in models}}


class VideoIntelligenceModule:
    name: str = "video_intelligence"

    def register(self, container: Container) -> None:
        container.register_factory(
            ReadStillText,
            lambda c: ReadStillText(
                c.resolve(MediaLibrary), c.resolve(AppPaths), RapidOcrStillEngine()
            ),
        )
        container.register_factory(RemoteVisionGateway, lambda _c: RemoteVisionGateway())
        container.register_factory(RemoteVisionRegistry, lambda c: c.resolve(RemoteVisionGateway))
        container.register_factory(
            TransformersVlm,
            lambda c: TransformersVlm(remote_gateway=c.resolve(RemoteVisionGateway)),
        )
        container.register_factory(
            VisionLanguageAnalyzer,
            lambda c: c.resolve(TransformersVlm),
        )
        container.register_factory(
            FrameSource, lambda c: FfmpegFrameSource(c.resolve(ProcessRunner))
        )
        container.register_factory(
            ProductSpotter,
            lambda c: ClipProductSpotter(
                c.resolve(ProcessRunner), c.resolve(ClipRuntime), RapidOcrStillEngine()
            ),
        )
        container.register_factory(
            AnalyzeVideo,
            lambda c: AnalyzeVideo(
                c.resolve(MediaLibrary),
                UpstreamResolver(c.resolve(MediaInspector)),
                c.resolve(FrameSource),
                signal_analyzers(
                    c.resolve(AppPaths).install("video_intelligence", "models"),
                    c.resolve(ClipRuntime),
                    c.resolve(RemoteVisionGateway),
                ),
                c.resolve(AppPaths),
            ),
        )
        container.register_factory(VideoAnalyzer, lambda c: c.resolve(AnalyzeVideo))
        container.register_factory(
            FaceFinder,
            lambda c: MediaPipeFaceFinder(
                ModelStore(c.resolve(AppPaths).install("video_intelligence", "models"))
            ),
        )
        container.register_factory(VideoResults, lambda c: VideoResults(c.resolve(MediaLibrary)))
        container.register_factory(VideoCatalog, lambda c: c.resolve(VideoResults))
        container.register_factory(ClipRuntime, lambda _c: ClipRuntime())
        container.register_factory(
            ShotIndexes, lambda c: ShotIndexes(c.resolve(MediaLibrary), c.resolve(AppPaths))
        )
        container.register_factory(ShotIndexCatalog, lambda c: c.resolve(ShotIndexes))
        container.register_factory(
            VisualTextEncoder, lambda c: ClipTextEncoder(c.resolve(ClipRuntime))
        )
