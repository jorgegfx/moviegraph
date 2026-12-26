"""`moviegraph evals`: score one variant's similars, write the spot-check, record the run."""

from __future__ import annotations

import json
import logging
import math
from datetime import datetime

import numpy as np
import polars as pl

from moviegraph.publish import run_registry
from moviegraph.settings import CATALOG, EVALS, PIPELINE, SIMILARS, load_config

from .gate import THRESHOLDS
from .metrics import movielens
from .metrics.pairs import recall
from .metrics.similars import (
    co_rating,
    co_rating_bootstrap,
    co_rating_seeds,
    coverage,
    genre_coherence,
    same_director,
    same_year_country,
    top_level_genres,
)

log = logging.getLogger("moviegraph.evals")

YEAR_WINDOW = 2  # year-matched co-rating baseline: random partners released within 2 years of the source
SPOTCHECK = PIPELINE / "evals" / "datasets" / "spotcheck_50.csv"


def spotcheck_report(films: pl.DataFrame, similars: pl.DataFrame, variant: str, top_n: int = 5,
                     director_rows: dict[str, list[tuple[str, float]]] | None = None, shown: int = 20) -> str:
    """Top `top_n` per spot-check title, plus the "More from this director" row when `director_rows` is given
    (built from the catalog by similarity/knn.py `director_row`, as the site will). The director row leaves out the
    main list (the top `shown`), so same-director films ranked below `top_n` but within `shown` are named with their
    rank; without that line they look missing from both (eval-runs E16, E21)."""
    names = films.select("qid", "title", "year")
    label = {q: f"{t} ({y})" for q, t, y in names.iter_rows()}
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
        below = (similars.filter((pl.col("qid") == row["qid"]) & pl.col("rank").is_between(top_n + 1, shown)
                                 & pl.col("same_director")).sort("rank")
                 if row["qid"] and "same_director" in similars.columns else similars.clear())
        if not below.is_empty():
            lines.append("")
            lines.append(f"*Same director, in the main list below the top {top_n}:* "
                         + "; ".join(f"{label[q]} #{r}" for q, r in below.select("similar_qid", "rank").iter_rows()))
        more = (director_rows or {}).get(row["qid"] or "", [])
        if more:
            lines.append("")
            lines.append("*More from this director:* " + "; ".join(f"{label[q]}, {s:.3f}" for q, s in more))
        lines.append("")
    return "\n".join(lines)


def _director_rows(films: pl.DataFrame, similars: pl.DataFrame, variant: str,
                   weights: dict) -> dict[str, list[tuple[str, float]]]:
    """Each spot-check film's director row, leaving out the films in its main list (the top `shown`, 20)."""
    from moviegraph.features.combine import run as combine_run
    from moviegraph.similarity.knn import director_row, series_groups, settings

    c = combine_run(variant)
    sim_cfg = settings(weights, variant)
    series = series_groups(films, sim_cfg)
    shown = (similars.filter(pl.col("rank") <= sim_cfg["shown"]).group_by("qid")
             .agg(pl.col("similar_qid")).rows())
    main = {q: set(s) for q, s in shown}
    return {q: director_row(c, films, series, q, exclude=main.get(q, set()))
            for q in pl.read_csv(SPOTCHECK)["qid"].drop_nulls().to_list()}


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


def cluster_scores(variant: str) -> dict:
    """The cluster checks from `moviegraph clusters` (data/clusters/<variant>/measures.json), if it has run for this
    variant: dbcv, noise_share, largest_cluster_share_max and the counts. Empty otherwise."""
    from moviegraph.clustering.umap_hdbscan import CLUSTERS

    path = CLUSTERS / variant / "measures.json"
    if not path.exists():
        return {}
    m = json.loads(path.read_text(encoding="utf-8"))
    out = {k: v for k, v in m.items() if k not in ("variant", "settings")}
    fit_path = CLUSTERS / variant / "name_fit.parquet"  # judge_cluster_name job
    if fit_path.exists():
        from .metrics.name_labels import gate_value

        out.update(gate_value(pl.read_parquet(fit_path)))  # calibrated, reported (spec Decisions 2026-12-24, 12-26)
    names_path = CLUSTERS / variant / "names.parquet"
    if names_path.exists():
        from moviegraph.settings import RAW

        from .metrics.name_claims import measures as claim_measures

        labels = dict(pl.read_parquet(RAW / "labels.parquet").select("qid", "label").iter_rows())
        c = claim_measures(pl.read_parquet(names_path), pl.read_parquet(CATALOG / "films.parquet"), labels)
        out["cluster_name_false_claims_max"] = c["name_false_claims"]  # gated (spec Decisions 2026-12-26)
        out["cluster_name_claims"] = {"names": c["names"], "with_claim": c["names_with_claim"],
                                      "false": [f"{x['name']}: {x['claim']} {x['titles']}/10" for x in c["false_claims"]]}
    from moviegraph.llm.jobs.judge_reasons import faithfulness

    out.update(faithfulness() or {})  # judged sample of the reasons, 95% lower bound (spec Decisions 2026-12-24)
    from .metrics.reason_labels import gate_agreement

    out.update(gate_agreement())  # the gated judge against the 200 human labels (spec eval table)
    from .metrics.search import QUERIES
    from .metrics.search import scores as search_scores

    if QUERIES.exists():  # the search checks, on the offline v1 search (moviegraph.search)
        from moviegraph.search import Searcher

        s = search_scores(Searcher(variant))
        s.pop("search_per_query", None)
        out.update(s)
    return out


