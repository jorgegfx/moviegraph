"""Offline checks on a similars table: co-rating agreement, genre coherence, coverage (thresholds in gate.py).

Co-rating agreement, as implemented (the spec's wording leaves the pair score open): for each top-10 pair with
both films in MovieLens, the Jaccard overlap of the users who rated each film >= 4. The score is the mean over
those pairs divided by the mean over random pairs drawn for the same source films. Jaccard rather than "any
user liked both", because with 25M ratings nearly every pair of popular films shares some fan.
"""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np
import polars as pl

from moviegraph.features.genres import top_level_genres

from .movielens import CoLikes

__all__ = ["co_rating", "coverage", "genre_coherence", "same_director", "same_year_country", "top_level_genres"]


def top_pairs(similars: pl.DataFrame, top_n: int) -> pl.DataFrame:
    return similars.filter(pl.col("rank") <= top_n).select("qid", "similar_qid")


def jaccard(cl: CoLikes, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    both = cl.counts[a, b].astype(np.float64)
    union = cl.likes[a].astype(np.float64) + cl.likes[b] - both
    return np.divide(both, union, out=np.zeros_like(both), where=union > 0)


def pair_scores(similars: pl.DataFrame, ml_ids: pl.DataFrame, cl: CoLikes, top_n: int = 10,
                seed: int = 0, years: dict[str, int] | None = None,
                window: int = 2) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(source column, top-pair Jaccard, random-pair Jaccard), one entry per top-N pair with both films in
    MovieLens. Each top pair gets one random partner for the same source, drawn with `seed`.

    With `years` (qid -> release year), the random partner is drawn from films released within `window` years
    of the source: the year-matched baseline. Random pairs that only share a year score about 2.1x the plain
    baseline (eval-runs E9), so the plain score partly rewards matching on year alone.
    """
    if years is not None:
        return _year_matched(similars, ml_ids, cl, top_n, seed, years, window)
    col = cl.index()
    pos = {q: col[m] for q, m in ml_ids.iter_rows() if m in col}
    pairs = [(pos[a], pos[b]) for a, b in top_pairs(similars, top_n).iter_rows() if a in pos and b in pos]
    if not pairs:
        empty = np.array([], dtype=np.float64)
        return np.array([], dtype=np.int64), empty, empty
    a, b = (np.array(x) for x in zip(*pairs))
    top = jaccard(cl, a, b)
    rng = np.random.default_rng(seed)
    pool = np.array(sorted(set(pos.values())))
    rand_b = pool[rng.integers(0, len(pool), size=len(a))]
    clash = rand_b == a
    while clash.any():  # never pair a film with itself
        rand_b[clash] = pool[rng.integers(0, len(pool), size=int(clash.sum()))]
        clash = rand_b == a
    return a, top, jaccard(cl, a, rand_b)


def _year_matched(similars: pl.DataFrame, ml_ids: pl.DataFrame, cl: CoLikes, top_n: int, seed: int,
                  years: dict[str, int], window: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    col = cl.index()
    pos = {q: col[m] for q, m in ml_ids.iter_rows() if m in col and years.get(q) is not None}
    year_of = {c: years[q] for q, c in pos.items()}
    pairs = [(pos[a], pos[b]) for a, b in top_pairs(similars, top_n).iter_rows() if a in pos and b in pos]
    if not pairs:
        empty = np.array([], dtype=np.float64)
        return np.array([], dtype=np.int64), empty, empty
    a, b = (np.array(x) for x in zip(*pairs))
    pool = np.array(sorted(year_of, key=lambda c: (year_of[c], c)))
    pool_years = np.array([year_of[c] for c in pool])
    ya = np.array([year_of[c] for c in a])
    lo = np.searchsorted(pool_years, ya - window, side="left")
    hi = np.searchsorted(pool_years, ya + window, side="right")
    rng = np.random.default_rng(seed)
    rand_b = pool[lo + (rng.random(len(a)) * (hi - lo)).astype(int)]
    clash = (rand_b == a) & (hi - lo > 1)
    while clash.any():  # never pair a film with itself
        idx = np.flatnonzero(clash)
        rand_b[idx] = pool[lo[idx] + (rng.random(len(idx)) * (hi[idx] - lo[idx])).astype(int)]
        clash = (rand_b == a) & (hi - lo > 1)
    return a, jaccard(cl, a, b), jaccard(cl, a, rand_b)


def co_rating(similars: pl.DataFrame, ml_ids: pl.DataFrame, cl: CoLikes, top_n: int = 10, seed: int = 0,
              years: dict[str, int] | None = None, window: int = 2) -> dict:
    """Mean Jaccard of top-N pairs vs. random pairs for the same sources; `ml_ids` maps qid -> movieId.
    With `years`, the random pairs are year-matched (see pair_scores)."""
    a, top, rand = pair_scores(similars, ml_ids, cl, top_n, seed, years, window)
    if not len(a):
        return {"co_rating_vs_random": 0.0, "co_rating_pairs": 0}
    return {
        "co_rating_vs_random": float(top.mean() / rand.mean()) if rand.mean() > 0 else float("inf"),
        "co_rating_jaccard_top": float(top.mean()),
        "co_rating_jaccard_random": float(rand.mean()),
        "co_rating_pairs": len(a),
        "co_rating_sources": len(np.unique(a)),
    }


def _per_source(a: np.ndarray, top: np.ndarray, rand: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Sources (sorted) with their summed top and random Jaccard. Each source has as many random pairs as top
    pairs, so the score over any multiset of sources is sum(top) / sum(rand)."""
    src, inv = np.unique(a, return_inverse=True)
    return src, np.bincount(inv, weights=top), np.bincount(inv, weights=rand)


def co_rating_seeds(similars: pl.DataFrame, ml_ids: pl.DataFrame, cl: CoLikes, seeds: Iterable[int],
                    top_n: int = 10, years: dict[str, int] | None = None, window: int = 2) -> np.ndarray:
    """co_rating_vs_random for each random-pair seed: how much the score depends on the random draw alone."""
    out = []
    for s in seeds:
        _, top, rand = pair_scores(similars, ml_ids, cl, top_n, s, years, window)
        out.append(top.mean() / rand.mean())
    return np.array(out)


def co_rating_bootstrap(similars: pl.DataFrame, ml_ids: pl.DataFrame, cl: CoLikes, n_boot: int = 1000,
                        top_n: int = 10, seed: int = 0, boot_seed: int = 0,
                        against: pl.DataFrame | None = None, years: dict[str, int] | None = None,
                        window: int = 2) -> np.ndarray:
    """Bootstrap of co_rating_vs_random over source films (resampled with replacement, random pairs from `seed`).

    With `against` (another variant's similars), returns the paired difference (this minus `against`) on the
    source films both score, with the same resample applied to both, so shared variation cancels out.
    """
    src, top, rand = _per_source(*pair_scores(similars, ml_ids, cl, top_n, seed, years, window))
    if against is not None:
        src_o, top_o, rand_o = _per_source(*pair_scores(against, ml_ids, cl, top_n, seed, years, window))
        _, i, j = np.intersect1d(src, src_o, return_indices=True)
        top, rand, top_o, rand_o = top[i], rand[i], top_o[j], rand_o[j]
    rng = np.random.default_rng(boot_seed)
    idx = rng.integers(0, len(top), size=(n_boot, len(top)))
    ratio = top[idx].sum(1) / rand[idx].sum(1)
    if against is None:
        return ratio
    return ratio - top_o[idx].sum(1) / rand_o[idx].sum(1)


def same_director(similars: pl.DataFrame, films: pl.DataFrame, top_n: int = 10, dominated: int = 5) -> dict:
    """How much one director fills the lists: the share of top-N pairs sharing a director, and the share of
    films (with a director) whose top N holds `dominated` or more films by their director. Co-rating rewards
    director grouping, so it cannot see this failure (eval-runs E7); this measure can."""
    dirs = films.select("qid", pl.col("director_qids").fill_null([]).alias("d"))
    pairs = (top_pairs(similars, top_n).join(dirs, on="qid")
             .join(dirs.rename({"qid": "similar_qid", "d": "d2"}), on="similar_qid")
             .filter(pl.col("d").list.len() > 0)
             .with_columns(pl.col("d").list.set_intersection("d2").list.len().gt(0).alias("x")))
    if pairs.is_empty():
        return {"same_director_share": 0.0, "director_dominated_share": 0.0}
    per = pairs.group_by("qid").agg(pl.col("x").sum())
    return {"same_director_share": float(pairs["x"].mean()),
            "director_dominated_share": float((per["x"] >= dominated).mean())}


def same_year_country(similars: pl.DataFrame, films: pl.DataFrame, top_n: int = 10, seed: int = 0) -> dict:
    """Pull of release year and country: share of top-N pairs from the same year, and sharing a country (P495),
    each next to the same share for random pairs from the same sources (seeded), since a third of the catalog is
    from the US and some years are crowded. The user's spot-check found lists filled from one year (E9)."""
    meta = films.select("qid", "year", pl.col("country_qids").fill_null([]).alias("c"))
    top = top_pairs(similars, top_n)
    qids = films["qid"].to_list()
    rng = np.random.default_rng(seed)
    pick = rng.integers(0, len(qids), size=top.height)
    rand = top.with_columns(pl.Series("similar_qid", [qids[i] for i in pick])).filter(pl.col("qid") != pl.col("similar_qid"))
    out = {}
    for name, pairs in [("", top), ("_random", rand)]:
        p = (pairs.join(meta, on="qid").join(meta.rename({"qid": "similar_qid", "year": "y2", "c": "c2"}), on="similar_qid"))
        out[f"same_year_share{name}"] = float((p["year"] == p["y2"]).mean())
        has = p.filter((pl.col("c").list.len() > 0) & (pl.col("c2").list.len() > 0))
        out[f"same_country_share{name}"] = float(has["c"].list.set_intersection(has["c2"]).list.len().gt(0).mean())
    return out


def genre_coherence(similars: pl.DataFrame, genres: dict[str, set[str]], top_n: int = 10) -> dict:
    """Share of top-N pairs sharing a top-level genre, over pairs where both films have one."""
    hits = total = 0
    for a, b in top_pairs(similars, top_n).iter_rows():
        ga, gb = genres.get(a), genres.get(b)
        if ga and gb:
            total += 1
            hits += bool(ga & gb)
    return {"genre_coherence": hits / total if total else 0.0, "genre_pairs": total}


def coverage(similars: pl.DataFrame, qids: Iterable[str], shown: int = 20) -> dict:
    """Share of catalog movies with a full list of `shown` similars."""
    qids = list(qids)
    full = set(similars.group_by("qid").len().filter(pl.col("len") >= shown)["qid"].to_list())
    return {"coverage": sum(q in full for q in qids) / len(qids) if qids else 0.0}
