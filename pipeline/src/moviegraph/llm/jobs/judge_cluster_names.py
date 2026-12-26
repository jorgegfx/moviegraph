"""Builds queue items for the 'judge_cluster_name' job: the cluster-name fit check (spec eval table, >= 90%).

For each named cluster (data/clusters/<variant>/names.parquet, one item per distinct name item), the judge model
(`judge_model`, a different model from the namer) sees the name, the description and the 10 representative titles
and answers whether the name fits most of them. Item id: the name's item id plus a hash of name and description,
so a renamed cluster is judged again. Results: data/clusters/<variant>/name_fit.parquet (item_id, name, fits,
reason); `fit_share` is the raw judge share; the gate calibrates it with human labels (evals/metrics/name_labels.py `gate_value`).
"""

from __future__ import annotations

import hashlib
from typing import Any

import polars as pl

from ...settings import DATA, load_config

PROMPT = "judge_cluster_name"
OUTPUT = DATA / "clusters"


def _dir() -> Any:
    return DATA / "clusters" / load_config("weights")["active_variant"]


def build_items(films: pl.DataFrame) -> list[tuple[str, float, dict[str, Any]]]:
    names = pl.read_parquet(_dir() / "names.parquet").unique("item_id", keep="first", maintain_order=True)
    label = {q: f"{t} ({y})" if y else t for q, t, y in films.select("qid", "title", "year").iter_rows()}
    pop = {q: p or 0.0 for q, p in films.select("qid", "popularity").iter_rows()}
    items = []
    for r in names.iter_rows(named=True):
        h = hashlib.sha256(f"{r['name']}\n{r['description']}".encode()).hexdigest()[:8]
        items.append((f"{r['item_id']}:{h}", float(sum(pop.get(q, 0) for q in r["representative_qids"])),
                      {"name": r["name"], "description": r["description"],
                       "titles": "; ".join(label[q] for q in r["representative_qids"])}))
    return items


MIN_FITTING = 8  # the label rule: at least 8 of the 10 titles fit (datasets README)


def benchmark_items(films: pl.DataFrame, source: str | None = None) -> list[tuple[str, float, dict[str, Any]]]:
    """The current names; with `source` (a label CSV such as evals/datasets/cluster_name_labels.csv), only the
    labelled ones, to score a judge version against the labels without a full run (llm-findings F39)."""
    items = build_items(films)
    if source is None:
        return items
    ids = set(pl.read_csv(source, infer_schema=False)["item_id"])
    return [it for it in items if it[0] in ids]


def postprocess(data: dict[str, Any]) -> dict[str, Any]:
    if "titles_fitting" not in data:  # v1 output
        return {"fits": bool(data["fits"]), "reason": data["reason"].strip()}
    n = int(data["titles_fitting"])  # v4: the rule applied in code too, whatever the judge's own yes/no
    return {"fits": bool(data["fits"]) and n >= MIN_FITTING, "reason": data["reason"].strip(), "titles_fitting": n,
            "false_part": data["false_part"].strip()}


def export(rows: list[tuple[str, Any]]) -> pl.DataFrame:
    """name_fit.parquet: the judgements for the current names only."""
    from ...settings import CATALOG

    out = dict(rows)
    films = pl.read_parquet(CATALOG / "films.parquet")
    from ..prompts import load_prompt

    judge = load_prompt(PROMPT).fingerprint  # which judge drew a label sample (evals/metrics/name_labels.py)
    recs = [{"item_id": i, "name": inp["name"], "titles_fitting": None, "false_part": None, **out[i], "judge": judge}
            for i, _, inp in build_items(films) if i in out]
    df = pl.DataFrame(recs, schema={"item_id": pl.Utf8, "name": pl.Utf8, "fits": pl.Boolean, "reason": pl.Utf8,
                                    "titles_fitting": pl.Int8, "false_part": pl.Utf8, "judge": pl.Utf8})
    df.write_parquet(_dir() / "name_fit.parquet")
    return df


def fit_share(variant: str) -> float | None:
    path = DATA / "clusters" / variant / "name_fit.parquet"
    if not path.exists():
        return None
    df = pl.read_parquet(path)
    return round(float(df["fits"].mean()), 4) if df.height else None
