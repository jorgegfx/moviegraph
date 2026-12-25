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
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

_SKIPPED = object()  # sequential run hit the deadline before this row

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
        workers: int = 1,
        progress: Callable[[dict[str, float]], None] | None = None,
    ) -> dict[str, float]:
        """Process pending rows, most popular first, until none are left or `hours` run out.

        With workers > 1 the handler runs in a thread pool (match OLLAMA_NUM_PARALLEL); results are written
        from this thread. The deadline is checked between batches, so a session can overrun by one batch.
        """
        deadline = time.monotonic() + hours * 3600
        done = failed = 0
        start = time.monotonic()
        pool = ThreadPoolExecutor(max_workers=workers) if workers > 1 else None
        try:
            while time.monotonic() < deadline:
                rows = self.db.execute(
                    "SELECT item_id, inputs, attempts FROM jobs WHERE job=? AND fingerprint=? AND status='pending' "
                    "ORDER BY priority DESC LIMIT ?",
                    (job, fingerprint, batch),
                ).fetchall()
                if not rows:
                    break
                for (item_id, _, attempts), (out, exc) in zip(rows, self._map(handler, rows, pool, deadline)):
                    if exc is None and out is _SKIPPED:
                        continue
                    if exc is None:
                        self._set(job, item_id, fingerprint, "done", output=json.dumps(out))
                        done += 1
                    else:
                        status = "failed" if attempts + 1 >= max_attempts else "pending"
                        self._set(job, item_id, fingerprint, status, error=str(exc)[:500], bump=True)
                        failed += status == "failed"
                self.db.commit()  # checkpoint after every batch
                if progress:
                    progress(self._stats(job, fingerprint, done, failed, start))
        finally:
            if pool:
                pool.shutdown(wait=True)
        return self._stats(job, fingerprint, done, failed, start)

    @staticmethod
    def _map(handler, rows, pool, deadline):
        def call(inputs: str):
            try:
                return handler(json.loads(inputs)), None
            except Exception as exc:  # noqa: BLE001 - record and move on
                return None, exc

        if pool is None:  # sequential: stop mid-batch at the deadline
            out = []
            for _, inputs, _ in rows:
                out.append(call(inputs) if time.monotonic() < deadline else (_SKIPPED, None))
            return out
        return list(pool.map(call, [inputs for _, inputs, _ in rows]))

    def _stats(self, job, fingerprint, done, failed, start) -> dict[str, float]:
        elapsed = time.monotonic() - start
        remaining = self.pending(job, fingerprint)
        rate = done / elapsed * 3600 if elapsed else 0.0
        return {"done": done, "failed": failed, "remaining": remaining, "per_hour": rate,
                "eta_hours": remaining / rate if rate else float("inf")}

    def outputs(self, job: str, fingerprint: str) -> list[tuple[str, Any]]:
        """(item_id, output) for every done row of this job and fingerprint."""
        rows = self.db.execute(
            "SELECT item_id, output FROM jobs WHERE job=? AND fingerprint=? AND status='done' ORDER BY item_id",
            (job, fingerprint),
        ).fetchall()
        return [(item_id, json.loads(out)) for item_id, out in rows]

    def recheck(self, job: str, fingerprint: str, check: Callable[[Any, dict[str, Any]], None]) -> int:
        """Puts back as pending (attempts reset) every done row whose output fails `check(output, inputs)`, a rule
        added after the row was done. Returns how many were put back."""
        rows = self.db.execute(
            "SELECT item_id, inputs, output FROM jobs WHERE job=? AND fingerprint=? AND status='done'",
            (job, fingerprint),
        ).fetchall()
        bad = []
        for item_id, inputs, out in rows:
            try:
                check(json.loads(out), json.loads(inputs))
            except ValueError as exc:
                bad.append((f"recheck: {exc}", time.time(), job, item_id, fingerprint))
        self.db.executemany(
            "UPDATE jobs SET status='pending', attempts=0, error=?, updated_at=? WHERE job=? AND item_id=? AND fingerprint=?",
            bad,
        )
        self.db.commit()
        return len(bad)

    def counts(self, job: str, fingerprint: str) -> dict[str, int]:
        rows = self.db.execute(
            "SELECT status, COUNT(*) FROM jobs WHERE job=? AND fingerprint=? GROUP BY status", (job, fingerprint)
        ).fetchall()
        return dict(rows)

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
