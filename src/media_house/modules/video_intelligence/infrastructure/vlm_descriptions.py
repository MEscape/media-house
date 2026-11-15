"""Keyframe descriptions by a small local vision-language model (deep profile only).

SmolVLM-256M-Instruct (Apache-2.0) through ``transformers``, greedy decoding (deterministic), on
sparse keyframes only (every ``description_every``-th planned colour frame). The prompt asks for
what is VISIBLE; the description is stored as text and never interpreted: speech, intent and story
are out of scope for this module. The model loads once per run; the GPU is used when present.
"""

import base64
from collections.abc import Sequence
from io import BytesIO
from pathlib import Path
from typing import Any

import numpy as np

from media_house.core.infrastructure.models import cached_snapshot
from media_house.modules.video_intelligence.application.ports import (
    DecodedVideo,
    MeasureRequest,
    VisionImageInput,
    VisionLanguageBackend,
    VisionReply,
)
from media_house.modules.video_intelligence.domain.signals import DescriptionSignals
from media_house.modules.video_intelligence.domain.values import AnalyzerId, DeviceKind
from media_house.modules.video_intelligence.infrastructure.hf_models import (
    ensure_snapshot,
    revision_of,
    snapshot_reason,
)
from media_house.modules.video_intelligence.infrastructure.numpy_picture import (
    rgb_frame,
    usable_rgb_frames,
)
from media_house.modules.video_intelligence.infrastructure.numpy_signals import guarded, own
from media_house.modules.video_intelligence.infrastructure.torch_support import (
    OnceLoaded,
    device_label,
    package_version,
    resolve_device,
)
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import ExternalSystemError
from media_house.shared.logging import get_logger

_log = get_logger(__name__)

REVISION = "1"
REPO = "HuggingFaceTB/SmolVLM-256M-Instruct"
LICENSE = "Apache-2.0"
PROMPT = (
    "Describe in one or two short sentences what is visible in this image: the place, the people "
    "or objects and what they are doing. Describe only what you can see."
)


class RemoteVisionGateway:
    """Mutable holder allowing the composition root to attach a routed remote VLM backend."""

    def __init__(self, backend: VisionLanguageBackend | None = None) -> None:
        self._backend = backend

    def attach(self, backend: VisionLanguageBackend) -> None:
        self._backend = backend

    @property
    def backend(self) -> VisionLanguageBackend | None:
        return self._backend


