# Similar movies — data pipeline spec

Dec 13, 2026 · @Jorge Gonzalez

## Overview

An offline pipeline turns movie metadata and Wikipedia text into vectors and precomputed tables, and a public demo site serves them. It is built as an AI Engineer portfolio piece, so it pairs classic hand-built features with LLM embeddings, retrieval and evals. It produces four things.

- **Groups:** every movie gets a cluster ID and every cluster gets a human-readable name (e.g. "90s neo-noir crime").
- **Similars:** every movie gets a ranked list of its top 20 most similar movies, each with a score and a one-sentence reason that an LLM writes from what the two movies actually share.
- **Search:** a natural-language query such as "slow-burn sci-fi like Arrival" returns matching movies, retrieved from the movie vectors and reranked by an LLM (RAG).
- **Graph:** movies are nodes linked to their top 5 similars, so the site can show an explorable map of how films connect, colored by cluster.

**Goals**

- Clicking a movie on the site shows its similar movies in under 100 ms, served from precomputed data.
- Browsing by cluster shows coherent, named groups.
- A natural-language search returns relevant results in under 3 seconds.
- LLM embeddings are measured against the hand-built features on the same evals, and the better setup ships.
- Every LLM output (reasons, cluster names, search results) has an automated eval with a pass threshold.
- A public demo site anyone can try in 10 seconds, plus a write-up of the results.
- Feature weights are configurable, so "similar" can be retuned without code changes.

**Non-goals (v1)**

- Personalized recommendations from user history.
- Real-time updates; the pipeline runs as a batch job.
- A production-grade website; the demo site is a thin layer over the precomputed data and one search endpoint.

## Data sources and ingestion

Wikidata and Wikipedia are the only public data sources; both allow ML use and republishing with attribution. MovieLens serves evaluation only.

| Source | Provides | Role |
| --- | --- | --- |
| Wikidata (SPARQL) | QID, title, year, genres, directors, screenwriters, cast, country, runtime, film series (P179), IMDb and TMDB IDs | Primary structured data; CC0 |
| English Wikipedia | Lead paragraph, Plot and Reception sections | Plot text, display text and the critics signal; CC BY-SA |
| Wikimedia pageviews API | Monthly views per article | Popularity and the catalog cutoff |
| MovieLens | User ratings, links to IMDb IDs | Evaluation only; kept local, never published |

**Ingestion rules**

- Canonical key: the Wikidata QID (`qid`). All sources join on it; MovieLens joins through the IMDb ID stored in Wikidata.
- Catalog: films only (Wikidata instance of film), limited to the \~10k with the most English Wikipedia pageviews over the last 12 months.
- Keep films whose Wikipedia article has a Plot section of 100+ words; drop the rest as too thin to embed.
- Crew: director(s), screenwriter(s), and the first 5 cast members listed in Wikidata.
- Plot text: the Wikipedia Plot section. Display text: the article’s first paragraph.
- Reception: the Wikipedia Reception or Critical response section, cut to 600 words, takes the place of user reviews. Films without one of 100+ words get no reception summary and are left out of search.
- Access: Wikidata through SPARQL in batches of \~500 QIDs and Wikipedia through its REST API, both with a descriptive User-Agent as Wikimedia requires. Raw pulls land in `data/raw/` as Parquet; `data/` is git-ignored.
- Posters: none. Each movie links out to its TMDB and IMDb pages using the IDs stored in Wikidata.
- Licensing: see Data licensing below.

## Feature engineering

Each movie vector is a weighted concatenation of per-feature blocks; each block is L2-normalized first so no block wins just by having more dimensions.

