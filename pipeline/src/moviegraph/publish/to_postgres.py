"""COPY the published tables into Neon (Postgres + pgvector), tagged with run_id, in one transaction.

The four data tables (movies, clusters, movie_docs, similar_movies) are dropped, recreated from
contracts/schema.sql and loaded with COPY inside a single transaction, and the run's pipeline_runs row is written
there too, marked published (every other row unmarked). Postgres DDL is transactional, so the search route keeps
reading the previous run until the commit and then sees the new one whole; a failure part-way rolls everything back.
pipeline_runs itself is never dropped: it keeps the history of published runs.

Storage: when a run is already published, the old and new tables both exist until the commit, so the database
briefly holds two copies (one copy of B9 is 198 MB, which Neon reports as 0.23 GB; the free tier allows 0.5 GB). When
no run is published yet (only dev tables, or none), nothing is being read, so the old tables are dropped and
committed first and the peak stays at one copy. The sizes before, at the peak and after are reported.

Rows are the same as the development load's (publish/dev_db.py `rows`), with the real run_id. reason_evidence is left
empty, as there: the site never reads it, and the JSON for 500,000 rows would roughly double the database.
"""
from __future__ import annotations

import os
from typing import Any

from ..settings import REPO, load_env
from .dev_db import COLUMNS, rows

DATA_TABLES = ["movie_docs", "similar_movies", "movies", "clusters"]  # drop order (foreign keys)


def schema_sql() -> str:
    """contracts/schema.sql with pipeline_runs created only if missing, so its history survives a publish."""
    sql = (REPO / "contracts" / "schema.sql").read_text(encoding="utf-8")
    a = "CREATE TABLE pipeline_runs ("
    if sql.count(a) != 1:
        raise RuntimeError("contracts/schema.sql: expected one `CREATE TABLE pipeline_runs (`")
    return sql.replace(a, "CREATE TABLE IF NOT EXISTS pipeline_runs (")


def run_row(record: dict[str, Any]) -> tuple[Any, ...]:
    """The pipeline_runs row for a local run record (data/runs/<run_id>/run.json)."""
    from psycopg.types.json import Jsonb

    return (record["run_id"], record["started_at"], record.get("weights_version"),
            Jsonb(record.get("model_versions") or {}), Jsonb(record.get("prompt_fingerprints") or {}),
            record.get("movie_count"), Jsonb(record.get("eval_scores") or {}))


def load(variant: str, record: dict[str, Any], url: str | None = None) -> dict[str, Any]:
    import psycopg

    load_env()
    url = url or os.environ["NEON_DATABASE_URL"]
    data = rows(variant, run_id=record["run_id"])
    with psycopg.connect(url, connect_timeout=30, autocommit=True) as c:
        before = c.execute("select pg_size_pretty(pg_database_size(current_database()))").fetchone()[0]
        replaced = None
        if c.execute("select to_regclass('public.movies')").fetchone()[0]:
            replaced = c.execute("select min(run_id) from movies").fetchone()[0]
        live = bool(c.execute("select to_regclass('public.pipeline_runs')").fetchone()[0]) and bool(
            c.execute("select count(*) from pipeline_runs where published").fetchone()[0])
        if not live:  # nothing published (e.g. only dev tables): no reader to protect, so free the space first
            for t in DATA_TABLES:
                c.execute(f"DROP TABLE IF EXISTS {t} CASCADE")
    with psycopg.connect(url, connect_timeout=30) as c:  # the with-block commits once, at its end
        for t in DATA_TABLES:
            c.execute(f"DROP TABLE IF EXISTS {t} CASCADE")
        c.execute(schema_sql())
        for table in ["movies", "clusters", "movie_docs", "similar_movies"]:
            with c.cursor().copy(f"COPY {table} ({COLUMNS[table]}) FROM STDIN") as cp:
                for row in data[table]:
                    cp.write_row(row)
        c.execute("UPDATE pipeline_runs SET published = false WHERE published")
        c.execute("INSERT INTO pipeline_runs (run_id, started_at, weights_version, model_versions, prompt_fingerprints, "
                  "movie_count, eval_scores, published) VALUES (%s, %s, %s, %s, %s, %s, %s, true) "
                  "ON CONFLICT (run_id) DO UPDATE SET published = true, eval_scores = EXCLUDED.eval_scores",
                  run_row(record))
        counts = {t: c.execute(f"select count(*) from {t}").fetchone()[0] for t in COLUMNS}
        peak = c.execute("select pg_size_pretty(pg_database_size(current_database()))").fetchone()[0]
    with psycopg.connect(url, connect_timeout=30, autocommit=True) as c:
        c.execute("ANALYZE")
        after = c.execute("select pg_size_pretty(pg_database_size(current_database()))").fetchone()[0]
        live = c.execute("select run_id from pipeline_runs where published").fetchall()
    return {"run_id": record["run_id"], "replaced_run": replaced, "dropped_first": not live, **counts, "db_size_before": before,
            "db_size_peak": peak, "db_size_after": after, "published_rows": [r[0] for r in live]}
