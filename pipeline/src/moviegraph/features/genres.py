"""Top-level genres per film, from config/genres.yaml: genre QIDs (P136) plus instance-of classes (P31)."""

from __future__ import annotations

import polars as pl


def top_level_genres(films: pl.DataFrame, cfg: dict) -> dict[str, set[str]]:
    """qid -> top-level genres. A mapping value is one genre or a list of them; unmapped QIDs are ignored."""
    def as_set(v) -> set[str]:
        return {v} if isinstance(v, str) else set(v)

    mapping = {q: as_set(v) for q, v in (cfg.get("mapping") or {}).items()}
    classes = {q: as_set(v) for q, v in (cfg.get("classes") or {}).items()}
    has_classes = "class_qids" in films.columns
    out = {}
    for row in films.iter_rows(named=True):
        g: set[str] = set()
        for q in row["genre_qids"] or []:
            g |= mapping.get(q, set())
        if has_classes:
            for q in row["class_qids"] or []:
                g |= classes.get(q, set())
        out[row["qid"]] = g
    return out
