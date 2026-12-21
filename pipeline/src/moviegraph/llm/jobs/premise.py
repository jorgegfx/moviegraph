"""Builds queue items for the 'premise' job: premise, kind, tone and structure per film (prompt
llm/prompts/premise.md), from the plot and the reception summary.

Added 2026-12-21 after the user's spot-check of the movie-document variant (eval-runs E9): the embedding missed
premise and tone (time loops, memory erasure, nonlinear crime, slow-burn sci-fi). The prompt forbids names,
places, nationalities and years, which also carried country and era into the lists; the model still writes some
nationality and war words (known limitation, llm-findings F13).
Results go to data/llm/premise.parquet (qid, premise text), which features/movie_docs.py and the `premise`
block read.
"""

from __future__ import annotations

import re
from typing import Any

import polars as pl

from ...settings import DATA
from .themes import truncate_words

PROMPT = "premise"
OUTPUT = DATA / "llm" / "premise.parquet"
SUMMARIES = DATA / "llm" / "reception_summary.parquet"
MAX_PLOT_WORDS = 800  # plot + summary + answer inside num_ctx 4096
NO_CRITICS = "(no critics' summary)"


def build_items(films: pl.DataFrame) -> list[tuple[str, float, dict[str, Any]]]:
    """(qid, priority = popularity, prompt inputs) per film; the critics' summary when there is one."""
    summaries = dict(pl.read_parquet(SUMMARIES).select("qid", "summary").iter_rows()) if SUMMARIES.exists() else {}
    return [(r["qid"], float(r["popularity"] or 0),
             {"title": r["title"], "plot": truncate_words(r["plot"], MAX_PLOT_WORDS),
              "critics": summaries.get(r["qid"]) or NO_CRITICS})
            for r in films.select("qid", "popularity", "title", "plot").iter_rows(named=True)]


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().rstrip(".").strip()


def postprocess(data: dict[str, Any]) -> str:
    """One text line: "<Kind>. <Premise>. Tone: <tone>." (embedded, and put in the document).

    `structure` is asked for but left out of the line: in the v2 benchmark about 12 of the 20 spot-check answers
    other than "linear" were wrong (llm-findings F13), so it would add noise to the embedding. The queue stores
    only this line, so the structure answers are not kept.
    """
    kind, premise, tone = (_clean(data[k]) for k in ("kind", "premise", "tone"))
    if not (kind and premise):
        raise ValueError("empty premise or kind")
    line = f"{kind[:1].upper()}{kind[1:]}. {premise[:1].upper()}{premise[1:]}."
    return f"{line} Tone: {tone.lower()}." if tone else line


def export(rows: list[tuple[str, Any]]) -> pl.DataFrame:
    df = pl.DataFrame({"qid": [q for q, _ in rows], "premise": [t for _, t in rows]},
                      schema={"qid": pl.Utf8, "premise": pl.Utf8})
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    df.write_parquet(OUTPUT)
    return df
