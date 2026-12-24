"""Single entry point the Makefile calls."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from .llm import list_prompts, load_prompt

app = typer.Typer(no_args_is_help=True)
ROOT = Path(__file__).resolve().parents[2]  # pipeline/
CONFIG = ROOT / "config"


@app.command()
def prompts() -> None:
    """List prompts with version and fingerprint (validates every prompt file)."""
    for pid in list_prompts():
        p = load_prompt(pid)
        typer.echo(f"{p.id:22} v{p.version}  {p.fingerprint}  model={p.model}  output={p.output}")


Model = Annotated[str | None, typer.Option(help="Ollama tag to use instead of config/models.yaml (e.g. qwen3:8b).")]


@app.command("llm-job")
def llm_job(job: str, hours: float = 1.5, model: Model = None) -> None:
    """Run one LLM job from the work queue for up to HOURS (resumable), then export its results."""
    from .llm import runner
    from .logs import setup

    setup(f"llm-{job}")
    runner.run_job(job, hours, model)


@app.command()
def benchmark(prompt: str = "themes", n: int = 100, model: Model = None,
              spotcheck: Annotated[bool, typer.Option(help="Use the 50 spot-check films instead of a random sample.")] = False,
              ) -> None:
    """Time N calls of one prompt on a random sample; saves outputs to data/llm/benchmarks/ for review."""
    from .llm import runner
    from .logs import setup

    setup(f"benchmark-{prompt}")
    runner.benchmark(prompt, n, model, spotcheck=spotcheck)


@app.command("bench-report")
def bench_report(files: Annotated[list[Path] | None, typer.Argument(
        help="Benchmark files (default: every file in data/llm/benchmarks/, oldest first).")] = None) -> None:
    """Recompute the automatic measures of saved benchmark runs (evals/metrics/llm_outputs.py) as Markdown tables."""
    import polars as pl

    from evals.metrics import llm_outputs as m

    from .llm.runner import BENCHMARKS
    from .settings import CATALOG

    paths = files or sorted(BENCHMARKS.glob("*.jsonl"), key=lambda p: p.stem.rsplit("-", 2)[-2:])
    sources: dict[str, str] = {}
    comedies: set[str] | None = None  # catalog films with comedy among their top-level genres (Wikidata)
    tables: dict[str, list[dict]] = {}
    for path in paths:
        summary, rows = m.load_run(path)
        if summary["prompt"] == "reception_summary":
            if not sources:
                sources = dict(pl.read_parquet(CATALOG / "films.parquet").select("qid", "reception").iter_rows())
            measures = m.summary_measures(rows, sources)
        elif summary["prompt"] == "themes":
            measures = m.themes_measures(rows)
        elif summary["prompt"] == "premise":
            if comedies is None:
                from evals.metrics.similars import top_level_genres

                from .settings import load_config
                films = pl.read_parquet(CATALOG / "films.parquet")
                comedies = {q for q, g in top_level_genres(films, load_config("genres")).items() if "comedy" in g}
            measures = m.premise_measures(rows, comedies)
        elif summary["prompt"] == "cluster_name" and any(r.get("inputs") for r in rows):
            measures = {"valid": sum(bool(r.get("ok")) for r in rows), **m.cluster_name_measures(m.cluster_name_rows(rows))}
        else:
            measures = {"items": len(rows), "valid": sum(bool(r.get("ok")) for r in rows)}
        tables.setdefault(summary["prompt"], []).append(
            {"file": path.name, "model": summary["model"], "v": summary["version"], "per_hour": summary["per_hour"],
             "hit_limit": summary["hit_token_limit"], **measures})
    for prompt, rows in tables.items():
        cols = list(dict.fromkeys(c for r in rows for c in r))  # versions may add measures (premise v3: style)
        typer.echo(f"\n### {prompt}\n\n| " + " | ".join(cols) + " |\n|" + " --- |" * len(cols))
        for r in rows:
            typer.echo("| " + " | ".join(str(r.get(c, "")) for c in cols) + " |")


@app.command()
def ingest(
    stage: Annotated[list[str] | None, typer.Option(
        help="Only these stages: candidates, pageviews, wikidata, wikipedia, catalog.")] = None,
    force: Annotated[bool, typer.Option(help="Rebuild the stages' Parquet files even if they exist.")] = False,
    refresh: Annotated[bool, typer.Option(help="Ignore the HTTP cache and fetch again (monthly refresh).")] = False,
) -> None:
    """Wikidata + Wikipedia -> data/raw/*.parquet -> data/catalog/films.parquet."""
    from .ingest import catalog

    unknown = set(stage or []) - set(catalog.STAGES)
    if unknown:
        raise typer.BadParameter(f"unknown stage(s) {sorted(unknown)}; choose from {catalog.STAGES}")
    catalog.run(stage or None, force=force, refresh=refresh)


Variant = Annotated[str | None, typer.Option(help="Variant in config/weights.yaml (default: active_variant).")]


def _logged(step: str) -> None:
    from .logs import setup

    setup(step)


@app.command()
def features(variant: Variant = None) -> None:
    """Build the variant's feature blocks -> data/features/<variant>/<block>.parquet."""
    from .features import blocks

    _logged("features")
    blocks.run(variant)


@app.command()
def similars(variant: Variant = None) -> None:
    """Exact cosine kNN over the combined vectors -> data/similars/<variant>.parquet (top 50 per movie)."""
    from .similarity import knn

    _logged("similars")
    knn.run(variant)


@app.command()
def evals(variant: Variant = None) -> None:
    """Score a variant's similars (co-rating, genre coherence, coverage), write the spot-check, record the run."""
    from evals import run as evals_run

    _logged("evals")
    evals_run.run(variant)


@app.command("co-rating-ci")
def co_rating_ci(
    variants: Annotated[list[str], typer.Argument(help="Variants whose similars to score.")],
    baseline: Annotated[str | None, typer.Option(help="Also report each variant's paired difference from this.")] = None,
    seeds: int = 20,
    boot: int = 1000,
    year_matched: Annotated[bool, typer.Option(help="Random pairs from films released within 2 years.")] = False,
) -> None:
    """Uncertainty of co-rating: spread over random-pair seeds and a bootstrap over source films."""
    from evals import run as evals_run

    _logged("evals")
    evals_run.uncertainty(variants, baseline, seeds, boot, year_matched=year_matched)


@app.command()
def pairs(
    variants: Annotated[list[str] | None, typer.Argument(help="Variants whose similars to score.")] = None,
    baseline: Annotated[str | None, typer.Option(help="Also report each variant's paired difference from this.")] = None,
    split: Annotated[str, typer.Option(help="dev, test (held out until the step 3 pick) or all.")] = "dev",
    resolve: Annotated[bool, typer.Option(help="Fill and check the pair set's QIDs from the catalog first.")] = False,
    boot: int = 1000,
) -> None:
    """Must-include pairs (evals/datasets/must_include_pairs.csv): recall@5, recall@20 and found@50."""
    from evals import run as evals_run

    _logged("evals")
    if resolve and evals_run.resolve_pairs():
        raise typer.Exit(1)
    if variants:
        evals_run.pair_eval(variants, baseline, split, boot)


@app.command()
def runs() -> None:
    """List recorded runs (data/runs/) with their main scores."""
    from .publish.run_registry import runs as all_runs

    keys = ["co_rating_vs_random", "genre_coherence", "coverage"]
    for r in all_runs():
        s = r["eval_scores"]
        typer.echo(f"{r['run_id']:34} movies={r['movie_count']:<6} " + "  ".join(f"{k}={s.get(k)}" for k in keys))


@app.command()
def clusters(variant: Variant = None) -> None:
    """UMAP + HDBSCAN, two levels, and the 2D map -> data/clusters/<variant>/ (settings: weights.yaml clusters)."""
    from .clustering import map2d, umap_hdbscan

    _logged("clusters")
    umap_hdbscan.run(variant)
    map2d.run(variant)


@app.command("cluster-sweep")
def cluster_sweep(variant: Variant = None) -> None:
    """Broad-level cluster checks over UMAP neighbours x HDBSCAN settings -> data/clusters/<variant>/sweep-*.json."""
    from .clustering import umap_hdbscan

    _logged("cluster-sweep")
    umap_hdbscan.sweep(variant)


@app.command("name-labels")
def name_labels(variant: Variant = None,
                write: Annotated[bool, typer.Option(help="Write the blind sample CSV (overwrites labels!).")] = False,
                n_accepted: int = 32) -> None:
    """Calibrate the cluster-name judge with human labels (evals/datasets/cluster_name_labels.csv): --write makes
    the blind sample (every rejected name + N random accepted ones); without it, scores the filled labels."""
    import json

    import polars as pl

    from evals.metrics import name_labels as nl

    from .settings import CATALOG, DATA, load_config

    d = DATA / "clusters" / (variant or load_config("weights")["active_variant"])
    fit = pl.read_parquet(d / "name_fit.parquet")
    if write:
        if nl.LABELS.exists() and pl.read_csv(nl.LABELS, infer_schema=False)["fits"].fill_null("").str.strip_chars().ne("").any():
            raise typer.BadParameter(f"{nl.LABELS} already has labels; move it away first")
        df = nl.write_sample(fit, pl.read_parquet(d / "names.parquet"), pl.read_parquet(CATALOG / "films.parquet"),
                             n_accepted)
        typer.echo(f"wrote {df.height} names to {nl.LABELS}")
    else:
        typer.echo(json.dumps(nl.score(pl.read_csv(nl.LABELS, infer_schema=False), fit), indent=2))


for name in ["graph", "publish"]:
    def _cmd(name: str = name) -> None:
        raise NotImplementedError(f"'{name}' is not implemented yet; see docs/spec.md milestones")
    app.command(name=name)(_cmd)


if __name__ == "__main__":
    app()
