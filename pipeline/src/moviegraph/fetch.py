"""Polite HTTP client for Wikimedia APIs with a persistent SQLite response cache.

Every successful response is stored under data/cache/http.db, keyed by method, URL and body,
so an interrupted ingest resumes where it stopped and reruns cost no requests.
Requests are paced to ``max_rps`` across all threads. 429, 5xx and MediaWiki ``maxlag`` errors are
retried with backoff, honouring Retry-After; every retry is logged.
"""

from __future__ import annotations

import hashlib
import json
import logging
import sqlite3
import threading
import time
import zlib
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import httpx

log = logging.getLogger("moviegraph.fetch")

RETRY_STATUS = {429, 500, 502, 503, 504}


class CachedClient:
    def __init__(self, user_agent: str, cache_path: Path, refresh: bool = False, timeout: float = 90.0,
                 max_retries: int = 6, max_rps: float = 0.0):
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(cache_path, check_same_thread=False)
        self._db.execute("CREATE TABLE IF NOT EXISTS http (key TEXT PRIMARY KEY, status INTEGER, body BLOB, fetched REAL)")
        self._db.commit()
        self._lock = threading.Lock()
        self._pace_lock = threading.Lock()
        self._next_slot = 0.0
        self._interval = 1.0 / max_rps if max_rps > 0 else 0.0
        self._http = httpx.Client(headers={"User-Agent": user_agent, "Accept-Encoding": "gzip"},
                                  timeout=timeout, follow_redirects=True)
        self.refresh = refresh
        self.max_retries = max_retries
        self.requests = 0  # network requests made (cache hits excluded)
        self.retries = 0

    def get_json(self, url: str, params: dict[str, Any] | None = None, ok_status: Iterable[int] = (200,)) -> tuple[int, Any]:
        return self._request("GET", url, params=params, data=None, ok_status=set(ok_status))

    def post_json(self, url: str, data: dict[str, Any], ok_status: Iterable[int] = (200,)) -> tuple[int, Any]:
        return self._request("POST", url, params=None, data=data, ok_status=set(ok_status))

    def _pace(self) -> None:
        if not self._interval:
            return
        with self._pace_lock:
            now = time.monotonic()
            wait = self._next_slot - now
            self._next_slot = max(now, self._next_slot) + self._interval
        if wait > 0:
            time.sleep(wait)

    def _retry(self, what: str, attempt: int, wait: float) -> None:
        self.retries += 1
        log.warning("%s -> retry %d/%d in %.0fs", what, attempt + 1, self.max_retries, wait)
        time.sleep(wait)

    def _request(self, method, url, params, data, ok_status) -> tuple[int, Any]:
        key = hashlib.sha256(json.dumps([method, url, params, data], sort_keys=True).encode()).hexdigest()
        if not self.refresh:
            with self._lock:
                row = self._db.execute("SELECT status, body FROM http WHERE key=?", (key,)).fetchone()
            if row:
                return row[0], json.loads(zlib.decompress(row[1]))
        short = url.split("?")[0][-80:]
        delay = 2.0
        for attempt in range(self.max_retries + 1):
            self._pace()
            try:
                resp = self._http.request(method, url, params=params, data=data)
            except httpx.TransportError as exc:
                if attempt == self.max_retries:
                    raise
                self._retry(f"{method} {short}: {type(exc).__name__}", attempt, delay)
                delay *= 2
                continue
            self.requests += 1
            retry_after = resp.headers.get("Retry-After")
            if resp.status_code in RETRY_STATUS and attempt < self.max_retries:
                wait = min(float(retry_after) if retry_after and retry_after.isdigit() else delay, 120)
                self._retry(f"{method} {short}: HTTP {resp.status_code} (Retry-After: {retry_after})", attempt, wait)
                delay *= 2
                continue
            if resp.status_code not in ok_status:
                log.error("%s %s: HTTP %s %s", method, short, resp.status_code, resp.text[:200])
                resp.raise_for_status()
                raise httpx.HTTPStatusError(f"unexpected status {resp.status_code}", request=resp.request, response=resp)
            try:
                body = resp.json() if resp.content else None
            except json.JSONDecodeError as exc:
                # A 200 cut off mid-stream (the query service appends its timeout error to the partial JSON).
                if attempt == self.max_retries:
                    raise RuntimeError(f"{method} {short}: invalid JSON after {attempt + 1} tries "
                                       f"({len(resp.content):,} bytes): {exc}") from exc
                self._retry(f"{method} {short}: invalid JSON ({len(resp.content):,} bytes)", attempt, delay)
                delay *= 2
                continue
            if isinstance(body, dict) and body.get("error", {}).get("code") == "maxlag":
                if attempt == self.max_retries:
                    return resp.status_code, body  # not cached, so a rerun tries again
                server_wait = float(retry_after) if retry_after and retry_after.isdigit() else 5
                wait = min(max(server_wait, delay), 120)
                self._retry(f"{method} {short}: maxlag", attempt, wait)
                delay *= 2
                continue
            with self._lock:
                self._db.execute("INSERT OR REPLACE INTO http VALUES (?,?,?,?)",
                                 (key, resp.status_code, zlib.compress(json.dumps(body).encode()), time.time()))
                self._db.commit()
            return resp.status_code, body
        raise RuntimeError("unreachable")


def parallel_map[T, R](fn: Callable[[T], R], items: list[T], workers: int, label: str, every: int = 500) -> list[R]:
    """Run fn over items with a small thread pool, keeping order and logging progress."""
    out: list[R] = []
    start = time.monotonic()
    log.info("%s: %d items, %d workers", label, len(items), workers)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for i, result in enumerate(pool.map(fn, items), 1):
            out.append(result)
            if i % every == 0 or i == len(items):
                elapsed = time.monotonic() - start
                eta = elapsed / i * (len(items) - i)
                log.info("  %s: %d/%d (%.0fs elapsed, ~%.0f min left)", label, i, len(items), elapsed, eta / 60)
    return out
