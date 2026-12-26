"""The site's static per-movie and per-cluster JSON (contracts/json/movie.schema.json, cluster.schema.json) ->
data/site/<variant>/movie/<qid>.json and cluster/<id>.json. graph/export.py writes map.json and graph/ into the same
folder, which is what the CDN serves (publish/to_r2.py syncs it as is; in development `npm run data` in web/).

- movie: the catalog fields, top-level genres, the broad cluster, the other films of its Wikidata series (P179) by
  year, up to `MORE_FROM_DIRECTOR` other films by its directors outside that series (most popular first), the variant's director cap,
  and the 50 candidates in default rank with their per-block scores, the short reason labels
  (`moviegraph evidence`) and the reason sentence (data/llm/reasons.parquet, one per undirected pair; null when the
  pair has none, which is most candidates past the top 5).
- cluster: its row of the clusters table, its parent (for a sub-cluster) or sub-clusters, the representative films
  and every member, most popular first.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import polars as pl

from ..settings import CATALOG, DATA, SIMILARS, SITE, load_config

MORE_FROM_DIRECTOR = 10


def _write(path: Path, obj: Any) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def _ref(row: dict[str, Any]) -> dict[str, Any]:
    return {"qid": row["qid"], "title": row["title"], "year": row["year"]}


def candidates(similars: pl.DataFrame, labels: pl.DataFrame | None, reasons: pl.DataFrame | None,
               films: pl.DataFrame) -> dict[str, list[dict[str, Any]]]:
    """qid -> its candidates in rank order, as the contract's candidate objects."""
    blocks = [c[3:] for c in similars.columns if c.startswith("bs_")]
    df = similars.join(films.select(pl.col("qid").alias("similar_qid"), "title", "year"), on="similar_qid")
    if labels is not None:
        df = df.join(labels.select("qid", "similar_qid", "reason_labels"), on=["qid", "similar_qid"], how="left")
    else:
        df = df.with_columns(pl.lit(None, pl.List(pl.Utf8)).alias("reason_labels"))
    df = df.with_columns(pl.min_horizontal("qid", "similar_qid").alias("_s"), pl.max_horizontal("qid", "similar_qid").alias("_t"))
    if reasons is not None:
        df = df.join(reasons.rename({"source": "_s", "target": "_t"}), on=["_s", "_t"], how="left")
    else:
        df = df.with_columns(pl.lit(None, pl.Utf8).alias("reason_text"))
    out: dict[str, list[dict[str, Any]]] = {}
    for r in df.sort("qid", "rank").iter_rows(named=True):
        out.setdefault(r["qid"], []).append({
            "qid": r["similar_qid"], "title": r["title"], "year": r["year"], "score": round(float(r["score"]), 4),
            "block_scores": {b: round(float(r[f"bs_{b}"]), 4) for b in blocks},
            "same_director": bool(r["same_director"]), "reason_text": r["reason_text"],
            "reason_labels": list(r["reason_labels"] or [])})
    return out


def movie_files(films: pl.DataFrame, genres: dict[str, set[str]], cluster_of: dict[str, int],
                cands: dict[str, list[dict[str, Any]]], director_cap: int | None) -> dict[str, dict[str, Any]]:
    rows = films.to_dicts()
    by_qid = {r["qid"]: r for r in rows}
    series: dict[str, list[str]] = {}
    directed: dict[str, list[str]] = {}
    for r in rows:
        for s in r["series_qids"] or []:
            series.setdefault(s, []).append(r["qid"])
        for d in r["director_qids"] or []:
            directed.setdefault(d, []).append(r["qid"])
    out = {}
    for r in rows:
        q = r["qid"]
        if q not in cands:
            continue
        same = {m for s in r["series_qids"] or [] for m in series[s]} - {q}
        by_dir = {m for d in r["director_qids"] or [] for m in directed[d]} - {q} - same  # series films have their own row
        out[q] = {
            "qid": q, "title": r["title"], "year": r["year"], "genres": sorted(genres.get(q, set())),
            "overview": r["overview"] or "", "wikipedia_url": r["wikipedia_url"],
            "tmdb_id": r["tmdb_id"], "imdb_id": r["imdb_id"], "cluster_id": cluster_of[q],
            "same_series": [_ref(by_qid[m]) for m in sorted(same, key=lambda m: (by_qid[m]["year"] or 0, m))],
            "more_from_director": [_ref(by_qid[m]) for m in sorted(by_dir, key=lambda m: -(by_qid[m]["popularity"] or 0))
                                   ][:MORE_FROM_DIRECTOR],
            "director_cap": director_cap, "candidates": cands[q]}
    return out


