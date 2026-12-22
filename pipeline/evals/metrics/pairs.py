"""Must-include pairs: hand-picked (source, target) pairs, scored by where the target lands in the source's list.

The set is `evals/datasets/must_include_pairs.csv` (README there). Each pair names a film the source's list should
hold. Measures, per variant: recall@5 and recall@20 (share of pairs whose target ranks in the top k of the default
ranking) and found@50 (anywhere in the 50 stored candidates). A target missing from the 50 counts as a miss at
every k. The difference between two variants gets a paired bootstrap over source films (pairs of one source are
resampled together, since they share a list).
"""

from __future__ import annotations

import numpy as np
import polars as pl

KS = (5, 20, 50)


def read_pairs(path) -> pl.DataFrame:
    return pl.read_csv(path, schema_overrides={"source_year": pl.Int64, "target_year": pl.Int64,
                                               "source_qid": pl.String, "target_qid": pl.String})


def resolve(pairs: pl.DataFrame, films: pl.DataFrame, series: dict[str, str | None]) -> tuple[pl.DataFrame, list[str]]:
    """Fill source_qid and target_qid from the catalog by exact title and year; return the pairs and the problems.

    Problems: a title and year with no match or several, a QID already given that disagrees with the lookup, a
    pair of one film with itself, and a pair in one series group (series members are kept out of the lists, so
    such a target can never be found).
    """
    index: dict[tuple[str, int], list[str]] = {}
    for q, t, y in films.select("qid", "title", "year").iter_rows():
        index.setdefault((t, y), []).append(q)
    problems: list[str] = []
    out = {"source_qid": [], "target_qid": []}
    for row in pairs.iter_rows(named=True):
        for side in ("source", "target"):
            key = (row[f"{side}_title"], row[f"{side}_year"])
            hits = index.get(key, [])
            given = row[f"{side}_qid"]
            if len(hits) != 1:
                problems.append(f"{key[0]} ({key[1]}): {len(hits)} catalog matches")
            elif given and given != hits[0]:
                problems.append(f"{key[0]} ({key[1]}): given {given}, catalog {hits[0]}")
            out[f"{side}_qid"].append(hits[0] if len(hits) == 1 else given)
        s, t = out["source_qid"][-1], out["target_qid"][-1]
        if s and s == t:
            problems.append(f"{row['source_title']}: paired with itself")
        elif s and t and series.get(s) and series.get(s) == series.get(t):
            problems.append(f"{row['source_title']} -> {row['target_title']}: same series ({series[s]})")
    return pairs.with_columns(pl.Series("source_qid", out["source_qid"], dtype=pl.String),
                              pl.Series("target_qid", out["target_qid"], dtype=pl.String)), problems


def target_ranks(similars: pl.DataFrame, pairs: pl.DataFrame) -> np.ndarray:
    """Rank of each pair's target in its source's list (1 = first), or 0 if it is not among the stored candidates."""
    ranks = dict(zip(zip(similars["qid"].to_list(), similars["similar_qid"].to_list()),
                     similars["rank"].to_list(), strict=True))
    return np.array([ranks.get((s, t), 0) for s, t in pairs.select("source_qid", "target_qid").iter_rows()])


def recall(ranks: np.ndarray, k: int) -> float:
    return float(((ranks > 0) & (ranks <= k)).mean()) if len(ranks) else float("nan")


def summary(ranks: np.ndarray, pairs: pl.DataFrame, by: tuple[str, ...] = ("kind", "origin")) -> dict:
    """recall@k overall and for each value of the `by` columns, with the pair counts."""
    out: dict = {"pairs": len(ranks), **{f"recall@{k}": round(recall(ranks, k), 4) for k in KS}}
    for col in by:
        if col not in pairs.columns:
            continue
        vals = pairs[col].to_list()
        out[f"by_{col}"] = {v: {"pairs": int(sum(x == v for x in vals)),
                                **{f"recall@{k}": round(recall(ranks[[x == v for x in vals]], k), 4) for k in KS}}
                            for v in sorted(set(vals))}
    return out


def paired_bootstrap(a: np.ndarray, b: np.ndarray, sources: list[str], k: int, n_boot: int = 1000,
                     seed: int = 0) -> np.ndarray:
    """recall@k of `a` minus that of `b` on the same pairs, resampling source films with replacement."""
    groups: dict[str, list[int]] = {}
    for i, s in enumerate(sources):
        groups.setdefault(s, []).append(i)
    idx = list(groups.values())
    hit_a, hit_b = (a > 0) & (a <= k), (b > 0) & (b <= k)
    rng = np.random.default_rng(seed)
    out = np.empty(n_boot)
    for n in range(n_boot):
        rows = np.concatenate([idx[j] for j in rng.integers(0, len(idx), len(idx))])
        out[n] = hit_a[rows].mean() - hit_b[rows].mean()
    return out
