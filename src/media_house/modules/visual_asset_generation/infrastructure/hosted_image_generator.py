"""Opt-in hosted ImageGenerator adapter strictly gated by policy and spend budget."""

import base64
import http.client
import json
from collections.abc import Callable
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image

from media_house.modules.visual_asset_generation.application.ports import GeneratedImage
from media_house.modules.visual_asset_generation.domain.generation import GenerationRequest
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import ExternalSystemError
from media_house.shared.logging import get_logger

_log = get_logger(__name__)

_DEFAULT_ENDPOINT = "https://openrouter.ai/api/v1"
_DEFAULT_MODEL = "black-forest-labs/flux.2-klein-4b"
_ESTIMATED_COST_USD = 0.02

type HttpPostFn = Callable[[str, str, int, str, bytes, dict[str, str], float], tuple[int, bytes]]
type SecretLookupFn = Callable[[str], str | None]
type BudgetCheckFn = Callable[[float], bool]
type SpendRecordFn = Callable[[str, str, float], None]


def _default_post(
    scheme: str,
    host: str,
    port: int,
    path: str,
    body: bytes,
    headers: dict[str, str],
    timeout: float,
) -> tuple[int, bytes]:
    conn_cls = http.client.HTTPSConnection if scheme == "https" else http.client.HTTPConnection
    conn = conn_cls(host, port, timeout=timeout)
    try:
        conn.request("POST", path, body=body, headers=headers)
        resp = conn.getresponse()
        return resp.status, resp.read(20_000_000)
    finally:
        conn.close()


class HostedImageGenerator:
    """Structurally implements :class:`ImageGenerator` with strict opt-in & spend gates."""

    def __init__(
        self,
        *,
        enabled: bool,
        provider: str = "openrouter",
        model: str = _DEFAULT_MODEL,
        endpoint: str = _DEFAULT_ENDPOINT,
        api_key_secret: str = "openrouter_api_key",  # noqa: S107 - secret key name
        secret_lookup: SecretLookupFn = lambda _k: None,
        can_spend: BudgetCheckFn | None = None,
        record_spend: SpendRecordFn | None = None,
        post: HttpPostFn = _default_post,
    ) -> None:
        self._enabled = enabled
        self._provider = provider
        self._model = model
        self._endpoint = endpoint
        self._api_key_secret = api_key_secret
        self._secret_lookup = secret_lookup
        self._can_spend = can_spend or (lambda _cost: True)
        self._record_spend = record_spend
        self._post = post

    def identity(self) -> str:
        return f"hosted-image:{self._provider}/{self._model}"

    def unavailable(self) -> str | None:
        if not self._enabled:
            return "hosted image generation is disabled in configuration"
        if not self._secret_lookup(self._api_key_secret):
            return f"API key secret {self._api_key_secret!r} is not configured"
        if not self._can_spend(_ESTIMATED_COST_USD):
            return "remaining AI spend budget is insufficient for image generation"
        return None

    def generate(
        self,
        request: GenerationRequest,
        destination: Path,
        cancellation: CancellationToken,
    ) -> GeneratedImage:
        cancellation.raise_if_cancelled()
        if (why := self.unavailable()) is not None:
            raise ExternalSystemError(
                f"Image generation unavailable: {why}",
                user_message=f"Image generation cannot run ({why}).",
            )
        key = self._secret_lookup(self._api_key_secret) or ""
        parts = urlsplit(self._endpoint)
        host = parts.hostname or ""
        port = parts.port or (443 if parts.scheme == "https" else 80)
        base = parts.path.rstrip("/")
        payload = json.dumps(
            {
                "model": self._model,
                "prompt": request.prompt,
                "size": f"{request.width}x{request.height}",
                "response_format": "b64_json",
                **({"seed": request.seed} if request.seed is not None else {}),
            }
        ).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {key}",
        }
        try:
            status, raw = self._post(
                parts.scheme, host, port, f"{base}/images/generations", payload, headers, 90.0
            )
        except (OSError, http.client.HTTPException) as exc:
            raise ExternalSystemError(
                f"Image generation request failed: {exc.__class__.__name__}",
                user_message="The hosted image provider did not answer.",
            ) from exc
        if status != 200:
            raise ExternalSystemError(
                f"Hosted image provider returned HTTP {status}",
                user_message=f"Image generation failed (HTTP {status}).",
                details={"status": status, "provider": self._provider},
            )
        try:
            body = json.loads(raw)
            b64 = body["data"][0]["b64_json"]
            image_bytes = base64.b64decode(b64)
            img = Image.open(BytesIO(image_bytes)).convert("RGBA")
        except (ValueError, KeyError, IndexError, OSError) as exc:
            raise ExternalSystemError(
                f"Hosted image reply could not be decoded: {exc}",
                user_message="The hosted image provider returned unreadable data.",
            ) from exc

        destination.parent.mkdir(parents=True, exist_ok=True)
        img.save(destination, format="PNG")
        if self._record_spend is not None:
            self._record_spend(self._provider, self._model, _ESTIMATED_COST_USD)
        _log.info(
            "Hosted image generated",
            provider=self._provider,
            model=self._model,
            cost_usd=_ESTIMATED_COST_USD,
        )
        return GeneratedImage(model=self._model, model_version=self._provider, seed=request.seed)
