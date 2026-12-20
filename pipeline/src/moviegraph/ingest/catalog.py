"""Ingest orchestration: candidates -> pageviews (60-day pre-filter, then 12 months) -> Wikidata details
-> Wikipedia text -> catalog.

Each stage writes Parquet under data/raw/ and is skipped when its file exists (``force`` reruns it).
HTTP responses are cached separately, so a forced rerun repeats no requests unless ``refresh`` is set.
The catalog stage keeps the ``catalog_size`` most-viewed films whose Plot has enough words and writes
data/catalog/films.parquet.
"""

from __future__ import annotations

import csv
import logging
import re
import unicodedata
from collections.abc import Callable
from datetime import date
from pathlib import Path

import polars as pl

from .. import logs
from ..fetch import CachedClient
from ..settings import CACHE, CATALOG, PIPELINE, RAW, load_config, user_agent
from . import pageviews, wikidata, wikipedia

STAGES = ["candidates", "pageviews", "wikidata", "wikipedia", "catalog"]
SPOTCHECK = PIPELINE / "evals" / "datasets" / "spotcheck_50.csv"
log = logging.getLogger("moviegraph.ingest")


def _stage(path: Path, force: bool, build: Callable[[], pl.DataFrame]) -> pl.DataFrame:
    if path.exists() and not force:
        log.info("skip %s (exists; use --force to rebuild)", path.name)
        return pl.read_parquet(path)
    df = build()
    path.parent.mkdir(parents=True, exist_ok=True)
    df.write_parquet(path)
    log.info("wrote %s: %d rows", path.relative_to(path.parents[1]), df.height)
    return df


def run(stages: list[str] | None = None, force: bool = False, refresh: bool = False) -> None:
    logs.setup("ingest")
    cfg = load_config("ingest")
    wanted = set(stages or STAGES)
    workers = cfg["http"]
    log.info("ingest config v%s; stages=%s force=%s refresh=%s", cfg["version"], sorted(wanted), force, refresh)
    client = CachedClient(user_agent(), CACHE / "http.db", refresh=refresh,
                          max_rps=float(workers.get("max_requests_per_second", 0)))
    try:
        _run(cfg, wanted, force, client, workers)
    except BaseException:
        log.exception("ingest failed")
        raise
    finally:
        log.info("network requests this run: %d, retries: %d", client.requests, client.retries)


def _run(cfg: dict, wanted: set[str], force: bool, client: CachedClient, workers: dict) -> None:

    def need(name: str) -> bool:
        return force and name in wanted

    cands_path = RAW / "candidates.parquet"
    previous = pl.read_parquet(cands_path) if cands_path.exists() else None
    cands = _stage(cands_path, need("candidates"), lambda: stable_order(
        pl.DataFrame(wikidata.candidates(client, cfg["film_classes"])), previous))

    recent = _stage(RAW / "recent_views.parquet", need("pageviews"), lambda: pl.DataFrame(pageviews.recent(
        client, cands["wikipedia_title"].to_list(), cfg["prefilter_days"], workers["pageviews_workers"])))

    top_recent = (cands.join(recent, on="wikipedia_title", how="left")
                  .sort("recent_views", descending=True, nulls_last=True).head(cfg["pageviews_top_by_recent"]))
    views = _stage(RAW / "pageviews.parquet", need("pageviews"), lambda: pl.DataFrame(pageviews.fetch(
        client, top_recent["wikipedia_title"].to_list(), cfg["pageviews_months"],
        str(cfg["pageviews_end_month"]), workers["pageviews_workers"])))

    ranked = (top_recent.join(views.select("wikipedia_title", "pageviews"), on="wikipedia_title")
              .sort("pageviews", descending=True).head(cfg["fetch_text_top_by_pageviews"]))

    details = _stage(RAW / "wikidata.parquet", need("wikidata"), lambda: pl.DataFrame(wikidata.details(
        client, ranked["qid"].to_list(), workers["wikidata_workers"], cfg["cast_top_n"])))

    def build_labels() -> pl.DataFrame:
        cols = ["class_qids", "genre_qids", "director_qids", "writer_qids", "cast_qids", "country_qids"]
        qids = {q for c in cols for row in details[c].to_list() for q in row}
        qids |= {q for row in details["series_qids"].to_list() for q in row}
        return pl.DataFrame(wikidata.labels(client, sorted(qids), workers["wikidata_workers"]),
                            schema={"qid": pl.Utf8, "label": pl.Utf8})

    _stage(RAW / "labels.parquet", need("wikidata"), build_labels)
    _stage(RAW / "series.parquet", need("wikidata"), lambda: pl.DataFrame(
        wikidata.series_info(client, sorted({q for row in details["series_qids"].to_list() for q in row}),
                             workers["wikidata_workers"]),
        schema={"qid": pl.Utf8, "class_qids": pl.List(pl.Utf8), "parent_qids": pl.List(pl.Utf8)}))

    text = _stage(RAW / "wikipedia.parquet", need("wikipedia"), lambda: pl.DataFrame(wikipedia.fetch(
        client, ranked["wikipedia_title"].to_list(), workers["wikipedia_workers"], cfg["reception_max_words"])))

    if "catalog" in wanted or not (CATALOG / "films.parquet").exists():
        films = build_catalog(ranked, details, text, cfg)
        CATALOG.mkdir(parents=True, exist_ok=True)
        films.write_parquet(CATALOG / "films.parquet")
        report(ranked, details, text, films, cfg)
        fill_spotcheck_qids(films, details)


