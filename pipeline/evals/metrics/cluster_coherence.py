"""How coherent the titles a cluster is shown by are, in the active variant's combined film vectors (the vectors the
clusters come from). The test of llm-findings F43's reading: are clusters whose name was labelled `n` ones whose 10
representative titles (the most popular core members, cluster_names.plan) are mixed?

Measures per cluster, on L2-normalized vectors:
- `rep_centroid`: mean cosine of the 10 representatives to the centroid of all members (primary, fixed before
  looking at the labels);
- `rep_pairwise`: mean cosine between pairs of representatives;
- `member_centroid`: the same as `rep_centroid` over all members, for scale;
- `rep_soft`: share of the representatives that were soft-assigned (noise at that level);
- `rep_probability`: mean HDBSCAN membership probability of the representatives (broad level only).
"""

from __future__ import annotations

from typing import Any

import numpy as np


def normalize(x: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(x, axis=1, keepdims=True)
    return x / np.where(n == 0, 1, n)


def coherence(vectors: np.ndarray, index: dict[str, int], members: list[str], reps: list[str]) -> dict[str, float]:
    """`vectors` normalized row-wise; `index` qid -> row."""
    m = vectors[[index[q] for q in members if q in index]]
    r = vectors[[index[q] for q in reps if q in index]]
    c = m.mean(axis=0)
    c = c / (np.linalg.norm(c) or 1)
    pair = r @ r.T
    k = len(r)
    return {"rep_centroid": float((r @ c).mean()), "member_centroid": float((m @ c).mean()),
            "rep_pairwise": float((pair.sum() - k) / (k * (k - 1))) if k > 1 else float("nan")}


def auc(pos: list[float], neg: list[float]) -> float:
    """P(a `pos` value > a `neg` value), ties half: 0.5 is no separation."""
    return sum((a > b) + 0.5 * (a == b) for a in pos for b in neg) / (len(pos) * len(neg))


def load(variant: str | None = None) -> tuple[np.ndarray, dict[str, int], Any]:
    """Normalized combined vectors, qid -> row, and the assignments table."""
    import polars as pl

    from moviegraph.features.combine import run as combine_run
    from moviegraph.settings import DATA, load_config

    variant = variant or load_config("weights")["active_variant"]
    c = combine_run(variant)
    a = pl.read_parquet(DATA / "clusters" / variant / "assignments.parquet")
    return normalize(np.asarray(c.vectors, dtype=np.float32)), {q: i for i, q in enumerate(c.qids)}, a


def representatives(qids: list[str], soft: dict[str, bool], pop: dict[str, float], n: int = 10) -> list[str]:
    """The `n` most popular core members, soft ones filling in: the rule of cluster_names.plan."""
    core = sorted((q for q in qids if not soft[q]), key=lambda q: -pop.get(q, 0))
    rest = sorted((q for q in qids if soft[q]), key=lambda q: -pop.get(q, 0))
    return (core + rest)[:n]


def sweep_sub(settings: list[dict[str, Any]], variant: str | None = None) -> list[dict[str, Any]]:
    """For each sub-level setting (a `clusters.sub` dict of weights.yaml), recluster the sub level on the cached
    UMAP (the broad level is unchanged) and report the named clusters' `rep_pairwise` (size-independent, unlike
    `rep_centroid`, which counts the titles in their own centroid): its quartiles and the share at or above the
    current clustering's 78th percentile (the share of clusters F44 found as tight as those whose names all fit),
    with cluster counts and sizes. A named cluster is a broad cluster plus each sub-cluster of a split one."""
    import polars as pl

    from moviegraph.clustering.umap_hdbscan import reduce_cached, two_level
    from moviegraph.features.combine import run as combine_run
    from moviegraph.settings import CATALOG, load_config

    weights = load_config("weights")
    variant = variant or weights["active_variant"]
    cfg = weights["clusters"]
    c = combine_run(variant)
    x = reduce_cached(c.vectors, variant, cfg["umap"])
    vec = normalize(np.asarray(c.vectors, dtype=np.float32))
    idx = {q: i for i, q in enumerate(c.qids)}
    pop = {q: p or 0.0 for q, p in pl.read_parquet(CATALOG / "films.parquet").select("qid", "popularity").iter_rows()}
    out, cut = [], None
    for s in settings:
        lv = two_level(x, cfg | {"sub": s})
        broad, sub = lv["broad"], lv["sub"]
        raw_soft = dict(zip(c.qids, (lv["raw"] < 0).tolist()))
        sub_soft = dict(zip(c.qids, lv["sub_soft"].tolist()))
        groups: list[tuple[str, list[str], dict[str, bool]]] = []
        for b in np.unique(broad):
            m = np.where(broad == b)[0]
            groups.append(("broad", [c.qids[i] for i in m], raw_soft))
            subs = np.unique(sub[m])
            if len(subs) > 1:
                groups += [("sub", [c.qids[i] for i in np.where(sub == k)[0]], sub_soft) for k in subs]
        scores = {lvl: [] for lvl in ("broad", "sub")}
        for lvl, qs, soft in groups:
            r = representatives(qs, soft, pop)
            scores[lvl].append(coherence(vec, idx, qs, r)["rep_pairwise"])
        allv = np.array(scores["broad"] + scores["sub"])
        if cut is None:
            cut = float(np.quantile(allv, 0.78))
        sizes = np.array([len(g[1]) for g in groups if g[0] == "sub"]) if scores["sub"] else np.array([0])
        out.append({"setting": s, "named": len(allv), "broad": len(scores["broad"]), "sub": len(scores["sub"]),
                    "split_broad": int(sum(len(np.unique(sub[broad == b])) > 1 for b in np.unique(broad))),
                    "sub_size_median": int(np.median(sizes)), "sub_size_min": int(sizes.min()),
                    "sub_soft_share": round(float(lv["sub_soft"].mean()), 3),
                    "pairwise_quartiles": [round(float(q), 3) for q in np.quantile(allv, [0.25, 0.5, 0.75])],
                    "sub_pairwise_median": round(float(np.median(scores["sub"])), 3) if scores["sub"] else None,
                    "tight_cut": round(cut, 3), "tight_share": round(float((allv >= cut).mean()), 3),
                    "tight_share_sub": round(float((np.array(scores["sub"]) >= cut).mean()), 3) if scores["sub"] else None})
    return out
