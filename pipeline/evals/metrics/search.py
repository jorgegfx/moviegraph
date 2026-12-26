"""The search checks (spec eval table): relevance, nDCG@10 over graded queries, and grounding, the share of returned
titles that were among the retrieved candidates. Queries: evals/datasets/search_queries.csv (`query_id`, `query`,
`relevant`: "qid:grade; qid:grade" with grades 1-3, 3 the best; unlisted films are grade 0; optional `note`).

nDCG@10: DCG = sum over the top 10 of (2^grade - 1) / log2(rank + 1), divided by the DCG of the ideal order of the
listed films. The run's value is the mean over queries. Grounding is the mean over queries of
`moviegraph.search.grounding` (1.0 in v1 by construction).
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import polars as pl

QUERIES = Path(__file__).resolve().parents[1] / "datasets" / "search_queries.csv"
# Pooled grades (2026-12-26): every film in a query's returned top 10 that the query's list did not grade, graded
# after the fact (AI grades, titles shown sorted, without rank). A blank grade (film unknown to the grader) counts 0.
# The pool is from one system; films a later change brings into the top 10 are ungraded (0) until pooled again.
POOL = QUERIES.with_name("search_pool_grades.csv")


def pooled(path: Path = POOL) -> dict[str, dict[str, int]]:
    """query_id -> {qid: grade} from the pooled-grades file; {} without it."""
    if not path.exists():
        return {}
    out: dict[str, dict[str, int]] = {}
    for r in pl.read_csv(path, infer_schema=False).iter_rows(named=True):
        if r["grade"] not in (None, ""):
            out.setdefault(r["query_id"], {})[r["qid"]] = int(r["grade"])
    return out


def grades(relevant: str | None) -> dict[str, int]:
    out = {}
    for part in (relevant or "").split(";"):
        if ":" in part:
            q, g = part.strip().rsplit(":", 1)
            out[q.strip()] = int(g)
    return out


def ndcg(results: list[str], rel: dict[str, int], k: int = 10) -> float:
    dcg = sum((2 ** rel.get(q, 0) - 1) / math.log2(i + 2) for i, q in enumerate(results[:k]))
    ideal = sorted(rel.values(), reverse=True)[:k]
    idcg = sum((2 ** g - 1) / math.log2(i + 2) for i, g in enumerate(ideal))
    return dcg / idcg if idcg else float("nan")


def scores(searcher: Any, path: Path = QUERIES, pool_path: Path = POOL) -> dict[str, Any]:
    """search_ndcg10 (the gate value: listed plus pooled grades when the pool file exists),
    search_ndcg10_listed (the lists only, a lower bound) and search_grounding, and per-query values; {} without
    the query file."""
    if not path.exists():
        return {}
    df = pl.read_csv(path, infer_schema=False)
    pool = pooled(pool_path)
    per = []
    for r in df.iter_rows(named=True):
        out = searcher.search(r["query"])
        rel = grades(r.get("relevant"))
        both = {**pool.get(r["query_id"], {}), **rel}
        per.append({"query_id": r["query_id"], "ndcg10": ndcg(out["results"], both) if both else None,
                    "ndcg10_listed": ndcg(out["results"], rel) if rel else None, "grounding": out["grounding"]})
    graded = [p["ndcg10"] for p in per if p["ndcg10"] is not None]
    listed = [p["ndcg10_listed"] for p in per if p["ndcg10_listed"] is not None]
    res: dict[str, Any] = {"search_queries": len(per), "search_queries_graded": len(graded),
                           "search_grounding": round(sum(p["grounding"] for p in per) / len(per), 4) if per else None}
    if graded:
        res["search_ndcg10"] = round(sum(graded) / len(graded), 4)
        res["search_ndcg10_listed"] = round(sum(listed) / len(listed), 4)
        res["search_ndcg10_source"] = "listed+pooled" if pool else "listed"
    res["search_per_query"] = per
    return res
