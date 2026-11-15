"""Remote-first + SmolVLM fallback tests for ``TransformersVlm`` vision analysis."""

from collections.abc import Sequence
from unittest.mock import patch

import pytest

from media_house.modules.video_intelligence.application.contracts import (
    VisionImageInput,
    VisionReply,
)
from media_house.modules.video_intelligence.infrastructure.vlm_descriptions import (
    RemoteVisionGateway,
    TransformersVlm,
)
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import ExternalSystemError

_PNG_1X1_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


class _FakeVisionBackend:
    def __init__(self, reply: VisionReply | Exception) -> None:
        self._reply = reply
        self.calls = 0
        self.last_prompt: str | None = None
        self.last_asset_id: str | None = None

    def identity(self) -> str:
        return "fake/vision"

    def unavailable(self) -> str | None:
        return None

    def describe(
        self,
        prompt: str,
        images: Sequence[VisionImageInput],
        cancellation: CancellationToken,
        *,
        source_asset_id: str | None = None,
    ) -> VisionReply:
        self.calls += 1
        self.last_prompt = prompt
        self.last_asset_id = source_asset_id
        if isinstance(self._reply, Exception):
            raise self._reply
        return self._reply


def test_analyze_frames_uses_remote_gateway_when_healthy() -> None:
    backend = _FakeVisionBackend(
        VisionReply(
            text="Presenter shares an architecture diagram.",
            provider="gemini",
            model="gemini-2.5-flash",
            tier="remote_free",
            cost_usd=0.0005,
        )
    )
    gateway = RemoteVisionGateway(backend)
    vlm = TransformersVlm(remote_gateway=gateway)

    reply = vlm.analyze_frames(
        "Describe this keyframe.",
        (VisionImageInput("image/png", _PNG_1X1_B64),),
        CancellationToken(),
        source_asset_id="asset-42",
    )

    assert reply.provider == "gemini"
    assert reply.model == "gemini-2.5-flash"
    assert "architecture diagram" in reply.text
    assert backend.calls == 1
    assert backend.last_asset_id == "asset-42"


def test_analyze_frames_empty_images_returns_immediately_without_calling_backend() -> None:
    backend = _FakeVisionBackend(
        VisionReply(text="unused", provider="gemini", model="m", tier="t", cost_usd=0.0)
    )
    vlm = TransformersVlm(remote_gateway=RemoteVisionGateway(backend))

    reply = vlm.analyze_frames("Describe.", (), CancellationToken())
    assert reply.text == ""
    assert reply.provider == "none"
    assert backend.calls == 0


def test_analyze_frames_falls_back_to_local_smolvlm_when_remote_errors() -> None:
    backend = _FakeVisionBackend(ExternalSystemError("remote VLM throttled (429)"))
    gateway = RemoteVisionGateway(backend)
    vlm = TransformersVlm(remote_gateway=gateway)
    local_reply = VisionReply(
        text="Local SmolVLM description",
        provider="transformers",
        model="HuggingFaceTB/SmolVLM-256M-Instruct",
        tier="local",
        cost_usd=0.0,
    )

    with patch.object(TransformersVlm, "_analyze_frames_local", return_value=local_reply):
        reply = vlm.analyze_frames(
            "Summarize screen content.",
            (VisionImageInput("image/png", _PNG_1X1_B64),),
            CancellationToken(),
        )

    assert backend.calls == 1
    assert reply.provider == "transformers"
    assert reply.tier == "local"
    assert reply.text == "Local SmolVLM description"


def test_analyze_frames_raises_when_remote_and_local_fail() -> None:
    backend = _FakeVisionBackend(ExternalSystemError("remote unavailable"))
    vlm = TransformersVlm(remote_gateway=RemoteVisionGateway(backend))

    with (
        patch.object(
            TransformersVlm,
            "_analyze_frames_local",
            side_effect=ExternalSystemError("no local weights"),
        ),
        pytest.raises(ExternalSystemError),
    ):
        vlm.analyze_frames(
            "Summarize.",
            (VisionImageInput("image/png", _PNG_1X1_B64),),
            CancellationToken(),
        )
