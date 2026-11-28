"""A language model reached over an OpenAI-compatible chat API.

Local servers (Ollama, llama.cpp server, vLLM) and hosted providers (Groq, Cerebras, OpenRouter,
Gemini; presets in ``domain.config.LLM_PROVIDERS``) speak the same ``/chat/completions`` API.

Privacy by construction: the endpoint must be on this machine (``localhost``, ``127.0.0.1`` or
``::1``) unless the settings say ``allow_remote_endpoint``, in which case the user has decided
that transcripts may leave the machine. A bearer key is sent only when the settings name a secret
(``api_key_secret``); it is read from the application's secrets at call time and never logged.
Nothing is downloaded, and only the one configured endpoint is ever contacted.

Rate limits: 429 and 5xx answers are retried up to ``max_attempts`` times, waiting what
``Retry-After`` asks (bounded) or a short exponential backoff. Every answered request logs its
usage (prompt/completion counts) for quota and cost tracking.
"""

import http.client
import json
import socket
import time
from collections.abc import Callable, Sequence
from urllib.parse import urlsplit

from media_house.modules.content_intelligence.application.ports import (
    EngineIdentity,
    ImageFramePart,
    LlmReply,
)
from media_house.modules.content_intelligence.domain.config import LOOPBACK_HOSTS, LlmSettings
from media_house.modules.content_intelligence.domain.routing import LoopbackModelInfo
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import ExternalSystemError
from media_house.shared.logging import get_logger

_log = get_logger(__name__)

_MAX_REPLY_BYTES = 2_000_000
_PROBE_SECONDS = 2.0
_VERSION = "openai-chat-v1"
_RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})
#: Endpoints that reject OpenAI's optional ``seed`` field on ``/chat/completions``.
_NO_SEED_HOSTS = frozenset({"generativelanguage.googleapis.com"})
#: Hosts that understand OpenRouter's extra request fields (``reasoning``, ``usage``,
#: ``provider``) and answer with the billed cost and the model that actually served.
_OPENROUTER_HOSTS = frozenset({"openrouter.ai"})
#: A longer ``Retry-After`` (a daily quota, typically) fails at once instead of blocking a job.
_MAX_WAIT_SECONDS = 60.0
_BACKOFF_SECONDS = 1.0

#: ``(status, Retry-After header or None, body)``.
type HttpAnswer = tuple[int, str | None, bytes]
#: ``(scheme, host, port, path, body, headers, timeout) -> answer``; raises ``OSError`` /
#: ``http.client.HTTPException`` for transport failures. Swapped by tests (no network).
type HttpPost = Callable[[str, str, int, str, bytes, dict[str, str], float], HttpAnswer]
#: ``(scheme, host, port, path, timeout) -> answer`` for local loopback model discovery.
type HttpGet = Callable[[str, str, int, str, float], HttpAnswer]
#: Secret name (``groq_api_key``) -> value, or ``None`` when it is not configured.
type SecretLookup = Callable[[str], str | None]


def http_get(scheme: str, host: str, port: int, path: str, timeout: float) -> HttpAnswer:
    connection_type = (
        http.client.HTTPSConnection if scheme == "https" else http.client.HTTPConnection
    )
    connection = connection_type(host, port, timeout=timeout)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        return (
            response.status,
            response.getheader("Retry-After"),
            response.read(_MAX_REPLY_BYTES + 1),
        )
    finally:
        connection.close()


def discover_loopback_models(
    urls: Sequence[str], *, get: HttpGet = http_get
) -> tuple[LoopbackModelInfo, ...]:
    """Probe loopback Ollama / OpenAI-compatible servers for locally installed models."""
    found: list[LoopbackModelInfo] = []
    seen: set[tuple[str, str]] = set()
    for raw_url in urls:
        parts = urlsplit(raw_url.strip())
        host = parts.hostname or ""
        if parts.scheme not in {"http", "https"} or host not in LOOPBACK_HOSTS:
            continue
        port = parts.port or (443 if parts.scheme == "https" else 80)
        base = parts.path.rstrip("/")
        endpoint = f"{parts.scheme}://{host}:{port}{base or '/v1'}"

        # 1. Try Ollama native /api/tags first (provides quantized size & parameter metadata)
        ollama_models = _probe_ollama_tags(parts.scheme, host, port, endpoint, get)
        for item in ollama_models:
            if (item.endpoint, item.model) not in seen:
                seen.add((item.endpoint, item.model))
                found.append(item)

        # 2. Try OpenAI-compatible /models on base (llama.cpp server, vLLM, Ollama /v1)
        if not ollama_models:
            for item in _probe_openai_models(parts.scheme, host, port, base, endpoint, get):
                if (item.endpoint, item.model) not in seen:
                    seen.add((item.endpoint, item.model))
                    found.append(item)
    return tuple(found)


