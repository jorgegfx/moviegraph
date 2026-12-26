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
def llm_job(job: str, hours: float = 1.5, model: Model = None,
            recheck: Annotated[bool, typer.Option(help="First queue again the done items that fail the job's check().")] = False,
            ) -> None:
    """Run one LLM job from the work queue for up to HOURS (resumable), then export its results."""
    from .llm import runner
    from .logs import setup

    setup(f"llm-{job}")
    runner.run_job(job, hours, model, recheck)


@app.command()
def benchmark(prompt: str = "themes", n: int = 100, model: Model = None,
              spotcheck: Annotated[bool, typer.Option(help="Use the 50 spot-check films instead of a random sample.")] = False,
              source: Annotated[str | None, typer.Option(
                  help="Build the items from this file (judge_reason: a saved reason benchmark).")] = None,
              seed: Annotated[int, typer.Option(help="Random sample seed.")] = 0,
              think: Annotated[bool | None, typer.Option(
                  "--think/--no-think", help="Override the tag's think option (qwen3 reasoning).")] = None,
              max_tokens: Annotated[int | None, typer.Option(help="Override the prompt's max_tokens.")] = None,
              ) -> None:
    """Time N calls of one prompt on a random sample; saves outputs to data/llm/benchmarks/ for review."""
    from .llm import runner
    from .logs import setup

    setup(f"benchmark-{prompt}")
    runner.benchmark(prompt, n, model, seed=seed, spotcheck=spotcheck, source=source, think=think,
                     max_tokens=max_tokens)


@app.command("bench-report")
def bench_report(files: Annotated[list[Path] | None, typer.Argument(
        help="Benchmark files (default: every file in data/llm/benchmarks/, oldest first).")] = None) -> None:
    """Recompute the automatic measures of saved benchmark runs (evals/metrics/llm_outputs.py) as Markdown tables."""
    import json

    import polars as pl

    from evals.metrics import llm_outputs as m

    from .llm.runner import BENCHMARKS
    from .settings import CATALOG

    paths = files or sorted(BENCHMARKS.glob("*.jsonl"), key=lambda p: p.stem.rsplit("-", 2)[-2:])
    sources: dict[str, str] = {}
    comedies: set[str] | None = None  # catalog films with comedy among their top-level genres (Wikidata)
    tones: dict[str, tuple[list[str], list[str]]] | None = None  # pair -> both films' tone lists (reason)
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
        elif summary["prompt"] == "reason" and any(r.get("inputs") for r in rows):
            if tones is None:
                from .llm.jobs.reasons import pairs

                tones = {f"{p['source']}|{p['target']}": (t["film_a"], t["film_b"])
                         for p in pairs(pl.read_parquet(CATALOG / "films.parquet"))
                         if (t := json.loads(p["evidence"]).get("tones"))}
            measures = m.reason_measures(rows, tones)
        elif summary["prompt"] == "judge_reason":
            measures = m.judge_reason_measures(rows)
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


@app.command()
def evidence(variant: Variant = None) -> None:
    """Reason evidence (top 5) and short reason labels (all 50) per similar pair ->
    data/similars/<variant>-evidence.parquet (settings: weights.yaml reasons)."""
    from .similarity import evidence as ev

    _logged("evidence")
    df = ev.run(variant)
    typer.echo(f"{df.height} pairs, {df['evidence'].is_not_null().sum()} with evidence")


@app.command("cluster-table")
def cluster_table(variant: Variant = None) -> None:
    """The published clusters table (contracts/schema.sql) from clusters + names, checked to match ->
    data/clusters/<variant>/clusters_table.parquet."""
    from .clustering import naming

    _logged("cluster-table")
    df = naming.run(variant)
    broad = int(df["parent_id"].is_null().sum())
    typer.echo(f"{df.height} clusters ({broad} broad, {df.height - broad} sub), "
               f"{df['name'].n_unique()} distinct names")


REASON_LABEL_RUNS = ["reason-llama3.1_latest-20261224-115604.jsonl", "reason-llama3.1_latest-20261224-115848.jsonl"]
REASON_JUDGE_RUNS = ["judge_reason-qwen3_8b-20261224-115627.jsonl", "judge_reason-qwen3_8b-20261224-115912.jsonl"]


@app.command("label-page")
def label_page(merge: Annotated[Path | None, typer.Option(
                   help="An export from the page: write its labels into evals/datasets/reason_labels.csv.")] = None,
               recheck: Annotated[int | None, typer.Option(
                   help="A blind recheck page of this many random rows (data/labels/reason_labels_recheck.html).")] = None,
               judged: Annotated[bool, typer.Option(
                   help="A page of the judge's rejections, with its reasons (data/labels/reason_labels_judged.html).")] = False,
               ) -> None:
    """A local page for labelling the 200 reasons by hand (data/labels/reason_labels.html; open it in a browser).
    No judge verdict or AI label is shown; progress stays in the browser. --merge writes the exported labels."""
    from evals.metrics import label_page as lp

    from .settings import DATA

    if merge:
        typer.echo(lp.merge(merge))
        return
    if judged:
        from .llm.runner import BENCHMARKS

        out = DATA / "labels" / "reason_labels_judged.html"
        rej = lp.judge_rejections([BENCHMARKS / f for f in REASON_JUDGE_RUNS])
        typer.echo(f"{lp.write_page(out, judged=rej)} rows: {out}")
        return
    out = DATA / "labels" / ("reason_labels_recheck.html" if recheck else "reason_labels.html")
    typer.echo(f"{lp.write_page(out, recheck=recheck)} rows: {out}")


