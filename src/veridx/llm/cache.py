"""SQLite response cache so re-runs cost nothing and results are reproducible."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from pathlib import Path


def cache_key(provider: str, model: str, messages: list[dict], temperature: float,
              max_tokens: int, sample_tag: str) -> str:
    payload = json.dumps([provider, model, messages, round(temperature, 3), max_tokens, sample_tag],
                         sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class ResponseCache:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        # several runner processes may share the cache (experiments/run_parallel.sh):
        # wait for a writer instead of failing, and use WAL so readers never block
        self._conn = sqlite3.connect(str(path), check_same_thread=False, timeout=60)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS responses (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
        )
        self._conn.commit()

    def get(self, key: str) -> dict | None:
        with self._lock:
            row = self._conn.execute("SELECT value FROM responses WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, key: str, value: dict) -> None:
        with self._lock:
            self._conn.execute("INSERT OR REPLACE INTO responses VALUES (?, ?)",
                               (key, json.dumps(value, ensure_ascii=False)))
            self._conn.commit()
