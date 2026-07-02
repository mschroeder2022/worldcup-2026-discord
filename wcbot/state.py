"""SQLite-backed post state for idempotency.

Every outbound post is recorded under a (key, post_type) pair, e.g.
("daily:2026-06-12", "schedule") or ("results:2026-06-12", "results").
`claim()` is an atomic INSERT OR IGNORE so concurrent jobs can't both win;
if the Discord post then fails, the caller calls `release()` to retry.
"""

from __future__ import annotations

import sqlite3
import threading

_SCHEMA = """
CREATE TABLE IF NOT EXISTS posts (
    key TEXT NOT NULL,
    post_type TEXT NOT NULL,
    posted_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    PRIMARY KEY (key, post_type)
);
"""

# post_type values used by the app: one morning schedule, one evening results.
SCHEDULE = "schedule"
RESULTS = "results"


class StateStore:
    def __init__(self, path: str = "state.db"):
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.executescript(_SCHEMA)
        self._conn.commit()
        self._lock = threading.Lock()

    def has_posted(self, key: str, post_type: str) -> bool:
        with self._lock:
            cur = self._conn.execute(
                "SELECT 1 FROM posts WHERE key = ? AND post_type = ?", (key, post_type)
            )
            return cur.fetchone() is not None

    def claim(self, key: str, post_type: str) -> bool:
        """Atomically mark (key, post_type); True if we are the first claimant."""
        with self._lock:
            cur = self._conn.execute(
                "INSERT OR IGNORE INTO posts (key, post_type) VALUES (?, ?)",
                (key, post_type),
            )
            self._conn.commit()
            return cur.rowcount == 1

    def release(self, key: str, post_type: str) -> None:
        """Undo a claim after a failed post so it can be retried."""
        with self._lock:
            self._conn.execute(
                "DELETE FROM posts WHERE key = ? AND post_type = ?", (key, post_type)
            )
            self._conn.commit()

    def mark(self, key: str, post_type: str) -> None:
        self.claim(key, post_type)

    def close(self) -> None:
        self._conn.close()