def run(variant: str | None = None, top_n: int = 10) -> dict:
    weights = load_config("weights")
    variant = variant or weights["active_variant"]
    films = pl.read_parquet(CATALOG / "films.parquet")
    similars = pl.read_parquet(SIMILARS / f"{variant}.parquet")
    from moviegraph.similarity.knn import drop_ignored_directors, settings
    films = drop_ignored_directors(films, settings(weights, variant))  # same-director measure and director row

    ml_ids = movielens.join(films)
    log.info("MovieLens join: %d of %d catalog films", ml_ids.height, films.height)
    cl = movielens.colikes(ml_ids["movieId"].to_list())

    scores: dict = {"movielens_matched": ml_ids.height}
    scores |= co_rating(similars, ml_ids, cl, top_n)
    years = {q: y for q, y in films.select("qid", "year").iter_rows() if y is not None}
    ym = co_rating(similars, ml_ids, cl, top_n, years=years, window=YEAR_WINDOW)
    scores["co_rating_vs_year_matched"] = ym["co_rating_vs_random"]
    genres = top_level_genres(films, load_config("genres"))
    scores["films_with_genre"] = sum(bool(g) for g in genres.values())
    scores |= genre_coherence(similars, genres, top_n)
    scores |= same_director(similars, films, top_n)
    scores |= same_year_country(similars, films, top_n)
    scores |= coverage(similars, films["qid"].to_list(), weights["similars"]["shown"])
    scores |= cluster_scores(variant)
    scores = {k: (round(v, 4) if isinstance(v, float) and math.isfinite(v) else v) for k, v in scores.items()}

    run_id = run_registry.new_run_id(variant)
    path = run_registry.record(run_id, variant, films.height, scores)
    (path.parent / "spotcheck.md").write_text(
        spotcheck_report(films, similars, variant, director_rows=_director_rows(films, similars, variant, weights)),
        encoding="utf-8")

    log.info("run %s (%s)", run_id, variant)
    for k, v in scores.items():
        log.info("  %-28s %s", k, v)
    log.info("gate (checks measured so far):")
    for line in gate_lines(scores):
        log.info(line)
    log.info("spot-check: %s", path.parent / "spotcheck.md")
    return scores


def uncertainty(variants: list[str], baseline: str | None = None, seeds: int = 20, n_boot: int = 1000,
                top_n: int = 10, year_matched: bool = False) -> dict:
    """How far co_rating_vs_random can be trusted: spread over random-pair seeds 0..seeds-1, a bootstrap over
    source films (95% interval), and each variant's paired difference from `baseline`. Writes
    data/evals/co_rating_uncertainty-<timestamp>.json."""
    films = pl.read_parquet(CATALOG / "films.parquet")
    ml_ids = movielens.join(films)
    cl = movielens.colikes(ml_ids["movieId"].to_list())
    sims = {v: pl.read_parquet(SIMILARS / f"{v}.parquet") for v in {*variants, *([baseline] if baseline else [])}}
    yr = ({q: y for q, y in films.select("qid", "year").iter_rows() if y is not None} if year_matched else None)
    kw = {"years": yr, "window": YEAR_WINDOW}

    out: dict = {"seeds": seeds, "n_boot": n_boot, "top_n": top_n, "baseline": baseline,
                 "random_pairs": f"year-matched within {YEAR_WINDOW} years" if year_matched else "any film",
                 "variants": {}}
    log.info("random pairs: %s", out["random_pairs"])
    log.info("co-rating uncertainty: seeds 0..%d, %d bootstrap resamples of source films", seeds - 1, n_boot)
    for v in variants:
        by_seed = co_rating_seeds(sims[v], ml_ids, cl, range(seeds), top_n, **kw)
        boot = co_rating_bootstrap(sims[v], ml_ids, cl, n_boot, top_n, **kw)
        r = {"seed0": round(float(by_seed[0]), 4), "seed_mean": round(float(by_seed.mean()), 4),
             "seed_sd": round(float(by_seed.std(ddof=1)), 4), "seed_min": round(float(by_seed.min()), 4),
             "seed_max": round(float(by_seed.max()), 4),
             "boot_ci95": [round(float(x), 4) for x in np.percentile(boot, [2.5, 97.5])]}
        log.info("  %-20s seed 0 %.3f | seeds mean %.3f sd %.4f range %.3f-%.3f | bootstrap 95%% %.3f-%.3f",
                 v, r["seed0"], r["seed_mean"], r["seed_sd"], r["seed_min"], r["seed_max"], *r["boot_ci95"])
        if baseline and v != baseline:
            diff = co_rating_bootstrap(sims[v], ml_ids, cl, n_boot, top_n, against=sims[baseline], **kw)
            r["diff_vs_baseline_mean"] = round(float(diff.mean()), 4)
            r["diff_vs_baseline_ci95"] = [round(float(x), 4) for x in np.percentile(diff, [2.5, 97.5])]
            r["diff_vs_baseline_share_above_0"] = round(float((diff > 0).mean()), 4)
            log.info("  %-20s minus %s: %+.3f, paired bootstrap 95%% %+.3f to %+.3f, above 0 in %.1f%%",
                     "", baseline, r["diff_vs_baseline_mean"], *r["diff_vs_baseline_ci95"],
                     100 * r["diff_vs_baseline_share_above_0"])
        out["variants"][v] = r

    tag = "-year_matched" if year_matched else ""
    path = EVALS / f"co_rating_uncertainty{tag}-{datetime.now():%Y%m%d-%H%M%S}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    log.info("written: %s", path)
    return out


