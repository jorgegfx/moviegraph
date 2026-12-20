"""`moviegraph evals`: score one variant's similars, write the spot-check, record the run."""

from __future__ import annotations

import logging
import math

import polars as pl

from moviegraph.publish import run_registry
from moviegraph.settings import CATALOG, PIPELINE, SIMILARS, load_config

from .gate import THRESHOLDS
from .metrics import movielens
from .metrics.similars import co_rating, coverage, genre_coherence, top_level_genres

log = logging.getLogger("moviegraph.evals")

SPOTCHECK = PIPELINE / "evals" / "datasets" / "spotcheck_50.csv"


def spotcheck_report(films: pl.DataFrame, similars: pl.DataFrame, variant: str, top_n: int = 5) -> str:
    names = films.select("qid", "title", "year")
    sims = (similars.filter(pl.col("rank") <= top_n)
            .join(names.rename({"qid": "similar_qid", "title": "s_title", "year": "s_year"}), on="similar_qid"))
    lines = [f"# Spot-check: {variant}", "", "Top 5 similars per title, by eye: does each list feel right?", ""]
    for row in pl.read_csv(SPOTCHECK).iter_rows(named=True):
        lines.append(f"## {row['title']} ({row['year']})")
        lines.append(f"*Check:* {row['what_to_check']}")
        lines.append("")
        rows = sims.filter(pl.col("qid") == row["qid"]).sort("rank") if row["qid"] else sims.clear()
        if rows.is_empty():
            lines.append("- not in the catalog")
        for r in rows.iter_rows(named=True):
            lines.append(f"{r['rank']}. {r['s_title']} ({r['s_year']}), {r['score']:.3f}")
        lines.append("")
    return "\n".join(lines)


def gate_lines(scores: dict) -> list[str]:
    out = []
    for key, limit in THRESHOLDS.items():
        if key not in scores:
            out.append(f"  {key:28} not measured yet")
            continue
        value = scores[key]
        ok = value <= limit if key.endswith("_max") else value >= limit
        op = "<=" if key.endswith("_max") else ">="
        out.append(f"  {key:28} {value:8.3f}  {op} {limit:<5}  {'PASS' if ok else 'FAIL'}")
    return out


def run(variant: str | None = None, top_n: int = 10) -> dict:
    weights = load_config("weights")
    variant = variant or weights["active_variant"]
    films = pl.read_parquet(CATALOG / "films.parquet")
    similars = pl.read_parquet(SIMILARS / f"{variant}.parquet")

    ml_ids = movielens.join(films)
    log.info("MovieLens join: %d of %d catalog films", ml_ids.height, films.height)
    cl = movielens.colikes(ml_ids["movieId"].to_list())

    scores: dict = {"movielens_matched": ml_ids.height}
    scores |= co_rating(similars, ml_ids, cl, top_n)
    genres = top_level_genres(films, load_config("genres"))
    scores["films_with_genre"] = sum(bool(g) for g in genres.values())
    scores |= genre_coherence(similars, genres, top_n)
    scores |= coverage(similars, films["qid"].to_list(), weights["similars"]["shown"])
    scores = {k: (round(v, 4) if isinstance(v, float) and math.isfinite(v) else v) for k, v in scores.items()}

    run_id = run_registry.new_run_id(variant)
    path = run_registry.record(run_id, variant, films.height, scores)
    (path.parent / "spotcheck.md").write_text(spotcheck_report(films, similars, variant), encoding="utf-8")

    log.info("run %s (%s)", run_id, variant)
    for k, v in scores.items():
        log.info("  %-28s %s", k, v)
    log.info("gate (checks measured so far):")
    for line in gate_lines(scores):
        log.info(line)
    log.info("spot-check: %s", path.parent / "spotcheck.md")
    return scores
