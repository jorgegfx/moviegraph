"""Build per-feature blocks: plot, genre, themes, director, writer style, cast, country, era, movie doc, premise,
style.

Each block is written to data/features/<variant>/<block>.parquet as `qid` + `vector` (float32 list). A movie with no
data for a block is left out of that block's file; combine gives it a zero vector there and, with
`missing_block: redistribute`, moves that block's weight to the movie's other blocks.
Settings per block come from config/weights.yaml (`variants.<variant>.blocks.<block>`). A block's name is its builder
unless it sets `builder:`, so one builder can feed two blocks with different settings, e.g. `premise_v3` and
`premise_v5` reading two premise snapshots (`builder_of`).
"""

from __future__ import annotations

import hashlib
import logging
import re
from collections import Counter
from collections.abc import Callable
from typing import Any

import numpy as np
import polars as pl

from ..settings import CACHE, CATALOG, DATA, FEATURES, load_config
from .genres import top_level_genres

log = logging.getLogger("moviegraph.features")

EMBED_CACHE = CACHE / "embeddings"
THEMES = DATA / "llm" / "themes.parquet"  # written by `moviegraph llm-job themes`
ERA_RANGE = (1910, 2030)  # years mapped onto a quarter circle (see era_block)
DEFAULT_PLOT_MODEL = "bge_base"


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


def _frame(qids: list[str], vecs: np.ndarray, keep: np.ndarray | None = None) -> pl.DataFrame:
    """Block table; rows where `keep` is False (no data) or the vector is all zeros are left out."""
    vecs = np.asarray(vecs, dtype=np.float32)
    ok = np.linalg.norm(vecs, axis=1) > 0
    if keep is not None:
        ok &= keep
    return pl.DataFrame({"qid": [q for q, k in zip(qids, ok) if k], "vector": vecs[ok]})


def plot_block(films: pl.DataFrame, model_key: str) -> pl.DataFrame:
    """Plot section embedding. Long plots are truncated by the model (512 tokens for bge)."""
    vecs = embed(films["plot"].to_list(), model_key)
    return _frame(films["qid"].to_list(), vecs)


def genre_block(films: pl.DataFrame) -> pl.DataFrame:
    """Multi-hot over the top-level genres in config/genres.yaml."""
    cfg = load_config("genres")
    names = cfg["top_level"]
    col = {g: i for i, g in enumerate(names)}
    genres = top_level_genres(films, cfg)
    m = np.zeros((films.height, len(names)), dtype=np.float32)
    for i, q in enumerate(films["qid"].to_list()):
        for g in genres[q]:
            m[i, col[g]] = 1.0
    return _frame(films["qid"].to_list(), m)


def id_tfidf_block(docs: list[list[str]], qids: list[str], min_films: int, svd_dims: int | None,
                   label: str) -> pl.DataFrame:
    """TF-IDF over IDs (people, themes) used by at least `min_films` films, then optional SVD.

    Films with no ID left after the `min_films` filter are left out of the block. SVD is skipped when it
    would not reduce the dimensions; `svd_dims: null` keeps the exact sparse space (as a dense matrix).
    """
    from sklearn.decomposition import TruncatedSVD
    from sklearn.feature_extraction.text import TfidfVectorizer

    counts = Counter(t for d in docs for t in set(d))
    vocab = sorted(t for t, n in counts.items() if n >= min_films)
    if not vocab:
        log.warning("block %s: no ID is shared by %d films", label, min_films)
        return pl.DataFrame({"qid": [], "vector": []}, schema={"qid": pl.Utf8, "vector": pl.List(pl.Float32)})
    vec = TfidfVectorizer(analyzer=lambda d: d, vocabulary=vocab, sublinear_tf=True,
                          lowercase=False)  # IDs are QIDs; a callable analyzer never lowercases anyway
    x = vec.fit_transform(docs)
    has = np.asarray(x.getnnz(axis=1) > 0)
    if svd_dims and svd_dims < len(vocab):
        svd = TruncatedSVD(n_components=svd_dims, random_state=0)
        dense = svd.fit_transform(x).astype(np.float32)
        log.info("block %s: %d IDs (>= %d films) -> SVD %d dims, %.0f%% of variance kept, %d films covered",
                 label, len(vocab), min_films, svd_dims, 100 * svd.explained_variance_ratio_.sum(), has.sum())
    else:
        dense = x.toarray().astype(np.float32)
        log.info("block %s: %d IDs (>= %d films), no SVD, %d films covered", label, len(vocab), min_films, has.sum())
    return _frame(qids, dense, has)


