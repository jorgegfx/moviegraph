# MovieGraph

Find similar movies, see why they're similar, and explore how films connect.
Built on open data (Wikidata + Wikipedia) and open models running on a single local GPU.

> Status: scaffolding. See [docs/spec.md](docs/spec.md) for the full design and milestones.

## What it does

- **Similars:** top 20 similar films for each movie, re-rankable with weight sliders, each with a one-sentence reason written by a local LLM and checked by an LLM judge.
- **Groups:** clusters of films with LLM-written names.
- **Search:** natural-language queries such as "slow-burn sci-fi like Arrival", over vector embeddings.
- **Graph:** an explorable map of films linked to their closest matches.

## Repo layout

| Path | What |
| --- | --- |
| `pipeline/` | Python: ingestion, features, similarity, clustering, LLM jobs, evals, publish |
| `pipeline/src/moviegraph/llm/prompts/` | Every prompt, one versioned file each |
| `web/` | Next.js site on Vercel; Node only serves static JSON and one search route |
| `contracts/` | SQL schema and JSON Schemas shared by both sides |
| `docs/` | Spec, decision records, [pipeline overview](docs/pipeline.md), [journal](docs/journal.md), [LLM benchmarks](docs/benchmarks.md), [LLM findings](docs/llm-findings.md) (research record), [eval runs](docs/eval-runs.md), write-up |

## Running the pipeline

```bash
cd pipeline
uv sync --extra dev
uv run moviegraph prompts      # list and validate prompts
make test
make reasons HOURS=1.5         # resumable LLM session (needs Ollama running)
```

Copy `.env.example` to `.env` first. `data/` is git-ignored.

## Data and licensing

Film data comes from Wikidata (CC0) and Wikipedia (CC BY-SA 4.0); Wikipedia-derived text is shared under
CC BY-SA 4.0. MovieLens ratings are used locally for evaluation only and are never published
(Harper and Konstan, 2015). No TMDB or IMDb data is used. Non-commercial project.
