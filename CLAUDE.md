# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

MovieGraph: an offline Python pipeline turns Wikidata + Wikipedia into similar-movie lists, clusters, a graph and LLM-written reasons; a thin Next.js site serves the precomputed results. [docs/spec.md](docs/spec.md) is the source of truth: data model, eval thresholds, the seven milestones, and the dated decisions under "Milestones and decisions" (read that list before changing scope, models, ranking or refresh). Read the relevant section before implementing a step. Pipeline modules not yet built are `NotImplementedError` stubs whose docstrings name their job; the real code so far is ingest, every feature block (including movie documents and the LLM premise block), combine, exact kNN with series grouping and the same-director cap, clustering (UMAP + HDBSCAN, two levels, the 2D map, the `clusters` table), the graph (edges, bridge films, `map.json` and the 2-hop files), the reason evidence and short labels (`moviegraph evidence`), the LLM jobs `themes`, `reception_summary`, `premise` (its v3 style feeds a separate `style` block; older variants read a frozen snapshot via `premise_file`), `cluster_name`, `judge_cluster_name`, `reason` (v7 run in full with evidence without per-film premise lines and the line checks; faithfulness passes, E31) and `judge_reason` (qwen3 with reasoning on via `models.yaml` `llm.prompt_options`, on a fixed hash-chosen 1,000 sample), the offline evals (`pipeline/evals/`: MovieLens co-rating plain and year-matched, `co-rating-ci`, the must-include pairs (`moviegraph pairs`), genre coherence, coverage, same-director/year/country shares, spot-check) with a local run registry (`data/runs/`), the prompt loader, the work queue, the Ollama client and the eval gate.

