"""Builds queue items for the 'reception_summary' job: ~80 words on tone, pacing, themes and style from the
Wikipedia Reception section (prompt llm/prompts/reception_summary.md).

Only films with `has_reception` (Reception >= reception_min_words in config/ingest.yaml) are queued; the others
get no summary, their movie document uses the plot only, and they are left out of search.
Results go to data/llm/reception_summary.parquet (qid, summary), which features/movie_docs.py reads.
"""

from __future__ import annotations

import re
from typing import Any

import polars as pl

from ...settings import DATA

PROMPT = "reception_summary"
OUTPUT = DATA / "llm" / "reception_summary.parquet"

# "Here is a summary of ...:" / "Summary:" lines some models put before the answer
_PREAMBLE = re.compile(r"^\s*(here(?: is|'s)[^\n:]*:|summary\s*:)\s*", re.IGNORECASE)
# "The pacing was not mentioned." sentences, which say nothing about the film (kept if they go on with "but ...")
_NOT_MENTIONED = re.compile(r"\b(not|never) (specifically |explicitly |directly )?(mentioned|commented on|discussed|addressed)"
                            r"|\bno (specific )?mention\b", re.IGNORECASE)


def build_items(films: pl.DataFrame) -> list[tuple[str, float, dict[str, Any]]]:
    """(qid, priority = popularity, prompt inputs) per film with a Reception section."""
    rows = films.filter(pl.col("has_reception")).select("qid", "popularity", "title", "year", "reception")
    return [(r["qid"], float(r["popularity"] or 0),
             {"title": r["title"], "year": r["year"] if r["year"] is not None else "year unknown",
              "reception_text": r["reception"]})
            for r in rows.iter_rows(named=True)]


def postprocess(text: str) -> str:
    """Drop a leading preamble, surrounding quotes, "X was not mentioned" sentences and a last sentence cut off
    by max_tokens; one paragraph."""
    text = _PREAMBLE.sub("", text.strip())
    text = re.sub(r"\s+", " ", text).strip()
    if text.startswith('"') and text.endswith('"') and text.count('"') == 2:
        text = text[1:-1].strip()
    sentences = re.split(r"(?:(?<=[.!?])|(?<=[.!?][\"\u201d']))\s+", text)
    if len(sentences) > 1 and not re.search(r"[.!?][\"\u201d']?$", sentences[-1]):
        sentences = sentences[:-1]
    text = " ".join(s for s in sentences if not (_NOT_MENTIONED.search(s) and not re.search(r"\b(but|while|though)\b", s)))
    if not text:
        raise ValueError("empty summary after postprocessing")
    return text


def export(rows: list[tuple[str, Any]]) -> pl.DataFrame:
    df = pl.DataFrame({"qid": [q for q, _ in rows], "summary": [s for _, s in rows]},
                      schema={"qid": pl.Utf8, "summary": pl.Utf8})
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    df.write_parquet(OUTPUT)
    return df
