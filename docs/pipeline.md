# MovieGraph data pipeline, from Wikidata to the web app

As of 2026-12-20. The [spec](spec.md) is the source of truth for every stage; this page explains how the stages fit together and what each one does today. Progress against the plan is in the [journal](journal.md).

## Overview

MovieGraph turns open data (Wikidata and English Wikipedia) into similar-movie lists, clusters, a graph and short LLM-written reasons for about 10,000 films. Everything is computed offline on one Windows machine with a local GPU. The Next.js site only serves the precomputed results.

The pipeline has eight stages, run in this order through one CLI (`uv run moviegraph <step>`, in `pipeline/`):

1. **Ingest:** Wikidata and Wikipedia become the film catalog.
2. **Features:** each film gets a weighted feature vector, built partly from LLM outputs.
3. **Similarity:** exact nearest neighbours give 50 candidate similars per film.
4. **Clustering and graph:** clusters, cluster names, a 2D map and a similarity graph.
5. **LLM jobs:** a resumable work queue runs the local model for themes, summaries, reasons and names.
6. **Evals and gate:** offline scores decide whether a run may be published.
7. **Publish:** tables go to Postgres on Neon and static JSON goes to Cloudflare R2.
8. **Serve:** the Next.js app on Vercel reads that JSON and runs one search query against Postgres.

![Pipeline: five offline stages fed by a local LLM queue, an eval gate, Neon and R2, then the Next.js site and the browser](img/pipeline.svg)

The local LLM feeds three stages, and only a run that passes the eval gate reaches Neon and R2, which the site reads.

Every stage reads and writes Parquet under the repo-root `data/` folder, which git ignores. So any stage can be rerun alone. Changing `config/weights.yaml` reruns from the combine step onward, and embeddings and LLM outputs are cached by input hash, so they are never recomputed for that.

| Folder in `data/` | Holds |
| --- | --- |
| `cache/` | HTTP responses (`http.db`) and embedding caches |
| `raw/` | One Parquet file per ingest stage |
| `catalog/` | `films.parquet`, the catalog every later stage starts from |
| `llm/` | The SQLite work queue, LLM outputs and benchmark files |
| `features/` | Feature blocks and each variant's `movie_docs.parquet` |
| `similars/` | One candidate table per weights variant |
| `runs/` | One `run.json` per eval run (the run registry) |
| `logs/` | One log file per command run |

Three decision records bind every stage: open data only, never TMDB or IMDb data ([ADR 0001](adr/0001-open-data-only.md)); prompts are versioned files ([ADR 0002](adr/0002-prompts-as-files.md)); local GPU and open models only ([ADR 0003](adr/0003-local-first.md)).

## Step 1: Ingest

`moviegraph ingest` cuts about 165,000 Wikidata films down to a 10,000-film catalog in `data/catalog/films.parquet`. Settings live in `config/ingest.yaml`, and the full design is in [ingest.md](ingest.md).

1. **Candidates:** one SPARQL query finds every film with an English Wikipedia article (164,605 in December 2026).
2. **Pageviews:** 60-day views pre-rank every candidate, 50 titles a request. The top 15,000 then get 12-month views, which set popularity. The top 12,000 go on.
3. **Details:** `wbgetentities` fetches title, year, genres, directors, writers, the first 5 cast members, countries, runtime, series and sequel links, and the IMDb and TMDB IDs. It also builds `labels.parquet` (QID to English name) and `series.parquet`.
4. **Text:** the Wikipedia API fetches each article as plain text and splits it into overview, Plot and Reception. Reception keeps the critical response and drops box office, awards and home media, cut to 600 words.
5. **Catalog:** with no network, the stage joins everything, drops films with a Plot under 100 words, and keeps the top 10,000 by 12-month views.

| After | Films | Kept by |
| --- | --- | --- |
| Candidates | ~165,000 | Has an English Wikipedia article |
| Pre-filter | 15,000 | Most views in the last 60 days |
| Ranking | 12,000 | Most views in the last 12 months |
| Catalog | 10,000 | Plot of 100+ words, then by 12-month views |

