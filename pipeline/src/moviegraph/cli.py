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
def benchmark(prompt: str = "themes", n: int = 100, model: Model = None) -> None:
    """Time N calls of one prompt on a random sample; saves outputs to data/llm/benchmarks/ for review."""
    from .llm import runner
    from .logs import setup

    setup(f"benchmark-{prompt}")
    runner.benchmark(prompt, n, model)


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


@app.command()
def runs() -> None:
    """List recorded runs (data/runs/) with their main scores."""
    from .publish.run_registry import runs as all_runs

    keys = ["co_rating_vs_random", "genre_coherence", "coverage"]
    for r in all_runs():
        s = r["eval_scores"]
        typer.echo(f"{r['run_id']:34} movies={r['movie_count']:<6} " + "  ".join(f"{k}={s.get(k)}" for k in keys))


for name in ["clusters", "graph", "publish"]:
    def _cmd(name: str = name) -> None:
        raise NotImplementedError(f"'{name}' is not implemented yet; see docs/spec.md milestones")
    app.command(name=name)(_cmd)


if __name__ == "__main__":
    app()
