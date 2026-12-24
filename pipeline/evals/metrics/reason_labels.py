"""Human labels for the reason faithfulness judge (spec eval table: the judge agrees with 200 human labels >= 90%).

`write_sample` writes evals/datasets/reason_labels.csv from saved reason benchmark runs: every valid sentence
(200 from two runs of 100 pairs), shuffled (seed 0), with the evidence the writer saw and without any judge verdict.
The labeller fills `supported` (y or yes: every claim is stated by the evidence; n: at least one is not; n or no) and may add a
`note`. Unlike the cluster-name sample, this is not stratified by the judge's verdict, so the labels serve any
judge version: `score` joins them by `item_id` (the judge's item id: reason item id + sentence hash) to the
verdicts of one or more judge runs and reports:
- human_supported: the labeller's faithfulness share, with a Wilson 95% interval (the quantity the 95% gate is
  about);
- judge_supported, agreement (the spec's >= 90%), false_accepts (judge yes, human no), false_rejects (judge no,
  human yes), and the judge's precision and recall for "unsupported".
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

import polars as pl

from moviegraph.llm.jobs.judge_reasons import item

from .name_labels import _wilson

LABELS = Path(__file__).resolve().parents[1] / "datasets" / "reason_labels.csv"
COLUMNS = ["item_id", "film_a", "film_b", "evidence", "sentence", "supported", "note"]


def _rows(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()[1:]]


def write_sample(reason_runs: list[Path], path: Path = LABELS, seed: int = 0) -> pl.DataFrame:
    recs = []
    for run in reason_runs:
        for r in _rows(run):
            if not r.get("ok"):
                continue
            ev = r["inputs"]["evidence"]
            lines = ev.splitlines()
            recs.append({"item_id": item(r["qid"], ev, r["output"])[0], "film_a": lines[0].removeprefix("Film A: "),
                         "film_b": lines[1].removeprefix("Film B: "), "evidence": "\n".join(lines[2:]),
                         "sentence": r["output"], "supported": "", "note": ""})
    if len({r["item_id"] for r in recs}) != len(recs):
        raise ValueError("duplicate sentences across the runs")
    random.Random(seed).shuffle(recs)
    df = pl.DataFrame(recs, schema={c: pl.Utf8 for c in COLUMNS})
    df.write_csv(path, include_bom=True)  # BOM: Excel reads it as UTF-8
    return df


def judge_verdicts(judge_runs: list[Path]) -> pl.DataFrame:
    rows = [{"item_id": r["qid"], "judge": bool(r["output"]["supported"])}
            for run in judge_runs for r in _rows(run) if r.get("ok")]
    return pl.DataFrame(rows, schema={"item_id": pl.Utf8, "judge": pl.Boolean}).unique("item_id", keep="last")


def score(labels: pl.DataFrame, verdicts: pl.DataFrame) -> dict[str, Any]:
    v = labels["supported"].fill_null("").str.strip_chars().str.to_lowercase().replace({"yes": "y", "no": "n"})
    lab = labels.with_columns(v.alias("_v")).filter(pl.col("_v").is_in(["y", "n"]))
    lab = lab.with_columns((pl.col("_v") == "y").alias("human"))
    k, n = int(lab["human"].sum()), lab.height
    lo, hi = _wilson(k, n)
    out: dict[str, Any] = {"labelled": n, "human_supported": round(k / n, 4) if n else None,
                           "human_supported_low": round(lo, 4) if n else None,
                           "human_supported_high": round(hi, 4) if n else None}
    j = lab.join(verdicts, on="item_id", how="inner")
    if not j.height:
        return out | {"judged": 0}
    fa = int((j["judge"] & ~j["human"]).sum())
    fr = int((~j["judge"] & j["human"]).sum())
    tn = int((~j["judge"] & ~j["human"]).sum())  # both say unsupported
    return out | {
        "judged": j.height, "judge_supported": round(float(j["judge"].mean()), 4),
        "agreement": round(float((j["judge"] == j["human"]).mean()), 4),
        "false_accepts": fa, "false_rejects": fr,
        "unsupported_precision": round(tn / (tn + fr), 4) if tn + fr else None,
        "unsupported_recall": round(tn / (tn + fa), 4) if tn + fa else None,
    }


def check_verdicts(labels: pl.DataFrame, check: str, verdicts: pl.DataFrame | None = None) -> pl.DataFrame:
    """item_id, judge for a rule-based check on the labelled rows: `tone` (no one-film tone word,
    `llm_outputs.one_film_tone_words`), or `judge+tone` (the judge's verdict and the tone check)."""
    from .llm_outputs import one_film_tone_words

    ok = {r["item_id"]: not one_film_tone_words(r["evidence"], r["sentence"]) for r in labels.iter_rows(named=True)}
    if check == "judge+tone":
        if verdicts is None:
            raise ValueError("judge+tone needs judge verdicts")
        ok = {i: v and ok.get(i, True) for i, v in verdicts.iter_rows()}
    elif check != "tone":
        raise ValueError(f"unknown check {check!r}")
    return pl.DataFrame({"item_id": list(ok), "judge": list(ok.values())}, schema={"item_id": pl.Utf8, "judge": pl.Boolean})