def stable_order(new: pl.DataFrame, previous: pl.DataFrame | None) -> pl.DataFrame:
    """Keep films from the previous candidates list in their old order and append new ones (sorted by QID).

    The 60-day pre-filter requests titles in batches of 50 in list order and the HTTP cache is keyed by the
    request, so a stable order lets a rebuild reuse every unchanged batch instead of shifting all of them.
    """
    if previous is None:
        return new.sort("qid")
    pos = previous.select("qid").with_row_index("_pos")
    return (new.join(pos, on="qid", how="left")
            .sort([pl.col("_pos").is_null(), "_pos", "qid"])
            .drop("_pos"))


def released(cfg: dict) -> pl.Expr:
    """Films with a release year no later than this year; with require_release_year off, everything passes."""
    if not cfg.get("require_release_year", False):
        return pl.lit(True)
    return pl.col("year").is_not_null() & (pl.col("year") <= date.today().year)


def build_catalog(ranked: pl.DataFrame, details: pl.DataFrame, text: pl.DataFrame, cfg: dict) -> pl.DataFrame:
    films = (ranked.join(details, on="qid", how="inner")
             .join(text.filter(~pl.col("missing")).drop("missing"), on="wikipedia_title", how="inner")
             .filter(pl.col("plot_words") >= cfg["plot_min_words"])
             .filter(released(cfg))
             .sort("pageviews", descending=True)
             .head(cfg["catalog_size"]))
    return films.with_columns(
        pl.col("pageviews").cast(pl.Float64).alias("popularity"),
        ("https://en.wikipedia.org/wiki/" + pl.col("resolved_title").str.replace_all(" ", "_")).alias("wikipedia_url"),
        (pl.col("reception_words") >= cfg["reception_min_words"]).alias("has_reception"),
    )


def report(ranked, details, text, films, cfg) -> None:
    n = films.height
    log.info("--- ingest report ---")
    log.info(f"fetched text for:           {ranked.height}")
    log.info(f"missing Wikipedia text:     {text.filter(pl.col('missing')).height}")
    log.info(f"plot < {cfg['plot_min_words']} words (dropped): {text.filter(pl.col('plot_words') < cfg['plot_min_words']).height}")
    log.info(f"not released (dropped):     {details.filter(~released(cfg)).height}")
    log.info(f"catalog films:              {n}")
    if n:
        log.info(f"lowest pageviews kept:      {films['pageviews'].min():,}")
        log.info(f"reception >= {cfg['reception_min_words']} words:     {films['has_reception'].sum()} ({films['has_reception'].mean():.0%})  -> search coverage")
        log.info(f"with IMDb ID:               {films['imdb_id'].is_not_null().sum()}  -> MovieLens join")
        log.info(f"in a film series:           {(films['series_qids'].list.len() > 0).sum()}")
        log.info(f"no director / writer / cast: {(films['director_qids'].list.len() == 0).sum()} / "
              f"{(films['writer_qids'].list.len() == 0).sum()} / {(films['cast_qids'].list.len() == 0).sum()}")
        log.info(f"years:                      {films['year'].min()}-{films['year'].max()}")


def _norm(title: str) -> str:
    s = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def match_title(title: str, year: int, films: pl.DataFrame) -> str | None:
    """QID of the most popular film whose title matches (exactly, else as a prefix) within one year."""
    near = films.filter((pl.col("year") - year).abs() <= 1)
    t = _norm(title)
    for exact in (True, False):
        hits = [(r["popularity"] or 0, r["qid"]) for r in near.iter_rows(named=True)
                if r["title"] and ((_norm(r["title"]) == t) if exact else _norm(r["title"]).startswith(t + " "))]
        if hits:
            return max(hits)[1]
    return None


def fill_spotcheck_qids(films: pl.DataFrame, details: pl.DataFrame, path: Path = SPOTCHECK) -> None:
    """Fill empty qid cells in the spot-check list; report titles not found or not in the catalog."""
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    fields = list(rows[0].keys())
    in_catalog = set(films["qid"].to_list())
    pool = details.select("qid", "title", "year").join(
        films.select("qid", "popularity"), on="qid", how="left")
    missing, outside = [], []
    for r in rows:
        if not r["qid"]:
            r["qid"] = match_title(r["title"], int(r["year"]), pool) or ""
        if not r["qid"]:
            missing.append(r["title"])
        elif r["qid"] not in in_catalog:
            outside.append(r["title"])
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    log.info(f"\nspot-check: {len(rows) - len(missing)}/{len(rows)} QIDs known")
    if missing:
        log.info(f"  not matched (fill the qid by hand): {', '.join(missing)}")
    if outside:
        log.info(f"  matched but not in the catalog: {', '.join(outside)}")
