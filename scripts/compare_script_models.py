"""Run ONE saved script prompt on several hosted models and score each answer.

Example (keys as ``MEDIA_HOUSE_SECRET_<PROVIDER>_API_KEY`` in the environment):
    uv run --no-sync python scripts/compare_script_models.py \
        --prompt scratch/aldi-gemini-r2/call-02-prompt.txt --output scratch/model-bench \
        groq:openai/gpt-oss-120b gemini:gemini-3.8-flash openrouter:google/gemma-4-31b-it:free

The prompt file is a ``call-NN-prompt.txt`` written by ``generate_script_with_model.py`` (system,
a ``=====`` line, user). The prompt text IS SENT to every listed provider. Each answer is read the
way the pipeline reads it (strict JSON), checked for unknown fact keys and missing product names,
and scored with ``domain/craft.py``. One request per model: free tiers allow few per day.
"""

import argparse
import io
import json
import os
import re
import sys
import time
from pathlib import Path

from media_house.core.domain import json_codec
from media_house.modules.content_intelligence.application.generation import ConfiguredTextGenerator
from media_house.modules.content_intelligence.domain.config import provider_llm_settings
from media_house.modules.content_intelligence.infrastructure.loopback_llm import LoopbackChatModel
from media_house.modules.production_project.domain.craft import evaluate_script, feedback_for_model
from media_house.modules.production_project.domain.facts import referenced_keys
from media_house.modules.production_project.domain.prompts import LlmScript, extract_json, specs_of
from media_house.modules.production_project.domain.scaffold import script_from_specs
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import ExternalSystemError


def main() -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prompt", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--target", nargs=2, type=float, default=(12.0, 20.0))
    parser.add_argument("models", nargs="+", help="provider:model-id")
    args = parser.parse_args()
    out: Path = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    system, _, user = args.prompt.read_text(encoding="utf-8").partition("\n\n=====\n\n")
    allowed_keys = set(re.findall(r"^- ([\w\-]+): ", user, re.MULTILINE))
    names = re.findall(r"Produkte: (.*)", user)
    products = [n.strip() for n in names[0].split(",")] if names else []
    model = LoopbackChatModel(
        secret=lambda name: os.environ.get(f"MEDIA_HOUSE_SECRET_{name.upper()}")
    )
    print(
        f"prompt: {len(system) + len(user)} chars; {len(allowed_keys)} fact keys; "
        f"{len(products)} products"
    )
    for spec in args.models:
        provider, _, model_id = spec.partition(":")
        gen = ConfiguredTextGenerator(
            model, provider_llm_settings(provider, model_id, max_attempts=2)
        )
        tag = re.sub(r"[^\w.-]+", "_", spec)
        started = time.monotonic()
        try:
            answer = gen.generate(system, user, CancellationToken())
        except ExternalSystemError as exc:
            print(f"{spec}: REFUSED ({exc.user_message[:110]})")
            continue
        seconds = time.monotonic() - started
        (out / f"{tag}.txt").write_text(answer, encoding="utf-8")
        try:
            raw = json_codec.decode(LlmScript, json.loads(extract_json(answer)))
        except (ValueError, TypeError) as exc:
            print(f"{spec}: {seconds:.0f}s, {len(answer)} chars, INVALID JSON ({str(exc)[:90]})")
            continue
        script = script_from_specs(specs_of(raw))
        unknown = sorted(
            {k for sc in script.scenes for s in sc.sentences for k in referenced_keys(s.text)}
            - allowed_keys
        )
        spoken = " ".join(s.text for sc in script.scenes for s in sc.sentences).casefold()
        missing = [p for p in products if p.casefold() not in spoken]
        report = evaluate_script(script, target_minutes=(args.target[0], args.target[1]))
        weak = ", ".join(f"{c.key} {c.score}" for c in report.weakest(60))
        print(
            f"{spec}: {seconds:.0f}s, {len(raw.scenes)} scenes, {report.measures.words} words "
            f"(~{report.measures.minutes} min), craft {report.score}/{report.verdict}; "
            f"unknown fact keys {len(unknown)} {unknown[:3]}; "
            f"products not named {len(missing)}; weak: {weak}"
        )
        (out / f"{tag}.feedback.txt").write_text(feedback_for_model(report), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
