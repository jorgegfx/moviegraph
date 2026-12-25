"""Builds queue items for the 'judge_reason' job: the reason faithfulness check (spec eval table: >= 95% fully
supported; the judge must agree with 200 human labels >= 90%).

The judge model (`judge_model`, qwen3:8b, a different model from the writer) sees the evidence exactly as the
reason prompt saw it (`similarity.evidence.render`) and the sentence, and lists every claim the evidence does not
state. Item id: the reason's item id plus a hash of the sentence, so a rewritten reason is judged again.

Sources: a fixed random sample of the production reasons (data/llm/reasons.parquet; `reasons.judge_sample`, seed
`reasons.judge_seed`; spec Decisions 2026-12-24: judging all 40,303 with reasoning on takes about 38 h) for
`llm-job judge_reason`; or a saved reason benchmark
file for `benchmark --prompt judge_reason --source <file>` (`benchmark_items`). Results:
data/llm/reason_faithfulness.parquet (item_id, supported, unsupported_claims).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import polars as pl

from ...settings import DATA, load_config
from ...similarity.evidence import render
from .reasons import OUTPUT as REASONS

PROMPT = "judge_reason"
OUTPUT = DATA / "llm" / "reason_faithfulness.parquet"


def item(reason_item_id: str, evidence_text: str, sentence: str, priority: float = 0.0) -> tuple[str, float, dict]:
    h = hashlib.sha256(sentence.encode()).hexdigest()[:8]
    return f"{reason_item_id}:{h}", priority, {"evidence": evidence_text, "sentence": sentence}


def build_items(films: pl.DataFrame) -> list[tuple[str, float, dict[str, Any]]]:
    if not REASONS.exists():
        raise FileNotFoundError(f"{REASONS} not found: run `moviegraph llm-job reason` first")
    cfg = load_config("weights")["reasons"]
    reasons = pl.read_parquet(REASONS)
    if cfg.get("judge_sample"):
        reasons = sample(reasons, cfg["judge_sample"], cfg.get("judge_seed", 0))
    return [item(r["item_id"], render(json.loads(r["evidence"])), r["reason_text"])
            for r in reasons.iter_rows(named=True)]


def sample(reasons: pl.DataFrame, n: int, seed: int = 0) -> pl.DataFrame:
    """The n pairs with the smallest hash of "<seed>:<pair>" (the pair: the item id without its evidence hash), a
    random sample that stays put when pairs leave or join the file. A pair whose retry fails twice drops out and
    only its place is refilled, so runs stay paired (llm-findings F34). A row-based seeded sample reshuffles."""
    key = [hashlib.sha256(f"{seed}:{i.split(':')[0]}".encode()).hexdigest() for i in reasons["item_id"]]
    return reasons.with_columns(pl.Series("_key", key)).sort("_key").head(n).drop("_key")


def benchmark_items(films: pl.DataFrame, source: str | Path | None = None) -> list[tuple[str, float, dict[str, Any]]]:
    """Judge items for the valid sentences of a saved reason benchmark file (same evidence text, same sentence)."""
    if source is None:
        raise SystemExit("judge_reason benchmarks need --source <reason benchmark .jsonl>")
    rows = [json.loads(line) for line in Path(source).read_text(encoding="utf-8").splitlines()[1:]]
    return [item(r["qid"], r["inputs"]["evidence"], r["output"]) for r in rows if r.get("ok")]


def postprocess(data: dict[str, Any]) -> dict[str, Any]:
    claims = [c.strip() for c in data["unsupported_claims"] if c.strip()]
    return {"supported": bool(data["supported"]) and not claims, "unsupported_claims": claims}


def export(rows: list[tuple[str, Any]]) -> pl.DataFrame:
    """reason_faithfulness.parquet: the judgements for the current reasons only."""
    from ...settings import CATALOG

    out = dict(rows)
    current = {i for i, _, _ in build_items(pl.read_parquet(CATALOG / "films.parquet"))}
    recs = [{"item_id": i, **v} for i, v in out.items() if i in current]
    df = pl.DataFrame(recs, schema={"item_id": pl.Utf8, "supported": pl.Boolean,
                                    "unsupported_claims": pl.List(pl.Utf8)})
    df.write_parquet(OUTPUT)
    return df


def faithfulness() -> dict[str, float] | None:
    """The gate's reason_faithfulness: the 95% lower bound (Wilson) of the supported share of the judged sample
    (spec Decisions 2026-12-24), with the share and the counts."""
    if not OUTPUT.exists():
        return None
    df = pl.read_parquet(OUTPUT)
    if not df.height:
        return None
    from evals.metrics.name_labels import _wilson

    k = int(df["supported"].sum())
    lo, _ = _wilson(k, df.height)
    return {"reason_faithfulness": round(lo, 4), "reason_faithfulness_share": round(k / df.height, 4),
            "reason_faithfulness_judged": df.height}
