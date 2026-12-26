"""Paths, config files and .env loading shared by every step."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

PIPELINE = Path(__file__).resolve().parents[2]  # pipeline/
REPO = PIPELINE.parent
CONFIG = PIPELINE / "config"
DATA = REPO / "data"  # git-ignored
RAW = DATA / "raw"
CATALOG = DATA / "catalog"
CACHE = DATA / "cache"
FEATURES = DATA / "features"   # one Parquet per feature block: qid + vector
SIMILARS = DATA / "similars"   # one Parquet per weights variant
EVALS = DATA / "evals"         # MovieLens join and co-like counts (local only, never published)
RUNS = DATA / "runs"           # local run registry: one folder per run
GRAPH = DATA / "graph"         # one folder per variant: edges and bridges
SITE = DATA / "site"           # one folder per variant: the static JSON the site reads, synced to the CDN as is


def load_config(name: str) -> dict[str, Any]:
    return yaml.safe_load((CONFIG / f"{name}.yaml").read_text(encoding="utf-8"))


def load_env(path: Path = REPO / ".env") -> None:
    """Read KEY=VALUE lines from the repo-root .env. Variables already set in the environment win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def user_agent() -> str:
    load_env()
    ua = os.environ.get("WIKIMEDIA_USER_AGENT", "")
    if not ua or "<you>" in ua or "<contact>" in ua:
        raise SystemExit(
            "Set WIKIMEDIA_USER_AGENT in .env (copy .env.example): Wikimedia requires a descriptive "
            "User-Agent with contact details, e.g. 'moviegraph/0.1 (https://github.com/<user>/moviegraph; <email>)'."
        )
    return ua