def era_block(films: pl.DataFrame) -> pl.DataFrame:
    """Release year as a point on a quarter circle: same year -> cosine 1, 1910 vs 2030 -> cosine 0.

    The spec's single 0-1 number can't work as a block: every block is L2-normalized, and a one-number
    vector normalizes to 1, so every pair of films would score 1.
    """
    lo, hi = ERA_RANGE
    years = films["year"].to_numpy().astype(np.float64)
    theta = np.clip((years - lo) / (hi - lo), 0, 1) * np.pi / 2
    m = np.stack([np.cos(theta), np.sin(theta)], axis=1)
    return _frame(films["qid"].to_list(), m, ~np.isnan(years))


def writer_style_block(films: pl.DataFrame, model_key: str, exclude_self: bool = True) -> pl.DataFrame:
    """Mean plot embedding of the other films by the movie's writer(s); films whose writers have no other
    film in the catalog are left out (milestone 2 measures how many that is)."""
    plots = embed(films["plot"].to_list(), model_key)
    by_writer: dict[str, list[int]] = {}
    writers = films["writer_qids"].to_list()
    for i, ws in enumerate(writers):
        for w in set(ws or []):
            by_writer.setdefault(w, []).append(i)
    m = np.zeros_like(plots)
    for i, ws in enumerate(writers):
        others = {j for w in set(ws or []) for j in by_writer[w]}
        if exclude_self:
            others.discard(i)
        if others:
            m[i] = plots[sorted(others)].mean(axis=0)
    out = _frame(films["qid"].to_list(), m)
    log.info("block writer_style: %d of %d films have a writer with another film in the catalog (%.0f%%)",
             out.height, films.height, 100 * out.height / films.height)
    return out


def themes_block(films: pl.DataFrame, svd_dims: int | None, min_films: int = 2) -> pl.DataFrame:
    """TF-IDF over the LLM-extracted themes (data/llm/themes.parquet), then SVD."""
    if not THEMES.exists():
        raise FileNotFoundError(f"{THEMES} not found: run `moviegraph llm-job themes` first")
    themes = dict(pl.read_parquet(THEMES).select("qid", "themes").iter_rows())
    qids = films["qid"].to_list()
    docs = [themes.get(q) or [] for q in qids]
    log.info("block themes: %d of %d films have themes", sum(bool(d) for d in docs), len(qids))
    return id_tfidf_block(docs, qids, min_films, svd_dims, "themes")


def movie_doc_block(films: pl.DataFrame, variant: str, spec: dict[str, Any]) -> pl.DataFrame:
    """Embedding of the movie document (features/movie_docs.py); also writes the documents for search and publish.

    Search embeds queries with the same model (web/lib/embed.ts), so variants that search uses keep bge_small.
    """
    from . import movie_docs

    docs = movie_docs.run(variant, spec.get("premise", False), spec.get("premise_file"),
                          **{k: spec.get(k, True) for k in movie_docs.SWITCHES})
    texts = docs["doc_text"].to_list()
    movie_docs.log_truncation(texts, spec["model"])
    return _frame(docs["qid"].to_list(), embed(texts, spec["model"]))


LLM = DATA / "llm"
STYLE = re.compile(r"\s*Style: (.+?)\.?\s*$")  # premise v3 lines end with "Style: <style>." unless it is "none"


def premises(file: str | None = None) -> dict[str, str]:
    """qid -> premise line from data/llm/<file>: `premise.parquet` (the latest `llm-job premise` export) by
    default, or a frozen snapshot such as `premise-v2.parquet` (with its `.json` record) for older variants."""
    path = LLM / (file or "premise.parquet")
    if not path.exists():
        raise FileNotFoundError(f"{path} not found: run `moviegraph llm-job premise` first")
    return dict(pl.read_parquet(path).select("qid", "premise").iter_rows())


def split_style(line: str) -> tuple[str, str | None]:
    """("<Kind>. <Premise>. Tone: <tone>.", "<style>" or None) from a premise line."""
    m = STYLE.search(line)
    return (line[: m.start()].rstrip(), m.group(1).strip()) if m else (line, None)