def _probe_ollama_tags(
    scheme: str, host: str, port: int, endpoint: str, get: HttpGet
) -> list[LoopbackModelInfo]:
    try:
        status, _, raw = get(scheme, host, port, "/api/tags", 0.4)
    except (OSError, http.client.HTTPException):
        return []
    if status != 200 or not raw:
        return []
    try:
        data = json.loads(raw)
        models = data.get("models") if isinstance(data, dict) else None
        if not isinstance(models, list):
            return []
    except ValueError:
        return []
    out: list[LoopbackModelInfo] = []
    for entry in models:
        if not isinstance(entry, dict):
            continue
        name = entry.get("name") or entry.get("model")
        if not isinstance(name, str) or not name.strip():
            continue
        size = entry.get("size")
        raw_details = entry.get("details")
        details: dict[object, object] = raw_details if isinstance(raw_details, dict) else {}
        param = details.get("parameter_size")
        out.append(
            LoopbackModelInfo(
                endpoint=endpoint,
                model=name.strip(),
                size_bytes=int(size) if isinstance(size, int) and size > 0 else None,
                parameter_size=str(param) if isinstance(param, str) else None,
            )
        )
    return out


def _probe_openai_models(
    scheme: str, host: str, port: int, base: str, endpoint: str, get: HttpGet
) -> list[LoopbackModelInfo]:
    path = f"{base}/models" if base else "/v1/models"
    try:
        status, _, raw = get(scheme, host, port, path, 0.4)
    except (OSError, http.client.HTTPException):
        return []
    if status != 200 or not raw:
        return []
    try:
        data = json.loads(raw)
        items = data.get("data") if isinstance(data, dict) else None
        if not isinstance(items, list):
            return []
    except ValueError:
        return []
    out: list[LoopbackModelInfo] = []
    for entry in items:
        if isinstance(entry, dict) and isinstance(entry.get("id"), str) and entry["id"].strip():
            out.append(LoopbackModelInfo(endpoint=endpoint, model=entry["id"].strip()))
    return out


class LoopbackServerDiscovery:
    """TTL-cached implementation of :class:`LoopbackDiscovery`."""

    def __init__(self, get: HttpGet = http_get, *, ttl_seconds: float = 15.0) -> None:
        self._get = get
        self._ttl_seconds = ttl_seconds
        self._cached: tuple[tuple[str, ...], float, tuple[LoopbackModelInfo, ...]] | None = None

    def discover(self, urls: Sequence[str]) -> tuple[LoopbackModelInfo, ...]:
        key = tuple(urls)
        now = time.monotonic()
        if (
            self._cached is not None
            and self._cached[0] == key
            and now - self._cached[1] < self._ttl_seconds
        ):
            return self._cached[2]
        models = discover_loopback_models(key, get=self._get)
        self._cached = (key, now, models)
        return models


def http_post(
    scheme: str,
    host: str,
    port: int,
    path: str,
    body: bytes,
    headers: dict[str, str],
    timeout: float,
) -> HttpAnswer:
    connection_type = (
        http.client.HTTPSConnection if scheme == "https" else http.client.HTTPConnection
    )
    connection = connection_type(host, port, timeout=timeout)
    try:
        connection.request("POST", path, body=body, headers=headers)
        response = connection.getresponse()
        return (
            response.status,
            response.getheader("Retry-After"),
            response.read(_MAX_REPLY_BYTES + 1),
        )
    finally:
        connection.close()


def _target(settings: LlmSettings) -> tuple[str, str, int, str]:
    """``(scheme, host, port, base path)``; raises for a refused endpoint."""
    parts = urlsplit(settings.endpoint or "")
    host = parts.hostname or ""
    if parts.scheme not in {"http", "https"} or not host:
        raise ExternalSystemError(
            f"Unsupported language-model endpoint {settings.endpoint!r}",
            user_message="The language-model address must be an http(s) URL.",
        )
    if host not in LOOPBACK_HOSTS and not settings.allow_remote_endpoint:
        raise ExternalSystemError(
            f"Refused language-model endpoint on host {host!r}",
            user_message=(
                "The language model must run on this computer. Allow a remote endpoint "
                "explicitly if transcripts may leave this machine."
            ),
        )
    port = parts.port or (443 if parts.scheme == "https" else 80)
    return parts.scheme, host, port, parts.path.rstrip("/")


