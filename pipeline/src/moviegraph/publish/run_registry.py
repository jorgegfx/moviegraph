"""Record run_id, weights, model and prompt fingerprints, and eval scores in pipeline_runs.

Locally a run is a folder data/runs/<run_id>/ holding run.json (the same fields as the pipeline_runs table in
contracts/schema.sql) and reports such as the spot-check. Publish copies the record to Postgres (milestone 7).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path
from typing import Any

from ..settings import CONFIG, DATA, RUNS, load_config

CONFIGS = ("ingest", "weights", "genres", "models")
# LLM outputs each block is built from (prompt ids). The record names the prompt and model configured now,
# which matches the stored outputs as long as the job was rerun after the last prompt or model change.
BLOCK_PROMPTS = {"themes": ["themes"], "movie_doc": ["themes", "reception_summary"], "premise": ["premise"],
                 "style": ["premise"]}


def _block_prompts(name: str, spec: dict) -> list[str]:
    """Prompt ids behind one block, by its builder (`builder:` or its name); a movie document uses the premise only
    with `premise: true`."""
    builder = spec.get("builder", name)
    return BLOCK_PROMPTS.get(builder, []) + (["premise"] if builder == "movie_doc" and spec.get("premise") else [])


def _prompts(blocks: dict[str, dict]) -> set[str]:
    """Prompt ids behind a variant's blocks."""
    return {p for b, s in blocks.items() for p in _block_prompts(b, s)}
DEFAULT_PLOT_MODEL = "bge_base"  # as in features/blocks.py


def new_run_id(variant: str) -> str:
    return f"{dt.datetime.now():%Y%m%d-%H%M%S}-{variant}"


def config_versions() -> dict[str, Any]:
    return {name: load_config(name).get("version") for name in ("ingest", "weights", "genres")}


def config_hashes() -> dict[str, str]:
    """First 16 hex digits of each config file's SHA-256, so an edit without a version bump still shows."""
    return {n: hashlib.sha256((CONFIG / f"{n}.yaml").read_bytes()).hexdigest()[:16] for n in CONFIGS}


def model_versions(variant: str) -> dict[str, str]:
    """Embedding models and LLM tags behind the variant's blocks."""
    models = load_config("models")
    embeddings, tags = models["embeddings"], models["llm"]["models"]
    blocks = load_config("weights")["variants"][variant]["blocks"]
    out = {f"{b}.embedding": embeddings[s["model"]] for b, s in blocks.items() if "model" in s}
    if "writer_style" in blocks and "model" not in blocks["writer_style"]:
        out["writer_style.embedding"] = embeddings[blocks.get("plot", {}).get("model") or DEFAULT_PLOT_MODEL]
    for pid in sorted(_prompts(blocks)):
        from ..llm import load_prompt

        out[f"{pid}.llm"] = tags[load_prompt(pid).model]
    return out


def _snapshot(premise_file: str) -> dict[str, Any]:
    """The record of a frozen premise snapshot (data/llm/<premise_file>.json)."""
    path = DATA / "llm" / Path(premise_file).with_suffix(".json")
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"fingerprint": f"unknown ({path.name} missing)"}


def _premise_fingerprint(blocks: dict[str, dict], current: str) -> str:
    """The premise output's fingerprint, per block that reads it: the snapshot's recorded one for a block with
    `premise_file`, the prompt file's (`current`) for the live premise.parquet. A blend of snapshots (B9) gets them
    all, sorted and joined with "+"."""
    fps = {_snapshot(s["premise_file"])["fingerprint"] if s.get("premise_file") else current
           for b, s in blocks.items() if "premise" in _block_prompts(b, s)}
    return "+".join(sorted(fps))


def block_prompt_fingerprints(variant: str) -> dict[str, str]:
    """Fingerprints of the prompts behind the variant's blocks: the prompt file's now, or, for a variant that
    reads a frozen premise snapshot (`premise_file`), the fingerprint recorded with the snapshot."""
    from ..llm import load_prompt

    blocks = load_config("weights")["variants"][variant]["blocks"]
    out = {pid: load_prompt(pid).fingerprint for pid in sorted(_prompts(blocks))}
    if "premise" in out:
        out["premise"] = _premise_fingerprint(blocks, out["premise"])
    return out


def record(run_id: str, variant: str, movie_count: int, eval_scores: dict[str, Any],
           prompt_fingerprints: dict[str, str] | None = None) -> Path:
    versions = config_versions()
    row = {
        "run_id": run_id,
        "started_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "variant": variant,
        "weights_version": versions["weights"],
        "config_versions": versions,
        "config_hashes": config_hashes(),
        "model_versions": model_versions(variant),
        "prompt_fingerprints": (block_prompt_fingerprints(variant) if prompt_fingerprints is None
                                else prompt_fingerprints),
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
