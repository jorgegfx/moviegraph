"""Builds queue items for the 'themes' job: 8-12 themes per film from its plot (prompt llm/prompts/themes.md).

Results go to data/llm/themes.parquet (qid, themes), which the themes feature block reads.
"""

from __future__ import annotations

import re
from typing import Any

import polars as pl

from ...settings import DATA

PROMPT = "themes"
OUTPUT = DATA / "llm" / "themes.parquet"
MAX_PLOT_WORDS = 900  # keeps prompt + answer well inside the model context; most plots are shorter


def truncate_words(text: str, n: int) -> str:
    words = text.split()
    return text if len(words) <= n else " ".join(words[:n]) + " ..."


def build_items(films: pl.DataFrame) -> list[tuple[str, float, dict[str, Any]]]:
    """(qid, priority = popularity, prompt inputs) per film."""
    return [(r["qid"], float(r["popularity"] or 0), {"title": r["title"], "plot": truncate_words(r["plot"], MAX_PLOT_WORDS)})
            for r in films.select("qid", "popularity", "title", "plot").iter_rows(named=True)]


def normalize(theme: str) -> str:
    """Lowercase, hyphens as spaces ("self-discovery" = "self discovery"), single spaces, no edge punctuation."""
    return re.sub(r"[\s-]+", " ", theme.lower()).strip(" .,;:\"'")


def postprocess(data: dict[str, Any]) -> list[str]:
    """Lowercase, trim and de-duplicate, keeping the model's order."""
    out: dict[str, None] = {}
    for t in data["themes"]:
        t = normalize(t)
        if t:
            out.setdefault(t)
    return list(out)


def export(rows: list[tuple[str, Any]]) -> pl.DataFrame:
    df = pl.DataFrame({"qid": [q for q, _ in rows], "themes": [t for _, t in rows]},
                      schema={"qid": pl.Utf8, "themes": pl.List(pl.Utf8)})
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    df.write_parquet(OUTPUT)
    return df
