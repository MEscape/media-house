"""End-to-end composition root integration test for Media-House's AI network."""

from pathlib import Path

import pytest

from media_house.bootstrap.application import Application, StartupOptions
from media_house.modules.caption_engine.application.contracts import CaptionAdvisorSlot
from media_house.modules.content_intelligence.application.contracts import (
    AiStatusProvider,
    TaskProfile,
    TaskTextGenerator,
)
from media_house.modules.control_center.presentation.viewmodels.pipeline_viewmodel import (
    PipelineViewModel,
)
from media_house.modules.media_pipeline.application.contracts import GpuPressureTracker
from media_house.modules.opportunity_engine.application.contracts import OpportunityAdvisorSlot
from media_house.modules.revision_engine.application.contracts import RevisionAdvisorSlot
from media_house.modules.screen_recording_intelligence.application.contracts import (
    ScreenSemanticSlot,
)
from media_house.modules.thumbnail_design.application.contracts import ThumbnailAdvisorSlot
from media_house.modules.video_intelligence.application.contracts import (
    RemoteVisionRegistry,
    VisionLanguageAnalyzer,
)
from media_house.shared.configuration import Environment

pytestmark = pytest.mark.integration


def test_full_composition_wires_ai_network_bridges_and_control_center(tmp_path: Path) -> None:
    app = Application.start(StartupOptions(env={}, home=tmp_path, environment=Environment.TEST))
    try:
        container = app.container

        status_provider = container.resolve(AiStatusProvider)
        task_gen = container.resolve(TaskTextGenerator)
        tracker = container.resolve(GpuPressureTracker)

        # Device profiler reads live GPU pressure snapshot from Media Pipeline tracker.
        status = status_provider.status()
        assert status.device_caps.gpu_pressure == tracker.snapshot()

        # Remote vision registry and VisionLanguageAnalyzer are registered in composition.
        assert container.resolve(RemoteVisionRegistry) is not None
        assert container.resolve(VisionLanguageAnalyzer) is not None

        # All five advisory slots are populated by composition bridges without cycle imports.
        assert container.resolve(OpportunityAdvisorSlot).advisor is not None
        assert container.resolve(CaptionAdvisorSlot).advisor is not None
        assert container.resolve(ThumbnailAdvisorSlot).advisor is not None
        assert container.resolve(RevisionAdvisorSlot).advisor is not None
        assert container.resolve(ScreenSemanticSlot).advisor is not None

        # Fast structured task profile resolves a deterministic identity string.
        assert task_gen.identity(TaskProfile.FAST_STRUCTURED)

        # Control Center PipelineViewModel consumes live AI status cleanly.
        vm = PipelineViewModel(ai_status=status_provider.status)
        assert "balanced" in vm.ai_chip_text
        assert "Hardware:" in vm.ai_summary
        assert "Spend:" in vm.ai_summary
    finally:
        app.shutdown()
