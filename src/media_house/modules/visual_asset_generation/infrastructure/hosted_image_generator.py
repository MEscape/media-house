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
_DEFAULT_REFERENCE_MODEL = "google/gemini-nano-banana-2.1"
#: flux.2-klein-4b measured 0.015 USD for a 16:9 plate (2026-11-15).
_ESTIMATED_COST_USD = 0.02
#: Measured 2026-11-15 on OpenRouter (5 reference photos, one 896x1200 picture).
_REFERENCE_COST_USD = {"google/gemini-nano-banana-2.1": 0.045, "google/gemini-3-pro-image": 0.141}
_MAX_REFERENCE_SIDE = 1280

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
        reference_model: str = _DEFAULT_REFERENCE_MODEL,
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
        self._reference_model = reference_model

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

    def estimated_cost(self, request: GenerationRequest) -> float:
        if request.references:
            return _REFERENCE_COST_USD.get(self._reference_model, 0.06)
        return _ESTIMATED_COST_USD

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
        model = self._reference_model if request.references else self._model
        estimate = self.estimated_cost(request)
        if not self._can_spend(estimate):
            raise ExternalSystemError(
                "AI spend budget exhausted",
                user_message=(
                    "The AI spend budget is used up for today or this session "
                    "(settings ai.daily_budget_usd / ai.per_run_budget_usd)."
                ),
            )
        content: list[dict[str, object]] = [_reference_part(Path(r)) for r in request.references]
        content.append({"type": "text", "text": request.prompt})
        body = self._chat(
            {
                "model": model,
                "messages": [{"role": "user", "content": content}],
                "modalities": ["image", "text"] if request.references else ["image"],
                "image_config": {"aspect_ratio": _aspect(request.width, request.height)},
                **({"seed": request.seed} if request.seed is not None else {}),
            }
        )
        img, cost = _picture(body, estimate)
        destination.parent.mkdir(parents=True, exist_ok=True)
        img.save(destination, format="PNG")
        if self._record_spend is not None:
            self._record_spend(self._provider, model, cost)
        _log.info(
            "Hosted image generated",
            provider=self._provider,
            model=model,
            references=len(request.references),
            cost_usd=cost,
        )
        return GeneratedImage(model=model, model_version=self._provider, seed=request.seed)

    def _chat(self, payload: dict[str, object]) -> dict[str, object]:
        key = self._secret_lookup(self._api_key_secret) or ""
        parts = urlsplit(self._endpoint)
        host = parts.hostname or ""
        port = parts.port or (443 if parts.scheme == "https" else 80)
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {key}"}
        try:
            status, raw = self._post(
                parts.scheme,
                host,
                port,
                f"{parts.path.rstrip('/')}/chat/completions",
                json.dumps(payload).encode("utf-8"),
                headers,
                180.0,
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
        except ValueError as exc:
            raise ExternalSystemError(
                "Hosted image reply is not JSON",
                user_message="The hosted image provider returned unreadable data.",
            ) from exc
        if not isinstance(body, dict):
            raise ExternalSystemError(
                "Hosted image reply is not an object",
                user_message="The hosted image provider returned unreadable data.",
            )
        return body


def _reference_part(path: Path) -> dict[str, object]:
    try:
        with Image.open(path) as im:
            picture = im.convert("RGB")
    except OSError as exc:
        raise ExternalSystemError(
            f"Reference picture unreadable: {exc}",
            user_message="A reference photo cannot be read.",
        ) from exc
    picture.thumbnail((_MAX_REFERENCE_SIDE, _MAX_REFERENCE_SIDE))
    buffer = BytesIO()
    picture.save(buffer, format="JPEG", quality=90)
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{encoded}"}}


def _picture(body: dict[str, object], estimate: float) -> tuple[Image.Image, float]:
    """The picture and its real cost from a chat reply (or the legacy images/generations shape)."""
    try:
        if "choices" in body:
            message = body["choices"][0]["message"]  # type: ignore[index]
            url = message["images"][0]["image_url"]["url"]
            data = base64.b64decode(url.split(",", 1)[1])
        else:
            data = base64.b64decode(body["data"][0]["b64_json"])  # type: ignore[index]
        img = Image.open(BytesIO(data)).convert("RGB")
    except (ValueError, KeyError, IndexError, TypeError, OSError) as exc:
        raise ExternalSystemError(
            f"Hosted image reply could not be decoded: {exc}",
            user_message="The image model returned no picture (it may have refused the request).",
        ) from exc
    usage = body.get("usage")
    cost = usage.get("cost") if isinstance(usage, dict) else None
    return img, float(cost) if isinstance(cost, (int, float)) else estimate


def _aspect(width: int, height: int) -> str:
    """The closest aspect ratio the image models accept."""
    ratios = {"1:1": 1.0, "3:4": 0.75, "4:3": 4 / 3, "9:16": 9 / 16, "16:9": 16 / 9, "2:3": 2 / 3}
    wanted = width / max(1, height)
    return min(ratios, key=lambda k: abs(ratios[k] - wanted))
