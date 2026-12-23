"""UMAP to 10 dims + HDBSCAN, two levels, soft-assign noise (spec, "Groups").

Input: the active variant's combined film vectors (features/combine.py), so groups and similars come from the same
vectors. Steps:
1. UMAP to `clusters.umap.dims` dimensions, cosine metric (`reduce`). Cached in data/clusters/<variant>/umap10.npy,
   keyed by a hash of the vectors and the settings, because UMAP is the slow step.
2. Broad level: HDBSCAN on the reduced vectors (`cluster`). Films it labels noise get the majority cluster of their
   `soft_k` nearest clustered neighbours (`soft_assign`) and are marked `soft`; the noise share is measured before.
3. Sub level: HDBSCAN again inside each broad cluster (all its members, soft ones too), with its own settings; noise
   inside a cluster is soft-assigned within it. A broad cluster too small to split is its own single sub-cluster.

IDs: broad clusters are 0..B-1, largest first; sub-clusters are numbered on from B, each with `parent_id`.
Outputs in data/clusters/<variant>/: assignments.parquet (qid, cluster_id, subcluster_id, soft, sub_soft,
probability) and clusters.parquet (cluster_id, parent_id, level, size). Measures (`measures`): broad cluster count,
noise share before soft assignment (reported, not gated), largest broad cluster share, DBCV of the broad level (hdbscan's
`validity_index`, noise excluded), and the sub-level counts.
"""

from __future__ import annotations

import hashlib
import json
import logging
from typing import Any

import numpy as np
import polars as pl

from ..settings import DATA, load_config

log = logging.getLogger("moviegraph.clusters")

CLUSTERS = DATA / "clusters"


def reduce(vectors: np.ndarray, dims: int, n_neighbors: int, min_dist: float = 0.0, metric: str = "cosine",
           seed: int = 0) -> np.ndarray:
    """UMAP projection. A fixed `seed` makes it reproducible (and single-threaded)."""
    import umap

    return umap.UMAP(n_components=dims, n_neighbors=n_neighbors, min_dist=min_dist, metric=metric,
                     random_state=seed).fit_transform(vectors).astype(np.float32)


def reduce_cached(vectors: np.ndarray, variant: str, cfg: dict[str, Any], name: str = "umap10") -> np.ndarray:
    """`reduce`, cached in data/clusters/<variant>/<name>.npy with a key of the vectors and the settings."""
    key = hashlib.sha256(vectors.tobytes() + json.dumps(cfg, sort_keys=True).encode()).hexdigest()[:16]
    out = CLUSTERS / variant
    path, keyfile = out / f"{name}.npy", out / f"{name}.key"
    if path.exists() and keyfile.exists() and keyfile.read_text() == key:
        log.info("%s: cached (%s)", name, key)
        return np.load(path)
    log.info("%s: UMAP to %d dims on %d films", name, cfg["dims"], len(vectors))
    x = reduce(vectors, cfg["dims"], cfg["n_neighbors"], cfg.get("min_dist", 0.0), cfg.get("metric", "cosine"),
               cfg.get("seed", 0))
    out.mkdir(parents=True, exist_ok=True)
    np.save(path, x)
    keyfile.write_text(key)
    return x