class TransformersVlm:
    """Structurally implements ``application.ports.SignalAnalyzer`` for ``DESCRIPTIONS``.

    Checks an attached remote multimodal backend first (if permitted by policy and budget), then
    seamlessly falls back to local ``SmolVLM-256M-Instruct``.
    """

    analyzer = AnalyzerId.DESCRIPTIONS

    def __init__(
        self,
        hub_cache: Path | None = None,
        repo: str = REPO,
        directory: Path | None = None,
        remote_gateway: RemoteVisionGateway | None = None,
    ) -> None:
        """``directory``: a model folder to use as it is (no hub lookup, no download)."""
        self._cache = hub_cache
        self._repo = repo
        self._directory = directory
        self._gateway = remote_gateway
        self._loaded: OnceLoaded[tuple[Any, Any]] = OnceLoaded()

    def _active_remote(self) -> VisionLanguageBackend | None:
        backend = self._gateway.backend if self._gateway is not None else None
        if backend is not None and backend.unavailable() is None:
            return backend
        return None

    def identity(self) -> dict[str, str]:
        if (remote := self._active_remote()) is not None:
            return {
                "vlm": remote.identity(),
                "vlm_revision": REVISION,
            }
        snapshot = self._directory or cached_snapshot(self._repo, self._cache)
        return {
            "vlm": f"{self._repo}@{revision_of(snapshot) if snapshot else 'not-cached'}",
            "transformers": package_version("transformers"),
            "torch": package_version("torch"),
            "vlm_revision": REVISION,
        }

    def unavailable(self, allow_downloads: bool = False) -> str | None:
        if self._active_remote() is not None:
            return None
        if self._directory is not None:
            return (
                None
                if self._directory.is_dir()
                else f"the model folder {self._directory} is missing"
            )
        return snapshot_reason(self._repo, LICENSE, self._cache, allow_downloads)

    def device(self, requested: DeviceKind) -> str:
        if self._active_remote() is not None:
            return "remote"
        return device_label(requested)

    def analyze_frames(
        self,
        prompt: str,
        images: Sequence[VisionImageInput],
        cancellation: CancellationToken,
        *,
        source_asset_id: str | None = None,
    ) -> VisionReply:
        """Direct multimodal analysis helper for keyframes / screen-recording UI frames."""
        cancellation.raise_if_cancelled()
        if not images:
            return VisionReply("", "none", "none", "deterministic", 0.0)
        if (remote := self._active_remote()) is not None:
            try:
                return remote.describe(
                    prompt, images, cancellation, source_asset_id=source_asset_id
                )
            except ExternalSystemError as exc:
                _log.warning(
                    "Remote VLM failed during frame analysis; falling back to local SmolVLM",
                    reason=exc.user_message,
                )
        return self._analyze_frames_local(prompt, images, cancellation)

    def _analyze_frames_local(
        self,
        prompt: str,
        images: Sequence[VisionImageInput],
        cancellation: CancellationToken,
    ) -> VisionReply:
        cancellation.raise_if_cancelled()
        import torch
        from PIL import Image

        device = resolve_device(DeviceKind.AUTO)
        model, processor = self._load(False, device)
        pil_images = [
            Image.open(BytesIO(base64.b64decode(img.data_base64))).convert("RGB") for img in images
        ]
        messages = [
            {
                "role": "user",
                "content": [
                    *[{"type": "image"} for _ in pil_images],
                    {"type": "text", "text": prompt},
                ],
            }
        ]
        rendered = processor.apply_chat_template(messages, add_generation_prompt=True)
        inputs = processor(text=rendered, images=pil_images, return_tensors="pt").to(device)
        with torch.inference_mode():
            generated = model.generate(**inputs, max_new_tokens=160, do_sample=False)
        answer = processor.batch_decode(
            generated[:, inputs["input_ids"].shape[1] :], skip_special_tokens=True
        )[0]
        return VisionReply(
            text=" ".join(answer.split()),
            provider="transformers",
            model=self._repo,
            tier="local",
            cost_usd=0.0,
        )

    def measure(
        self,
        video: DecodedVideo,
        request: MeasureRequest,
        cancellation: CancellationToken,
    ) -> DescriptionSignals:
        frames = own(video)
        chosen = usable_rgb_frames(frames, request.rgb_plan)[:: request.settings.description_every]
        if (remote := self._active_remote()) is not None:
            remote_result = self._try_remote_measure(
                remote, frames, tuple(chosen), request, cancellation
            )
            if remote_result is not None:
                return remote_result

        device = resolve_device(request.device)

        def work() -> DescriptionSignals:
            import torch
            from PIL import Image

            model, processor = self._load(request.allow_downloads, device)
            texts: list[str] = []
            for frame in chosen:
                cancellation.raise_if_cancelled()
                image = Image.fromarray(np.ascontiguousarray(rgb_frame(frames, frame)))
                messages = [
                    {
                        "role": "user",
                        "content": [{"type": "image"}, {"type": "text", "text": PROMPT}],
                    }
                ]
                prompt = processor.apply_chat_template(messages, add_generation_prompt=True)
                inputs = processor(text=prompt, images=[image], return_tensors="pt").to(device)
                with torch.inference_mode():
                    generated = model.generate(
                        **inputs,
                        max_new_tokens=request.settings.description_max_tokens,
                        do_sample=False,
                    )
                answer = processor.batch_decode(
                    generated[:, inputs["input_ids"].shape[1] :], skip_special_tokens=True
                )[0]
                texts.append(" ".join(answer.split()))
            return DescriptionSignals(
                model=self.identity()["vlm"], frames=tuple(chosen), texts=tuple(texts)
            )

        return guarded("Describing keyframes", work)

    def _try_remote_measure(
        self,
        remote: VisionLanguageBackend,
        frames: Any,
        chosen: tuple[int, ...],
        request: MeasureRequest,
        cancellation: CancellationToken,
    ) -> DescriptionSignals | None:
        from PIL import Image

        texts: list[str] = []
        used_model = remote.identity()
        try:
            for frame in chosen:
                cancellation.raise_if_cancelled()
                buf = BytesIO()
                image = Image.fromarray(np.ascontiguousarray(rgb_frame(frames, frame)))
                image.save(buf, format="JPEG", quality=85)
                encoded = base64.b64encode(buf.getvalue()).decode("ascii")
                reply = remote.describe(
                    PROMPT,
                    (VisionImageInput("image/jpeg", encoded),),
                    cancellation,
                )
                used_model = f"{reply.provider}:{reply.model}@{reply.tier}"
                texts.append(" ".join(reply.text.split()))
        except ExternalSystemError as exc:
            _log.warning(
                "Remote VLM measurement failed, falling back to local SmolVLM",
                reason=exc.user_message,
            )
            return None
        return DescriptionSignals(model=used_model, frames=chosen, texts=tuple(texts))

    def _load(self, allow_downloads: bool, device: str) -> tuple[Any, Any]:
        def load() -> tuple[Any, Any]:
            from transformers import AutoModelForImageTextToText, AutoProcessor

            snapshot = str(
                self._directory or ensure_snapshot(self._repo, self._cache, allow_downloads)
            )
            processor = AutoProcessor.from_pretrained(snapshot, local_files_only=True)
            model = AutoModelForImageTextToText.from_pretrained(snapshot, local_files_only=True)
            return model.eval(), processor

        model, processor = self._loaded.get(self._repo, load)
        return model.to(device), processor
