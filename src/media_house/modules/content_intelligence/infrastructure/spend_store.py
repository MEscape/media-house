"""SQLite persistence adapter for Content Intelligence spend tracking and prompt caching."""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from media_house.modules.content_intelligence.application.ports import CachedAiReply
from media_house.modules.content_intelligence.domain.ledger import (
    ExecutionProvenance,
    SpendRecord,
)
from media_house.modules.content_intelligence.domain.routing import RouteTier, TaskProfile


class SqliteSpendRepository:
    """Persists API spend events and deterministic non-asset AI cache entries in SQLite."""

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path
        self._initialized = False

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self._db_path, timeout=10.0)
        try:
            with conn:
                if not self._initialized:
                    conn.execute(
                        """
                        CREATE TABLE IF NOT EXISTS ai_spend_ledger (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            day_utc TEXT NOT NULL,
                            run_id TEXT NOT NULL,
                            provider TEXT NOT NULL,
                            model TEXT NOT NULL,
                            route_tier TEXT NOT NULL,
                            task_profile TEXT NOT NULL,
                            prompt_tokens INTEGER NOT NULL,
                            completion_tokens INTEGER NOT NULL,
                            cost_usd REAL NOT NULL,
                            created_at TEXT NOT NULL DEFAULT (datetime('now'))
                        )
                        """
                    )
                    conn.execute(
                        "CREATE INDEX IF NOT EXISTS idx_ai_spend_day ON ai_spend_ledger(day_utc)"
                    )
                    conn.execute(
                        """
                        CREATE TABLE IF NOT EXISTS ai_response_cache (
                            cache_key TEXT PRIMARY KEY,
                            response_text TEXT NOT NULL,
                            provenance_json TEXT NOT NULL,
                            created_at TEXT NOT NULL DEFAULT (datetime('now'))
                        )
                        """
                    )
                    self._initialized = True
                yield conn
        finally:
            conn.close()

    def load_daily_spend(self, day_utc: str) -> float:
        try:
            with self._connect() as conn:
                row = conn.execute(
                    "SELECT COALESCE(SUM(cost_usd), 0.0) FROM ai_spend_ledger WHERE day_utc = ?",
                    (day_utc,),
                ).fetchone()
            return float(row[0]) if row else 0.0
        except sqlite3.Error:
            return 0.0

    def record(self, entry: SpendRecord) -> None:
        try:
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO ai_spend_ledger (
                        day_utc, run_id, provider, model, route_tier, task_profile,
                        prompt_tokens, completion_tokens, cost_usd
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        entry.day_utc,
                        entry.run_id,
                        entry.provider,
                        entry.model,
                        entry.route_tier.value,
                        entry.task_profile,
                        entry.prompt_tokens,
                        entry.completion_tokens,
                        entry.cost_usd,
                    ),
                )
                conn.commit()
        except sqlite3.Error:
            # Spend ledger persistence failure must never crash media generation.
            return

    def get(self, cache_key: str, *, source_asset_id: str | None = None) -> CachedAiReply | None:
        del source_asset_id
        return self.get_cached(cache_key)

    def put(
        self, cache_key: str, entry: CachedAiReply, *, source_asset_id: str | None = None
    ) -> None:
        del source_asset_id
        self.put_cached(cache_key, entry)

    def get_cached(self, cache_key: str) -> CachedAiReply | None:
        try:
            with self._connect() as conn:
                row = conn.execute(
                    "SELECT response_text, provenance_json FROM ai_response_cache "
                    "WHERE cache_key = ?",
                    (cache_key,),
                ).fetchone()
            if not row:
                return None
            raw = json.loads(str(row[1]))
            provenance = ExecutionProvenance(
                provider=str(raw["provider"]),
                model=str(raw["model"]),
                route_tier=RouteTier(str(raw["route_tier"])),
                task_profile=TaskProfile(str(raw["task_profile"])),
                device=str(raw["device"]),
                prompt_tokens=int(raw.get("prompt_tokens", 0)),
                completion_tokens=int(raw.get("completion_tokens", 0)),
                cost_usd=0.0,
                cache_hit=True,
                attempts=int(raw.get("attempts", 1)),
                downgraded_due_to_budget=bool(raw.get("downgraded_due_to_budget", False)),
                cost_source=str(raw.get("cost_source", "estimate")),
                served_model=_opt_str(raw.get("served_model")),
                served_provider=_opt_str(raw.get("served_provider")),
            )
            return CachedAiReply(text=str(row[0]), provenance=provenance)
        except (sqlite3.Error, ValueError, KeyError, TypeError):
            return None

    def put_cached(self, cache_key: str, entry: CachedAiReply) -> None:
        try:
            payload = json.dumps(
                {
                    "provider": entry.provenance.provider,
                    "model": entry.provenance.model,
                    "route_tier": entry.provenance.route_tier.value,
                    "task_profile": entry.provenance.task_profile.value,
                    "device": entry.provenance.device,
                    "prompt_tokens": entry.provenance.prompt_tokens,
                    "completion_tokens": entry.provenance.completion_tokens,
                    "cost_usd": entry.provenance.cost_usd,
                    "attempts": entry.provenance.attempts,
                    "downgraded_due_to_budget": entry.provenance.downgraded_due_to_budget,
                    "cost_source": entry.provenance.cost_source,
                    "served_model": entry.provenance.served_model,
                    "served_provider": entry.provenance.served_provider,
                }
            )
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO ai_response_cache (
                        cache_key, response_text, provenance_json
                    ) VALUES (?, ?, ?)
                    """,
                    (cache_key, entry.text, payload),
                )
                conn.commit()
        except sqlite3.Error:
            return


def _opt_str(value: object) -> str | None:
    return value if isinstance(value, str) and value else None
