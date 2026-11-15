"""Tests for opt-in budget-gated HostedImageGenerator and ImageGenerationService fallback."""

import base64
import json
from io import BytesIO
from pathlib import Path

from PIL import Image

from media_house.modules.visual_asset_generation.domain.generation import (
    GenerationKind,
    GenerationRequest,
)
from media_house.modules.visual_asset_generation.infrastructure.hosted_image_generator import (
    HostedImageGenerator,
)
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import ExternalSystemError


def test_hosted_image_generator_disabled_and_budget_gates() -> None:
    disabled = HostedImageGenerator(enabled=False, secret_lookup=lambda _k: "key")
    assert disabled.unavailable() is not None

    no_secret = HostedImageGenerator(enabled=True, secret_lookup=lambda _k: None)
    assert no_secret.unavailable() is not None

    over_budget = HostedImageGenerator(
        enabled=True,
        secret_lookup=lambda _k: "key",
        can_spend=lambda _c: False,
    )
    assert "budget" in (over_budget.unavailable() or "")


def test_hosted_image_generator_handles_http_errors_and_records_spend(tmp_path: Path) -> None:
    req = GenerationRequest(
        request_id="req-1",
        concept="studio desk lamp",
        kind=GenerationKind.CONCEPT_VISUAL,
        prompt="studio desk lamp",
        reason="closing b-roll gap",
        width=512,
        height=512,
    )
    recorded: list[tuple[str, str, float]] = []

    def fail_post(*_args: object) -> tuple[int, bytes]:
        return 429, b'{"error": "rate limit"}'

    failing = HostedImageGenerator(
        enabled=True,
        secret_lookup=lambda _k: "sk-test",
        post=fail_post,
    )
    try:
        failing.generate(req, tmp_path / "out.png", CancellationToken())
    except ExternalSystemError:
        pass
    else:
        raise AssertionError("Expected ExternalSystemError on HTTP 429")

    buf = BytesIO()
    Image.new("RGB", (64, 64), (20, 40, 60)).save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")

    def ok_post(*_args: object) -> tuple[int, bytes]:
        return 200, json.dumps({"data": [{"b64_json": b64}]}).encode("utf-8")

    out_path = tmp_path / "generated.png"
    working = HostedImageGenerator(
        enabled=True,
        secret_lookup=lambda _k: "sk-test",
        record_spend=lambda p, m, c: recorded.append((p, m, c)),
        post=ok_post,
    )
    out = working.generate(req, out_path, CancellationToken())
    assert out.model
    assert out_path.is_file()
    assert len(recorded) == 1 and recorded[0][2] > 0.0