[docs/benchmarks.md](docs/benchmarks.md) records LLM benchmark runs (setup, command, results, decision); add a section, newest first, for each new one. [docs/llm-findings.md](docs/llm-findings.md) is the research record of LLM findings (numbered findings with status and evidence, measure definitions, threats to validity, open questions, every prompt version's text): this is a research project, so record every LLM observation there the day it is made, including negative results and prompt versions that are never committed. Automatic measures live in `pipeline/evals/metrics/llm_outputs.py`; `moviegraph bench-report` recomputes them. [docs/eval-runs.md](docs/eval-runs.md) records every `moviegraph evals` run (what changed since the previous run, all scores, findings); add a row, and a finding when there is one, for each new run. [docs/journal.md](docs/journal.md) tracks where the project is on the plan. Read it at the start of a session. Keep it updated as work happens: when a checklist item or step changes state, a decision is made, or an exit check passes or fails, update the Status table and add a dated log entry (newest first). Link to the spec instead of copying it.

## Commands

Pipeline (run from `pipeline/`, needs `uv`; copy `.env.example` to `.env` at the repo root first):

```bash
uv sync --extra dev
uv run pytest -q                                   # all tests (same as `make test`)
uv run pytest tests/test_prompts.py::test_render_and_missing_input -q   # one test
uv run ruff check src tests evals                  # lint (run by hand: no pipeline CI)
uv run moviegraph prompts                          # load + validate every prompt file (run by hand)
uv run moviegraph features && uv run moviegraph similars && uv run moviegraph evals   # baseline + scores (--variant X)
uv run moviegraph co-rating-ci hybrid hand_built --baseline hand_built   # seed spread, bootstrap CI, paired difference (--year-matched)
uv run moviegraph pairs llm_embedding_style hand_built --baseline llm_embedding_style   # must-include pairs, dev split (--resolve fills QIDs; --split test only at the step 3 pick)
uv run moviegraph benchmark --prompt premise --spotcheck   # one prompt on the 50 spot-check films (or --n 100 random); needs Ollama
uv run moviegraph search-parity                    # web/lib/search-rules.json + data/search/parity.json
uv run moviegraph dev-db                           # dev load into NEON_DATABASE_URL (not the gated publish; --replace)
uv run moviegraph publish --dry-run                # gate + freshness checks only; without the flag: R2 then Neon (make publish runs evals first)
make reasons HOURS=1.5                             # resumable LLM session; needs Ollama running
```

Each `make` target is a thin wrapper over `uv run moviegraph <step>` (see `pipeline/Makefile`). `make publish` depends on `make evals`.

Web (run from `web/`):

```bash
npm install
npm run typecheck          # tsc --noEmit
npm run check:contracts    # validates contracts/json/samples/*.json against contracts/json/*.schema.json
npm run check:site         # validates the real files in data/site/<variant>/ (local only)
npm run data               # serves data/site/<variant>/ on :3001 as the dev CDN (web/.env.local: NEXT_PUBLIC_CDN_BASE=http://localhost:3001)
npm run check:search-parse # TS parser vs the shared cases, and locally vs Python (data/search/parity.json)
npm run check:search-results  # route top 10 vs Python; needs npm run dev and the dev database
npm run dev
```

CI (`.github/workflows/`) is web-ci only, on changes to `web/**`, `contracts/**` or `pipeline/config/search.yaml` (typecheck, check:contracts, check:search-parse). There is no pipeline CI: run ruff, pytest and `moviegraph prompts` by hand before committing pipeline changes.

## Architecture

**Pipeline flow** (`pipeline/src/moviegraph/`; every stage from ingest to the Next.js site, with a diagram (`docs/img/pipeline.svg`) and what is built vs stubbed: [docs/pipeline.md](docs/pipeline.md); keep its status table current when a stage changes state; ingest stages and why they're shaped that way: [docs/ingest.md](docs/ingest.md)): `ingest` → `features` → `similarity` → `clustering` → `graph` → `llm/jobs` → `evals` → `publish`. Every step reads and writes Parquet under the repo-root `data/` (git-ignored), so any step can be rerun alone. Changing `config/weights.yaml` reruns from `features/combine` onward without recomputing embeddings. `cli.py` (Typer) is the single entry point.

**Feature vectors**: per-block vectors are L2-normalized and concatenated with `sqrt(weight)` scaling, so the cosine of two movie vectors equals the weighted sum of per-block cosines when both films have every block. With a missing block, the weights are redistributed per film, and the score becomes Σ √(p_i·p_j)·cos. Walkthrough with line references: [docs/pipeline.md, "How weights and vectors become similarities"](docs/pipeline.md#how-weights-and-vectors-become-similarities). Per-block scores are kept and published (`similar_movies.block_scores`) because the site re-ranks the 50 stored candidates in the browser with weight sliders (`web/lib/reweight.ts`) and the LLM reasons use the top blocks as evidence. `weights.yaml` defines three variants (A hand-built, B LLM embedding, C hybrid) and `active_variant`; comparing them is the project's headline result.

**Prompts are files, not code** (ADR 0002): each prompt is `llm/prompts/<id>.md` with a YAML header (`id` must equal the filename, `version`, `model`, `temperature`, `max_tokens`, `inputs`, `output`) and a Jinja2 body. `output: json` prompts need a sibling `<id>.schema.json`. `llm/prompts.py` fails if the declared `inputs` don't exactly match the template variables, or if a render is missing or adds variables. `model` is a key into `config/models.yaml`, never a model tag. Never put prompt text in Python. When changing a prompt body or settings, bump `version`.

**LLM work queue** (`llm/queue.py`): SQLite, one row per `(job, item_id, prompt fingerprint)`. The fingerprint is a hash of the prompt settings + body, so editing a prompt re-queues only that job's items. Sessions process the most popular items first until the hour budget runs out, checkpoint after each batch, and resume where they stopped. Each `llm/jobs/<job>.py` builds queue items for one prompt.

**Eval gate** (`evals/gate.py`): publish happens only if every threshold passes (keys ending in `_max` are upper bounds). Thresholds mirror the table in `docs/spec.md`; keep the two in sync.

**Contracts** (`contracts/`): `schema.sql` defines the published Postgres tables (the pipeline writes them, web only reads); `contracts/json/` holds JSON Schemas for the static per-movie files on the CDN, each with a sample in `samples/`. Changing a published shape means updating the contract, its sample, `web/lib/types.ts` and the pipeline writer together.

**Web** (`web/`): Next.js on Vercel. Node only serves: movie, cluster and graph data are static JSON fetched from the CDN (Cloudflare R2, `lib/cdn.ts`); the only server code is `app/api/search/route.ts` (`lib/search/`), which parses the query with a TypeScript port of `pipeline/src/moviegraph/search` (rules in `lib/search-rules.json`, generated by `moviegraph search-parity` from `config/search.yaml`; keep the two parsers identical, checked by `npm run check:search-parse`), embeds it and runs one exact-cosine query on Neon. No LLM at request time in v1. The query embedder (`lib/embed.ts`, transformers.js `Xenova/bge-small-en-v1.5`, CLS pooling, normalized) must match the pipeline's `bge_small` embedding of `movie_docs` exactly. Its files are fetched at a pinned revision into the git-ignored `web/models/` by `scripts/fetch-model.mjs` (before `dev` and `build`) and bundled with the search route by `next.config.ts`, which also lists onnxruntime-node's Linux binaries by hand (the tracer misses them).

## Constraints

Decision records in [docs/adr/](docs/adr/) bind all work; read them before touching ingestion, models or publishing:

- [0001](docs/adr/0001-open-data-only.md): Wikidata and Wikipedia only, never TMDB or IMDb data; MovieLens stays local for evals.
- [0002](docs/adr/0002-prompts-as-files.md): prompts are versioned files (see Architecture above).
- [0003](docs/adr/0003-local-first.md): local GPU and open models only; no paid model APIs in the pipeline.

`docs/spec.md` has the Windows read-only attribute on purpose. Ask before editing it; if approved, clear the flag (`attrib -R docs/spec.md`), edit, then set it back (`attrib +R docs/spec.md`).