class LoopbackChatModel:
    """Stateless: every call carries its settings."""

    def __init__(
        self,
        secret: SecretLookup = lambda _name: None,
        post: HttpPost = http_post,
    ) -> None:
        self._secret = secret
        self._post = post

    def identity(self, settings: LlmSettings) -> EngineIdentity:
        host = urlsplit(settings.endpoint or "").hostname or ""
        # A hosted provider is part of the identity: the same model id may answer differently.
        version = _VERSION if host in LOOPBACK_HOSTS else f"{_VERSION}@{host}"
        return EngineIdentity("openai-compatible-chat", version, settings.model)

    def unavailable(self, settings: LlmSettings) -> str | None:
        try:
            _, host, port, _ = _target(settings)
            self._headers(settings)
        except ExternalSystemError as exc:
            return exc.user_message
        try:
            with socket.create_connection((host, port), timeout=_PROBE_SECONDS):
                return None
        except OSError as exc:
            return f"nothing is listening at {host}:{port} ({exc.__class__.__name__})"

    def _headers(self, settings: LlmSettings) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if (name := settings.api_key_secret) is not None:
            key = self._secret(name)
            if not key:
                variable = f"MEDIA_HOUSE_SECRET_{name.upper()}"
                raise ExternalSystemError(
                    f"API key secret {name!r} is not configured",
                    user_message=f"Set the environment variable {variable} to use this provider.",
                )
            headers["Authorization"] = f"Bearer {key}"
        return headers

    def complete(
        self,
        system: str,
        user: str,
        settings: LlmSettings,
        cancellation: CancellationToken,
    ) -> LlmReply:
        return self._execute_chat(system, user, (), settings, cancellation)

    def complete_multimodal(
        self,
        system: str,
        user: str,
        images: Sequence[ImageFramePart],
        settings: LlmSettings,
        cancellation: CancellationToken,
    ) -> LlmReply:
        return self._execute_chat(system, user, images, settings, cancellation)

    def _execute_chat(
        self,
        system: str,
        user: str,
        images: Sequence[ImageFramePart],
        settings: LlmSettings,
        cancellation: CancellationToken,
    ) -> LlmReply:
        cancellation.raise_if_cancelled()
        scheme, host, port, base = _target(settings)
        headers = self._headers(settings)
        include_seed = settings.seed is not None and host not in _NO_SEED_HOSTS
        include_response_format = True
        started = time.perf_counter()
        attempts = max(1, settings.max_attempts)
        status = 0
        retry_after: str | None = None
        raw = b""
        attempt = 0
        compat_retried = False
        while attempt < attempts:
            attempt += 1
            body = _build_payload(
                system,
                user,
                settings,
                include_seed=include_seed,
                include_response_format=include_response_format,
                images=images,
                openrouter=host in _OPENROUTER_HOSTS,
            )
            try:
                status, retry_after, raw = self._post(
                    scheme,
                    host,
                    port,
                    f"{base}/chat/completions",
                    body,
                    headers,
                    settings.timeout_seconds,
                )
            except (OSError, http.client.HTTPException) as exc:
                if attempt == attempts:
                    raise ExternalSystemError(
                        f"Language model request failed: {exc.__class__.__name__}",
                        user_message="The language model did not answer.",
                        details={"host": host, "model": settings.model},
                    ) from exc
                retry_wait = _wait_seconds(None, attempt) or 0.0
                _log.warning(
                    "Language model connection failed, retrying",
                    host=host,
                    error=exc.__class__.__name__,
                    attempt=attempt,
                    wait_seconds=retry_wait,
                )
                if cancellation.wait(retry_wait):
                    cancellation.raise_if_cancelled()
                continue
            if status == 400 and not compat_retried:
                drop_seed, drop_rf = _unsupported_optional_fields(
                    raw, include_seed=include_seed, include_response_format=include_response_format
                )
                if drop_seed or drop_rf:
                    compat_retried = True
                    include_seed = include_seed and not drop_seed
                    include_response_format = include_response_format and not drop_rf
                    attempt -= 1
                    continue
            if status not in _RETRY_STATUSES or attempt == attempts:
                break
            wait = _wait_seconds(retry_after, attempt)
            if wait is None:
                break
            _log.warning(
                "Language model busy, retrying",
                host=host,
                status=status,
                attempt=attempt,
                wait_seconds=wait,
            )
            if cancellation.wait(wait):
                cancellation.raise_if_cancelled()
        if status != 200 or len(raw) > _MAX_REPLY_BYTES:
            provider_error = _error_summary(raw)
            _log.warning(
                "Language model returned an error",
                status=status,
                host=host,
                model=settings.model,
                provider_error=provider_error,
            )
            raise ExternalSystemError(
                f"Language model answered HTTP {status}",
                user_message=_http_error_message(status),
                details={
                    "status": status,
                    "host": host,
                    "model": settings.model,
                    "retry_after": retry_after,
                    **({"provider_error": provider_error} if provider_error else {}),
                },
            )
        try:
            data = json.loads(raw)
            text = data["choices"][0]["message"]["content"]
            usage = data.get("usage") or {}
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise ExternalSystemError(
                "Language model reply has an unexpected shape",
                user_message="The language model returned an unreadable answer.",
            ) from exc
        if not isinstance(text, str) or not text.strip():
            raise ExternalSystemError(
                "Language model reply has no text",
                user_message="The language model returned no text.",
            )
        reply = LlmReply(
            text,
            _count(usage.get("prompt_tokens")),
            _count(usage.get("completion_tokens")),
            cost_usd=_cost(usage.get("cost")),
            served_model=_label(data.get("model")),
            served_provider=_label(data.get("provider")),
        )
        # Field names avoid "token": the log redactor masks any key containing it.
        _log.info(
            "Language model usage",
            host=host,
            model=settings.model,
            usage_prompt=reply.prompt_tokens,
            usage_completion=reply.completion_tokens,
            billed_usd=reply.cost_usd,
            served_model=reply.served_model,
            served_provider=reply.served_provider,
            attempts=attempt,
            seconds=round(time.perf_counter() - started, 2),
        )
        return reply


