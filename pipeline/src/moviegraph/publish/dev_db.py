"""Development load of the published tables into the database in NEON_DATABASE_URL (`moviegraph dev-db`), so the
web search route can be built and tested before the gated publish. NOT the publish step: it skips the eval gate, tags
every row with a `dev-<time>` run_id, and writes no `pipeline_runs` row marked published. `make publish`
(publish/to_postgres.py) stays the only way to put a run live.

Creates contracts/schema.sql (with the vector extension) and loads the active variant: `movies` (10,000), `clusters`,
`movie_docs` (only films with a Reception section of 100+ words, as search requires; doc text, reception summary
and the bge_small embedding the movie_doc block was built from), and `similar_movies` (50 per film, without the
evidence JSON). Refuses when any of these tables exists, unless `replace` (which drops and recreates them).
"""

from __future__ import annotations

import os
import time
from typing import Any

import numpy as np
import polars as pl

from ..settings import (
    CATALOG,
    DATA,
    FEATURES,
    RAW,
    REPO,
    SIMILARS,
    load_config,
    load_env,
)

TABLES = ["movie_docs", "similar_movies", "movies", "clusters", "pipeline_runs"]  # drop order (foreign keys)
BLOCK_ORDER = ["movie_doc", "premise_v3", "premise_v5", "style_v3", "style_v5", "era"]  # schema.sql block_scores


def _vec(v: np.ndarray) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in v) + "]"


def rows(variant: str, run_id: str | None = None) -> dict[str, Any]:
    """The four published tables' rows for the variant, tagged with run_id (default: a `dev-<time>` id). Also used
    by the gated publish (publish/to_postgres.py)."""
    from ..features.genres import top_level_genres

    films = pl.read_parquet(CATALOG / "films.parquet")
    names = dict(pl.read_parquet(RAW / "labels.parquet").iter_rows())
    genres = top_level_genres(films, load_config("genres"))
    cdir = DATA / "clusters" / variant
    a = {q: (c, s) for q, c, s in pl.read_parquet(cdir / "assignments.parquet").select("qid", "cluster_id", "subcluster_id").iter_rows()}
    m2 = {q: (x, y) for q, x, y in pl.read_parquet(cdir / "map.parquet").select("qid", "map_x", "map_y").iter_rows()}
    run_id = run_id or time.strftime("dev-%Y%m%d-%H%M%S")
    people = lambda qs: [names[q] for q in qs or [] if q in names] or None
    movies = [(r["qid"], r["title"], r["year"], sorted(genres.get(r["qid"], set())) or None, people(r["director_qids"]),
               people(r["writer_qids"]), r["overview"], r["wikipedia_url"], r["tmdb_id"], r["imdb_id"],
               (r["series_qids"] or [None])[0], r["director_qids"], r["popularity"], *a.get(r["qid"], (None, None)),
               *m2.get(r["qid"], (None, None)), run_id)
              for r in films.iter_rows(named=True)]
    clusters = [(r["cluster_id"], r["parent_id"], r["name"], r["description"], r["size"], r["top_keywords"],
                 r["representative_qids"])
                for r in pl.read_parquet(cdir / "clusters_table.parquet").sort(pl.col("parent_id").is_not_null(), "cluster_id").iter_rows(named=True)]
    searchable = set(films.filter(pl.col("has_reception"))["qid"])
    docs = pl.read_parquet(FEATURES / variant / "movie_docs.parquet").join(
        pl.read_parquet(FEATURES / variant / "movie_doc.parquet"), on="qid")
    model = load_config("models")["embeddings"]["bge_small"]
    movie_docs = [(q, t, s, _vec(np.asarray(v)), model) for q, t, s, v in
                  docs.select("qid", "doc_text", "reception_summary", "vector").iter_rows() if q in searchable]
    sim = pl.read_parquet(SIMILARS / f"{variant}.parquet")
    ev = SIMILARS / f"{variant}-evidence.parquet"
    if ev.exists():
        sim = sim.join(pl.read_parquet(ev).select("qid", "similar_qid", "reason_labels"), on=["qid", "similar_qid"], how="left")
    from ..graph.edges import pair_reasons

    r = pair_reasons()
    sim = sim.with_columns(pl.min_horizontal("qid", "similar_qid").alias("source"), pl.max_horizontal("qid", "similar_qid").alias("target"))
    if r is not None:
        sim = sim.join(r, on=["source", "target"], how="left")
    similar = [(x["qid"], x["similar_qid"], x["rank"], x["score"], [x[f"bs_{b}"] for b in BLOCK_ORDER], x["same_director"],
                x.get("reason_labels"), x.get("reason_text"), None)
               for x in sim.iter_rows(named=True)]
    return {"run_id": run_id, "movies": movies, "clusters": clusters, "movie_docs": movie_docs, "similar_movies": similar}


COLUMNS = {
    "movies": "qid, title, year, genres, director, writers, overview, wikipedia_url, tmdb_id, imdb_id, series_qid, "
              "director_qids, popularity, cluster_id, subcluster_id, map_x, map_y, run_id",
    "clusters": "cluster_id, parent_id, name, description, size, top_keywords, representative_qids",
    "movie_docs": "qid, doc_text, reception_summary, embedding, embedding_model",
    "similar_movies": "qid, similar_qid, rank, score, block_scores, same_director, reason_labels, reason_text, reason_evidence",
}


def run(variant: str | None = None, replace: bool = False) -> dict[str, Any]:
    import psycopg

    load_env()
    variant = variant or load_config("weights")["active_variant"]
    data = rows(variant)
    schema = (REPO / "contracts" / "schema.sql").read_text(encoding="utf-8")
    with psycopg.connect(os.environ["NEON_DATABASE_URL"], connect_timeout=30) as c:
        have = {t for (t,) in c.execute("select table_name from information_schema.tables where table_schema='public'")}
        clash = have & set(TABLES)
        if clash and not replace:
            raise SystemExit(f"tables already exist: {sorted(clash)}; rerun with --replace to drop and recreate them")
        for t in TABLES:
            c.execute(f"DROP TABLE IF EXISTS {t} CASCADE")
        c.execute(schema)
        for table in ["movies", "clusters", "movie_docs", "similar_movies"]:
            with c.cursor().copy(f"COPY {table} ({COLUMNS[table]}) FROM STDIN") as cp:
                for row in data[table]:
                    cp.write_row(row)
        c.execute("ANALYZE")
        counts = {t: c.execute(f"select count(*) from {t}").fetchone()[0] for t in COLUMNS}
        size = c.execute("select pg_size_pretty(pg_database_size(current_database()))").fetchone()[0]
    return {"run_id": data["run_id"], "variant": variant, **counts, "db_size": size}
