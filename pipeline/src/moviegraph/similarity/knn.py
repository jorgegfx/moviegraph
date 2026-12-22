"""Exact cosine kNN; keep top 50 candidates with per-block scores.

Output: data/similars/<variant>.parquet, one row per (qid, similar_qid) with `rank` (1 = most similar), `score`
(the cosine of the combined vectors) and one `bs_<block>` column per block holding that block's raw cosine,
which the site re-weights in the browser. The movie itself and other films of its series group (series.py: P179,
parent series, P155/P156) are excluded.

`same_director` marks candidates that share a director with the movie. With `similars.director_cap: N`, only the
first N of them keep their place; the rest move, in order, behind every other candidate, so the top 20 holds at
most N films by the same director. The site's "More from this director" row is built from the catalog, not from
these candidates (`director_row`; spec, decision 2026-12-21). The site applies the same cap after re-weighting. A variant can override any `similars`
setting under `variants.<variant>.similars`.

With `similars.genre_rerank: w`, the 50 candidates are re-ordered by score + w * genre overlap before the cap
(`genre_rerank`); `score` stays the cosine and `genre_overlap` is stored so the site can apply the same order.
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


def genre_overlap(df: pl.DataFrame, genres: dict[str, set[str]]) -> pl.DataFrame:
    """`genre_overlap`: Jaccard of the two films' top-level genres (features/genres.py). Where either film has no
    genre, the mean overlap of the source's other candidates (0 if none has one), so a missing Wikidata genre neither
    helps nor hurts a candidate against the others."""
    def jac(a: set[str], b: set[str]) -> float | None:
        return len(a & b) / len(a | b) if a and b else None

    ov = [jac(genres.get(q, set()), genres.get(s, set())) for q, s in zip(df["qid"].to_list(), df["similar_qid"].to_list())]
    df = df.with_columns(pl.Series("genre_overlap", ov, dtype=pl.Float32))
    return df.with_columns(pl.col("genre_overlap").fill_null(pl.col("genre_overlap").mean().over("qid")).fill_null(0.0))


def genre_rerank(df: pl.DataFrame, genres: dict[str, set[str]], weight: float) -> pl.DataFrame:
    """Re-order each film's candidates by score + weight * genre_overlap (ties keep the cosine order); `score` stays
    the cosine. The user's fix 3 from the B7 review (eval-runs E13), for lists that drift out of the film's genre."""
    df = genre_overlap(df, genres)
    key = pl.col("score") + weight * pl.col("genre_overlap")
    return (df.with_columns(key.alias("_key")).sort(["qid", "_key", "rank"], descending=[False, True, False])
            .with_columns(pl.int_range(1, pl.len() + 1).over("qid").cast(pl.Int16).alias("rank")).drop("_key"))


def drop_ignored_directors(films: pl.DataFrame, sim_cfg: dict) -> pl.DataFrame:
    """Remove the director credits listed in `similars.director_ignore` (film QID -> director QIDs).

    Wikidata's P57 has guest and uncredited directors with no qualifier to tell them apart (eval-runs E13), and a
    rule on credit order drops real co-directors, so the exceptions are kept by hand. Applies to the same-director
    flag, the cap, the director row and the same-director measure; the feature blocks keep every credit.
    """
    ignore = {q: set(d) for q, d in (sim_cfg.get("director_ignore") or {}).items()}
    if not ignore:
        return films
    cleaned = [[d for d in (ds or []) if d not in ignore.get(q, ())] for q, ds in
               zip(films["qid"].to_list(), films["director_qids"].to_list())]
    return films.with_columns(pl.Series("director_qids", cleaned, dtype=pl.List(pl.String)))


def mark_same_director(df: pl.DataFrame, films: pl.DataFrame) -> pl.DataFrame:
    dirs = films.select("qid", pl.col("director_qids").fill_null([]).alias("_d"))
    out = (df.join(dirs, on="qid", how="left")
           .join(dirs.rename({"qid": "similar_qid", "_d": "_d2"}), on="similar_qid", how="left")
           .with_columns(pl.col("_d").list.set_intersection("_d2").list.len().gt(0).fill_null(False)
                         .alias("same_director")))
    return out.drop("_d", "_d2").sort("qid", "rank")


def cap_same_director(df: pl.DataFrame, cap: int) -> pl.DataFrame:
    """Keep the first `cap` same-director candidates in place; move the rest, in order, to the end of the list."""
    over = (pl.col("same_director").cast(pl.Int32).cum_sum().over("qid") > cap) & pl.col("same_director")
    return (df.with_columns(over.alias("_over")).sort("qid", "_over", "rank")
            .with_columns(pl.int_range(1, pl.len() + 1).over("qid").cast(pl.Int16).alias("rank"))
            .drop("_over"))


def director_row(c: Combined, films: pl.DataFrame, series: list[str | None], qid: str, n: int = 5,
                 exclude: set[str] | frozenset[str] = frozenset()) -> list[tuple[str, float]]:
    """The "More from this director" row: catalog films sharing a director with `qid`, ranked by combined score.

    Built from the catalog, not from the 50 candidates (spec, decision 2026-12-21), so a director's films show even
    when the similarity alone ranks them below 50. Left out: the film itself, its series group (shown in "Same
    series") and `exclude`, the films already in the main list (the top 20), so the row does not repeat them. Any
    Wikidata director credit counts (P57 marks no guest or uncredited credits). Returns (qid, score) pairs, best first.
    """
    i = c.qids.index(qid)
    dirs = films["director_qids"].to_list()
    mine = set(dirs[i] or [])
    if not mine:
        return []
    out = [(j, float(c.vectors[i] @ c.vectors[j])) for j in range(len(c.qids))
           if j != i and c.qids[j] not in exclude and mine & set(dirs[j] or [])
           and not (series[i] and series[j] == series[i])]
    return [(c.qids[j], s) for j, s in sorted(out, key=lambda x: -x[1])[:n]]


def series_groups(films: pl.DataFrame, sim_cfg: dict) -> list[str | None]:
    if not sim_cfg.get("exclude_same_series", True):
        return [None] * films.height
    info = pl.read_parquet(RAW / "series.parquet") if (RAW / "series.parquet").exists() else None
    return groups(films, info, set(sim_cfg.get("series_ignore") or {}))


def settings(cfg: dict, variant: str) -> dict:
    return {**cfg["similars"], **(cfg["variants"][variant].get("similars") or {})}


def run(variant: str | None = None) -> pl.DataFrame:
    cfg = load_config("weights")
    variant = variant or cfg["active_variant"]
    sim_cfg = settings(cfg, variant)
    films = pl.read_parquet(CATALOG / "films.parquet")
    c = combine_run(variant)
    series = series_groups(films, sim_cfg)
    films = drop_ignored_directors(films, sim_cfg)
    if any(series):
        sizes = pl.Series(series).drop_nulls().value_counts(sort=True)
        log.info("series groups: %d films in %d groups; largest %s", sizes["count"].sum(), sizes.height,
                 sizes["count"].head(5).to_list())
    df = top_k(c, series, sim_cfg["candidates"])
    if sim_cfg.get("genre_rerank"):
        from ..features.genres import top_level_genres

        df = genre_rerank(df, top_level_genres(films, load_config("genres")), sim_cfg["genre_rerank"])
        log.info("genre re-rank: score + %.3f * genre overlap", sim_cfg["genre_rerank"])
    df = mark_same_director(df, films)
    if sim_cfg.get("director_cap") is not None:
        df = cap_same_director(df, sim_cfg["director_cap"])
        moved = df.filter(pl.col("same_director") & (pl.col("rank") <= sim_cfg["shown"])).group_by("qid").len()
        log.info("director cap %d: at most %d same-director films in each top %d (%d films have any)",
                 sim_cfg["director_cap"], moved["len"].max() if moved.height else 0, sim_cfg["shown"], moved.height)
    SIMILARS.mkdir(parents=True, exist_ok=True)
    df.write_parquet(SIMILARS / f"{variant}.parquet")
    counts = df.group_by("qid").len()["len"]
    log.info("similars %s: %d movies, %d rows, min list length %d", variant, counts.len(), df.height, counts.min())
    return df
