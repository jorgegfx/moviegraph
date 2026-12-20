"""Record run_id, weights, model and prompt fingerprints, and eval scores in pipeline_runs.

Locally a run is a folder data/runs/<run_id>/ holding run.json (the same fields as the pipeline_runs table in
contracts/schema.sql) and reports such as the spot-check. Publish copies the record to Postgres (milestone 7).
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

from ..settings import RUNS, load_config


def new_run_id(variant: str) -> str:
    return f"{dt.datetime.now():%Y%m%d-%H%M%S}-{variant}"


def config_versions() -> dict[str, Any]:
    return {name: load_config(name).get("version") for name in ("ingest", "weights", "genres")}


def model_versions(variant: str) -> dict[str, str]:
    """Embedding models the variant's blocks use (LLM tags join in milestone 3)."""
    embeddings = load_config("models")["embeddings"]
    blocks = load_config("weights")["variants"][variant]["blocks"]
    return {f"{b}.embedding": embeddings[s["model"]] for b, s in blocks.items() if "model" in s}


def record(run_id: str, variant: str, movie_count: int, eval_scores: dict[str, Any],
           prompt_fingerprints: dict[str, str] | None = None) -> Path:
    versions = config_versions()
    row = {
        "run_id": run_id,
        "started_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "variant": variant,
        "weights_version": versions["weights"],
        "config_versions": versions,
        "model_versions": model_versions(variant),
        "prompt_fingerprints": prompt_fingerprints or {},
        "movie_count": movie_count,
        "eval_scores": eval_scores,
        "published": False,
    }
    folder = RUNS / run_id
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "run.json"
    path.write_text(json.dumps(row, indent=2), encoding="utf-8")
    return path


def runs() -> list[dict[str, Any]]:
    """Every recorded run, oldest first."""
    if not RUNS.exists():
        return []
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(RUNS.glob("*/run.json"))]
