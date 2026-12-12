"""Response caching service with in-memory LRU + SQLite persistence."""

import hashlib
from collections import OrderedDict
from datetime import datetime
from pathlib import Path
from typing import Any

from database.database import db_session, init_db


class ResponseCache:
    """Two-tier response cache (in-memory LRU + SQLite response_cache table)."""

    def __init__(self, max_memory_entries: int = 128, db_path: Path | str | None = None):
        self.max_memory_entries = max_memory_entries
        self.db_path = db_path
        self._memory: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self.hits = 0
        self.misses = 0

    @staticmethod
    def make_key(normalized_query: str, mode_scope: str = "general") -> str:
        raw = f"{mode_scope}::{normalized_query.strip().lower()}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def get(self, normalized_query: str, mode_scope: str = "general") -> dict[str, Any] | None:
        key = self.make_key(normalized_query, mode_scope)
        if key in self._memory:
            self._memory.move_to_end(key)
            self.hits += 1
            return self._memory[key]

        try:
            init_db(self.db_path)
            with db_session(self.db_path) as conn:
                row = conn.execute(
                    "SELECT response_text, mode, intent, created_at FROM response_cache WHERE cache_key = ?",
                    (key,),
                ).fetchone()
                if row:
                    entry = {
                        "response": row["response_text"],
                        "mode": row["mode"],
                        "intent": row["intent"],
                        "created_at": row["created_at"],
                    }
                    self._put_memory(key, entry)
                    self.hits += 1
                    return entry
        except Exception:
            pass

        self.misses += 1
        return None

    def set(
        self,
        normalized_query: str,
        response_text: str,
        mode: str,
        intent: str | None = None,
        mode_scope: str = "general",
    ) -> None:
        key = self.make_key(normalized_query, mode_scope)
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        entry = {
            "response": response_text,
            "mode": mode,
            "intent": intent,
            "created_at": now_str,
        }
        self._put_memory(key, entry)

        try:
            init_db(self.db_path)
            with db_session(self.db_path) as conn:
                conn.execute(
                    """
                    INSERT INTO response_cache (cache_key, query_normalized, response_text, mode, intent, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(cache_key) DO UPDATE SET
                        response_text = excluded.response_text,
                        mode = excluded.mode,
                        intent = excluded.intent,
                        created_at = excluded.created_at
                    """,
                    (key, normalized_query, response_text, mode, intent, now_str),
                )
        except Exception:
            pass

    def _put_memory(self, key: str, entry: dict[str, Any]) -> None:
        self._memory[key] = entry
        self._memory.move_to_end(key)
        while len(self._memory) > self.max_memory_entries:
            self._memory.popitem(last=False)

    def clear(self) -> None:
        self._memory.clear()
        self.hits = 0
        self.misses = 0
        try:
            init_db(self.db_path)
            with db_session(self.db_path) as conn:
                conn.execute("DELETE FROM response_cache")
        except Exception:
            pass

    def stats(self) -> dict[str, int]:
        return {"hits": self.hits, "misses": self.misses, "memory_entries": len(self._memory)}


default_cache = ResponseCache()