PAIRS = PIPELINE / "evals" / "datasets" / "must_include_pairs.csv"


def resolve_pairs(path=PAIRS, write: bool = True) -> list[str]:
    """Fill the pair set's QIDs from the catalog and check every pair (evals/metrics/pairs.py `resolve`).

    Writes the QIDs back only when there are no problems; returns the problems."""
    from moviegraph.similarity.knn import series_groups, settings

    from .metrics.pairs import read_pairs, resolve

    films = pl.read_parquet(CATALOG / "films.parquet")
    weights = load_config("weights")
    groups = series_groups(films, settings(weights, weights["active_variant"]))
    resolved, problems = resolve(read_pairs(path), films, dict(zip(films["qid"].to_list(), groups, strict=True)))
    for p in problems:
        log.warning("pair problem: %s", p)
    if write and not problems:
        resolved.write_csv(path)
        log.info("resolved %d pairs, QIDs written to %s", resolved.height, path)
    return problems


def pair_eval(variants: list[str], baseline: str | None = None, split: str = "dev", n_boot: int = 1000,
              path=PAIRS) -> dict:
    """Score each variant on the must-include pairs of one split (dev by default; test is held out until the step 3
    pick). Writes data/evals/must_include_pairs-<split>-<timestamp>.json."""
    from .metrics.pairs import KS, paired_bootstrap, read_pairs, summary, target_ranks

    pairs = read_pairs(path)
    if pairs["source_qid"].is_null().any() or pairs["target_qid"].is_null().any():
        raise SystemExit("pairs have no QIDs yet: run `moviegraph pairs --resolve` first")
    if split != "all":
        pairs = pairs.filter(pl.col("split") == split)
    sources = pairs["source_qid"].to_list()
    ranks = {v: target_ranks(pl.read_parquet(SIMILARS / f"{v}.parquet"), pairs)
             for v in {*variants, *([baseline] if baseline else [])}}
    out: dict = {"split": split, "pairs": pairs.height, "sources": len(set(sources)), "n_boot": n_boot,
                 "baseline": baseline, "variants": {}, "ranks": {}}
    log.info("must-include pairs, split %s: %d pairs from %d source films", split, pairs.height, len(set(sources)))
    for v in variants:
        r = summary(ranks[v], pairs)
        log.info("  %-28s recall@5 %.3f  recall@20 %.3f  found@50 %.3f", v, r["recall@5"], r["recall@20"],
                 r["recall@50"])
        if baseline and v != baseline:
            for k in KS[:2]:
                d = paired_bootstrap(ranks[v], ranks[baseline], sources, k, n_boot)
                r[f"diff@{k}_vs_baseline"] = round(float(recall(ranks[v], k) - recall(ranks[baseline], k)), 4)
                r[f"diff@{k}_ci95"] = [round(float(x), 4) for x in np.percentile(d, [2.5, 97.5])]
                log.info("  %-28s @%d minus %s: %+.3f, paired bootstrap 95%% %+.3f to %+.3f", "", k, baseline,
                         r[f"diff@{k}_vs_baseline"], *r[f"diff@{k}_ci95"])
        out["variants"][v] = r
        out["ranks"][v] = {f"{a} -> {b}": int(x) for a, b, x in
                           zip(pairs["source_title"], pairs["target_title"], ranks[v], strict=True)}
    path_out = EVALS / f"must_include_pairs-{split}-{datetime.now():%Y%m%d-%H%M%S}.json"
    path_out.parent.mkdir(parents=True, exist_ok=True)
    path_out.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    log.info("written: %s", path_out)
    return out