Requests are paced to about 2–3 a second for Wikimedia's rate limits. Every response is cached in `data/cache/http.db`, so `--force --stage <name>` rebuilds a stage with no network calls. A film has `has_reception` when its Reception section has 100+ words; only those films get a movie document and appear in search. IMDb and TMDB IDs are kept only for outbound links and the MovieLens join in evals.

## Step 2: Features

`moviegraph features --variant X` builds one vector per film from weighted feature blocks. The blocks a variant uses and their weights are set in `config/weights.yaml` (version 7).

**Feature blocks** (`features/blocks.py`):

| Block | Built from | Method |
| --- | --- | --- |
| `plot` | Wikipedia Plot | bge-base-en-v1.5 embedding (512-token limit) |
| `genre` | Wikidata genres and classes | Multi-hot over the top-level genres in `config/genres.yaml` |
| `themes` | LLM themes per plot | TF-IDF over theme words used by 2+ films, SVD to 128 dims |
| `director` | Wikidata directors | TF-IDF over directors with 2+ films, SVD to 64 dims |
| `cast` | First 5 cast members | TF-IDF over actors with 3+ films, SVD to 64 dims |
| `writer_style` | The writers' other films | Mean plot embedding of the writers' other films in the catalog |
| `country` | Wikidata countries of origin (P495) | TF-IDF over countries with 2+ films (72 dims), so a shared rare country counts for more than a shared US |
| `era` | Release year | A point on a quarter circle: same year gives cosine 1, 1910 vs 2030 gives 0 |
| `movie_doc` | Movie document (below) | bge-small or bge-base embedding |
| `premise` | LLM premise line | bge-small embedding of the premise line alone |

**LLM inputs to features.** Two LLM jobs (step 5) must run before the blocks that use them:

- `themes` reads the Plot and returns themes as JSON (`data/llm/themes.parquet`). It feeds the `themes` block.
- `reception_summary` reads the Reception text and writes about 80 words on how critics saw the film's tone, pacing, themes and style (`data/llm/reception_summary.parquet`).
- `premise` reads the Plot and the reception summary and returns kind, premise, tone and structure as JSON, joined into one line (Heat, v1: "Crime drama, heist thriller. Professional thieves are pursued by a determined detective in a cat-and-mouse game. Tone: complex, nuanced, melancholy. Told as: nonlinear, character-driven.") in `data/llm/premise.parquet`. It feeds the `premise` block and the document's `premise: true` switch. Added 2026-12-21: v1 benchmarked (llm-findings F12: `kind` good, `structure` noise), v2 written, no full run yet.

**Movie documents** (`features/movie_docs.py`) give each film one text, written to `data/features/<variant>/movie_docs.parquet` in this order: title and year, genres, director, writers and stars, themes, the critics' summary, then the plot. Switches on the block leave parts out: `title: false` writes "Released <year>." instead of the title line (title words leaked into similarity, eval-runs E7), `year: false` drops the year too (lists filled from one year, E9), `people: false` drops the director, writer and cast line, `cast: false` only the cast. `premise: true` puts the LLM premise line first. The plot goes last because the embedder stops at 512 tokens, so any cut falls on it. The same document text is the search index, so the web app's query embedder must match the `bge_small` model exactly.

**Combine** (`features/combine.py`): each block is L2-normalized, then the blocks are concatenated with each scaled by √weight. The cosine of two film vectors is then the weighted sum of their per-block cosines. A film missing a block gets zeros there, and its other weights are scaled up so its vector stays unit length.

| Variant | Blocks and weights |
| --- | --- |
| `plot_only` | plot 1.00 (the baseline) |
| `hand_built` (A) | plot 0.40, genre 0.15, themes 0.15, director 0.10, writer_style 0.10, cast 0.05, era 0.05 |
| `llm_embedding` (B) | movie_doc 1.00 on bge-small |
| `llm_embedding_base` | movie_doc 1.00 on bge-base (a comparison only) |
| `hybrid` (C) | movie_doc 0.60, genre 0.15, director 0.10, writer_style 0.10, era 0.05 |
| `llm_embedding_notitle` | B with `title: false`; `_cap` adds `director_cap: 2` |
| `llm_embedding_noyear` → `_premise_block` | B without title and year, cap 2; then a separate era block (B3); without cast (B4); with the premise line in the document (B5) or as its own block (B6) (eval-runs E9) |
| `hybrid_notitle` → `hybrid_cap` | C with one fix added per step: no title; no people line; country 0.10; era 0.10; `director_cap: 2` (2026-12-21 experiments, eval-runs E8) |

