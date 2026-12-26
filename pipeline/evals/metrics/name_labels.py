"""Human labels for the cluster-name judge (eval-runs E26): a blind sample to label, and the judge's agreement.

`write_sample` writes evals/datasets/cluster_name_labels.csv: every name the judge rejected plus `n_accepted`
random accepted ones (seed 0), shuffled, without the judge's verdict. The labeller fills `fits` (y or n) and may
add a `note`. `score` joins the labels to data/clusters/<variant>/name_fit.parquet by `item_id` and reports:
- agreement: share of labelled names where the judge and the labeller agree; with the judge's acceptance
  precision (labeller says fits | judge accepted) and the labeller's fit rate among judge rejections;
- est_fit: the labeller-corrected fit share of all judged names, stratified: accepted share × precision +
  rejected share × fit rate among rejections. Rejections are a census and acceptances a random sample, so
  est_fit is unbiased for the labeller's view; its 95% interval (Wilson on the precision, the main uncertainty)
  is reported as est_fit_low / est_fit_high.
"""

from __future__ import annotations

import math
import random
from pathlib import Path
from typing import Any

import polars as pl

LABELS = Path(__file__).resolve().parents[1] / "datasets" / "cluster_name_labels.csv"


def _wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if not n:
        return float("nan"), float("nan")
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def write_sample(fit: pl.DataFrame, names: pl.DataFrame, films: pl.DataFrame, n_accepted: int = 32,
                 path: Path = LABELS, seed: int = 0) -> pl.DataFrame:
    """fit: name_fit.parquet; names: names.parquet. Writes the blind CSV and returns it."""
    label = {q: f"{t} ({y})" if y else t for q, t, y in films.select("qid", "title", "year").iter_rows()}
    info = {r["item_id"]: r for r in names.unique("item_id", keep="first").iter_rows(named=True)}
    rows = fit.to_dicts()
    rejected = [r for r in rows if not r["fits"]]
    accepted = [r for r in rows if r["fits"]]
    rng = random.Random(seed)
    pick = rejected + rng.sample(accepted, min(n_accepted, len(accepted)))
    rng.shuffle(pick)
    out = []
    for r in pick:
        n = info[r["item_id"].rsplit(":", 1)[0]]
        out.append({"item_id": r["item_id"], "level": n["level"], "name": n["name"], "description": n["description"],
                    "titles": "; ".join(label[q] for q in n["representative_qids"]), "fits": "", "note": "",
                    "sampled_by": r.get("judge") or ""})
    df = pl.DataFrame(out)
    df.write_csv(path, include_bom=True)
    return df


def score(labels: pl.DataFrame, fit: pl.DataFrame) -> dict[str, Any]:
    """labels: the filled CSV (fits y/n); fit: name_fit.parquet (all judged names)."""
    lab = labels.filter(pl.col("fits").cast(pl.Utf8).str.strip_chars().str.to_lowercase().is_in(["y", "n"]))
    lab = lab.with_columns((pl.col("fits").str.strip_chars().str.to_lowercase() == "y").alias("human"))
    j = lab.join(fit.select("item_id", pl.col("fits").alias("judge")), on="item_id", how="inner")
    acc, rej = j.filter(pl.col("judge")), j.filter(~pl.col("judge"))
    prec_k, prec_n = int(acc["human"].sum()), acc.height
    rej_k, rej_n = int(rej["human"].sum()), rej.height
    p_acc = float(fit["fits"].mean())
    prec = prec_k / prec_n if prec_n else float("nan")
    rej_fit = rej_k / rej_n if rej_n else float("nan")
    lo, hi = _wilson(prec_k, prec_n)
    return {
        "labelled": j.height, "judged": fit.height, "judge_fit": round(p_acc, 4),
        "agreement": round(float((j["human"] == j["judge"]).mean()), 4) if j.height else None,
        "precision": round(prec, 4), "accepted_labelled": prec_n,
        "fit_among_rejected": round(rej_fit, 4), "rejected_labelled": rej_n,
        "est_fit": round(p_acc * prec + (1 - p_acc) * rej_fit, 4),
        "est_fit_low": round(p_acc * lo + (1 - p_acc) * rej_fit, 4),
        "est_fit_high": round(p_acc * hi + (1 - p_acc) * rej_fit, 4),
    }


def gate_value(fit: pl.DataFrame, path: Path = LABELS) -> dict[str, Any]:
    """The gate's cluster_name_fit (spec Decisions 2026-12-24): the 95% lower bound of the calibrated fit share when
    every labelled row matches a currently judged name and both strata are labelled; otherwise the raw judge share.
    Returns cluster_name_fit, cluster_name_fit_judge, cluster_name_fit_source and the calibration fields."""
    raw = round(float(fit["fits"].mean()), 4)
    # no calibrated value, no `cluster_name_fit`: the gate reports it missing and fails (spec Decisions 2026-12-24
    # gates on the calibrated value; the raw judge share passed with a blank label sheet, 2026-12-26)
    out: dict[str, Any] = {"cluster_name_fit_judge": raw, "cluster_name_fit_source": "uncalibrated"}
    if not path.exists():
        return out
    labels = pl.read_csv(path, infer_schema=False)
    filled = labels.filter(pl.col("fits").fill_null("").str.strip_chars().str.to_lowercase().is_in(["y", "n"]))
    if filled.height == 0:
        return out
    s = score(labels, fit)
    stale = s["labelled"] < filled.height  # some labels belong to names that are no longer current
    # the sample is stratified on one judge's verdicts (all its rejections + some acceptances), so the estimate holds
    # only for that judge: labels drawn on another judge are stale (eval-runs E35)
    drawn = set(labels["sampled_by"].fill_null("").to_list()) - {""} if "sampled_by" in labels.columns else set()
    current = set(fit["judge"].drop_nulls().to_list()) if "judge" in fit.columns else set()
    if drawn and current and drawn != current:
        stale = True
    s["sampled_by"] = sorted(drawn)
    out["cluster_name_labels"] = {**s, "stale": stale}
    if stale or not s["accepted_labelled"] or (s["rejected_labelled"] == 0 and s["judge_fit"] < 1):
        return out
    out["cluster_name_fit"] = s["est_fit_low"]
    out["cluster_name_fit_source"] = "calibrated_low95"
    return out