def premise_block(films: pl.DataFrame, model_key: str, file: str | None = None) -> pl.DataFrame:
    """Embedding of the LLM premise line alone (kind, premise, tone), so its weight can be set apart from the
    rest of the movie document. The v3 style part is cut off: it has its own block (llm-findings F14)."""
    lines = premises(file)
    texts = {q: split_style(lines[q])[0] for q in films["qid"].to_list() if lines.get(q)}
    log.info("block premise: %d of %d films have a premise (%s)", len(texts), films.height, file or "premise.parquet")
    return _frame(list(texts), embed(list(texts.values()), model_key))


def style_block(films: pl.DataFrame, model_key: str, file: str | None = None) -> pl.DataFrame:
    """Embedding of the premise v3 style alone (film movement or national tradition). Kept apart from the premise
    line so its weight caps its pull: v3 names a style for nearly every film, most of them a nationality
    (llm-findings F14). Films with no style ("none") are left out, so their weight moves to their other blocks."""
    lines = premises(file)
    styles = {q: s for q in films["qid"].to_list() if lines.get(q) and (s := split_style(lines[q])[1])}
    log.info("block style: %d of %d films have a style", len(styles), films.height)
    return _frame(list(styles), embed(list(styles.values()), model_key))


def _people(films: pl.DataFrame, column: str, spec: dict[str, Any], label: str) -> pl.DataFrame:
    docs = [list(x or [])[: spec.get("top_n")] if spec.get("top_n") else list(x or []) for x in films[column].to_list()]
    return id_tfidf_block(docs, films["qid"].to_list(), spec.get("min_films", 1), spec.get("svd_dims"), label)


Builder = Callable[[pl.DataFrame, dict[str, Any], dict[str, Any], str], pl.DataFrame]

BUILDERS: dict[str, Builder] = {
    "plot": lambda films, spec, blocks, variant: plot_block(films, spec["model"]),
    "genre": lambda films, spec, blocks, variant: genre_block(films),
    "themes": lambda films, spec, blocks, variant: themes_block(films, spec.get("svd_dims"), spec.get("min_films", 2)),
    "director": lambda films, spec, blocks, variant: _people(films, "director_qids", spec, "director"),
    "cast": lambda films, spec, blocks, variant: _people(films, "cast_qids", spec, "cast"),
    "writer_style": lambda films, spec, blocks, variant: writer_style_block(
        films, spec.get("model") or blocks.get("plot", {}).get("model") or DEFAULT_PLOT_MODEL,
        spec.get("exclude_self", True)),
    "country": lambda films, spec, blocks, variant: _people(films, "country_qids", {"min_films": 2, **spec}, "country"),
    "era": lambda films, spec, blocks, variant: era_block(films),
    "movie_doc": lambda films, spec, blocks, variant: movie_doc_block(films, variant, spec),
    "premise": lambda films, spec, blocks, variant: premise_block(films, spec["model"], spec.get("premise_file")),
    "style": lambda films, spec, blocks, variant: style_block(films, spec["model"], spec.get("premise_file")),
}


def builder_of(name: str, spec: dict[str, Any]) -> str:
    """The builder a block uses: its `builder` setting, or else its name."""
    return spec.get("builder", name)


def run(variant: str | None = None) -> list[str]:
    """Build every block the variant uses; returns the block names."""
    weights = load_config("weights")
    variant = variant or weights["active_variant"]
    blocks = weights["variants"][variant]["blocks"]
    missing = [b for b, s in blocks.items() if builder_of(b, s) not in BUILDERS]
    if missing:
        raise NotImplementedError(f"variant {variant!r} needs blocks not built yet: {missing}")
    films = pl.read_parquet(CATALOG / "films.parquet")
    out = FEATURES / variant
    out.mkdir(parents=True, exist_ok=True)
    for name, spec in blocks.items():
        df = BUILDERS[builder_of(name, spec)](films, spec, blocks, variant)
        df.write_parquet(out / f"{name}.parquet")
        dims = len(df["vector"][0]) if df.height else 0
        log.info("block %-12s %d of %d movies x %d dims", name, df.height, films.height, dims)
    return list(blocks)
