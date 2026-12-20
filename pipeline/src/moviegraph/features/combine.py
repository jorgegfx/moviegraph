"""L2-normalize each block and concatenate with sqrt(weight) scaling from weights.yaml.

With unit blocks and sqrt(weight) scaling, the dot product of two movie vectors is the weighted sum of their
per-block cosines. A movie missing a block gets zeros there and, with `missing_block: redistribute`, its other
blocks' weights are scaled up proportionally so its vector stays unit length.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import polars as pl

from ..settings import CATALOG, FEATURES, load_config


@dataclass
class Combined:
    qids: list[str]
    blocks: dict[str, np.ndarray]    # block -> (n, d) unit rows, zeros where missing
    weights: np.ndarray              # (n, k) per-movie block weights after redistribution
    vectors: np.ndarray              # (n, sum d) concatenation; rows are unit length


def l2_normalize(m: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(m, axis=1, keepdims=True)
    return np.divide(m, norms, out=np.zeros_like(m), where=norms > 0)


def combine(qids: list[str], blocks: dict[str, pl.DataFrame], weights: dict[str, float],
            missing_block: str = "redistribute") -> Combined:
    index = {q: i for i, q in enumerate(qids)}
    names = list(weights)
    mats = {}
    for name in names:
        df = blocks[name].filter(pl.col("qid").is_in(qids))
        if df.is_empty():  # nobody has this block: zeros, and its weight moves to the other blocks
            mats[name] = np.zeros((len(qids), 1), dtype=np.float32)
            continue
        vecs = np.stack(df["vector"].to_numpy()).astype(np.float32)
        m = np.zeros((len(qids), vecs.shape[1]), dtype=np.float32)
        m[[index[q] for q in df["qid"]]] = vecs
        mats[name] = l2_normalize(m)
    present = np.stack([np.linalg.norm(mats[n], axis=1) > 0 for n in names], axis=1)
    w = np.array([weights[n] for n in names], dtype=np.float32)
    w = w / w.sum()
    per_movie = present * w
    if missing_block == "redistribute":
        per_movie = per_movie / np.maximum(per_movie.sum(axis=1, keepdims=True), 1e-12)
    elif missing_block != "zero":
        raise ValueError(f"missing_block must be redistribute or zero, not {missing_block!r}")
    vectors = np.concatenate([mats[n] * np.sqrt(per_movie[:, [i]]) for i, n in enumerate(names)], axis=1)
    return Combined(qids, mats, per_movie, vectors)


def run(variant: str | None = None) -> Combined:
    cfg = load_config("weights")
    variant = variant or cfg["active_variant"]
    spec = cfg["variants"][variant]["blocks"]
    qids = pl.read_parquet(CATALOG / "films.parquet")["qid"].to_list()
    blocks = {name: pl.read_parquet(FEATURES / variant / f"{name}.parquet") for name in spec}
    return combine(qids, blocks, {n: s["weight"] for n, s in spec.items()}, cfg.get("missing_block", "redistribute"))
