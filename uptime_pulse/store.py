"""SQLite history for check results."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from .checker import CheckResult

SCHEMA = """
CREATE TABLE IF NOT EXISTS checks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    url         TEXT NOT NULL,
    ok          INTEGER NOT NULL,
    status_code INTEGER,
    latency_ms  REAL,
    error       TEXT,
    checked_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_checks_url_time ON checks (url, checked_at);
"""


class Store:
    def __init__(self, path: str | Path = "uptime.db"):
        self.path = str(path)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> "Store":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def record(self, result: CheckResult) -> None:
        self.conn.execute(
            "INSERT INTO checks (name, url, ok, status_code, latency_ms, error, checked_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                result.name,
                result.url,
                int(result.ok),
                result.status_code,
                result.latency_ms,
                result.error,
                result.checked_at,
            ),
        )
        self.conn.commit()

    def last_ok(self, url: str) -> bool | None:
        """Previous UP/DOWN for *url*, or None if never checked."""
        row = self.conn.execute(
            "SELECT ok FROM checks WHERE url = ? ORDER BY id DESC LIMIT 1", (url,)
        ).fetchone()
        return None if row is None else bool(row["ok"])

    def history(self, limit: int = 20) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM checks ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()

    def summary(self) -> list[dict]:
        """One row per target: last state, uptime %, average latency."""
        rows = self.conn.execute(
            """
            SELECT name, url,
                   COUNT(*)                                   AS total,
                   SUM(ok)                                    AS up_count,
                   AVG(latency_ms)                            AS avg_latency_ms,
                   MAX(checked_at)                            AS last_checked_at
            FROM checks GROUP BY name, url ORDER BY name
            """
        ).fetchall()
        out = []
        for row in rows:
            last = self.conn.execute(
                "SELECT ok, status_code, error FROM checks WHERE url = ?"
                " ORDER BY id DESC LIMIT 1",
                (row["url"],),
            ).fetchone()
            out.append(
                {
                    "name": row["name"],
                    "url": row["url"],
                    "total": row["total"],
                    "uptime_pct": round(100.0 * row["up_count"] / row["total"], 2),
                    "avg_latency_ms": (
                        round(row["avg_latency_ms"], 1)
                        if row["avg_latency_ms"] is not None
                        else None
                    ),
                    "last_checked_at": row["last_checked_at"],
                    "last_ok": bool(last["ok"]),
                    "last_status": last["status_code"],
                    "last_error": last["error"],
                }
            )
        return out