@app.command("reason-labels")
def reason_labels(write: Annotated[bool, typer.Option(help="Write the label CSV (refuses if it has labels).")] = False,
                  judge: Annotated[list[Path] | None, typer.Option(
                      help="Judge run files to score (default: the two judge runs on reason v4).")] = None,
                  labels: Annotated[Path | None, typer.Option(
                      help="A labelled copy of the file to score (default: evals/datasets/reason_labels.csv).")] = None,
                  check: Annotated[str | None, typer.Option(
                      help="Score a rule-based check instead of the judge alone: tone, or judge+tone.")] = None,
                  ) -> None:
    """Calibrate the reason judge with human labels (evals/datasets/reason_labels.csv): --write makes the 200-row
    file from the two reason v4 benchmark runs; without it, scores the labels against judge runs."""
    import json

    import polars as pl

    from evals.metrics import reason_labels as rl

    from .llm.runner import BENCHMARKS

    if write:
        if rl.LABELS.exists() and rl.LABELS.stat().st_size and pl.read_csv(rl.LABELS, infer_schema=False)["supported"].fill_null("") \
                .str.strip_chars().ne("").any():
            raise typer.BadParameter(f"{rl.LABELS} already has labels; move it away first")
        df = rl.write_sample([BENCHMARKS / f for f in REASON_LABEL_RUNS])
        typer.echo(f"wrote {df.height} sentences to {rl.LABELS}")
    else:
        runs = judge or [BENCHMARKS / f for f in REASON_JUDGE_RUNS]
        lab = pl.read_csv(labels or rl.LABELS, infer_schema=False)
        verdicts = rl.judge_verdicts(runs)
        if check:
            verdicts = rl.check_verdicts(lab, check, verdicts)
        typer.echo(json.dumps(rl.score(lab, verdicts), indent=2))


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


@app.command()
def graph(variant: Variant = None) -> None:
    """Graph edges, bridge films, map.json and the 2-hop files -> data/graph/<variant>/ (settings: weights.yaml
    graph; needs `moviegraph clusters` and `cluster-table`)."""
    from .graph import bridges, edges, export

    _logged("graph")
    e = edges.run(variant)
    b = bridges.run(variant)
    x = export.run(variant)
    typer.echo(f"{e.height} edges ({int(e['cross_cluster'].sum())} cross-cluster, {int(e['mutual'].sum())} mutual); "
               f"{int(b['bridge'].sum())} bridge films; map {x['map_nodes']} films / {x['map_edges']} edges; "
               f"{x['files']} 2-hop files (median {x['hood_median']}, max {x['hood_max']} films)")


@app.command("site-json")
def site_json(variant: Variant = None) -> None:
    """The site's per-movie and per-cluster JSON -> data/site/<variant>/movie/, cluster/ (contracts/json; needs
    `similars`, `evidence`, `cluster-table` and the reason job's output). `graph` writes map.json and graph/ there."""
    from . import site

    _logged("site-json")
    r = site.run(variant)
    typer.echo(f"{r['movies']} movie files ({r['top5_with_reason']} of the top-5 candidates with a reason, "
               f"{r['candidates_with_reason']} in all); {r['clusters']} cluster files")


@app.command("search-parity")
def search_parity(variant: Variant = None) -> None:
    """Write web/lib/search-rules.json (from config/search.yaml) and data/search/parity.json (Python's parses and
    top-10 results for the 60 eval queries, the shared parse cases and fuzzy-title variants), which the web search
    must match (web: npm run check:search-parse)."""
    import json

    import polars as pl

    from evals.metrics.search import QUERIES

    from .search import RULES_JSON, Searcher, parity, rules
    from .settings import DATA, REPO

    (REPO / RULES_JSON).write_text(json.dumps(rules(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    cases = json.loads((REPO / "contracts" / "search_parse_cases.json").read_text(encoding="utf-8"))["cases"]
    extra = ["something like Arival", "films like The Godfathr", "like Zzzz Unknown", "movies like Heat, from the 90s",
             "westerns 1960 to 1975", "dramas since 2015", "the 70s", "comedies until 1990", "sci-fi in 1999"]
    queries = pl.read_csv(QUERIES)["query"].to_list() + [c["query"] for c in cases] + extra
    out = DATA / "search" / "parity.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(parity(Searcher(variant), queries), ensure_ascii=False), encoding="utf-8")
    typer.echo(f"{RULES_JSON}; {out} ({len(queries)} queries)")


@app.command("dev-db")
def dev_db(variant: Variant = None, replace: bool = typer.Option(False, help="drop and recreate existing tables")) -> None:
    """Development load of the published tables into NEON_DATABASE_URL, for building the search route. Not the
    gated publish: rows are tagged dev-<time> and nothing is marked published (publish/dev_db.py)."""
    import json

    from .publish import dev_db as d

    _logged("dev-db")
    typer.echo(json.dumps(d.run(variant, replace), indent=2))


@app.command()
def publish(variant: Variant = None,
            run: str = typer.Option(None, help="run_id to publish (default: the variant's latest eval run)"),
            dry_run: bool = typer.Option(False, "--dry-run", help="only the gate and freshness checks")) -> None:
    """Publish one evaluated run: R2 (site JSON under <run_id>/), then Neon (tables in one transaction). Refuses
    unless every gate check passes and the run's inputs are unchanged (publish/release.py)."""
    from .publish import release

    _logged("publish")
    release.run(variant, run, dry_run, say=typer.echo)


if __name__ == "__main__":
    app()
