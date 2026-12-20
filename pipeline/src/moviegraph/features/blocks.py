"""Build per-feature blocks: plot, genre, themes, director, writer style, cast, era.

Each block is written to data/features/<variant>/<block>.parquet as `qid` + `vector` (float32 list). A movie with no
data for a block is left out of that block's file; combine gives it a zero vector there.
Implemented so far: plot (milestone 1). The others arrive in milestone 2.
"""

from __future__ import annotations

import hashlib
import logging

import numpy as np
import polars as pl

from ..settings import CACHE, CATALOG, FEATURES, load_config

log = logging.getLogger("moviegraph.features")

EMBED_CACHE = CACHE / "embeddings"


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def embed(texts: list[str], model_key: str, batch_size: int = 64) -> np.ndarray:
    """Normalized passage embeddings, cached by content hash per model, so reruns embed only new or changed text."""
    model_name = load_config("models")["embeddings"][model_key]
    path = EMBED_CACHE / f"{model_key}.parquet"
    hashes = [text_hash(t) for t in texts]
    cached: dict[str, np.ndarray] = {}
    if path.exists():
        old = pl.read_parquet(path)
        if old.height:
            cached = dict(zip(old["hash"].to_list(), old["vector"].to_numpy()))
    todo = sorted({h: t for h, t in zip(hashes, texts) if h not in cached}.items())
    if todo:
        import torch
        from sentence_transformers import SentenceTransformer

        device = "cuda" if torch.cuda.is_available() else "cpu"
        log.info("embedding %d texts with %s on %s (%d cached)", len(todo), model_name, device, len(set(hashes)) - len(todo))
        model = SentenceTransformer(model_name, device=device)
        vecs = model.encode([t for _, t in todo], batch_size=batch_size, normalize_embeddings=True,
                            show_progress_bar=True, convert_to_numpy=True).astype(np.float32)
        cached.update({h: v for (h, _), v in zip(todo, vecs)})
        EMBED_CACHE.mkdir(parents=True, exist_ok=True)
        keep = sorted(cached)
        pl.DataFrame({"hash": keep, "vector": np.stack([cached[h] for h in keep])}).write_parquet(path)
    else:
        log.info("all %d texts already embedded with %s", len(texts), model_name)
    return np.stack([cached[h] for h in hashes])


def plot_block(films: pl.DataFrame, model_key: str) -> pl.DataFrame:
    """Plot section embedding. Long plots are truncated by the model (512 tokens for bge)."""
    vecs = embed(films["plot"].to_list(), model_key)
    return pl.DataFrame({"qid": films["qid"], "vector": vecs})


BUILDERS = {"plot": lambda films, spec: plot_block(films, spec["model"])}


def run(variant: str | None = None) -> list[str]:
    """Build every block the variant uses; returns the block names."""
    weights = load_config("weights")
    variant = variant or weights["active_variant"]
    blocks = weights["variants"][variant]["blocks"]
    missing = [b for b in blocks if b not in BUILDERS]
    if missing:
        raise NotImplementedError(f"variant {variant!r} needs blocks not built yet: {missing}")
    films = pl.read_parquet(CATALOG / "films.parquet")
    out = FEATURES / variant
    out.mkdir(parents=True, exist_ok=True)
    for name, spec in blocks.items():
        df = BUILDERS[name](films, spec)
        df.write_parquet(out / f"{name}.parquet")
        log.info("block %-12s %d movies x %d dims", name, df.height, len(df["vector"][0]))
    return list(blocks)
