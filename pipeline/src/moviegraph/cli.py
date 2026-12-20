"""Single entry point the Makefile calls."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
import yaml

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


@app.command("llm-job")
def llm_job(job: str, hours: float = 1.5) -> None:
    """Run one LLM job from the work queue for up to HOURS, then print progress and ETA."""
    prompt = load_prompt(job)
    models = yaml.safe_load((CONFIG / "models.yaml").read_text())
    typer.echo(f"{prompt.id} v{prompt.version} on {models['llm']['models'][prompt.model]} for {hours} h")
    raise NotImplementedError("wire up WorkQueue + OllamaClient in milestone 5")


@app.command()
def benchmark(prompt: str = "reason", n: int = 500) -> None:
    """Time N calls of one prompt to set the real per-hour rate."""
    raise NotImplementedError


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


for name in ["features", "similars", "clusters", "graph", "evals", "publish"]:
    def _cmd(name: str = name) -> None:
        raise NotImplementedError(f"'{name}' is not implemented yet; see docs/spec.md milestones")
    app.command(name=name)(_cmd)


if __name__ == "__main__":
    app()
