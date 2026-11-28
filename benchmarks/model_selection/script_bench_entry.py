"""Run ``scripts/generate_script_with_model.py``, optionally forcing an OpenRouter reasoning value.

BM-2 (before roadmap R1) needed this: the app sent no ``reasoning`` field, and Claude Haiku 5.5
spent 15,999 of 16,000 output tokens on hidden reasoning (empty answer). Since R1 the app sends
its own value per route (``routing.reasoning_for``); ``BENCH_REASONING=null`` keeps it.
A JSON value (e.g. ``{"effort": "low"}``) overrides it for every OpenRouter request.
"""

import json
import os
import runpy
import sys
from pathlib import Path

from media_house.modules.content_intelligence.infrastructure import loopback_llm

_original = loopback_llm._build_payload
_reasoning = json.loads(os.environ.get("BENCH_REASONING", "null"))


def _with_reasoning(*args: object, **kwargs: object) -> bytes:
    payload = json.loads(_original(*args, **kwargs))  # type: ignore[arg-type]
    settings = args[2] if len(args) > 2 else kwargs.get("settings")
    if _reasoning is not None and "openrouter.ai" in str(getattr(settings, "endpoint", "")):
        payload["reasoning"] = _reasoning
    return json.dumps(payload).encode("utf-8")


loopback_llm._build_payload = _with_reasoning  # type: ignore[assignment]
sys.argv = ["generate_script_with_model.py", *sys.argv[1:]]
runpy.run_path(str(Path(__file__).resolve().parents[2] / "scripts/generate_script_with_model.py"), run_name="__main__")
