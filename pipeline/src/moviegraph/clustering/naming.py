"""The published `clusters` table (contracts/schema.sql, spec "Data model"): one row per broad and sub-cluster.

Joins the cluster structure (`clusters.parquet`, from `moviegraph clusters`) with the names (`names.parquet`, from
`moviegraph llm-job cluster_name`; the naming job itself is `llm/jobs/cluster_names.py`) and checks that they belong
to the same clustering before writing `data/clusters/<variant>/clusters_table.parquet`:

- cluster_id, parent_id: one id space for both levels (broad 0..B-1, sub from B on); parent_id is null for broad.
- name, description: the LLM name for the cluster's current members (an unsplit broad cluster and its only
  sub-cluster share one name).
- size: members after soft assignment of noise, so every film counts once per level.
- top_keywords: the themes given to the namer, ranked by TF-IDF over films (at most 10, each held by >= 5% of
  members).
- representative_qids: the 10 most popular members, core (non-soft) members first; the titles the namer and the
  name-fit judge saw.
"""

from __future__ import annotations

import polars as pl

from ..settings import DATA, load_config

COLUMNS = ["cluster_id", "parent_id", "name", "description", "size", "top_keywords", "representative_qids"]
SCHEMA = {"cluster_id": pl.Int32, "parent_id": pl.Int32, "name": pl.Utf8, "description": pl.Utf8,
          "size": pl.Int32, "top_keywords": pl.List(pl.Utf8), "representative_qids": pl.List(pl.Utf8)}
N_REPRESENTATIVES = 10


def build(clusters: pl.DataFrame, names: pl.DataFrame, assignments: pl.DataFrame) -> pl.DataFrame:
    """The table, after checking that the names describe the current clusters. Raises ValueError on a mismatch."""
    problems: list[str] = []
    ids = clusters["cluster_id"]
    if ids.n_unique() != clusters.height:
        problems.append("duplicate cluster_id in clusters.parquet")
    missing = set(ids) - set(names["cluster_id"])
    extra = set(names["cluster_id"]) - set(ids)
    if missing:
        problems.append(f"{len(missing)} clusters have no name (run `moviegraph llm-job cluster_name`): "
                        f"{sorted(missing)[:10]}")
    if extra:
        problems.append(f"{len(extra)} named clusters are not in clusters.parquet: {sorted(extra)[:10]}")

    current: dict[int, set[str]] = {}
    for col in ("cluster_id", "subcluster_id"):
        for c, qs in assignments.group_by(col).agg(pl.col("qid")).iter_rows():
            current[c] = set(qs)
    stale = [c for c, m in names.select("cluster_id", "members").iter_rows() if set(m) != current.get(c, set())]
    if stale:
        problems.append(f"{len(stale)} names were made for other members (rerun `moviegraph llm-job cluster_name`): "
                        f"{stale[:10]}")

    broad = set(clusters.filter(pl.col("level") == "broad")["cluster_id"])
    bad_parent = clusters.filter((pl.col("level") == "sub") & ~pl.col("parent_id").is_in(list(broad)))
    if bad_parent.height or clusters.filter((pl.col("level") == "broad") & pl.col("parent_id").is_not_null()).height:
        problems.append("parent_id must be null for broad clusters and a broad cluster_id for sub-clusters")
    if problems:
        raise ValueError("clusters table: " + "; ".join(problems))

    df = (clusters.select("cluster_id", "parent_id", "size")
          .join(names.select("cluster_id", "name", "description", pl.col("top_themes").alias("top_keywords"),
                             pl.col("representative_qids").list.head(N_REPRESENTATIVES)), on="cluster_id")
          .select(COLUMNS).cast(SCHEMA).sort("cluster_id"))
    sizes = {c: len(m) for c, m in current.items()}
    wrong = [c for c, s in df.select("cluster_id", "size").iter_rows() if sizes.get(c) != s]
    empty = df.filter((pl.col("name").fill_null("").str.strip_chars() == "")
                      | (pl.col("top_keywords").list.len() == 0) | (pl.col("representative_qids").list.len() == 0))
    if wrong or empty.height:
        raise ValueError(f"clusters table: sizes differ from assignments for {wrong[:10]}; "
                         f"{empty.height} rows lack a name, keywords or representatives")
    return df


def run(variant: str | None = None) -> pl.DataFrame:
    variant = variant or load_config("weights")["active_variant"]
    d = DATA / "clusters" / variant
    df = build(pl.read_parquet(d / "clusters.parquet"), pl.read_parquet(d / "names.parquet"),
               pl.read_parquet(d / "assignments.parquet"))
    df.write_parquet(d / "clusters_table.parquet")
    return df