`active_variant` picks which variant gets published. Comparing A, B and C is the project's headline result.

## Step 3: Similarity

`moviegraph similars --variant X` keeps the 50 nearest films for each film, with per-block scores, in `data/similars/<variant>.parquet`.

1. **Exact kNN** (`similarity/knn.py`): the combined vectors are multiplied in batches of 1,024 with NumPy. At 10,000 films, brute force is fast enough, so there is no approximate index.
2. **Series exclusion** (`similarity/series.py`): films are grouped by franchise through Wikidata series (P179), parent series and sequel links (P155/P156). Films in the same group never appear in each other's lists; the site shows them in a "Same series" row instead. Studio catalogues such as "Studio Ghibli Feature Films" are listed in `similars.series_ignore`, so they don't count as franchises.
3. **Same director** (`knn.py`): `same_director` marks candidates sharing a director with the film. With `similars.director_cap: N` (a variant can override any `similars` setting), only the first N keep their place and the rest move to the end of the 50, so the top 20 holds at most N; the site shows the director's films in a "More from this director" row built from the catalog.
4. **Output columns:** `qid`, `similar_qid`, `rank` (1–50), `score` (the combined cosine), `same_director` and one `bs_<block>` column per block with that block's raw cosine.

The per-block scores matter twice downstream. The site's weight sliders re-rank the 50 stored candidates in the browser with no server call. The LLM reasons use the top two blocks as evidence. There is no popularity re-rank in v1 (`similars.rerank.enabled: false`): the score is the cosine.

## Step 4: Clustering and graph

Clusters and the graph use the same film vectors as the similars, but in a reduced space. Both are planned for milestone 4 and are stubs today: `moviegraph clusters` and `moviegraph graph` raise `NotImplementedError`.

**Clusters** (`clustering/`):

1. `umap_hdbscan.py`: UMAP to 10 dimensions (cosine, `n_neighbors=30`), then HDBSCAN (`min_cluster_size=15`). It makes two levels: 30–60 broad clusters for navigation, and sub-clusters inside each. Films labelled noise are soft-assigned to their nearest cluster for display.
2. `naming.py`: queues one `cluster_names` LLM job per cluster with its top TF-IDF keywords, main genres and 10 most popular titles. The LLM returns a 2–5 word name and a one-line description. A name is regenerated only when membership changes by more than 20%.
3. `map2d.py`: a separate 2D UMAP projection gives each film its `map_x`, `map_y` for the map and graph layout.

**Graph** (`graph/`):

1. `edges.py`: each film's top 5 similars become undirected, deduplicated edges, each with its score and reason (at most 50,000 edges).
2. `bridges.py`: flags "bridge" films with edges into 3+ clusters and high sampled betweenness centrality.
3. `export.py`: writes `map.json` for the top 2,000 films by popularity, plus one 2-hop neighbourhood file per film (about 30 films each).

## Step 5: LLM jobs

Every LLM call in the pipeline goes through one resumable work queue and a local Ollama server. There are five jobs; each has a builder in `llm/jobs/<job>.py` and runs with `moviegraph llm-job <job> --hours N`.

| Job | Input | Output | Used by | Status |
| --- | --- | --- | --- | --- |
| `themes` | Plot | Themes as JSON | `themes` block, movie documents | Done: 10,000 films, 0 failed |
| `reception_summary` | Reception text | ~80-word critics' summary | Movie documents | Done: 8,545 of 8,546 films, 1 failed |
| `premise` | Plot + reception summary | Kind, premise, tone, structure as JSON, joined into one line | `premise` block, movie documents (`premise: true`) | Built; v1 benchmarked, v2 not yet run (2026-12-21) |
| `cluster_names` | Cluster keywords, genres, top titles | Name + one-line description | `clusters` table | Stub (milestone 4) |
| `reasons` | Top 2 blocks + shared fields per pair | One sentence of 25 words or fewer | `similar_movies.reason_text` | Stub (milestone 5) |

