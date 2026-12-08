from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path


class Cache:
    """Простой JSON-кэш на SQLite (потокобезопасный)."""

    def __init__(self, path: Path):
        self._lock = threading.Lock()
        self._closed = False
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        with self._lock:
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS cache ("
                " key TEXT PRIMARY KEY, value TEXT NOT NULL, fetched_at REAL NOT NULL)"
            )
            self._db.commit()

    def get(self, key: str, ttl: float) -> object | None:
        with self._lock:
            if self._closed:
                return None
            row = self._db.execute(
                "SELECT value, fetched_at FROM cache WHERE key = ?", (key,)
            ).fetchone()
        if not row:
            return None
        value, fetched_at = row
        if ttl >= 0 and time.time() - fetched_at > ttl:
            return None
        try:
            return json.loads(value)
        except ValueError:
            return None

    def set(self, key: str, value: object) -> None:
        payload = json.dumps(value, ensure_ascii=False)
        with self._lock:
            if self._closed:
                return
            self._db.execute(
                "INSERT INTO cache (key, value, fetched_at) VALUES (?, ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value, "
                "fetched_at = excluded.fetched_at",
                (key, payload, time.time()),
            )
            self._db.commit()

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
            self._db.close()
