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

from .movielens import CoLikes


def top_level_genres(films: pl.DataFrame, cfg: dict) -> dict[str, set[str]]:
    """qid -> top-level genres from genre QIDs (P136) and, where present, instance-of classes (P31)."""
    def as_set(v) -> set[str]:
        return {v} if isinstance(v, str) else set(v)

    mapping = {q: as_set(v) for q, v in (cfg.get("mapping") or {}).items()}
    classes = {q: as_set(v) for q, v in (cfg.get("classes") or {}).items()}
    has_classes = "class_qids" in films.columns
    out = {}
    for row in films.iter_rows(named=True):
        g: set[str] = set()
        for q in row["genre_qids"] or []:
            g |= mapping.get(q, set())
        if has_classes:
            for q in row["class_qids"] or []:
                g |= classes.get(q, set())
        out[row["qid"]] = g
    return out


def top_pairs(similars: pl.DataFrame, top_n: int) -> pl.DataFrame:
    return similars.filter(pl.col("rank") <= top_n).select("qid", "similar_qid")


def jaccard(cl: CoLikes, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    both = cl.counts[a, b].astype(np.float64)
    union = cl.likes[a].astype(np.float64) + cl.likes[b] - both
    return np.divide(both, union, out=np.zeros_like(both), where=union > 0)


def co_rating(similars: pl.DataFrame, ml_ids: pl.DataFrame, cl: CoLikes, top_n: int = 10, seed: int = 0) -> dict:
    """Mean Jaccard of top-N pairs vs. random pairs for the same sources; `ml_ids` maps qid -> movieId."""
    col = cl.index()
    pos = {q: col[m] for q, m in ml_ids.iter_rows() if m in col}
    pairs = [(pos[a], pos[b]) for a, b in top_pairs(similars, top_n).iter_rows() if a in pos and b in pos]
    if not pairs:
        return {"co_rating_vs_random": 0.0, "co_rating_pairs": 0}
    a, b = (np.array(x) for x in zip(*pairs))
    top = jaccard(cl, a, b)
    rng = np.random.default_rng(seed)
    pool = np.array(sorted(set(pos.values())))
    rand_b = pool[rng.integers(0, len(pool), size=len(a))]
    clash = rand_b == a
    while clash.any():  # never pair a film with itself
        rand_b[clash] = pool[rng.integers(0, len(pool), size=int(clash.sum()))]
        clash = rand_b == a
    rand = jaccard(cl, a, rand_b)
    return {
        "co_rating_vs_random": float(top.mean() / rand.mean()) if rand.mean() > 0 else float("inf"),
        "co_rating_jaccard_top": float(top.mean()),
        "co_rating_jaccard_random": float(rand.mean()),
        "co_rating_pairs": len(a),
        "co_rating_sources": len(np.unique(a)),
    }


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
