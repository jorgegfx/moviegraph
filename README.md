# MovieGraph

Find similar movies, see why they're similar, and explore how films connect.
Built on open data (Wikidata + Wikipedia) and open models running on a single local GPU.

**Live site: [moviegraph-explorer.vercel.app](https://moviegraph-explorer.vercel.app)** · first release, 27 December 2026
([about the method and its checks](https://moviegraph-explorer.vercel.app/about)).

> Status: v1 is published. The pipeline, evals and web app are built; the release passed all 10 eval-gate checks
> ([eval runs](docs/eval-runs.md), E44). The full design and milestones are in [docs/spec.md](docs/spec.md); where the
> project stands is in the [journal](docs/journal.md).

## What it does

- **Similar movies:** the top 20 similar films for each of 10,000 movies, re-rankable in the browser with weight
  sliders. The top 5 matches each get a one-sentence reason written by a local LLM from evidence about the pair, and a
  second LLM checks a sample of those sentences against their evidence; the others show short labels such as
  "same director".
- **Clusters:** two levels of film groups, named and described by the local LLM and checked by the second model.
- **Search:** natural-language queries such as "slow-burn sci-fi like Arrival" or "heist movies in the 90s": the query
  is parsed for titles, genres and years, then matched by embedding similarity. No LLM runs at request time.
- **Map:** the 2,000 most-viewed films drawn in two dimensions, linked to their closest matches, with bridge films
  that connect clusters.

## Results (release run E44)

| Check | Result | Needed |
| --- | --- | --- |
| MovieLens users who liked one film liked its similar films (co-rating vs random) | 3.97× | ≥ 3× |
| Similar films share a genre | 94.7% | ≥ 80% |
| Reasons supported by their evidence (LLM judge, 1,000 sampled, 95% lower bound) | 95.8% | ≥ 95% |
| Judge agrees with reference labels (200 sentences, labelled by an AI assistant) | 97.5% | ≥ 90% |
| Search relevance, nDCG@10 (60 AI-drafted queries) | 0.63 | ≥ 0.60 |

All 10 checks and their caveats: [docs/eval-runs.md](docs/eval-runs.md) and the site's
[About page](https://moviegraph-explorer.vercel.app/about).

## Repo layout

| Path | What |
| --- | --- |
| `pipeline/` | Python: ingestion, features, similarity, clustering, LLM jobs, evals, publish |
| `pipeline/src/moviegraph/llm/prompts/` | Every prompt, one versioned file each |
| `web/` | Next.js site on Vercel; Node only serves static JSON and one search route |
| `contracts/` | SQL schema and JSON Schemas shared by both sides |
| `docs/` | Spec, decision records, [pipeline overview](docs/pipeline.md), [journal](docs/journal.md), [LLM benchmarks](docs/benchmarks.md), [LLM findings](docs/llm-findings.md) (research record), [eval runs](docs/eval-runs.md), write-up |

## Running it

Pipeline (Python, [uv](https://docs.astral.sh/uv/); copy `.env.example` to `.env` first; `data/` is git-ignored):

```bash
cd pipeline
uv sync --extra dev
uv run moviegraph prompts      # list and validate prompts
make test
make reasons HOURS=1.5         # resumable LLM session (needs Ollama running)
uv run moviegraph evals        # scores and the eval gate
make publish                   # evals, then R2 and Neon (only if the gate passes)
```

Web (Next.js):

```bash
cd web
npm install
npm run data                   # serves data/site/<variant>/ on :3001 as the dev CDN
npm run dev                    # http://localhost:3000
```

The architecture, every pipeline stage and what feeds the site: [docs/pipeline.md](docs/pipeline.md).

## Data and licensing

Film data comes from Wikidata (CC0) and Wikipedia (CC BY-SA 4.0); Wikipedia-derived text is shared under
CC BY-SA 4.0. MovieLens ratings are used locally for evaluation only and are never published
(Harper and Konstan, 2015). No TMDB or IMDb data is used. Non-commercial project.

The code in this repository is released under the [MIT License](LICENSE). The license covers the code, not the
data: text derived from Wikipedia, including the evaluation sets in `pipeline/evals/datasets/` (such as the labelled
reason sentences), stays under CC BY-SA 4.0. The pipeline's outputs are not in the repository (`data/` is
git-ignored).
