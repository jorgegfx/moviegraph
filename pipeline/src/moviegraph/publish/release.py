"""`moviegraph publish`: put one evaluated run live, only if the eval gate passes (`make publish` runs evals first).

Steps, each refusing on any problem:
1. The run: the latest recorded eval run of the variant (data/runs/), or the one named.
2. Checks (`problems`): every gate threshold passes on its eval_scores (evals/gate.py); the inputs the evals measured
   have not changed since the run started (same config hashes; similars, clusters, cluster names, reasons and movie
   documents no newer than the run); the site JSON is complete and was built after those inputs.
3. R2 (publish/to_r2.py): the site JSON under `<run_id>/`, then its manifest.
4. Neon (publish/to_postgres.py): the tables in one transaction, the run marked published.
5. The local run record gets published: true, published_at and cdn_prefix.

The site switches when NEXT_PUBLIC_CDN_BASE (Vercel) is set to `<R2_PUBLIC_BASE>/<run_id>` and it redeploys; Neon
switches at step 4's commit. Between the two, pages read the old JSON while search reads the new tables: the same
films, at worst with older lists, for the few minutes of a redeploy.
"""
from __future__ import annotations

import datetime as dt
import json
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..settings import DATA, FEATURES, RUNS, SIMILARS, SITE, load_config, load_env
from . import run_registry


def measured_inputs(variant: str) -> list[Path]:
    """Files the eval scores were computed from (or that hold what the site shows), for the freshness check."""
    c = DATA / "clusters" / variant
    return [SIMILARS / f"{variant}.parquet", c / "assignments.parquet", c / "clusters_table.parquet",
            DATA / "llm" / "reasons.parquet", FEATURES / variant / "movie_docs.parquet",
            FEATURES / variant / "movie_doc.parquet"]


def pick_run(variant: str, run_id: str | None = None) -> dict[str, Any]:
    runs = [r for r in run_registry.runs() if r.get("variant") == variant]
    if run_id:
        runs = [r for r in runs if r["run_id"] == run_id]
    if not runs:
        raise SystemExit(f"no recorded eval run{' ' + run_id if run_id else ''} for {variant}; run `moviegraph evals`")
    return runs[-1]


def _mtime(p: Path) -> dt.datetime:
    return dt.datetime.fromtimestamp(p.stat().st_mtime).astimezone()


def problems(record: dict[str, Any], variant: str, site: Path | None = None) -> list[str]:
    """Everything that stops this run from being published; empty means go."""
    from evals.gate import passes

    out = [f"gate: {f}" for f in passes(record.get("eval_scores") or {})[1]]
    now = run_registry.config_hashes()
    for name, h in (record.get("config_hashes") or {}).items():
        if now.get(name) != h:
            out.append(f"stale: config/{name}.yaml changed since the run; rerun `moviegraph evals`")
    started = dt.datetime.fromisoformat(record["started_at"])
    inputs = [p for p in measured_inputs(variant) if p.exists()]
    for p in measured_inputs(variant):
        if not p.exists():
            out.append(f"missing: {p.relative_to(DATA.parent).as_posix()}")
        elif _mtime(p) > started:
            out.append(f"stale: {p.relative_to(DATA.parent).as_posix()} changed after the run started; rerun `moviegraph evals`")
    site = site or SITE / variant
    n = record.get("movie_count") or 0
    for sub in ("movie", "graph"):
        have = len(list((site / sub).glob("*.json"))) if (site / sub).exists() else 0
        if have != n:
            out.append(f"site: {have} files in {sub}/, expected {n}; run `moviegraph graph` and `moviegraph site-json`")
    clusters = DATA / "clusters" / variant / "clusters_table.parquet"
    if clusters.exists():
        import polars as pl

        k = pl.read_parquet(clusters).height
        have = len(list((site / "cluster").glob("*.json"))) if (site / "cluster").exists() else 0
        if have != k:
            out.append(f"site: {have} files in cluster/, expected {k}; run `moviegraph site-json`")
    m = site / "map.json"
    if not m.exists():
        out.append("site: map.json missing; run `moviegraph graph`")
    elif inputs and _mtime(m) < max(_mtime(p) for p in inputs):
        out.append("site: map.json is older than the inputs; run `moviegraph graph` and `moviegraph site-json`")
    return out


def mark_published(run_id: str, **extra: Any) -> Path:
    path = RUNS / run_id / "run.json"
    rec = json.loads(path.read_text(encoding="utf-8"))
    rec.update(published=True, published_at=dt.datetime.now().astimezone().isoformat(timespec="seconds"), **extra)
    path.write_text(json.dumps(rec, indent=2), encoding="utf-8")
    return path


def run(variant: str | None = None, run_id: str | None = None, dry_run: bool = False,
        say: Callable[[str], None] = print) -> dict[str, Any]:
    from . import to_postgres, to_r2

    variant = variant or load_config("weights")["active_variant"]
    record = pick_run(variant, run_id)
    rid = record["run_id"]
    found = problems(record, variant)
    if found:
        raise SystemExit(f"not publishing {rid}:\n  " + "\n  ".join(found))
    say(f"{rid}: gate passes, inputs unchanged since the run, site JSON complete")
    if dry_run:
        return {"run_id": rid, "dry_run": True}
    say(f"R2: uploading data/site/{variant}/ to {to_r2.bucket()}/{rid}/ ...")
    r2 = to_r2.upload(variant, rid, progress=lambda i, n: say(f"  {i:,} / {n:,}"))
    if to_r2.manifest(rid) is None:
        raise SystemExit(f"R2: no manifest for {rid} after the upload; rerun")
    say(f"R2: {r2['files']:,} files ({r2['uploaded']:,} sent, {r2['skipped']:,} already there)")
    say("Neon: loading the tables in one transaction ...")
    db = to_postgres.load(variant, record)
    load_env()
    base = (os.environ.get("R2_PUBLIC_BASE") or "<R2_PUBLIC_BASE>").rstrip("/")
    prefix = f"{base}/{rid}"
    mark_published(rid, cdn_prefix=prefix)
    say(f"Neon: {db['movies']:,} movies, {db['similar_movies']:,} similar rows; size {db['db_size_after']} "
        f"(peak {db['db_size_peak']})")
    say(f"Next: set NEXT_PUBLIC_CDN_BASE={prefix} in Vercel and redeploy.")
    return {"run_id": rid, "r2": r2, "db": db, "cdn_base": prefix}
