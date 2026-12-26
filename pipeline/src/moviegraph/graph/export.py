"""Static graph JSON for the site (contracts/json/map.schema.json, graph.schema.json) -> data/site/<variant>/.

- `map.json`: the `graph.map_top_n` most popular films, the edges among them, and the broad clusters (for colours
  and the legend). Nodes sit at their 2D UMAP position (`map.parquet`); the site sizes them by popularity.
- `graph/<qid>.json`, one per film: its 2-hop neighbourhood, following each film's own top `edges_per_movie`
  similars twice (at most 1 + 5 + 25 = 31 films, the spec's "about 30"), plus every graph edge among those films.
  Following the undirected edges instead gives a median of 64 films and up to 546, because popular films sit in many
  other films' top 5.
"""

from __future__ import annotations

import json
import shutil
from typing import Any

import polars as pl

from ..settings import CATALOG, DATA, GRAPH, SIMILARS, SITE, load_config


def nodes(films: pl.DataFrame, assignments: pl.DataFrame, map2d: pl.DataFrame, bridges: pl.DataFrame) -> pl.DataFrame:
    return (films.select("qid", "title", "year", "popularity")
            .join(assignments.select("qid", "cluster_id"), on="qid")
            .join(map2d, on="qid")
            .join(bridges.select("qid", "bridge"), on="qid", how="left")
            .with_columns(pl.col("bridge").fill_null(False), pl.col("map_x").cast(pl.Float64).round(3).alias("x"),
                          pl.col("map_y").cast(pl.Float64).round(3).alias("y"), pl.col("popularity").fill_null(0.0))
            .select("qid", "title", "year", "x", "y", "popularity", "cluster_id", "bridge"))


def _edge_records(edges: pl.DataFrame) -> list[dict[str, Any]]:
    return (edges.select("source", "target", pl.col("score").cast(pl.Float64).round(4), "reason_text", "cross_cluster")
            .to_dicts())


def map_file(node_df: pl.DataFrame, edges: pl.DataFrame, clusters: pl.DataFrame, top_n: int) -> dict[str, Any]:
    top = node_df.sort("popularity", descending=True).head(top_n)
    keep = top["qid"]
    e = edges.filter(pl.col("source").is_in(keep) & pl.col("target").is_in(keep))
    broad = clusters.filter(pl.col("parent_id").is_null()).select("cluster_id", "name", "size").sort("cluster_id")
    return {"nodes": top.to_dicts(), "edges": _edge_records(e), "clusters": broad.to_dicts()}


def neighbourhoods(similars: pl.DataFrame, per_movie: int) -> dict[str, dict[str, int]]:
    """qid -> {film: hop} over each film's own top `per_movie` list, two hops."""
    out_of = {q: list(s) for q, s in similars.filter(pl.col("rank") <= per_movie).sort("rank")
              .group_by("qid", maintain_order=True).agg("similar_qid").iter_rows()}
    hood: dict[str, dict[str, int]] = {}
    for q, first in out_of.items():
        h = {q: 0}
        for n in first:
            h.setdefault(n, 1)
        for n in first:
            for m in out_of.get(n, []):
                h.setdefault(m, 2)
        hood[q] = h
    return hood


def neighbourhood_file(qid: str, hops: dict[str, int], node_by_qid: dict[str, dict[str, Any]],
                       edges_by_node: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    members = set(hops)
    seen: set[tuple[str, str]] = set()
    edges = []
    for n in hops:
        for e in edges_by_node.get(n, []):
            key = (e["source"], e["target"])
            if key not in seen and e["source"] in members and e["target"] in members:
                seen.add(key)
                edges.append(e)
    return {"qid": qid, "nodes": [node_by_qid[n] | {"hop": h} for n, h in hops.items()], "edges": edges}


def run(variant: str | None = None) -> dict[str, int]:
    weights = load_config("weights")
    variant = variant or weights["active_variant"]
    g = weights["graph"]
    cdir, gdir = DATA / "clusters" / variant, GRAPH / variant
    edges = pl.read_parquet(gdir / "edges.parquet")
    node_df = nodes(pl.read_parquet(CATALOG / "films.parquet"), pl.read_parquet(cdir / "assignments.parquet"),
                    pl.read_parquet(cdir / "map.parquet"), pl.read_parquet(gdir / "bridges.parquet"))
    out = SITE / variant
    shutil.rmtree(out / "graph", ignore_errors=True)  # this step's own output: no stale per-film files
    (out / "graph").mkdir(parents=True)
    shutil.rmtree(gdir / "json", ignore_errors=True)  # the old location (before 2026-12-26)
    m = map_file(node_df, edges, pl.read_parquet(cdir / "clusters_table.parquet"), g["map_top_n"])
    (out / "map.json").write_text(json.dumps(m, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    node_by_qid = {r["qid"]: r for r in node_df.to_dicts()}
    edges_by_node: dict[str, list[dict[str, Any]]] = {}
    for e in _edge_records(edges):
        edges_by_node.setdefault(e["source"], []).append(e)
        edges_by_node.setdefault(e["target"], []).append(e)
    sizes = []
    for qid, hops in neighbourhoods(pl.read_parquet(SIMILARS / f"{variant}.parquet"), g["edges_per_movie"]).items():
        f = neighbourhood_file(qid, hops, node_by_qid, edges_by_node)
        sizes.append(len(f["nodes"]))
        (out / "graph" / f"{qid}.json").write_text(json.dumps(f, ensure_ascii=False, separators=(",", ":")),
                                                   encoding="utf-8")
    return {"map_nodes": len(m["nodes"]), "map_edges": len(m["edges"]), "files": len(sizes),
            "hood_max": max(sizes), "hood_median": sorted(sizes)[len(sizes) // 2]}
