"""Resumable work queue for LLM jobs, stored in SQLite under data/.

One row per (job, item, prompt fingerprint). A session processes pending rows,
most popular first, until its time budget runs out. Bumping a prompt's version
changes its fingerprint, so only that job's rows are queued again.
"""

from __future__ import annotations

import json
import sqlite3
import time
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
  job          TEXT NOT NULL,
  item_id      TEXT NOT NULL,
  fingerprint  TEXT NOT NULL,
  priority     REAL NOT NULL DEFAULT 0,     -- higher first (e.g. pageviews)
  inputs       TEXT NOT NULL,               -- JSON
  status       TEXT NOT NULL DEFAULT 'pending',  -- pending | done | failed
  output       TEXT,                        -- JSON-encoded result
  error        TEXT,
  attempts     INTEGER NOT NULL DEFAULT 0,
  updated_at   REAL,
  PRIMARY KEY (job, item_id, fingerprint)
);
CREATE INDEX IF NOT EXISTS jobs_pending ON jobs (job, status, priority DESC);
"""


class WorkQueue:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.executescript(SCHEMA)

    def enqueue(self, job: str, fingerprint: str, items: Iterable[tuple[str, float, dict[str, Any]]]) -> int:
        rows = [(job, item_id, fingerprint, prio, json.dumps(inputs)) for item_id, prio, inputs in items]
        cur = self.db.executemany(
            "INSERT OR IGNORE INTO jobs (job, item_id, fingerprint, priority, inputs) VALUES (?,?,?,?,?)", rows
        )
        self.db.commit()
        return cur.rowcount

    def run(
        self,
        job: str,
        fingerprint: str,
        handler: Callable[[dict[str, Any]], Any],
        hours: float,
        batch: int = 200,
        max_attempts: int = 2,
    ) -> dict[str, float]:
        deadline = time.monotonic() + hours * 3600
        done = failed = 0
        start = time.monotonic()
        while time.monotonic() < deadline:
            rows = self.db.execute(
                "SELECT item_id, inputs, attempts FROM jobs WHERE job=? AND fingerprint=? AND status='pending' "
                "ORDER BY priority DESC LIMIT ?",
                (job, fingerprint, batch),
            ).fetchall()
            if not rows:
                break
            for item_id, inputs, attempts in rows:
                if time.monotonic() >= deadline:
                    break
                try:
                    out = handler(json.loads(inputs))
                    self._set(job, item_id, fingerprint, "done", output=json.dumps(out))
                    done += 1
                except Exception as exc:  # noqa: BLE001 - record and move on
                    status = "failed" if attempts + 1 >= max_attempts else "pending"
                    self._set(job, item_id, fingerprint, status, error=str(exc)[:500], bump=True)
                    failed += status == "failed"
            self.db.commit()  # checkpoint after every batch
        elapsed = time.monotonic() - start
        remaining = self.pending(job, fingerprint)
        rate = done / elapsed * 3600 if elapsed else 0.0
        return {"done": done, "failed": failed, "remaining": remaining, "per_hour": rate,
                "eta_hours": remaining / rate if rate else float("inf")}

    def pending(self, job: str, fingerprint: str) -> int:
        return self.db.execute(
            "SELECT COUNT(*) FROM jobs WHERE job=? AND fingerprint=? AND status='pending'", (job, fingerprint)
        ).fetchone()[0]

    def _set(self, job, item_id, fp, status, output=None, error=None, bump=False):
        self.db.execute(
            "UPDATE jobs SET status=?, output=COALESCE(?, output), error=?, attempts=attempts+?, updated_at=? "
            "WHERE job=? AND item_id=? AND fingerprint=?",
            (status, output, error, 1 if bump else 0, time.time(), job, item_id, fp),
        )