**Prompts are files** (`llm/prompts/<id>.md`): a YAML header (version, model key, temperature, max_tokens, inputs, output) and a Jinja2 body. JSON prompts have a sibling schema file. `llm/prompts.py` refuses a prompt whose declared inputs don't match its template. The model key points into `config/models.yaml`, never at a tag. Any change bumps `version`.

**Work queue** (`llm/queue.py`): a SQLite table with one row per job, item and prompt fingerprint. The fingerprint hashes the prompt settings, the body and the Ollama tag, so editing a prompt re-queues only that job. A session works most popular films first until its hour budget runs out, checkpoints each batch, and resumes where it stopped. Each item gets one validation retry inside the call.

**Model server:** Ollama on the RTX 5060 Ti (16 GB), 4 parallel requests, 4,096-token context. Summaries and themes use `llama3.1:latest` (8B, Q4_K_M). Benchmarks (`moviegraph benchmark`, `moviegraph bench-report`) compare prompts and models; results are in [benchmarks.md](benchmarks.md) and [llm-findings.md](llm-findings.md).

Themes, summaries and premises run before Features. Reasons run after Similarity, because they explain the final top 5 per film (about 50,000 sentences). Cluster names run after Clustering.

## Step 6: Evals and the gate

`moviegraph evals --variant X` scores a run offline, and `evals/gate.py` lets it be published only if every threshold passes. Each run is recorded in `data/runs/<run_id>/run.json`, and `moviegraph runs` lists them. The record holds weights, model versions, config hashes, prompt fingerprints and scores.

| Check | Method | Pass | Built |
| --- | --- | --- | --- |
| Co-rating agreement | MovieLens 25M: overlap of users rating both films 4+, top-10 similars vs random pairs | ≥ 3× random | Yes |
| Genre coherence | Share of top-10 similars sharing a top-level genre | ≥ 80% | Yes |
| Coverage | Films with a full 20-item list | ≥ 99% | Yes |
| Spot-check | 50 well-known titles reviewed by eye; lists "More from this director" too | Human sign-off | Yes |
| Diagnostics (no threshold) | Year-matched co-rating (random partners within 2 years); same-director, same-year and same-country shares of top-10 pairs; `co-rating-ci` for seed spread, bootstrap interval and paired differences | Recorded with every run | Yes |
| Cluster quality | HDBSCAN DBCV; noise share; largest cluster share | > 0.3; < 25%; < 10% | Milestone 4 |
| Cluster name fit | LLM judge on the 10 representative titles | ≥ 90% | Milestone 4 |
| Reason faithfulness | LLM judge vs stored evidence, calibrated on 200 human labels | ≥ 95%, judge agreement ≥ 90% | Milestone 5 |
| Search relevance, grounding | 60 hand-written queries; returned titles were retrieved | nDCG@10 ≥ 0.6; 100% | Milestone 6 |

No winner yet (2026-12-21). By the user's spot-check, the best lists come from the movie document without title, capped at 2 same-director films (`llm_embedding_notitle_cap`, about 28 of 47 right, co-rating 4.18×; year-matched 1.95×). Its successor without the year (`llm_embedding_noyear_era`) is the base for the premise experiment. A scores 3.70× and the plot-only baseline 2.58×.

**Co-rating rewards the release year by itself:** random pairs that only share a year score 2.15× random. The year-matched score removes that (same-year random pairs: 1.07×); the gate still uses the plain score until the spec changes (eval-runs E9). Every run is logged in [eval-runs.md](eval-runs.md). MovieLens is used only locally for evals and never published ([ADR 0001](adr/0001-open-data-only.md)).

## Step 7: Publish

`make publish` runs only after `make evals` passes the gate, and it sends results to two places, both tagged with the run's `run_id`. It is a stub today (`publish/to_postgres.py`, `publish/to_r2.py`) and comes in milestone 7.

- **Neon (Postgres + pgvector):** the tables are loaded with `COPY`. The schema is [`contracts/schema.sql`](../contracts/schema.sql).
- **Cloudflare R2 (static JSON):** one file per film, the cluster files, `map.json` and the 2-hop graph files. Their shapes are the JSON Schemas in [`contracts/json/`](../contracts/json/), each with a sample in `samples/`.