def cluster(x: np.ndarray, min_cluster_size: int, min_samples: int | None = None, method: str = "eom",
            epsilon: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    """HDBSCAN labels (-1 = noise) and membership probabilities."""
    import hdbscan

    h = hdbscan.HDBSCAN(min_cluster_size=min_cluster_size, min_samples=min_samples,
                        cluster_selection_method=method, cluster_selection_epsilon=epsilon)
    labels = h.fit_predict(x)
    return labels, h.probabilities_.astype(np.float32)


def soft_assign(x: np.ndarray, labels: np.ndarray, k: int = 15) -> np.ndarray:
    """Labels with noise (-1) replaced by the majority label of the `k` nearest clustered points (ties: the
    nearest of the tied). Unchanged if nothing is clustered."""
    from sklearn.neighbors import NearestNeighbors

    out = labels.copy()
    noise, core = np.where(labels < 0)[0], np.where(labels >= 0)[0]
    if not len(noise) or not len(core):
        return out
    nn = NearestNeighbors(n_neighbors=min(k, len(core))).fit(x[core])
    _, idx = nn.kneighbors(x[noise])
    for i, row in zip(noise, idx):
        votes = labels[core[row]]
        vals, counts = np.unique(votes, return_counts=True)
        best = vals[counts == counts.max()]
        out[i] = next(v for v in votes if v in best)  # nearest among the tied
    return out


def dbcv(x: np.ndarray, labels: np.ndarray) -> float:
    """DBCV (density-based cluster validity, -1 to 1) of a labelling, noise excluded; hdbscan's validity_index."""
    from hdbscan.validity import validity_index

    keep = labels >= 0
    if len(np.unique(labels[keep])) < 2:
        return float("nan")
    return float(validity_index(x[keep].astype(np.float64), labels[keep]))


def _relabel_by_size(labels: np.ndarray) -> np.ndarray:
    """Cluster labels renumbered 0.. by size, largest first; noise stays -1."""
    vals, counts = np.unique(labels[labels >= 0], return_counts=True)
    order = {v: i for i, v in enumerate(vals[np.argsort(-counts, kind="stable")])}
    return np.array([order.get(v, -1) for v in labels])


def two_level(x: np.ndarray, cfg: dict[str, Any]) -> dict[str, np.ndarray]:
    """Broad labels (raw and soft-assigned), their probabilities, and sub-cluster ids (numbered on from the
    broad count), plus whether each film's sub-cluster was soft-assigned."""
    b = cfg["broad"]
    raw, prob = cluster(x, b["min_cluster_size"], b.get("min_samples"), b.get("method", "eom"), b.get("epsilon", 0.0))
    raw = _relabel_by_size(raw)
    broad = soft_assign(x, raw, cfg.get("soft_k", 15))
    s = cfg["sub"]
    sub = np.full(len(x), -1)
    sub_soft = np.zeros(len(x), dtype=bool)
    next_id = int(broad.max()) + 1
    for c in range(int(broad.max()) + 1):
        idx = np.where(broad == c)[0]
        if len(idx) >= 2 * s["min_cluster_size"]:
            lab, _ = cluster(x[idx], s["min_cluster_size"], s.get("min_samples"), s.get("method", "eom"))
            lab = _relabel_by_size(lab)
        else:
            lab = np.full(len(idx), -1)
        if (lab < 0).all():  # too small or no structure: one sub-cluster
            lab = np.zeros(len(idx), dtype=int)
        else:
            sub_soft[idx] = lab < 0
            lab = soft_assign(x[idx], lab, cfg.get("soft_k", 15))
        sub[idx] = lab + next_id
        next_id += int(lab.max()) + 1
    return {"raw": raw, "broad": broad, "probability": prob, "sub": sub, "sub_soft": sub_soft}


def measures(x: np.ndarray, levels: dict[str, np.ndarray]) -> dict[str, Any]:
    raw, broad, sub = levels["raw"], levels["broad"], levels["sub"]
    sizes = np.bincount(broad)
    sub_sizes = np.unique(sub, return_counts=True)[1]
    return {
        "clusters_broad": len(sizes),
        "noise_share": round(float((raw < 0).mean()), 4),   # before soft assignment; reported, not gated
        "largest_cluster_share_max": round(float(sizes.max() / len(broad)), 4),
        "smallest_cluster": int(sizes.min()),
        "dbcv": round(dbcv(x, raw), 4),
        "clusters_sub": len(sub_sizes),
        "broad_split": sum(len(np.unique(sub[broad == k])) > 1 for k in range(len(sizes))),  # broad with 2+ subs
        "sub_largest": int(sub_sizes.max()),
        "sub_noise_share": round(float(levels["sub_soft"].mean()), 4),
        "sub_median_size": int(np.median(sub_sizes)),
    }


def run(variant: str | None = None) -> dict[str, Any]:
    from ..features.combine import run as combine_run

    weights = load_config("weights")
    variant = variant or weights["active_variant"]
    cfg = weights["clusters"]
    c = combine_run(variant)
    x = reduce_cached(c.vectors, variant, cfg["umap"])
    levels = two_level(x, cfg)
    m = measures(x, levels)
    out = CLUSTERS / variant
    out.mkdir(parents=True, exist_ok=True)
    pl.DataFrame({"qid": c.qids, "cluster_id": levels["broad"].astype(np.int32),
                  "subcluster_id": levels["sub"].astype(np.int32), "soft": levels["raw"] < 0,
                  "sub_soft": levels["sub_soft"], "probability": levels["probability"]}
                 ).write_parquet(out / "assignments.parquet")
    broad, sub = levels["broad"], levels["sub"]
    parent = {int(s): int(b) for s, b in zip(sub, broad)}
    rows = ([{"cluster_id": int(k), "parent_id": None, "level": "broad", "size": int(n)}
             for k, n in zip(*np.unique(broad, return_counts=True))]
            + [{"cluster_id": int(k), "parent_id": parent[int(k)], "level": "sub", "size": int(n)}
               for k, n in zip(*np.unique(sub, return_counts=True))])
    pl.DataFrame(rows, schema={"cluster_id": pl.Int32, "parent_id": pl.Int32, "level": pl.Utf8, "size": pl.Int32}
                 ).write_parquet(out / "clusters.parquet")
    (out / "measures.json").write_text(json.dumps({"variant": variant, "settings": cfg, **m}, indent=2))
    log.info("clusters %s: %s", variant, m)
    return m


def sweep(variant: str | None = None, neighbors: tuple[int, ...] = (15, 30, 50, 100),
          grid: tuple[tuple[int, int | None], ...] = ((15, None), (15, 5), (30, 1), (30, 3), (40, 3)),
          methods: tuple[str, ...] = ("eom", "leaf")) -> list[dict[str, Any]]:
    """Broad-level checks for each UMAP `n_neighbors` x (min_cluster_size, min_samples) x selection method:
    cluster count, noise share, largest share, DBCV (`validity_index`) and hdbscan's fast `relative_validity_`.
    Writes data/clusters/<variant>/sweep-<timestamp>.json. UMAP results are cached per `n_neighbors`."""
    import datetime as dt

    import hdbscan

    from ..features.combine import run as combine_run

    weights = load_config("weights")
    variant = variant or weights["active_variant"]
    base = weights["clusters"]["umap"]
    c = combine_run(variant)
    rows = []
    for nn in neighbors:
        cfg = {**base, "n_neighbors": nn}
        x = reduce_cached(c.vectors, variant, cfg, name="umap10" if nn == base["n_neighbors"] else f"umap10_nn{nn}")
        for mcs, ms in grid:
            for method in methods:
                h = hdbscan.HDBSCAN(min_cluster_size=mcs, min_samples=ms, cluster_selection_method=method,
                                    gen_min_span_tree=True).fit(x)
                lab = h.labels_
                sizes = np.bincount(lab[lab >= 0]) if (lab >= 0).any() else np.array([0])
                row = {"n_neighbors": nn, "min_cluster_size": mcs, "min_samples": ms, "method": method,
                       "clusters": int(lab.max() + 1), "noise_share": round(float((lab < 0).mean()), 4),
                       "largest_share": round(float(sizes.max() / len(lab)), 4),
                       "dbcv": round(dbcv(x, lab), 4), "relative_validity": round(float(h.relative_validity_), 4)}
                row["passes"] = bool(row["dbcv"] > 0.3 and row["largest_share"] < 0.10)  # the gated checks
                log.info("sweep %s", row)
                rows.append(row)
    path = CLUSTERS / variant / f"sweep-{dt.datetime.now():%Y%m%d-%H%M%S}.json"
    path.write_text(json.dumps(rows, indent=1))
    log.info("sweep written: %s", path)
    return rows
