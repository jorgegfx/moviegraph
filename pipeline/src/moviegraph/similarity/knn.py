"""Exact cosine kNN; keep top 50 candidates with per-block scores.

Output: data/similars/<variant>.parquet, one row per (qid, similar_qid) with `rank` (1 = most similar), `score`
(the cosine of the combined vectors) and one `bs_<block>` column per block holding that block's raw cosine,
which the site re-weights in the browser. The movie itself and other films of its series group (series.py: P179,
parent series, P155/P156) are excluded.
"""

from __future__ import annotations

import logging

import numpy as np
import polars as pl

from ..features.combine import Combined
from ..features.combine import run as combine_run
from ..settings import CATALOG, RAW, SIMILARS, load_config
from .series import groups

log = logging.getLogger("moviegraph.similars")


def top_k(c: Combined, series: list[str | None], k: int, batch: int = 1024) -> pl.DataFrame:
    n = len(c.qids)
    k = min(k, n - 1)
    codes = {s: i for i, s in enumerate(sorted({s for s in series if s}))}
    ser = np.array([codes[s] if s else -1 for s in series])
    rows_q, rows_s, scores = [], [], []
    for start in range(0, n, batch):
        stop = min(start + batch, n)
        sims = c.vectors[start:stop] @ c.vectors.T
        idx = np.arange(start, stop)
        sims[idx - start, idx] = -np.inf
        same = (ser[idx, None] == ser[None, :]) & (ser[idx, None] >= 0)
        sims[same] = -np.inf
        part = np.argpartition(-sims, k - 1, axis=1)[:, :k]
        order = np.argsort(-np.take_along_axis(sims, part, axis=1), axis=1, kind="stable")
        best = np.take_along_axis(part, order, axis=1)
        rows_q.append(np.repeat(idx, k))
        rows_s.append(best.ravel())
        scores.append(np.take_along_axis(sims, best, axis=1).ravel())
    qi, si, sc = np.concatenate(rows_q), np.concatenate(rows_s), np.concatenate(scores)
    keep = np.isfinite(sc)  # a movie whose whole neighbourhood is excluded gets fewer than k
    qi, si, sc = qi[keep], si[keep], sc[keep]
    qids = np.array(c.qids)
    df = pl.DataFrame({"qid": qids[qi], "similar_qid": qids[si], "score": sc.astype(np.float32)})
    df = df.with_columns(pl.int_range(1, pl.len() + 1).over("qid").cast(pl.Int16).alias("rank"))
    block_cols = {f"bs_{name}": np.einsum("ij,ij->i", m[qi], m[si]).astype(np.float32) for name, m in c.blocks.items()}
    return df.with_columns(**{name: pl.Series(v) for name, v in block_cols.items()})


def run(variant: str | None = None) -> pl.DataFrame:
    cfg = load_config("weights")
    variant = variant or cfg["active_variant"]
    films = pl.read_parquet(CATALOG / "films.parquet")
    c = combine_run(variant)
    if cfg["similars"].get("exclude_same_series", True):
        info = pl.read_parquet(RAW / "series.parquet") if (RAW / "series.parquet").exists() else None
        series = groups(films, info, set(cfg["similars"].get("series_ignore") or {}))
        sizes = pl.Series(series).drop_nulls().value_counts(sort=True)
        log.info("series groups: %d films in %d groups; largest %s", sizes["count"].sum(), sizes.height,
                 sizes["count"].head(5).to_list())
    else:
        series = [None] * films.height
    df = top_k(c, series, cfg["similars"]["candidates"])
    SIMILARS.mkdir(parents=True, exist_ok=True)
    df.write_parquet(SIMILARS / f"{variant}.parquet")
    counts = df.group_by("qid").len()["len"]
    log.info("similars %s: %d movies, %d rows, min list length %d", variant, counts.len(), df.height, counts.min())
    return df