| Published table | Holds | Read by |
| --- | --- | --- |
| `movies` | Title, year, genres, people, overview, Wikipedia link, series, popularity, cluster IDs, map position | Search results; also exported to JSON |
| `similar_movies` | 50 candidates per film: rank, score, `block_scores`, reason labels, reason sentence and its evidence | Exported to per-film JSON |
| `clusters` | Name, description, parent, size, keywords, 10 representative QIDs | Exported to cluster JSON |
| `movie_docs` | Document text, reception summary, 384-dim bge-small embedding (HNSW index) | The search API route |
| `pipeline_runs` | Run ID, weights version, model versions, prompt fingerprints, scores, `published` | Audit and the write-up |
| `graph_edges` | Source, target, score, reason, cluster-crossing flag | Exported to graph JSON |

The site switches to a new run atomically, so a visitor never sees half of one run and half of another. A change to a published shape means updating the contract, its sample, `web/lib/types.ts` and the pipeline writer together.

## Step 8: Serving in the Next.js app

The Node app on Vercel only serves results; nothing is computed per visit except one search query. There is no LLM at request time in v1.

| Page or route | Reads | How |
| --- | --- | --- |
| `/movie/[qid]` | `movie/<qid>.json` on R2 | `lib/cdn.ts` fetches it, cached for 24 hours |
| Weight sliders on the movie page | The 50 candidates' `block_scores` in that JSON | `lib/reweight.ts` re-ranks in the browser and shows the top 20 |
| `/cluster/[id]` | Cluster JSON on R2 | Static fetch |
| `/graph` | `map.json`, then `graph/<qid>.json` on click | Sigma.js over static JSON |
| `/api/search?q=` | `movie_docs` + `movies` on Neon | The only server code (below) |

**Search** (`web/app/api/search/route.ts`):

1. Rejects queries under 2 or over 200 characters.
2. Embeds the query in Node with transformers.js (`lib/embed.ts`: `Xenova/bge-small-en-v1.5`, CLS pooling, normalized). This must match the pipeline's `bge_small` embedding of the movie documents exactly, or the cosines are meaningless.
3. Runs one pgvector query (`lib/db.ts`, Neon serverless driver): the 50 nearest `movie_docs` by cosine, joined to `movies`.
4. Returns JSON with `s-maxage=86400`, so identical queries are cached for 24 hours.

The rule-based query parser ("like &lt;title&gt;", genre words, years) and the rate limits come in milestone 6. The page routes exist; the sliders, similars list and graph view are still TODOs in the code.

## Running it end to end

A full run, from `pipeline/` with Ollama running. Long LLM jobs resume where they stopped, so they can be split over several sessions.

```bash
uv run moviegraph ingest                                  # catalog
uv run moviegraph llm-job themes --hours 2                # LLM themes
uv run moviegraph llm-job reception_summary --hours 2     # critics' summaries
uv run moviegraph llm-job premise --hours 2.5             # kind, premise, tone, structure
uv run moviegraph features --variant hybrid               # blocks + combine
uv run moviegraph similars --variant hybrid               # 50 candidates per film
uv run moviegraph evals    --variant hybrid               # scores + run record
uv run moviegraph clusters                                # milestone 4
uv run moviegraph graph                                   # milestone 4
make reasons HOURS=1.5                                    # milestone 5
make publish                                              # milestone 7, gated on evals
```

| Stage | State on 2026-12-21 |
| --- | --- |
| Ingest | Built: 10,000-film catalog |
| Features: plot, genre, themes, director, cast, writer_style, country, era, movie_doc, premise | Built (premise block waits on the premise run) |
| Features: movie documents with `title`, `year`, `people`, `cast`, `premise` switches; 16 variants | Built; 13 scored |
| LLM: themes | Built and run: 10,000 films |
| LLM: reception summaries | Built and run: 8,545 of 8,546 films |
| LLM: premise | Built; v1 benchmarked, v2 not run |
| Similarity: kNN, series grouping, same-director flag and cap | Built |
| Evals: co-rating (plain and year-matched), `co-rating-ci`, genre coherence, coverage, same-director/year/country shares, spot-check, run registry, gate | Built |
| Clustering, graph, cluster names | Stubs (milestone 4) |
| LLM reasons and judge | Stubs (milestone 5) |
| Search parser, eval set | Milestone 6 |
| Publish to Neon and R2, live site | Stubs (milestone 7) |
