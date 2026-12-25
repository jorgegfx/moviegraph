"""Builds queue items for the 'reason' job (prompt llm/prompts/reason.md): one sentence per similar pair, citing only
its evidence (similarity/evidence.py, run by `moviegraph evidence`).

Items: each of the `reasons.catalog_top_n` most popular films' top `reasons.llm_top_n` similars, as unordered pairs:
a pair in both films' top lists gets one sentence ("Both ..."), so B9's 50,000 directed pairs need 40,303 items.
The evidence comes from the direction where the pair ranks higher. Item id: "<qid>|<qid>:<hash of the evidence>",
so changing the evidence (e.g. `reasons.block_rank`) re-queues the pair. Priority: the more popular film's
popularity. Pairs that share nothing (`evidence.has_shared`) get no item since reason v6 (eval-runs E28); the
benchmark keeps them (`benchmark_items`) so its seeded sample stays the same 200 pairs as earlier versions.
Results: data/llm/reasons.parquet (source, target, item_id, reason_text, evidence).
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

import polars as pl

from ...settings import DATA, load_config
from ...similarity import evidence as ev

PROMPT = "reason"
OUTPUT = DATA / "llm" / "reasons.parquet"


def pairs(films: pl.DataFrame) -> list[dict[str, Any]]:
    """One record per unordered pair: source < target, the evidence JSON, and the more popular film's popularity."""
    weights = load_config("weights")
    variant, cfg = weights["active_variant"], weights["reasons"]
    path = ev.path(variant)
    if not path.exists():
        raise FileNotFoundError(f"{path} not found: run `moviegraph evidence` first")
    pop = films.select("qid", pl.col("popularity").fill_null(0.0))
    top = pop.sort("popularity", descending=True).head(cfg["catalog_top_n"])["qid"]
    e = (pl.read_parquet(path).filter((pl.col("rank") <= cfg["llm_top_n"]) & pl.col("qid").is_in(top))
         .join(pop, on="qid"))
    e = (e.with_columns(pl.min_horizontal("qid", "similar_qid").alias("source"),
                        pl.max_horizontal("qid", "similar_qid").alias("target"))
         .sort(["rank", "popularity"], descending=[False, True])
         .group_by("source", "target", maintain_order=True)
         .agg(pl.col("evidence").first(), pl.col("popularity").max()))
    out = []
    for r in e.iter_rows(named=True):
        text = ev.render(json.loads(r["evidence"]))
        h = hashlib.sha256(text.encode()).hexdigest()[:8]
        out.append(r | {"item_id": f"{r['source']}|{r['target']}:{h}", "text": text,
                        "shared": ev.has_shared(json.loads(r["evidence"]))})
    return out


def build_items(films: pl.DataFrame) -> list[tuple[str, float, dict[str, Any]]]:
    return [(p["item_id"], float(p["popularity"]), {"evidence": p["text"]}) for p in pairs(films) if p["shared"]]


def benchmark_items(films: pl.DataFrame) -> list[tuple[str, float, dict[str, Any]]]:
    return [(p["item_id"], float(p["popularity"]), {"evidence": p["text"]}) for p in pairs(films)]


def postprocess(text: str) -> str:
    """First line, without surrounding quotes or a "Sentence:" style prefix. Length is measured, not enforced."""
    line = next((ln for ln in text.strip().splitlines() if ln.strip()), "").strip()
    line = re.sub(r"^(sentence|answer|reason)\s*:\s*", "", line, flags=re.IGNORECASE).strip().strip('"\u201c\u201d').strip()
    if not line:
        raise ValueError("empty reason")
    return line


def export(rows: list[tuple[str, Any]]) -> pl.DataFrame:
    from ...settings import CATALOG

    out = dict(rows)
    recs = [{"source": p["source"], "target": p["target"], "item_id": p["item_id"], "reason_text": out[p["item_id"]],
             "evidence": p["evidence"]}
            for p in pairs(pl.read_parquet(CATALOG / "films.parquet")) if p["item_id"] in out]
    df = pl.DataFrame(recs, schema={"source": pl.Utf8, "target": pl.Utf8, "item_id": pl.Utf8,
                                    "reason_text": pl.Utf8, "evidence": pl.Utf8})
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    df.write_parquet(OUTPUT)
    return df
