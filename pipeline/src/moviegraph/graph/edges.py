"""Top-5 similars as undirected, deduplicated edges (spec "Graph view") -> data/graph/<variant>/edges.parquet.

One row per pair that is in either film's top `graph.edges_per_movie` under the default ranking (after the
same-director cap): source < target by qid; score (the cosine, the same from both sides); reason_text (from the
direction where the pair ranks higher, else the pair's reason from data/llm/reasons.parquet, which holds one per
undirected pair; null for a pair without one); cross_cluster (the two films are in
different broad clusters); mutual (each is in the other's top list).
"""

from __future__ import annotations

import polars as pl

from ..settings import DATA, GRAPH, SIMILARS, load_config

SCHEMA = {"source": pl.Utf8, "target": pl.Utf8, "score": pl.Float32, "reason_text": pl.Utf8,
          "cross_cluster": pl.Boolean, "mutual": pl.Boolean}


def build(similars: pl.DataFrame, assignments: pl.DataFrame, per_movie: int = 5,
          reasons: pl.DataFrame | None = None) -> pl.DataFrame:
    top = similars.filter(pl.col("rank") <= per_movie)
    if "reason_text" not in top.columns:
        top = top.with_columns(pl.lit(None, pl.Utf8).alias("reason_text"))
    pairs = (top.with_columns(pl.min_horizontal("qid", "similar_qid").alias("source"),
                              pl.max_horizontal("qid", "similar_qid").alias("target"))
             .sort("rank")
             .group_by("source", "target", maintain_order=True)
             .agg(pl.col("score").max(), pl.col("reason_text").drop_nulls().first(), (pl.len() == 2).alias("mutual")))
    if reasons is not None:
        pairs = (pairs.join(reasons.rename({"reason_text": "_r"}), on=["source", "target"], how="left")
                 .with_columns(pl.coalesce("reason_text", "_r").alias("reason_text")).drop("_r"))
    cl = assignments.select("qid", "cluster_id")
    return (pairs.join(cl.rename({"qid": "source", "cluster_id": "_cs"}), on="source", how="left")
            .join(cl.rename({"qid": "target", "cluster_id": "_ct"}), on="target", how="left")
            .with_columns((pl.col("_cs") != pl.col("_ct")).alias("cross_cluster"))
            .select(list(SCHEMA)).cast(SCHEMA).sort("source", "target"))


def pair_reasons() -> pl.DataFrame | None:
    """source < target, reason_text: the reason job's sentences (llm/jobs/reasons.py), one per undirected pair."""
    from ..llm.jobs.reasons import OUTPUT

    if not OUTPUT.exists():
        return None
    r = pl.read_parquet(OUTPUT)
    return (r.select(pl.min_horizontal("source", "target").alias("source"),
                     pl.max_horizontal("source", "target").alias("target"), "reason_text")
            .unique(["source", "target"], keep="first"))


def run(variant: str | None = None) -> pl.DataFrame:
    weights = load_config("weights")
    variant = variant or weights["active_variant"]
    df = build(pl.read_parquet(SIMILARS / f"{variant}.parquet"),
               pl.read_parquet(DATA / "clusters" / variant / "assignments.parquet"),
               weights["graph"]["edges_per_movie"], pair_reasons())
    out = GRAPH / variant
    out.mkdir(parents=True, exist_ok=True)
    df.write_parquet(out / "edges.parquet")
    return df
