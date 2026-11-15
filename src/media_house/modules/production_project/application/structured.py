"""Model output, validated: JSON read strictly into a schema, repaired by asking again.

A model never decides anything free-form: its answer must parse into the typed schema, or it is
asked again with the exact error, up to ``attempts`` times; then the caller falls back to the
deterministic path. A confidential project never sends text to a remote model without consent.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass

from media_house.core.domain import json_codec
from media_house.modules.content_intelligence.application.contracts import (
    TaskProfile,
    TaskTextGenerator,
    TextGenerator,
)
from media_house.modules.production_project.domain.project import ProjectSettings
from media_house.modules.production_project.domain.prompts import extract_json, schema_hint
from media_house.shared.concurrency import CancellationToken
from media_house.shared.errors import ConflictError, Err, ExternalSystemError, Ok, Result
from media_house.shared.logging import get_logger

log = get_logger(__name__)
_LOOPBACK = ("127.0.0.1", "localhost", "::1")


@dataclass(frozen=True, slots=True)
class ModelUnusable:
    """The model could not be used or answered nothing valid (the caller falls back)."""

    reason: str


def is_remote(identity: str) -> bool:
    """A hosted model carries its host in its identity (``...@api.example.test``)."""
    host = identity.rpartition("@")[2] if "@" in identity else ""
    return bool(host) and host not in _LOOPBACK


def check_allowed(
    settings: ProjectSettings, generator: TextGenerator
) -> Result[None, ConflictError | ModelUnusable]:
    """Why this generator may not be used for this project, or ``Ok``. Local models are always
    fine; a remote one needs the consent a confidential project does not give by default."""
    why = generator.unavailable()
    if why:
        return Err(ModelUnusable(why))
    if settings.confidential and is_remote(generator.identity()) and not settings.remote_ai_allowed:
        return Err(
            ConflictError(
                "remote model refused for a confidential project",
                user_message=(
                    "Dieses Projekt ist vertraulich: Texte gehen nur an ein lokales Modell, "
                    "solange du ein externes nicht ausdrücklich erlaubst."
                ),
            )
        )
    return Ok(None)


def should_use_model(use_model: bool | None, generator: TextGenerator | None) -> bool:
    """Resolve explicit boolean or policy-driven ``None`` (``auto``) model activation."""
    if use_model is not None:
        return use_model
    if generator is None:
        return False
    return generator.unavailable() is None


def generate_structured[T](
    generator: TextGenerator,
    system: str,
    user: str,
    schema: type[T],
    cancellation: CancellationToken,
    *,
    attempts: int = 3,
    validate: Callable[[T], str] | None = None,
    profile: TaskProfile = TaskProfile.REASONING_EDITORIAL,
    used: list[str] | None = None,
) -> Result[T, ModelUnusable]:
    """Ask, parse strictly, and validate inside cross-provider failover + repair retries."""

    #: The newest reason a route's answer was refused: the next attempt tells the model.
    refused: list[str] = []

    def _validate_text(raw_text: str) -> str | None:
        try:
            decoded = json_codec.decode(schema, json.loads(extract_json(raw_text)))
            if validate is not None and (problem := validate(decoded)):
                refused.append(problem)
                return problem
            return None
        except (ValueError, TypeError) as exc:
            refused.append(str(exc))
            return str(exc)

    task_gen: TaskTextGenerator | None = (
        generator  # type: ignore[assignment]
        if callable(getattr(generator, "generate_for_task", None))
        else None
    )

    prompt = user
    last = "keine Antwort"
    for attempt in range(1, attempts + 1):
        cancellation.raise_if_cancelled()
        try:
            if task_gen is not None:
                outcome = task_gen.generate_for_task(
                    profile,
                    system,
                    prompt,
                    cancellation,
                    validator=_validate_text,
                )
                answer = outcome.text
                if used is not None:
                    used.append(f"{outcome.provenance.provider}:{outcome.provenance.model}")
            else:
                answer = generator.generate(system, prompt, cancellation)
        except ExternalSystemError as exc:
            if refused and attempt < attempts:
                # Every route answered but none passed: ask again with the exact problem, as
                # the plain path does (a different model alone does not fix a wrong key).
                last = refused[-1]
                refused.clear()
                prompt = (
                    f"{user}\n\nDeine letzte Antwort war ungültig ({last}). Antworte erneut NUR "
                    f"mit gültigem JSON in genau dieser Form:\n{schema_hint(schema)}"
                )
                continue
            return Err(
                ModelUnusable(f"{exc.user_message} {refused[-1] if refused else ''}".strip())
            )
        try:
            decoded = json_codec.decode(schema, json.loads(extract_json(answer)))
            if validate is not None and (problem := validate(decoded)):
                raise ValueError(problem)
            return Ok(decoded)
        except (ValueError, TypeError) as exc:
            last = str(exc)
            log.info("Model answer rejected", attempt=attempt, reason=last[:200])
            prompt = (
                f"{user}\n\nDeine letzte Antwort war ungültig ({last}). Antworte erneut NUR mit "
                f"gültigem JSON in genau dieser Form:\n{schema_hint(schema)}"
            )
    return Err(
        ModelUnusable(f"Die Antwort des Modells war nach {attempts} Versuchen ungültig: {last}")
    )