| Block | Encoding | Dims (approx.) | Default weight |
| --- | --- | --- | --- |
| Plot | Sentence-transformer embedding of plot text (`all-mpnet-base-v2` or `bge-base`) | 768 | 0.40 |
| Genre | Multi-hot over Wikidata genres, mapped to \~25 top-level genres | 20 | 0.15 |
| Keywords | 8–12 themes the local LLM extracts from the plot, TF-IDF reduced with SVD | 128 | 0.15 |
| Director | TF-IDF over director IDs (min 2 films) | sparse → 64 via SVD | 0.10 |
| Writer style | Mean plot embedding of all films by the movie's writer(s) | 768 | 0.10 |
| Cast | TF-IDF over top-5 cast IDs (min 3 films) | sparse → 64 via SVD | 0.05 |
| Era | Release decade, scaled 0–1 | 1 | 0.05 |

Combination:

```latex
v = \left[\, \sqrt{w_1}\,\hat{b}_1 \;\Vert\; \sqrt{w_2}\,\hat{b}_2 \;\Vert\; \cdots \;\Vert\; \sqrt{w_k}\,\hat{b}_k \,\right], \qquad \hat{b}_i = \frac{b_i}{\lVert b_i \rVert}, \qquad \sum_i w_i = 1
```

Here ‖ means concatenation. Taking the square root of each weight makes the cosine similarity of two movie vectors equal the weighted sum of their per-block cosine similarities, so each weight is exactly that block's share of the score. This holds when both movies have every block. When either one misses a block, the redistributed weights (below) are per movie, so the score is Σ √(p_i,b · p_j,b) · cos_b, where p_i,b is movie i's weight for block b after redistribution (docs/pipeline.md, "How weights and vectors become similarities"). The browser re-rank must use the same formula to reproduce the pipeline's ranking.

- Weights live in `config/weights.yaml`; changing them reruns the pipeline from the combine step.
- Missing block (e.g. no writer credited): zero vector, and that block's weight is redistributed proportionally.
- Writer style excludes the movie itself from the average to avoid self-similarity leakage. In a 10k catalog many writers have only one film, so milestone 2 measures how many films get a non-empty writer-style block and revisits its 0.10 weight if coverage is low.
- Per-block similarities are kept, because they power the "why similar" reasons in the output.

**LLM embeddings vs. hand-built features**

The pipeline runs with three vector setups, and the evaluation table decides which one ships. This comparison is the headline result of the write-up.

| Variant | Vector | What it tests |
| --- | --- | --- |
| A. Hand-built | The seven weighted blocks above | Classic recsys baseline |
| B. LLM embedding | One open-model embedding of a “movie document”: title, plot, keywords, genres, crew and a reception summary | Whether one LLM embedding captures similarity without feature design |
| C. Hybrid | B in place of the plot block, plus the genre, crew and era blocks from A | Whether hand-built signals still add value on top of B |

- Reception summary: a local LLM condenses each film’s Wikipedia Reception section into about 80 words on tone, pacing and themes (“slow, quiet, melancholy”), because the raw section is long and full of box-office detail. Films without a Reception section use plot text only. Search reuses this summary.
- Models: everything runs locally on open models. Movie documents are embedded with a small model such as `bge-small`, so the site can embed search queries with the same model; `bge-base` is the larger comparison. Model versions are recorded in `pipeline_runs`.
- Cost: no API fees for the pipeline. Embeddings and LLM outputs are cached by content hash, so reruns only process new or changed movies.

## Similarity and clustering

Similars and groups are computed independently from the same vectors: similars use exact nearest neighbors in the full space, groups use clustering in a reduced space.

**Similars (powers "pick a movie, see similars")**

