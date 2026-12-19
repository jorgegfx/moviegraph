"""Single entry point the Makefile calls."""

from __future__ import annotations

from pathlib import Path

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


for name in ["ingest", "features", "similars", "clusters", "graph", "evals", "publish"]:
    def _cmd(name: str = name) -> None:
        raise NotImplementedError(f"'{name}' is not implemented yet; see docs/spec.md milestones")
    app.command(name=name)(_cmd)


if __name__ == "__main__":
    app()