def _build_payload(
    system: str,
    user: str,
    settings: LlmSettings,
    *,
    include_seed: bool,
    include_response_format: bool,
    images: Sequence[ImageFramePart] = (),
    openrouter: bool = False,
) -> bytes:
    if images:
        user_content: object = [
            {"type": "text", "text": user},
            *[
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{img.mime_type};base64,{img.data_base64}"},
                }
                for img in images
            ],
        ]
    else:
        user_content = user
    payload: dict[str, object] = {
        "model": settings.model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user_content},
        ],
        "temperature": settings.temperature,
        "max_tokens": settings.max_output_tokens,
        "stream": False,
    }
    if include_seed and settings.seed is not None:
        payload["seed"] = settings.seed
    if include_response_format:
        payload["response_format"] = {"type": "json_object"}
    if openrouter:
        payload.update(_openrouter_fields(settings))
    return json.dumps(payload).encode("utf-8")


def _openrouter_fields(settings: LlmSettings) -> dict[str, object]:
    """Billed cost in the answer, the route's thinking setting, and the privacy constraint."""
    fields: dict[str, object] = {"usage": {"include": True}}
    if settings.reasoning == "off":
        fields["reasoning"] = {"enabled": False}
    elif settings.reasoning is not None:
        fields["reasoning"] = {"effort": settings.reasoning}
    if settings.zero_data_retention:
        fields["provider"] = {"zdr": True, "data_collection": "deny"}
    return fields


def _unsupported_optional_fields(
    raw: bytes, *, include_seed: bool, include_response_format: bool
) -> tuple[bool, bool]:
    text = raw[:2000].decode("utf-8", "replace").casefold()
    drop_seed = include_seed and "seed" in text
    drop_rf = include_response_format and ("response_format" in text or "json_object" in text)
    return drop_seed, drop_rf


def _http_error_message(status: int) -> str:
    if status in {401, 403}:
        return "The language-model provider rejected the API key or denied access."
    if status == 402:
        return "The language-model provider's quota or credit balance is exhausted."
    if status == 404:
        return "The requested language model or endpoint was not found."
    if status == 429:
        return "The language-model provider's rate limit is reached; try again later."
    if status in {500, 502, 503, 504}:
        return "The language-model provider is temporarily unavailable."
    return "The language model returned an error."


def _error_summary(raw: bytes) -> str | None:
    if not raw:
        return None
    try:
        parsed = json.loads(raw[:4096])
    except ValueError:
        return raw[:200].decode("utf-8", "replace").strip() or None
    if isinstance(parsed, dict):
        err = parsed.get("error")
        if isinstance(err, dict) and isinstance(err.get("message"), str):
            return err["message"].strip()[:200] or None
        if isinstance(err, str):
            return err.strip()[:200] or None
    return None


def _wait_seconds(retry_after: str | None, attempt: int) -> float | None:
    """Seconds to wait before the next attempt, or ``None`` when the wait is too long."""
    try:
        wait = float(retry_after) if retry_after is not None else None
    except ValueError:
        wait = None  # an HTTP date: fall back to the backoff
    if wait is None:
        wait = _BACKOFF_SECONDS * 2 ** (attempt - 1)
    return max(0.0, wait) if wait <= _MAX_WAIT_SECONDS else None


def _count(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _cost(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value) if value >= 0 else None


def _label(value: object) -> str | None:
    return value.strip()[:200] or None if isinstance(value, str) else None