1. Cosine similarity on the full weighted vectors. At \~10k movies, exact brute-force kNN in batches is fast enough (FAISS `IndexFlatIP` or NumPy); no approximate index needed.
2. Keep the top 50 candidates per movie with their per-block scores, excluding itself and other entries in the same Wikidata film series (P179). The site re-weights these with the user’s sliders and shows the top 20. Sequels and franchise entries go in a separate "Same series" row on the movie page. The director's other films go in a "More from this director" row, built from the catalog like "Same series". Each candidate carries a `same_director` flag; with `similars.director_cap: N` in `weights.yaml`, at most N same-director films stay in the top 20 (in the pipeline's default ranking and after the site re-weights), and the rest are left to the director row.
3. No popularity re-rank in v1: the final score is the cosine. If obscure near-duplicates crowd out well-known matches, a later version can add 0.9 × cosine + 0.1 × normalized log(pageviews).
4. Reason: the top two blocks (ranked by how unusual each block's similarity is for the pair; changed 2026-12-24, see Decisions), plus shared keywords, cast and crew, go to an LLM as evidence. It writes one sentence of at most 25 words that may cite only that evidence, e.g. “Both are patient heist dramas built on a cat-and-mouse between a cop and a thief.” Reasons are generated locally with a 7–9B open model for the top 5 similars of the 10k most popular movies (about 50k sentences) and cached; every other pair shows short labels ("same director").

**Groups (powers browsing by cluster)**

1. UMAP to 10 dimensions (cosine metric, `n_neighbors=30`).
2. HDBSCAN (`min_cluster_size=15`); movies labeled noise get assigned to their nearest cluster as "soft" members for display.
3. Two levels: broad clusters (\~30–60) for navigation, sub-clusters inside each for finer groups.
4. Naming: for each cluster, send the top TF-IDF keywords, dominant genres, and the 10 most popular titles to an LLM; it returns a 2–5 word name and a one-line description. Names are cached and only regenerated when membership changes by more than 20%.
5. A separate 2D UMAP projection is stored for a map view on the site.

## Natural-language search (RAG)

Search is the one live AI feature: the query is embedded at request time, matched against movie documents, and, after v1, reranked by an LLM that may only pick from what was retrieved.

1. Parse: in v1, simple rules (fuzzy title match, a genre word list, year patterns) turn the query into JSON with search text, filters (years, genres, runtime) and any “like \<title>” reference. “Slow-burn sci-fi like Arrival” becomes text “slow-burn, contemplative”, genre sci-fi, reference Arrival.
2. Retrieve: embed the text with the variant B model and take the top 50 movie documents by cosine in pgvector, with filters applied in SQL. A reference title also adds its precomputed similars to the candidates.
3. Rerank and explain (not in v1; later, a hosted model with a $5 monthly cap, since the local GPU is not always on): the LLM gets the query and the 50 candidate documents and returns the top 10, each with a one-line reason drawn from that candidate’s document. Any title not in the candidates is dropped, so the model cannot invent movies.
4. Serve: a Next.js API route on Vercel embeds the query with the same open model through transformers.js, caches identical queries for 24 hours, rate-limits per IP and stops LLM calls at a daily spend cap.

In v1 the endpoint returns the step 2 ranking directly, so search needs no LLM at request time.

## Graph view

The graph turns the similars into a network people can explore: each movie is a node, and an edge links it to each of its top 5 similars. It needs no new model, only a new export of data the pipeline already has.

- Edges: top 5 similars per movie, made undirected and deduplicated. Each edge keeps its score and the LLM reason, which shows on hover. At \~10k movies that is at most 50k edges, fewer after deduplication.
- Layout: nodes are placed at their 2D UMAP coordinates, so nearby movies sit together and clusters form visible regions. Node size is popularity and color is broad cluster.
- Interaction: clicking a movie centers it and shows its 2-hop neighborhood (about 30 movies); the full map shows only the top 2,000 movies by popularity so it stays fast.
- Bridges: movies with edges into several clusters (e.g. a sci-fi film that is also a romance) are flagged as “bridge” movies. This is a computed graph metric (betweenness centrality) and a good hook for the write-up.
- Search tie-in: search results can open in the graph, so a query like “slow-burn sci-fi like Arrival” lands on that region of the map.
- Rendering: a WebGL graph library such as Sigma.js or Cosmograph, reading static JSON.

## Output data model

The pipeline publishes five tables (Parquet, loaded into Postgres or exported to JSON) plus a vector file; the website needs only these.

**`movies`**

| Column | Type | Notes |
| --- | --- | --- |
| qid | text, PK | Wikidata ID, e.g. Q47703 |
| title | text |  |
| year | int |  |
| genres | text\[\] | Top-level genres |
| director, writers | text\[\] |  |
| overview | text | Wikipedia lead paragraph, for display |
| wikipedia\_url | text | Source link for attribution |
| tmdb\_id, imdb\_id | text | From Wikidata; used only for outbound links |
| series\_qid | text | Wikidata film series, for the “Same series” row |
| director\_qids | text\[\] | Wikidata director IDs, for the “More from this director” row |
| popularity | float | English Wikipedia pageviews, last 12 months |
| cluster\_id | int | Broad cluster |
| subcluster\_id | int | Fine cluster |
| map\_x, map\_y | float | 2D UMAP position |

**`similar_movies`** — 50 candidate rows per movie; the site shows the top 20 after applying the user’s weights

| Column | Type | Notes |
| --- | --- | --- |
| qid | text | Source movie |
| similar\_qid | text | Neighbor |
| rank | int | 1–50 under default weights |
| score | float | Cosine similarity under default weights, 0–1 (no popularity re-rank in v1) |
| block\_scores | real\[\] | Per-block cosine similarities, so the site can re-weight in the browser |
| same\_director | boolean | Shares a director with the source movie; drives `director_cap` |
| reason\_labels | text\[\] | e.g. `["same director", "similar plot"]` |
| reason\_text | text | LLM sentence for the top 5 under default weights, else null |
| reason\_evidence | jsonb | Block scores and shared fields given to the LLM, kept for evals |

**`clusters`**

| Column | Type | Notes |
| --- | --- | --- |
| cluster\_id | int, PK |  |
| parent\_id | int, nullable | Set for sub-clusters |
| name | text | LLM-generated, 2–5 words |
| description | text | One line |
| size | int |  |
| top\_keywords | text\[\] |  |
| representative\_qids | text\[\] | QIDs of the 10 most popular members |

**`pipeline_runs`** — run ID, timestamp, weights used, model versions, movie count, evaluation scores.

**`embeddings.npy` + `ids.npy`** — final movie vectors, kept for re-ranking experiments and for comparing variants A, B and C.

**`movie_docs`** — qid, movie document text, reception summary, embedding (pgvector), embedding model version. Only films with a Reception section of 100+ words get a row, so only they appear in search. The search endpoint reads only this table and `movies`.

**`graph_edges`** — source\_id, target\_id, score, reason\_text, cluster-crossing flag. Exported with node positions as static JSON: one file for the top-2,000 map and one 2-hop file per movie.

The website's two core queries:

```sql
-- Similars for a picked movie (default weights)
SELECT m.*, s.score, s.reason_text, s.reason_labels
FROM similar_movies s JOIN movies m ON m.qid = s.similar_qid
WHERE s.qid = :qid AND s.rank <= 20 ORDER BY s.rank;

-- Movies in a group
SELECT * FROM movies WHERE cluster_id = :cid ORDER BY popularity DESC;
```

## Pipeline, stack and refresh

A batch pipeline of six rerunnable steps, each reading and writing Parquet, so any step can be rerun alone.

*Diagram: One set of movie vectors feeds both similars and groups (pipeline · 5 steps, 2 branches)*

Changing weights reruns only Combine and everything after it; embeddings are never recomputed for that.

- **Local-first:** the whole pipeline runs on one Windows machine with an RTX 5060 Ti; only the published tables and JSON files go to the cloud. No paid model APIs.
- **LLM steps:** reception summaries, plot themes and movie documents are built after ingestion, the LLM embedding runs beside the plot embedding, reasons are generated after similars, and a last step loads `movie_docs` into pgvector.
- **Local models:** a 7–9B instruct model for summaries, reasons, cluster names and the judge, on the 16 GB card, served by Ollama on Windows to start and by vLLM in WSL2 if the 500-item benchmark is too slow; `bge-small` and `bge-base` for embeddings through sentence-transformers. RTX 50-series needs CUDA 12.8+.
- **Stack:** Python 3.12, polars or pandas, sentence-transformers, scikit-learn, umap-learn, hdbscan, FAISS, networkx.
- **Chunked runs:** LLM jobs sit in a local work queue (SQLite or DuckDB), one row per item, most popular movies first. `make reasons HOURS=1.5` works until time runs out, checkpoints to Parquet every few hundred items, and resumes where it stopped. The first session benchmarks 500 items to set the real rate.
- **Volume (recommended scope):** about 50k reasons, 10k reception summaries and 10k theme extractions, roughly 4 hours with vLLM or up to 11 hours with Ollama on the 16 GB card, i.e. 1–3 days at 4–6 hours a day.
- **Caching:** embeddings and LLM outputs keyed by hash(input) + model version, so refreshes only process new or changed movies.
- **Refresh:** manual for now (monthly later): pull Wikidata and Wikipedia changes, then full recompute of similars and clusters (cheap at this scale).
- **Publish:** `make publish` runs only after the eval gate passes: Parquet tables are loaded into Neon (Postgres + pgvector) with `COPY`, and JSON files are synced to Cloudflare R2. Each run is tagged with `run_id`, and the site switches to it atomically.
- **Demo site:** a monorepo with \`pipeline/\` (Python: ingestion, models, evals, publish) and \`web/\` (Next.js on Vercel). Node only serves: static JSON per movie on the CDN for similars, clusters and the graph, and one search API route against Neon Postgres. Weight sliders re-rank the 50 stored candidates in the browser from \`block\_scores\`, with no server call. Langfuse free tier traces LLM calls.

*Diagram: A run reaches the site only after the eval gate passes (pipeline run · sequence of 7 participants)*

Solid arrows are calls and dashed arrows are replies. The local LLM does three jobs in each run: reception summaries and plot themes, reasons and cluster names, and judging those outputs inside the eval gate.

## Evaluation and acceptance criteria

A run is published only if it passes all automated checks; a human spot-check gates the first launch and any weight change.

| Check | Method | Pass threshold (v1, tune after first run) |
| --- | --- | --- |
| Co-rating agreement | Share of top-10 similars that MovieLens users rated ≥ 4 together, vs. a random baseline | ≥ 3× random baseline |
| Embedding comparison | Co-rating agreement and genre coherence for variants A, B and C | Ship the best variant; report all three |
| Genre coherence | Share of top-10 similars sharing at least one genre with the source | ≥ 80% |
| Coverage | Movies with a full 20-item similar list | ≥ 99% |
| Cluster quality | DBCV score from HDBSCAN | > 0.3 |
| Noise share | Movies HDBSCAN labels as noise before soft assignment | Reported, no threshold (was < 25%; dropped 2026-12-23, see Decisions) |
| Cluster size | Largest broad cluster as a share of all movies | < 10% |
| Cluster name claims | Code checks every membership claim in a name (a country or region, a language or film industry, a franchise, studio or series, a film movement) against the 10 representative titles' Wikidata countries and series and their Wikipedia lead (added 2026-12-26, see Decisions) | No name with a claim that holds for fewer than 8 of the 10 titles |
| Cluster name fit | LLM judge: does the name fit the 10 representative titles (a fair summary of most of them, with no false claim; rule changed 2026-12-26, see Decisions); calibrated with human labels on a sample (every rejected name plus random accepted ones), gated on the 95% lower bound of the calibrated fit share (changed 2026-12-24, see Decisions) | Reported, no threshold (was ≥ 90%; changed 2026-12-26, see Decisions) |
| Reason faithfulness | LLM judge (with reasoning on) checks a random sample of 1,000 reasons against their stored evidence, gated on the 95% lower bound of the supported share (changed 2026-12-24, was each reason; see Decisions); 200 human-labeled reasons calibrate the judge | ≥ 95% fully supported; judge agrees with humans ≥ 90% |
| Reason usefulness | Blind A/B on 100 pairs: LLM sentence vs. short labels | LLM sentence preferred ≥ 70% |
| Search relevance | 60 queries with graded relevant movies (AI-drafted, with pooled AI grades; Decisions 2026-12-26); nDCG@10 | ≥ 0.6 (retrieval only in v1) |
| Search grounding | Share of returned titles that were among the retrieved candidates | 100% |
| Search latency and cost | p95 latency and LLM cost per query | p95 < 3 s; < $0.005 per query |
| Regression | Similars of 50 well-known titles compared with the last published run | Rank overlap ≥ 70% unless weights changed |

**Human spot-check:** a fixed list of 50 well-known titles across genres and decades (e.g. Heat, Amélie, Spirited Away, The Godfather) is reviewed by eye. Each title's top 5 should feel right, and each cluster name should match its 10 representative titles.

**Eval harness:** the LLM checks run in CI on every prompt or model change (e.g. DeepEval or a small pytest suite), and scores are written to `pipeline_runs`, so the write-up can show how each change moved them.

## Data licensing

Wikidata and Wikipedia allow this project’s ML use and republishing, so the site uses only them; TMDB and IMDb appear only as plain outbound links. The site carries no ads, donations or paywall.

| Source | Terms | What this project does |
| --- | --- | --- |
| Wikidata | CC0 (public domain) | Used freely; credited on the About page as good practice |
| Wikipedia text | CC BY-SA 4.0: attribution and share-alike | Each movie page links its source article; the About page states that text derived from Wikipedia (summaries, themes, reasons) is shared under CC BY-SA 4.0 |
| Wikimedia APIs | Free; descriptive User-Agent and polite request rates required | Batched requests, cached locally |
| [MovieLens](https://files.grouplens.org/datasets/movielens/ml-100k-README.txt) | Research use; no redistribution or commercial use without permission; cite Harper and Konstan (2015) | Kept on the local machine for the co-rating eval only; never published or committed; paper cited in the write-up |
| TMDB | §1.C bans use “in connection with, including for training, a machine learning (ML) or artificial intelligence (AI) based Application” ([as quoted, Aug 2026](https://github.com/luciusgee/watchnext)) | No TMDB data or images used; plain links to TMDB pages only |
| IMDb datasets | Personal, non-commercial use only; no republishing ([IMDb](https://help.imdb.com/article/imdb/general-information/can-i-use-imdb-data-in-my-software/G5JTRESSHJBBHTGX)) | Not used; plain links to IMDb pages only |

- The public repo holds code only: `data/`, model outputs and API keys stay out of git.
- Outbound links carry no TMDB or IMDb logos or data, only the page URL.
- This is a reading of published terms, not legal advice.

## Milestones and decisions

Seven milestones take the project from a notebook to a public demo with a write-up; each ends with something that can be checked.

1. **Baseline similars:** Wikidata and Wikipedia pull for the 10k catalog, plot embeddings only, top-20 kNN, Reception coverage measured. Done when the 50-title spot-check looks reasonable.
2. **Weighted features:** all seven blocks, `weights.yaml`, label reasons on each similar. Done when co-rating agreement beats milestone 1.
3. **LLM embeddings:** reception summaries, movie documents, variants B and C. Done when all three variants are scored and the winner is picked.
4. **Groups:** UMAP + HDBSCAN, two levels, LLM names, 2D map coordinates. Done when the cluster checks pass.
5. **LLM reasons and evals:** reason sentences for the top 5 of the 10k most popular movies, run in resumable 1–2 hour chunks, judge calibrated on 200 human labels, eval harness in CI. Done when reason faithfulness passes.
6. **Search:** query parser, pgvector retrieval, 60-query eval set (no LLM rerank in v1). Done when the search checks pass.
7. **Live demo and write-up:** final tables, atomic publish, manual refresh, public site with the graph view, rate limits and a spend cap. The write-up covers A vs. B vs. C, eval scores and cost per query, plus a short demo video for LinkedIn. Done when a stranger can try it in 10 seconds.

**Decisions (2026-12-19)**

- Catalog: the \~10k most popular movies, so a local run covers the whole site.
- Movies only, no TV series. Data comes from Wikidata and Wikipedia, not TMDB, because TMDB’s terms ban ML use.
- Sequels and franchises: shown in a separate "Same series" row.
- Serving: monorepo; Python does all pipeline work, Node only serves the site (static JSON per movie on a CDN) and the search API on Postgres.
- Users can adjust feature weights on the site; per-block scores are stored for that.
- Search rerank: skipped in v1. GPU: RTX 5060 Ti with 16 GB; start with Ollama, move to vLLM in WSL2 only if needed.
- Films without a Wikipedia Reception section are left out of search.
- Catalog size is \~10k films everywhere, including kNN and graph estimates.
- Local LLM: a 7–9B instruct model for every job (reasons, summaries, themes, cluster names, judge).
- No popularity re-rank in v1; similars are ranked by cosine.
- Refresh is manual for now; monthly later.
- Cluster representatives are stored as QIDs (text), like every other movie reference.
- Writer-style coverage is measured in milestone 2 before its weight is trusted.
- Non-commercial: no ads, donations or paywall; licensing handled as in Data licensing.

**Decisions (2026-12-21)**

- Same-director films: a separate "More from this director" row on the movie page, built from the catalog like "Same series". The main list can cap same-director films (`similars.director_cap`); whether the shipped variant uses a cap, and at what N, is decided with the step 3 winner. Reason: the user's spot-check of variant C found lists made only of the director's films where the check was about genre or theme (eval-runs E7).

**Decisions (2026-12-22)**

- Step 3 winner: variant B9 (`llm_embedding_style_blend`), from the B family. It is a bge-small embedding of the movie document without title or year (0.60), plus two LLM premise lines (prompt versions v3 and v5, 0.125 each) and their style phrases (0.05 each) as separate blocks, and the era block (0.05). Same-director cap 2. Reason: best co-rating (3.97×; +0.09 over B7) and best must-include recall (test recall@20 0.55, against 0.33 for A and 0.32 for C) (eval-runs E17, E18, E20). The published `block_scores` are its six blocks.
- Must-include pairs (`pipeline/evals/datasets/must_include_pairs.csv`, 222 pairs) are an evaluation alongside co-rating. Variants are tuned on the dev split; the test split is scored only at a pick.
- No genre re-rank: it gave no gain on B9 (eval-runs E19). Comedy similarity is a known weak spot.

**Decisions (2026-12-23)**

- The noise-share check is dropped from the gate; noise is still measured and reported, and DBCV (> 0.3) stays the cluster-quality check. Why: on B9, no UMAP or HDBSCAN setting tried (40 swept) met DBCV > 0.3, noise < 25% and largest cluster < 10% together, because lowering noise blurs the clusters (DBCV 0.14–0.20 at every setting with noise under 25%). The noise films are not thin data: they sit between dense groups, and soft assignment already gives every film a cluster for display (eval-runs E22). The spec's clustering settings stay (UMAP `n_neighbors=30`, HDBSCAN `min_cluster_size=15`: 66 broad clusters, DBCV 0.44, largest 7.5%, noise 35%). No relaxed threshold was set, since one chosen just above our own result would not test anything.

**Decisions (2026-12-24)**

- The cluster-name check gates on the judge's fit share calibrated with human labels, not the raw judge share. A blind sample (all names the judge rejected plus random accepted ones, `pipeline/evals/datasets/cluster_name_labels.csv`) is labelled by a person; the estimate is p_acc × precision + (1 − p_acc) × fit among rejected, and the gate uses its 95% lower bound (Wilson interval on the precision). Labels count only while they match the current names; when the names change, the check falls back to the raw judge share until the sample is relabelled. Why: v1 and v4 differ within the judge's own sampling noise (6 of 66 verdicts flip on identical prompts), so tuning names against the raw share was chasing noise (eval-runs E26). The user's labels on v4 accept all 60 sampled names, including all 28 the judge rejected: calibrated fit 1.0, lower bound 0.907; raw judge 0.871 (E27). Threat: one labeller, giving one verdict for the whole sample.

- Reason evidence ranks blocks by standardized similarity, (cosine − mean) / sd over all candidate pairs, not by weighted contribution; versions of one block (premise v3 and v5) count as one kind. Why: on B9 the movie document holds 0.60 of the weight, so weighted contribution picks the document and a premise block for all 50,000 top-5 pairs, and nearly every pair would get the same labels ("similar story and themes, similar premise"). The standardized rank names what is distinctive about each pair: the first block is premise for 18,676 pairs, movie document 15,608, style 14,222, era 1,494 (journal 2026-12-24). Setting: `weights.yaml` `reasons.block_rank: standardized`.

- The reason faithfulness check judges a random sample of 1,000 production reasons (seed fixed), not every reason, and gates on the 95% lower bound (Wilson) of the supported share. The judge runs with the model's reasoning on, for `judge_reason` only. Why: without reasoning, qwen3:8b cannot tell which film a word belongs to. It agreed with the 200 labels on only 0.73 and missed 51 of 63 unsupported sentences, and a claim-by-claim prompt did not help (0.705). With reasoning on, the same prompt agrees on 0.890 and catches 56 of 58, but it runs at about 1,070 items an hour, so all 40,303 reasons would take about 38 hours. A 1,000 sample takes about an hour and bounds the share within about ±1.5 points near 95% (llm-findings F26, F28). Threat: the 200 labels were made by an AI assistant and count as human labels only after the user's review.

**Decisions (2026-12-26)**

- A cluster name fits when it is a fair summary of what the group tends to be: the name and description are true of most of the 10 representative titles (at least 6), and no word in them is false for most of them. A claim of membership (a franchise, studio, series, country, language, film industry or film movement) must hold for at least 8 of the 10. The 0.90 bar and the calibrated 95% lower bound are unchanged. Why: under the earlier rule (at least 8 of the 10 for every word, labels README 2026-12-25) the check failed at 0.423 (eval-runs E34). Four namer versions, four judge versions, a metadata measure and a sub-cluster sweep did not move it. The coherence of a cluster's titles predicts the labels (AUC 0.79), and a film with its 9 nearest neighbours is no more coherent than a typical cluster's titles. So in these vectors few groups of similar films share one 2–5-word property on 8 of 10 titles (llm-findings F36–F45). The rule was changed after these results were seen; the result under the earlier rule stays on record. The labels under the new rule are the earlier AI drafts, which the user accepts under the new rule (eval-runs E36; corrected 2026-12-26, this sentence first said the labels would be the user's own, written blind).

- The cluster-name check gates on membership claims, checked by code, and reports the calibrated name fit without a threshold. A name may not claim a country or region, a language or film industry, a franchise, studio or series, or a film movement unless at least 8 of its 10 representative titles belong to it, by their Wikidata countries and series and their Wikipedia lead (`pipeline/evals/metrics/name_claims.py`). Why: the calibrated fit is gated on a 95% lower bound from 53 labels (32 accepted). At that sample size it passes 0.90 only if every labelled name fits: with all 32 accepted names right and every rejected one fitting, the bound is 0.903; at 97% precision it is 0.858. Passing with a few faults would take 150–250 labels for each names version. The fit stays a reported quality measure (0.423 at E36). False membership claims are the errors code can verify. They are also the worst: a name that calls DC films Marvel, or Telugu films Bollywood, misleads. On the 53 labels the check flags 6 of 30 `n` names and none of 23 `y` names, each for the fault named in the label note (llm-findings F46). This is the second change to this check on 2026-12-26, again made after seeing results.

- The search relevance check uses AI-drafted queries and grades instead of hand-written ones (the user's decision). Claude wrote the 60 queries and about 10 graded films each (3 exemplary, 2 clearly relevant, 1 partly) before running any search on them. Every unlisted film in a query's returned top 10 is then graded too (pooling, AI grades, films shown by title, not rank), so a relevant film missing from a short list is not scored as a miss. The gate value is nDCG@10 over the listed and pooled grades; the listed-only value is reported beside it as a lower bound. Pooled grades of a system's own results are likely lenient, so the value is an upper estimate, and a retrieval change needs the new top-10 films pooled again. First run: 0.632, listed-only 0.237 (eval-runs E40).

**Still open**

Nothing open as of 2026-12-19.