def cluster_files(table: pl.DataFrame, assignments: pl.DataFrame, films: pl.DataFrame) -> dict[int, dict[str, Any]]:
    info = {r["qid"]: r for r in films.select("qid", "title", "year", "popularity").to_dicts()}
    members: dict[int, list[str]] = {}
    for q, c, s in assignments.select("qid", "cluster_id", "subcluster_id").iter_rows():
        members.setdefault(c, []).append(q)
        if s is not None:
            members.setdefault(s, []).append(q)
    rows = table.to_dicts()
    name = {r["cluster_id"]: r["name"] for r in rows}
    out = {}
    for r in rows:
        cid, parent = r["cluster_id"], r["parent_id"]
        ms = sorted(members.get(cid, []), key=lambda q: -(info[q]["popularity"] or 0))
        out[cid] = {
            "cluster_id": cid, "name": r["name"], "description": r["description"], "size": r["size"],
            "top_keywords": list(r["top_keywords"] or []),
            "parent": {"cluster_id": parent, "name": name[parent]} if parent is not None else None,
            "subclusters": [{"cluster_id": x["cluster_id"], "name": x["name"], "size": x["size"]}
                            for x in rows if x["parent_id"] == cid],
            "representatives": [_ref(info[q]) for q in r["representative_qids"] or [] if q in info],
            "films": [{**_ref(info[q]), "popularity": round(float(info[q]["popularity"] or 0), 1)} for q in ms]}
    return out


def run(variant: str | None = None) -> dict[str, int]:
    from ..features.genres import top_level_genres
    from ..graph.edges import pair_reasons

    weights = load_config("weights")
    variant = variant or weights["active_variant"]
    films = pl.read_parquet(CATALOG / "films.parquet")
    cdir = DATA / "clusters" / variant
    assignments = pl.read_parquet(cdir / "assignments.parquet")
    ev = SIMILARS / f"{variant}-evidence.parquet"
    cands = candidates(pl.read_parquet(SIMILARS / f"{variant}.parquet"),
                       pl.read_parquet(ev) if ev.exists() else None, pair_reasons(), films)
    cap = (weights["variants"][variant].get("similars") or {}).get("director_cap")
    movies = movie_files(films, top_level_genres(films, load_config("genres")),
                         dict(assignments.select("qid", "cluster_id").iter_rows()), cands, cap)
    clusters = cluster_files(pl.read_parquet(cdir / "clusters_table.parquet"), assignments, films)
    out = SITE / variant
    for sub in ("movie", "cluster"):
        shutil.rmtree(out / sub, ignore_errors=True)
        (out / sub).mkdir(parents=True)
    for q, m in movies.items():
        _write(out / "movie" / f"{q}.json", m)
    for c, m in clusters.items():
        _write(out / "cluster" / f"{c}.json", m)
    with_reason = sum(1 for m in movies.values() for c in m["candidates"] if c["reason_text"])
    return {"movies": len(movies), "clusters": len(clusters), "candidates_with_reason": with_reason,
            "top5_with_reason": sum(1 for m in movies.values() for c in m["candidates"][:5] if c["reason_text"])}
