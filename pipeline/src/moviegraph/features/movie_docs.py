"""Assemble movie documents (title, genres, crew, themes, reception summary, plot) for variant B and search.

One plain-text document per film, written to data/features/movie_docs.parquet (qid, doc_text,
reception_summary); the `movie_doc` feature block embeds `doc_text`, and publish copies the table into
`movie_docs` (contracts/schema.sql). The short fields come first and the plot last: bge models read at most
512 tokens, so truncation only ever cuts the end of the plot. Films without a reception summary (no Reception
section of reception_min_words) get a document without one.
"""

from __future__ import annotations

import logging
import re

import polars as pl

from ..settings import CATALOG, DATA, FEATURES, RAW, load_config

log = logging.getLogger("moviegraph.features")

THEMES = DATA / "llm" / "themes.parquet"
SUMMARIES = DATA / "llm" / "reception_summary.parquet"
OUTPUT = FEATURES / "movie_docs.parquet"
MAX_GENRES = 8
MAX_CAST = 5
MAX_TOKENS = 512  # bge-small / bge-base max sequence length


def _names(qids: list[str] | None, labels: dict[str, str], limit: int | None = None) -> list[str]:
    out: dict[str, None] = {}
    for q in qids or []:
        if labels.get(q):
            out.setdefault(labels[q])
    return list(out)[:limit]


def _genre(label: str) -> str:
    """'heist film' -> 'heist'; keeps labels like 'film noir'."""
    return re.sub(r"\s+film$", "", label.strip()) if label.strip() != "film noir" else label.strip()


def document(film: dict, labels: dict[str, str], themes: list[str] | None, summary: str | None) -> str:
    year = f" ({film['year']})" if film.get("year") is not None else ""
    lines = [f"{film['title']}{year}."]
    genres = list(dict.fromkeys(_genre(g) for g in _names(film.get("genre_qids"), labels)))[:MAX_GENRES]
    if genres:
        lines.append("Genres: " + ", ".join(genres) + ".")
    crew = []
    for key, prefix, limit in [("director_qids", "Directed by", None), ("writer_qids", "Written by", None),
                               ("cast_qids", "Starring", MAX_CAST)]:
        names = _names(film.get(key), labels, limit)
        if names:
            crew.append(f"{prefix} {', '.join(names)}.")
    if crew:
        lines.append(" ".join(crew))
    if themes:
        lines.append("Themes: " + ", ".join(themes) + ".")
    if summary:
        lines.append("Critics: " + summary)
    lines.append("Plot: " + film["plot"].strip())
    return "\n".join(lines)


def build(films: pl.DataFrame) -> pl.DataFrame:
    """qid, doc_text, reception_summary for every film; needs the themes and reception_summary LLM outputs."""
    for path, job in [(THEMES, "themes"), (SUMMARIES, "reception_summary")]:
        if not path.exists():
            raise FileNotFoundError(f"{path} not found: run `moviegraph llm-job {job}` first")
    labels = dict(pl.read_parquet(RAW / "labels.parquet").select("qid", "label").iter_rows())
    themes = dict(pl.read_parquet(THEMES).select("qid", "themes").iter_rows())
    summaries = dict(pl.read_parquet(SUMMARIES).select("qid", "summary").iter_rows())
    rows = []
    for f in films.iter_rows(named=True):
        s = summaries.get(f["qid"]) if f.get("has_reception") else None
        rows.append({"qid": f["qid"], "doc_text": document(f, labels, themes.get(f["qid"]), s), "reception_summary": s})
    df = pl.DataFrame(rows, schema={"qid": pl.Utf8, "doc_text": pl.Utf8, "reception_summary": pl.Utf8})
    missing = films.filter(pl.col("has_reception") & ~pl.col("qid").is_in(list(summaries))).height
    log.info("movie docs: %d films, %d with a reception summary, %d with a Reception section but no summary yet",
             df.height, df["reception_summary"].is_not_null().sum(), missing)
    return df


def log_truncation(texts: list[str], model_key: str) -> None:
    """How many documents the embedding model cuts off at MAX_TOKENS (only the plot's end, by construction)."""
    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(load_config("models")["embeddings"][model_key])
    lengths = [len(ids) for ids in tok(texts, add_special_tokens=True)["input_ids"]]
    over = sum(n > MAX_TOKENS for n in lengths)
    log.info("movie docs: mean %.0f tokens, %d of %d (%.0f%%) over %d and cut at the end of the plot",
             sum(lengths) / len(lengths), over, len(lengths), 100 * over / len(lengths), MAX_TOKENS)


def run() -> pl.DataFrame:
    df = build(pl.read_parquet(CATALOG / "films.parquet"))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    df.write_parquet(OUTPUT)
    return df
