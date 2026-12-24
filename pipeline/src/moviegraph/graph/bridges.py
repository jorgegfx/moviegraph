"""Flag bridge movies (spec "Graph view") -> data/graph/<variant>/bridges.parquet.

A bridge film has edges into at least `graph.bridge.min_clusters` broad clusters (counted over its neighbours) and a
betweenness centrality in the top `graph.bridge.top_share` of all films. Betweenness is exact when
`betweenness_k` is null (about 6.5 min on B9's 40k edges); sampling is unstable here: 500 sampled sources matched the
exact bridge set at Jaccard 0.66, 2000 at 0.84. The cluster count alone is too loose: 41% of B9's films reach 3+
clusters (journal 2026-12-24).
"""

from __future__ import annotations

import networkx as nx
import polars as pl

from ..settings import DATA, GRAPH, load_config


def graph(edges: pl.DataFrame) -> nx.Graph:
    g = nx.Graph()
    g.add_edges_from(edges.select("source", "target").iter_rows())
    return g


def measure(edges: pl.DataFrame, assignments: pl.DataFrame, min_clusters: int = 3, top_share: float = 0.05,
            k: int | None = 500, seed: int = 0) -> pl.DataFrame:
    """qid, degree, clusters_reached, betweenness, bridge for every film in the graph."""
    g = graph(edges)
    cl = dict(assignments.select("qid", "cluster_id").iter_rows())
    bc = nx.betweenness_centrality(g, k=min(k, g.number_of_nodes()) if k else None, seed=seed)
    df = pl.DataFrame({"qid": list(g.nodes),
                       "degree": [g.degree(n) for n in g.nodes],
                       "clusters_reached": [len({cl[m] for m in g[n]}) for n in g.nodes],
                       "betweenness": [bc[n] for n in g.nodes]},
                      schema={"qid": pl.Utf8, "degree": pl.Int32, "clusters_reached": pl.Int32,
                              "betweenness": pl.Float64})
    n_top = max(1, round(top_share * df.height))
    cut = df["betweenness"].sort(descending=True)[n_top - 1]
    return df.with_columns(((pl.col("clusters_reached") >= min_clusters) & (pl.col("betweenness") >= cut))
                           .alias("bridge")).sort("qid")


def run(variant: str | None = None) -> pl.DataFrame:
    weights = load_config("weights")
    variant = variant or weights["active_variant"]
    b = weights["graph"]["bridge"]
    df = measure(pl.read_parquet(GRAPH / variant / "edges.parquet"),
                 pl.read_parquet(DATA / "clusters" / variant / "assignments.parquet"),
                 b["min_clusters"], b["top_share"], b["betweenness_k"], b["seed"])
    df.write_parquet(GRAPH / variant / "bridges.parquet")
    return df
