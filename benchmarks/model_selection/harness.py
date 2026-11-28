"""Shared model-call harness for the model-selection benchmarks (stdlib only).

Routes: ``chat:<provider>:<model>`` (OpenAI-compatible chat, JSON answer) and
``decide:<model>`` (OpenRouter typed-decision endpoint ``/api/alpha/decisions``).
Keys are read from ``.env`` (``MEDIA_HOUSE_SECRET_<PROVIDER>_API_KEY``) and never logged.
Every call returns a dict with latency, tokens, cost (USD, as billed when the provider says),
the served model id and the raw answer, so results can be re-scored without re-calling.
"""

import json
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
ENDPOINTS = {
    "openrouter": "https://openrouter.ai/api/v1/chat/completions",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
    "groq": "https://api.groq.com/openai/v1/chat/completions",
}
DECIDE = "https://openrouter.ai/api/alpha/decisions"


def _keys() -> dict[str, str]:
    out: dict[str, str] = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if line.startswith("MEDIA_HOUSE_SECRET_") and "=" in line:
            name, value = line.split("=", 1)
            out[name.removeprefix("MEDIA_HOUSE_SECRET_").removesuffix("_API_KEY").lower()] = (
                value.strip().strip('"')
            )
    return out


KEYS = _keys()


def _post(url: str, key: str, body: dict[str, Any], timeout: float) -> tuple[int, dict[str, Any]]:
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "User-Agent": "media-house-bench/1",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read())
        except ValueError:
            return exc.code, {"error": str(exc)}
    except (urllib.error.URLError, TimeoutError) as exc:
        return 0, {"error": str(exc)}


def chat(
    provider: str,
    model: str,
    system: str,
    user: str,
    *,
    max_tokens: int = 400,
    json_mode: bool = True,
    timeout: float = 120.0,
    reasoning_effort: str | None = None,
    attempts: int = 6,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "temperature": 0,
        "max_tokens": max_tokens,
    }
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    if provider == "openrouter":
        body["usage"] = {"include": True}
        if reasoning_effort:
            body["reasoning"] = {"effort": reasoning_effort}
    elif reasoning_effort:
        body["reasoning_effort"] = reasoning_effort
    for attempt in range(attempts):
        t0 = time.perf_counter()
        status, data = _post(ENDPOINTS[provider], KEYS[provider], body, timeout)
        dt = time.perf_counter() - t0
        if status == 429:  # new OpenRouter accounts: 20 requests/min per model
            time.sleep(15 * (attempt + 1))
            continue
        if status >= 500 or status == 0:
            time.sleep(2 + 4 * attempt)
            continue
        break
    usage = data.get("usage") or {}
    text = ""
    if data.get("choices"):
        text = data["choices"][0].get("message", {}).get("content") or ""
    return {
        "status": status,
        "latency_s": round(dt, 3),
        "served_model": data.get("model"),
        "provider": data.get("provider", provider),
        "in_tokens": usage.get("prompt_tokens"),
        "out_tokens": usage.get("completion_tokens"),
        "reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
        "cost_usd": usage.get("cost"),
        "text": text,
        "error": None if status == 200 else json.dumps(data)[:400],
    }


def decide(
    model: str, questions: dict[str, Any], state: dict[str, Any], *, timeout: float = 60.0
) -> dict[str, Any]:
    body = {"model": model, "questions": questions, "state": state}
    for attempt in range(3):
        t0 = time.perf_counter()
        status, data = _post(DECIDE, KEYS["openrouter"], body, timeout)
        dt = time.perf_counter() - t0
        if status == 429 or status >= 500 or status == 0:
            time.sleep(2 + 4 * attempt)
            continue
        break
    usage = data.get("usage") or {}
    return {
        "status": status,
        "latency_s": round(dt, 3),
        "served_model": data.get("model"),
        "provider": data.get("provider"),
        "in_tokens": usage.get("input_tokens"),
        "out_tokens": usage.get("output_tokens"),
        "cost_usd": usage.get("cost"),
        "answers": data.get("answers"),
        "error": None if status == 200 else json.dumps(data)[:400],
    }
