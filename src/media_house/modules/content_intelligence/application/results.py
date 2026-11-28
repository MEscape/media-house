"""Retrieve stored analyses without running anything."""

import json

from media_house.modules.content_intelligence.application.ports import (
    AiResponseCache,
    CachedAiReply,
)
from media_house.modules.content_intelligence.domain.errors import InvalidAnalysisDocument
from media_house.modules.content_intelligence.domain.ledger import ExecutionProvenance
from media_house.modules.content_intelligence.domain.model import ContentAnalysis
from media_house.modules.content_intelligence.domain.routing import RouteTier, TaskProfile
from media_house.modules.content_intelligence.domain.serialization import analysis_from_json
from media_house.modules.content_intelligence.domain.values import RESULT_OPERATION
from media_house.modules.media_library.application.contracts import (
    DerivedDocuments,
    DocumentSpec,
    MediaAssetDto,
    MediaError,
    MediaLibrary,
)
from media_house.shared.errors import Err, MediaHouseError, Ok, Result
from media_house.shared.filesystem import AppPaths
from media_house.shared.logging import get_logger

_log = get_logger(__name__)


class ContentResults:
    """Reads the content analyses the Media Library holds for an asset."""

    def __init__(self, library: MediaLibrary) -> None:
        self._library = library

    def latest(
        self, asset_id: str
    ) -> Result[tuple[ContentAnalysis, MediaAssetDto] | None, MediaError | InvalidAnalysisDocument]:
        """The most recently stored analysis of ``asset_id``, or ``Ok(None)`` if there is none."""
        stored = [
            a
            for a in self._library.list_derived(asset_id)
            if a.metadata.get("processing_type") == RESULT_OPERATION
        ]
        for asset in sorted(stored, key=lambda a: (a.created_at, a.id), reverse=True):
            loaded = self.load(asset.id)
            if isinstance(loaded, Ok):
                return Ok((loaded.value, asset))
            _log.warning("Stored content analysis unusable, trying an older one", asset_id=asset.id)
        return Ok(None)

    def load(
        self, analysis_asset_id: str
    ) -> Result[ContentAnalysis, MediaError | InvalidAnalysisDocument]:
        path = self._library.local_path(analysis_asset_id)
        if isinstance(path, Err):
            return path
        try:
            return Ok(analysis_from_json(path.value.read_text(encoding="utf-8")))
        except InvalidAnalysisDocument as exc:
            return Err(exc)
        except (OSError, UnicodeDecodeError, MediaHouseError) as exc:
            return Err(InvalidAnalysisDocument(f"unreadable: {exc}"))


class MediaLibraryAiCache:
    """Stores asset-bound AI replies in MediaLibrary and prompt-only hits in secondary cache."""

    def __init__(
        self,
        library: MediaLibrary,
        paths: AppPaths,
        secondary: AiResponseCache | None = None,
    ) -> None:
        self._library = library
        self._docs = DerivedDocuments(library, paths)
        self._secondary = secondary

    def get(self, cache_key: str, *, source_asset_id: str | None = None) -> CachedAiReply | None:
        if source_asset_id is not None:
            spec = DocumentSpec("ai_reply", 1, {"cache_key": cache_key})
            fp = self._docs.fingerprint(source_asset_id, spec)
            if isinstance(fp, Ok):
                loaded = self._docs.load(source_asset_id, fp.value, _parse_cached_reply)
                if loaded is not None:
                    return loaded[0]
        if self._secondary is not None:
            return self._secondary.get(cache_key, source_asset_id=None)
        return None

    def put(
        self, cache_key: str, entry: CachedAiReply, *, source_asset_id: str | None = None
    ) -> None:
        if source_asset_id is not None:
            source = self._library.get(source_asset_id)
            if isinstance(source, Ok):
                spec = DocumentSpec("ai_reply", 1, {"cache_key": cache_key})
                payload = _dump_cached_reply(entry)
                prov = entry.provenance
                self._docs.store(
                    source.value,
                    payload,
                    filename=f"ai-{cache_key[:12]}.json",
                    spec=spec,
                    display_name=f"ai-{prov.task_profile.value}-{cache_key[:8]}.json",
                    metadata={
                        "provider": prov.provider,
                        "model": prov.model,
                        "route_tier": prov.route_tier.value,
                        "task_profile": prov.task_profile.value,
                        "device": prov.device,
                        "cost_usd": prov.cost_usd,
                    },
                )
                return
        if self._secondary is not None:
            self._secondary.put(cache_key, entry, source_asset_id=None)


def _dump_cached_reply(entry: CachedAiReply) -> str:
    p = entry.provenance
    return json.dumps(
        {
            "text": entry.text,
            "provenance": {
                "provider": p.provider,
                "model": p.model,
                "route_tier": p.route_tier.value,
                "task_profile": p.task_profile.value,
                "device": p.device,
                "prompt_tokens": p.prompt_tokens,
                "completion_tokens": p.completion_tokens,
                "cost_usd": p.cost_usd,
                "attempts": p.attempts,
                "downgraded_due_to_budget": p.downgraded_due_to_budget,
                "cost_source": p.cost_source,
                "served_model": p.served_model,
                "served_provider": p.served_provider,
            },
        },
        ensure_ascii=False,
    )


def _parse_cached_reply(raw: str) -> CachedAiReply:
    data = json.loads(raw)
    if not isinstance(data, dict) or not isinstance(data.get("text"), str):
        raise ValueError("invalid cached AI reply envelope")
    prov = data.get("provenance")
    if not isinstance(prov, dict):
        raise ValueError("missing provenance")
    return CachedAiReply(
        text=data["text"],
        provenance=ExecutionProvenance(
            provider=str(prov["provider"]),
            model=str(prov["model"]),
            route_tier=RouteTier(str(prov["route_tier"])),
            task_profile=TaskProfile(str(prov["task_profile"])),
            device=str(prov["device"]),
            prompt_tokens=int(prov.get("prompt_tokens", 0)),
            completion_tokens=int(prov.get("completion_tokens", 0)),
            cost_usd=0.0,
            cache_hit=True,
            attempts=int(prov.get("attempts", 1)),
            downgraded_due_to_budget=bool(prov.get("downgraded_due_to_budget", False)),
            cost_source=str(prov.get("cost_source", "estimate")),
            served_model=_opt_str(prov.get("served_model")),
            served_provider=_opt_str(prov.get("served_provider")),
        ),
    )


def _opt_str(value: object) -> str | None:
    return value if isinstance(value, str) and value else None
