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

`moviegraph features --variant X` builds one vector per film from weighted feature blocks. The blocks a variant uses and their weights are set in `config/weights.yaml` (version 11).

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
| `premise` | LLM premise line | bge-small embedding of the premise line alone (kind, premise, tone; a v3 style part is cut off) |
| `style` | LLM premise v3 style | bge-small embedding of the style alone (film movement or national tradition); films answering "none" are left out. Kept as its own small block because v3 names a nationality for most films (llm-findings F14) |

**LLM inputs to features.** Two LLM jobs (step 5) must run before the blocks that use them:

- `themes` reads the Plot and returns themes as JSON (`data/llm/themes.parquet`). It feeds the `themes` block.
- `reception_summary` reads the Reception text and writes about 80 words on how critics saw the film's tone, pacing, themes and style (`data/llm/reception_summary.parquet`).
- `premise` reads the Plot and the reception summary and returns JSON joined into one line in `data/llm/premise.parquet`: kind, premise and tone, and from v3 a style (film movement or national tradition), e.g. Metropolis, v3: "Science fiction dystopian drama. A dystopian city is divided between the wealthy elite and oppressed workers. Tone: gloomy, philosophical, critical. Style: German Expressionist." It feeds the `premise` block (the line with the style cut off), the `style` block (the style alone) and the document's `premise: true` switch. A block's `premise_file` setting reads a frozen snapshot instead, and the run record takes the fingerprint from the snapshot's `.json` record: `premise-v2.parquet` keeps B5 and B6 reproducible, `premise-v3.parquet` (frozen when the prompt moved to v4) B7 and B7a, `premise-v5.parquet` B8. Full runs: v2, v3 and v5, 10,000 films each; `premise.parquet` now holds v5. v4 (comedy kind) is benchmarked only (llm-findings F12–F16). Nationality words are a known limitation (T11).

**Movie documents** (`features/movie_docs.py`) give each film one text, written to `data/features/<variant>/movie_docs.parquet` in this order: title and year, genres, director, writers and stars, themes, the critics' summary, then the plot. Switches on the block leave parts out: `title: false` writes "Released <year>." instead of the title line (title words leaked into similarity, eval-runs E7), `year: false` drops the year too (lists filled from one year, E9), `people: false` drops the director, writer and cast line, `cast: false` only the cast. `premise: true` puts the LLM premise line first. The plot goes last because the embedder stops at 512 tokens, so any cut falls on it. The same document text is the search index, so the web app's query embedder must match the `bge_small` model exactly.

**Combine** (`features/combine.py`): each block is L2-normalized, then the blocks are concatenated with each scaled by √weight. The cosine of two film vectors is then the weighted sum of their per-block cosines. A film missing a block gets zeros there, and its other weights are scaled up so its vector stays unit length. Step by step, with the exact formula when a block is missing: [How weights and vectors become similarities](#how-weights-and-vectors-become-similarities).

| Variant | Blocks and weights |
| --- | --- |
| `plot_only` | plot 1.00 (the baseline) |
| `hand_built` (A) | plot 0.40, genre 0.15, themes 0.15, director 0.10, writer_style 0.10, cast 0.05, era 0.05 |
| `llm_embedding` (B) | movie_doc 1.00 on bge-small |
| `llm_embedding_base` | movie_doc 1.00 on bge-base (a comparison only) |
| `hybrid` (C) | movie_doc 0.60, genre 0.15, director 0.10, writer_style 0.10, era 0.05 |
| `llm_embedding_notitle` | B with `title: false`; `_cap` adds `director_cap: 2` |
| `llm_embedding_noyear` → `_premise_block` | B without title and year, cap 2; then a separate era block (B3); without cast (B4); with the premise line in the document (B5) or as its own block (B6) (eval-runs E9) |
| `llm_embedding_style` (B7) | B6 on premise v3: movie_doc 0.60, premise 0.25, style 0.10, era 0.05, cap 2 (eval-runs E11, E12, llm-findings F14) |
| `llm_embedding_style_v5` (B8) | B7's blocks and weights on premise v5 (`premise-v5.parquet`): kind names the subject and, for comedies, the kind of comedy (eval-runs E15, llm-findings F16) |
| `llm_embedding_style_blend` (B9) | B7 and B8 blended: movie_doc 0.60, premise v3 and v5 0.125 each, style v3 and v5 0.05 each, era 0.05, cap 2. With every block present the score is the mean of B7's and B8's (eval-runs E17) |
| `llm_embedding_blend_genre1`, `_genre2`, `_genre5` (B9g1, B9g2, B9g5) | B9 with the genre re-rank, w 0.01, 0.02, 0.05. Not adopted: flat at small w, worse at 0.05 (eval-runs E19) |
| `llm_embedding_premise_v3` (B7a) | Ablation: B6's weights on premise v3, style not embedded (eval-runs E12) |
| `hybrid_notitle` → `hybrid_cap` | C with one fix added per step: no title; no people line; country 0.10; era 0.10; `director_cap: 2` (2026-12-21 experiments, eval-runs E8) |

`active_variant` picks which variant gets published: B9 `llm_embedding_style_blend` since the step 3 pick (2026-12-22, eval-runs E20). Its six blocks (`movie_doc`, `premise_v3`, `premise_v5`, `style_v3`, `style_v5`, `era`) are the published `block_scores` (contracts, `web/lib/types.ts`). Comparing A, B and C is the project's headline result.

## Step 3: Similarity

`moviegraph similars --variant X` keeps the 50 nearest films for each film, with per-block scores, in `data/similars/<variant>.parquet`.

1. **Exact kNN** (`similarity/knn.py`): the combined vectors are multiplied in batches of 1,024 with NumPy. At 10,000 films, brute force is fast enough, so there is no approximate index.
2. **Series exclusion** (`similarity/series.py`): films are grouped by franchise through Wikidata series (P179), parent series and sequel links (P155/P156). Films in the same group never appear in each other's lists; the site shows them in a "Same series" row instead. Studio catalogues such as "Studio Ghibli Feature Films" are listed in `similars.series_ignore`, so they don't count as franchises.
3. **Same director** (`knn.py`): `same_director` marks candidates sharing a director with the film. With `similars.director_cap: N` (a variant can override any `similars` setting), only the first N keep their place and the rest move to the end of the 50, so the top 20 holds at most N; the site shows the director's films in a "More from this director" row built from the catalog (`director_row`: every catalog film sharing a director, series members and the film's main list, its top 20, left out, ranked by the combined score; the spot-check report uses it too, and the site must leave out the re-weighted top 20). Director credits listed in `similars.director_ignore` (Sin City's Tarantino, The Greatest Story Ever Told's Lean; Wikidata marks neither as guest or uncredited) don't count for the flag, the cap, the row or the same-director measure (`drop_ignored_directors`); the feature blocks keep every credit.
4. **Genre re-rank** (`knn.genre_rerank`, off by default): with `similars.genre_rerank: w`, the 50 candidates are re-ordered by score + w × the Jaccard of the two films' top-level genres before the director cap, and a `genre_overlap` column is stored. Tried on B9 and not adopted (eval-runs E19).
5. **Output columns:** `qid`, `similar_qid`, `rank` (1–50), `score` (the combined cosine), `same_director` and one `bs_<block>` column per block with that block's raw cosine.

The per-block scores matter twice downstream. The site's weight sliders re-rank the 50 stored candidates in the browser with no server call. The LLM reasons use the top two blocks as evidence. There is no popularity re-rank in v1 (`similars.rerank.enabled: false`): the score is the cosine. The full path, from block vectors to the browser re-rank, is walked through in [How weights and vectors become similarities](#how-weights-and-vectors-become-similarities).

## How weights and vectors become similarities

This section is a code walkthrough of one path: from a film's data to a block vector, from the blocks to one film vector, and from film vectors to the stored scores. It ends with the browser re-rank. Line numbers are as of 2026-12-22. The formula is in the spec ([spec.md](spec.md), Combination); this section shows how the code carries it out, and where the code differs from it.

```
weights.yaml ─┐
films.parquet ─┼─► blocks.run ──► data/features/<variant>/<block>.parquet   (qid, vector) per block
LLM outputs ──┘        │
                       ▼
                 combine.run ──► Combined: unit block matrices, per-film weights, film vectors
                       │
                       ▼
                   knn.run ──► data/similars/<variant>.parquet   (rank, score, bs_<block>, same_director)
                       │
                       ▼
          publish (built)     ──► per-film JSON ──► web/lib/reweight.ts (slider re-rank of the 50)
```

### 1. The variant picks the blocks and their settings

`moviegraph features --variant X` ([cli.py](../pipeline/src/moviegraph/cli.py#L119)) calls `blocks.run` ([blocks.py](../pipeline/src/moviegraph/features/blocks.py#L246)).

- It reads `variants.<X>.blocks` from `config/weights.yaml`. Each entry is a block name with a `weight` and that block's settings (`model`, `svd_dims`, `min_films`, the document switches).
- For each block, it calls the builder registered in `BUILDERS` ([L229](../pipeline/src/moviegraph/features/blocks.py#L229)).
- It writes `data/features/<X>/<block>.parquet`: one row per film that has data for the block, `qid` plus `vector`.
- A block's name picks its builder, unless it sets `builder:` (`builder_of`). That lets one builder feed two blocks with different settings: B9's `premise_v3` and `premise_v5` both use the `premise` builder, on two snapshots. The block name is what the files and the `bs_<block>` columns are called.
- `weight` is not used here. Blocks are built without weights, so changing only weights skips this step's work: embeddings come from the cache.

### 2. How each block's vector is made

A block vector is a list of numbers that describes one aspect of a film (its plot, its genres, its release year), built so that two films that are alike in that aspect point in nearly the same direction. The cosine between the two vectors measures how alike they are. Blocks come in three kinds:

- **Text embeddings** (`plot`, `movie_doc`, `premise`, `style`, and `writer_style` as an average of them): a sentence-embedding model (bge, run locally) reads up to 512 tokens and returns a fixed-length vector, 384 numbers for bge-small and 768 for bge-base. Texts that mean similar things get nearby vectors even with no words in common.
- **Count-based vectors** (`genre`, `themes`, `director`, `cast`, `country`): one slot per genre or per Wikidata ID, filled by multi-hot or TF-IDF, then optionally compressed with SVD.
- **A hand-made shape** (`era`): the year as a point on a quarter circle.

Every builder ends in `_frame` ([L66](../pipeline/src/moviegraph/features/blocks.py#L66)). It drops films with no data and films whose vector is all zeros, so a missing block means a missing row, never a zero row.

| Block | Builder | Vector | Cosine between two films means |
| --- | --- | --- | --- |
| `plot` | `plot_block` [L75](../pipeline/src/moviegraph/features/blocks.py#L75) | bge embedding of the Plot text (768 dims for bge-base) | Plot meaning; bge cosines sit high (0.41–1 among A's stored pairs, mean 0.77) |
| `movie_doc` | `movie_doc_block` [L170](../pipeline/src/moviegraph/features/blocks.py#L170) | bge embedding of the movie document ([movie_docs.py](../pipeline/src/moviegraph/features/movie_docs.py); 384 dims for bge-small) | Everything the document says, cut at 512 tokens |
| `premise` | `premise_block` [L203](../pipeline/src/moviegraph/features/blocks.py#L203) | bge embedding of the LLM premise line, with any `Style:` part cut off by `split_style` [L197](../pipeline/src/moviegraph/features/blocks.py#L197) | Kind, premise and tone |
| `style` | `style_block` [L212](../pipeline/src/moviegraph/features/blocks.py#L212) | bge embedding of the style phrase alone (e.g. "German Expressionist"); films whose style is "none" are left out | Film movement or national tradition |
| `genre` | `genre_block` [L81](../pipeline/src/moviegraph/features/blocks.py#L81) | Multi-hot over the top-level genres | Share of genres in common (0 to 1, never negative) |
| `themes` | `themes_block` [L159](../pipeline/src/moviegraph/features/blocks.py#L159) → `id_tfidf_block` | TF-IDF over LLM theme words used by 2+ films, SVD to 128 | Shared themes, rare ones counting more |
| `director`, `cast`, `country` | `_people` [L222](../pipeline/src/moviegraph/features/blocks.py#L222) → `id_tfidf_block` [L94](../pipeline/src/moviegraph/features/blocks.py#L94) | TF-IDF over Wikidata IDs used by `min_films`+ films (cast: first `top_n`), SVD when `svd_dims` is set | Shared people or countries |
| `writer_style` | `writer_style_block` [L137](../pipeline/src/moviegraph/features/blocks.py#L137) | Mean plot embedding of the writers' *other* films | Whether the two films' writers write similar plots |
| `era` | `era_block` [L124](../pipeline/src/moviegraph/features/blocks.py#L124) | (cos θ, sin θ), θ = (year − 1910) / 120 · 90° | cos of the angle between the years: 1 for the same year, 0 for 1910 vs 2030 |

Details that change what the scores mean:

- **Embeddings** come from `embed` ([L37](../pipeline/src/moviegraph/features/blocks.py#L37)), which uses `sentence_transformers.SentenceTransformer` with the Hugging Face model named in `config/models.yaml` (`embeddings.bge_small`, `bge_base`).
  - `normalize_embeddings=True`, so each vector is already unit length.
  - Texts are encoded as passages, with no query instruction.
  - Vectors are cached in `data/cache/embeddings/<model_key>.parquet` by a SHA-256 hash of the text, so only new or changed texts are embedded again. That is why `title: false` on `movie_doc` costs a fresh embedding pass, but a weight change doesn't.
- **TF-IDF** uses `sublinear_tf=True` and IDF over the catalog, so a director with 2 films counts for more than one with 30, and a shared rare country more than a shared United States.
- **SVD can make cosines negative.** Raw TF-IDF cosines are 0 or more, but after `TruncatedSVD` two films with no ID in common can score below 0. Among A's stored pairs, `bs_director` goes down to −0.67 and `bs_cast` to −0.58. A negative block cosine lowers the total score, so having different directors counts against a pair, not just as zero. `hand_built_exact` (no SVD) exists to test this (eval-runs).
- **The era block barely separates films:** A's stored pairs average 0.97 on it, because films ten years apart still score cos(7.5°) = 0.99. Its 0.05 weight therefore moves scores by thousandths.
- **The premise and style blocks** read the `premise` LLM output (`premises`, [L188](../pipeline/src/moviegraph/features/blocks.py#L188)): `data/llm/premise.parquet`, or the frozen snapshot named by the block's `premise_file`. `split_style` cuts each line at `Style: `. The part before it goes to `premise`, and the style phrase goes to `style`.

**Worked example: B7 (`llm_embedding_style`).** Its four blocks all come from `embed` on bge-small, except era:

| Block | Weight | Text or input | Dims | Films with it (of 10,000) |
| --- | --- | --- | --- | --- |
| `movie_doc` | 0.60 | The movie document below | 384 | 10,000 |
| `premise` | 0.25 | `"<Kind>. <Premise>. Tone: <tone>."` from `premise-v3.parquet` | 384 | 10,000 |
| `style` | 0.10 | The style phrase alone, e.g. `"German Expressionist"` | 384 | 9,937 (63 answered "none", so their line has no `Style:` part) |
| `era` | 0.05 | Release year | 2 | 10,000 |

With `title: false, year: false` and `premise` left off, a B7 movie document reads, in this order (`movie_docs.document`, [movie_docs.py L44](../pipeline/src/moviegraph/features/movie_docs.py#L44)). The premise reaches B7 only through its own `premise` and `style` blocks; only B5 (`premise: true`) also puts the line first in the document:

```
Genres: <up to 8 Wikidata genre labels>.
Directed by <names>. Written by <names>. Starring <up to 5 names>.
Themes: <LLM themes job>.
Critics: <LLM reception_summary job, if the film has a Reception section>
Plot: <Wikipedia plot section>
```

So a B7 film vector, after combine, has 384 + 384 + 384 + 2 = 1,154 numbers. Counts measured on `data/features/llm_embedding_style/` on 2026-12-22.

### 3. Combine: one unit vector per film

`combine.run` ([combine.py](../pipeline/src/moviegraph/features/combine.py#L57)) reads every block file of the variant and calls `combine` ([L31](../pipeline/src/moviegraph/features/combine.py#L31)). For n films and blocks b = 1..k, with the yaml weights W_b:

1. **Align and normalize** (L36–44): each block becomes an n × d_b matrix, in catalog order. Films with no row get zeros. `l2_normalize` ([L26](../pipeline/src/moviegraph/features/combine.py#L26)) makes each non-zero row unit length, written b̂_i for film i. A block nobody has becomes one zero column.
2. **Normalize the weights** (L46–47): w_b = W_b / Σ W. The yaml weights need not sum to 1.
3. **Per-film weights** (L45, L48–50): `present[i, b]` is 1 when film i has block b. With `missing_block: redistribute`, film i's weights are p_ib = w_b · present_ib / Σ_c (w_c · present_ic). A film missing a block spreads that block's share over its other blocks, in proportion to their weights. With `zero`, p_ib = w_b · present_ib and the vector is shorter than 1.
4. **Concatenate** (L53): v_i = [√p_i1 · b̂_i1 ‖ √p_i2 · b̂_i2 ‖ … ‖ √p_ik · b̂_ik]. Every row has length 1, because Σ_b p_ib = 1.

The result, `Combined` ([L19](../pipeline/src/moviegraph/features/combine.py#L19)), holds four aligned fields. Row i of every array is film `qids[i]`. Only two functions read it: `top_k` and `director_row` in `similarity/knn.py`. `director_row` is called by `evals/run.py` (`_director_rows`) for the spot-check report.

| Field | Shape | Holds | Read by | Decides |
| --- | --- | --- | --- | --- |
| `qids` | n | QIDs in `films.parquet` order | `top_k` ([L31](../pipeline/src/moviegraph/similarity/knn.py#L31), [L52–53](../pipeline/src/moviegraph/similarity/knn.py#L52)), `director_row` ([L100](../pipeline/src/moviegraph/similarity/knn.py#L100), [L106–108](../pipeline/src/moviegraph/similarity/knn.py#L106)) | Which film each row is. It gives n, turns row numbers back into `qid` and `similar_qid`, finds a film's row, and checks the `exclude` set |
| `vectors` | n × Σd | v_i, unit rows | `top_k` ([L38](../pipeline/src/moviegraph/similarity/knn.py#L38)), `director_row` ([L105](../pipeline/src/moviegraph/similarity/knn.py#L105)) | Which films are similar and in what order: `score`, the top 50, the director row's order. Weights reach the rankings only through this field |
| `blocks` | block → n × d_b | b̂, unit rows, zeros where missing | `top_k` ([L55](../pipeline/src/moviegraph/similarity/knn.py#L55)), after the 50 are chosen | Why: the `bs_<block>` raw cosines that become `block_scores`. They don't affect the ranking |
| `weights` | n × k | p, per-film weights after redistribution | Tests only (`test_features.py`, `test_similars.py`) | Nothing at run time. A record of how much each block really counts for each film; the browser re-rank would need it (step 5) |

**The rule they rely on:** `qids` follows `films.parquet` order (`combine.run`, [L61](../pipeline/src/moviegraph/features/combine.py#L61)). The series list and `films["director_qids"]` that `knn` uses are built from the same file, so `series[i]` and `dirs[i]` describe the film in `vectors[i]`. Nothing checks this. Filtering or reordering films in only one of these places would make the series and director checks compare the wrong films.

**The score of two films** is the dot product of their vectors:

  score(i, j) = v_i · v_j = Σ_b √(p_ib · p_jb) · cos_b(i, j)

- **When both films have every block**, p_ib = p_jb = w_b, and the score is Σ_b w_b · cos_b(i, j). This is the spec's "weighted sum of block cosines", and each weight is that block's exact share.
- **When either film misses a block**, cos_b = 0 for that block, and every other block is weighted by the geometric mean of the two films' own weights. The score is then not Σ_b w_b · cos_b.
  - Measured on A's 500,000 stored pairs: the formula above matches `score` to 6 × 10⁻⁷ on every pair. Σ_b w_b · `bs_b` matches only on the 191,301 pairs (38%) where both films have all seven blocks. On the rest it is off by 0.074 on average, and by up to 0.31.
  - Only 5,552 of 10,000 films have all seven of A's blocks. `writer_style` is missing for 3,135, `director` for 2,165, `cast` for 1,302 and `genre` for 363.
  - Tests: `test_combined_dot_is_weighted_sum_of_block_cosines` and `test_score_with_a_missing_block_uses_both_films_weights` in `tests/test_similars.py`.
- B to B5 are not affected: every film has `movie_doc` and `era`. From B6 on, a film without a premise line misses the `premise` block. In B7, every film has a premise, but the 63 films whose style is "none" miss the `style` block, so their pairs use the redistributed formula.

### 4. kNN: the 50 candidates and their block scores

`moviegraph similars --variant X` calls `knn.run` ([knn.py](../pipeline/src/moviegraph/similarity/knn.py#L122)). It reads the merged `similars` settings: global, overridden by `variants.<X>.similars` (`settings`, [L118](../pipeline/src/moviegraph/similarity/knn.py#L118)). Then `top_k` ([L30](../pipeline/src/moviegraph/similarity/knn.py#L30)) runs:

1. **Scores** (L38): for 1,024 films at a time, `vectors[batch] @ vectors.T`. Every pair is scored with exact cosines; there is no approximate index.
2. **Exclusions** (L40–42): the film itself and every film in its series group (`similarity/series.py`) are set to −∞.
3. **Top 50** (L43–48): `argpartition` finds the 50 best, then a stable sort orders them. `rank` 1 is the highest `score`.
4. **Block scores** (L55): `bs_<block>` = b̂_ib · b̂_jb for each kept pair, the raw cosine with **no weight applied**, and 0 when either film misses the block. These are the `block_scores` the site and the LLM reasons get.

Then `mark_same_director` ([L74](../pipeline/src/moviegraph/similarity/knn.py#L74)) flags pairs sharing a director. If `director_cap` is set, `cap_same_director` ([L83](../pipeline/src/moviegraph/similarity/knn.py#L83)) keeps the first N flagged candidates in place and moves the rest, in order, behind all others. This only changes `rank`; `score` keeps the cosine. `similars.rerank` (popularity) is off in v1, and `similarity/rerank.py` is a stub.

Scores are compressed: in A, the rank-1 candidate averages 0.72 and the rank-50 one 0.62. That is why the spec doesn't use the raw score as a confidence threshold.

### 5. Re-ranking in the browser

`reweight` ([web/lib/reweight.ts](../web/lib/reweight.ts)) re-ranks the 50 stored candidates with the slider weights:

  s(j) = Σ_b (W_b / Σ W) · block_scores_b(j)

It then sorts, applies the same director cap (it drops the extra same-director candidates instead of moving them), and keeps 20.

**Known gap: this is not the pipeline's formula when a film misses a block.**
- The browser uses one weight per block for every pair, and counts a missing block as a cosine of 0. The pipeline instead moves that block's weight to the film's other blocks (step 3).
- So with the sliders left at the variant's own weights, the site's list differs from the pipeline's. For A, simulating `reweight` on the stored candidates keeps on average 14.1 of the pipeline's top 20, and the list is identical for only 0.6% of films.
- For B and its no-title variants (one block), and for B2–B5 (`movie_doc` and `era`, which every film has), the two agree exactly. B6 will differ for films without a premise line.
- Fixing this needs a presence flag per block for each film in the published JSON, because a stored `block_scores` of 0 can't tell "missing" from "no overlap" (genre). `reweight` could then use Σ √(p_ib · p_jb) · cos_b with the slider weights, and the default sliders would reproduce the pipeline's list.
- The measurement comes from a scratch script, not repo code yet. It should become a repo measure before it is cited as evidence. Open in the journal.

## Step 4: Clustering and graph

Clusters and the graph use the same film vectors as the similars, but in a reduced space. `moviegraph clusters` (clustering and the 2D map, 2026-12-22), the cluster names `moviegraph cluster-table` and `moviegraph graph` (2026-12-24) are built.

**Clusters** (`clustering/`):

1. `umap_hdbscan.py` (built): the active variant's combined vectors, UMAP to 10 dimensions (cosine, `n_neighbors=30`, `min_dist` 0, seed 0; cached as `data/clusters/<variant>/umap10.npy`), then HDBSCAN (`min_cluster_size=15`). Two levels: broad clusters for navigation, then HDBSCAN again inside each broad cluster for sub-clusters (`leaf` selection, `min_samples` 1, eval-runs E23; a cluster too small or too uniform to split is one sub-cluster). Noise films take the majority cluster of their 15 nearest clustered films (`soft_assign`) and are flagged `soft`. Settings: `weights.yaml` `clusters`. Outputs `assignments.parquet`, `clusters.parquet`, `measures.json` (DBCV, noise share before soft assignment (reported, not gated), largest broad share), which `moviegraph evals` adds to its scores. `moviegraph cluster-sweep` records the broad-level checks over a grid of settings (eval-runs E22).
   - `map2d.py` (built): a separate UMAP to 2 dimensions (`min_dist` 0.1) → `map.parquet` (`map_x`, `map_y`).
2. Cluster names (built in `llm/jobs/cluster_names.py`): one `cluster_name` item per cluster with its top TF-IDF themes (document frequency over films), top 3 genres and 10 most popular core titles. The LLM returns a 2–5 word name and a one-line description. A cluster keeps its name while its membership changes by 20% or less (Jaccard ≥ 0.8 with the cached members); an unsplit broad cluster's only sub-cluster shares its name. `judge_cluster_name` (`qwen3:8b`) scores the fit (eval-runs E24); the gate uses the fit calibrated with human labels on a sample (`evals/metrics/name_labels.py`, eval-runs E27).
3. `naming.py` (built, `moviegraph cluster-table`, run by `make names` after the naming job): the published `clusters` table (contracts/schema.sql) → `clusters_table.parquet`: `cluster_id` (one id space: broad 0–65, sub 66–242 on B9), `parent_id` (null for broad), `name`, `description`, `size` (after soft assignment), `top_keywords` (the namer's TF-IDF themes, 10), `representative_qids` (10 most popular members, core members first: the titles the namer and judge saw). It refuses to write if any cluster lacks a name, a name was made for other members (names older than the clustering), a parent is not a broad cluster, or a size differs from the assignments. On B9: 243 rows, 211 distinct names; 26 names are an unsplit broad cluster and its identical sub-cluster, and 4 names repeat across different clusters (E26).

**Graph** (`graph/`):

`moviegraph graph` runs the three steps (settings: `weights.yaml` `graph`; outputs in `data/graph/<variant>/`; about 7 minutes, almost all of it betweenness).

1. `edges.py` (built) → `edges.parquet`: each film's top 5 similars under the default ranking become undirected, deduplicated edges: `source` < `target`, `score` (the cosine, equal from both sides), `reason_text` (from the direction where the pair ranks higher; null until the reason job runs, step 5), `cross_cluster` (different broad clusters), `mutual`. B9: 40,303 edges from 50,000 directed pairs (9,697 mutual), 26% cross-cluster, one connected component; degree median 6, max 135.
2. `bridges.py` (built) → `bridges.parquet` (`qid`, `degree`, `clusters_reached`, `betweenness`, `bridge`): a bridge film has neighbours in 3+ broad clusters and betweenness in the top 5%. Betweenness is exact: sampling 500 sources matched the exact bridge set at Jaccard 0.66, 2,000 at 0.84. The cluster test alone is too loose (41% of films reach 3+ clusters). B9: 417 bridge films.
3. `export.py` (built) → `data/site/<variant>/map.json` (until 2026-12-26 `data/graph/<variant>/json/`; contract `contracts/json/map.schema.json`): the 2,000 most popular films at their 2D UMAP position, the edges among them, and the broad clusters for colours; and `json/graph/<qid>.json` (`graph.schema.json`), one per film: its 2-hop neighbourhood over each film's own top 5 (at most 1 + 5 + 25 = 31 films, the spec's "about 30"; median 23), each node with its `hop`, plus every edge among those films. Following undirected edges instead gives a median of 64 films and up to 546, because popular films sit in many other films' top 5. B9: `map.json` 539 KB with 2,159 edges; the 10,000 files total 79 MB.

**Site JSON** (`site/__init__.py`, `moviegraph site-json`, about 10 seconds): the per-movie and per-cluster files the site reads, written into `data/site/<variant>/` beside the graph files, so that folder is exactly what the CDN serves.

- `movie/<qid>.json` (`contracts/json/movie.schema.json`): the catalog fields, the top-level genres, the broad cluster, the films of the same Wikidata series by year, up to 10 more films by the same directors, the director cap, and the 50 candidates in default rank. Each candidate carries its per-block scores, short reason labels (`moviegraph evidence`) and the reason sentence. The reason job writes one sentence per undirected pair, so the sentence is joined in either direction; it is null for most candidates past the top 5.
- `cluster/<id>.json` (`cluster.schema.json`): the clusters-table row, the parent or the sub-clusters, the representatives, and every member, most popular first.
- In development, `npm run data` (web) serves that folder on port 3001 with CORS, and `web/.env.local` points `NEXT_PUBLIC_CDN_BASE` at it. `npm run check:site` validates map.json and a sample of the other files against the contracts.

## Step 5: LLM jobs

Every LLM call in the pipeline goes through one resumable work queue and a local Ollama server. There are five jobs; each has a builder in `llm/jobs/<job>.py` and runs with `moviegraph llm-job <job> --hours N`.

| Job | Input | Output | Used by | Status |
| --- | --- | --- | --- | --- |
| `themes` | Plot | Themes as JSON | `themes` block, movie documents | Done: 10,000 films, 0 failed |
| `reception_summary` | Reception text | ~80-word critics' summary | Movie documents | Done: 8,545 of 8,546 films, 1 failed |
| `premise` | Plot + reception summary | Kind, premise, tone (and structure, not kept) as JSON, joined into one line | `premise` block, movie documents (`premise: true`) | Built; v2 benchmarked, full run next (2026-12-21) |
| `cluster_name` | TF-IDF themes, top genres, 10 most popular core titles (`llm/jobs/cluster_names.py`) | Name + one-line description | `data/clusters/<variant>/names.parquet` → `clusters` table | Built; v9 run in full: countries and series shown; duplicates and false membership claims renamed in one round, with a retry check and a code repair (llm-findings F36, F37, F46–F48) |
| `judge_cluster_name` | Name, description, 10 representative titles (`llm/jobs/judge_cluster_names.py`) | Fits or not, with a reason | `name_fit.parquet` → `cluster_name_fit` | Built; v1 in production; v3 and v4 (stricter, with the written rule) agree with the labels less and were not kept (F38–F41) |
| `reason` | Evidence per pair (`similarity/evidence.py`, `moviegraph evidence`): titles and the shared style, kind, tone, genres, themes and people only, no per-film premise lines (`llm/jobs/reasons.py`; one item per unordered pair that shares something, 40,178 on B9); sentences that copy a line name or mix up lines are retried once, then left to the labels | One sentence of 25 words or fewer | `data/llm/reasons.parquet` → `similar_movies.reason_text`, graph edges | Built and run: v7 with the line checks, 39,483 sentences, 2026-12-25 (llm-findings F33–F35, eval-runs E31) |
| `judge_reason` | Evidence text and sentence (`llm/jobs/judge_reasons.py`): a fixed random 1,000 of the production pairs, chosen by a hash of the pair (`reasons.judge_sample`), or a saved reason benchmark (`benchmark --source`) | Supported or not, with the unsupported claims | `data/llm/reason_faithfulness.parquet` → `reason_faithfulness` (95% lower bound) | Built; qwen3:8b with `think: true` for this prompt only (`models.yaml` `llm.prompt_options`), about 1,070 an hour |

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
| Diagnostics (no threshold) | Year-matched co-rating (random partners within 2 years); same-director, same-year and same-country shares of top-10 pairs; `co-rating-ci` for seed spread, bootstrap interval and paired differences; must-include pairs (`moviegraph pairs`: recall@5, recall@20, found@50 on `evals/datasets/must_include_pairs.csv`, dev split while tuning) | Recorded with every run | Yes |
| Cluster quality | HDBSCAN DBCV; largest cluster share (noise share reported, not gated since 2026-12-23) | > 0.3; < 10% | B9: 0.444, 7.45% (pass); noise 34.9% |
| Cluster name fit | LLM judge (`judge_cluster_name`, `qwen3:8b`) on the 10 representative titles | Reported (was ≥ 90%) | B9, cluster_name v9: raw judge 0.912, uncalibrated (v6's labels are stale); v6 calibrated 0.423 (E36) |
| Cluster name claims | Code: membership claims (country, industry, franchise, studio, movement) against the 10 titles' Wikidata and Wikipedia lead (`evals/metrics/name_claims.py`) | No false claim | v9: 0 of 217, PASS (E39); v6: 12, FAIL (E37) |
| Reason faithfulness | LLM judge (`judge_reason`, qwen3:8b with reasoning on) on a random 1,000 of the reasons vs their stored evidence, gated on the 95% lower bound; calibrated on 200 labels (`moviegraph reason-labels`) | ≥ 95%, judge agreement ≥ 90% | PASS: 967 of 1,000, 95% low 0.954 (eval-runs E31); judge agreement with the AI-assisted labels 0.906, awaiting the user's review, not yet in the gate |
| Search relevance, grounding | 60 hand-written queries; returned titles were retrieved | nDCG@10 ≥ 0.6; 100% | Scorer and offline v1 search built (`evals/metrics/search.py`, `moviegraph.search`, 2026-12-26); grounding 1.0; nDCG@10 0.632 with AI-drafted queries and pooled AI grades (listed-only 0.237; journal 2026-12-26) |

No winner yet (2026-12-21). By the user's spot-check, the best lists come from the movie document without title, capped at 2 same-director films (`llm_embedding_notitle_cap`, about 28 of 47 right, co-rating 4.18×; year-matched 1.95×). Its successor without the year (`llm_embedding_noyear_era`) is the base for the premise experiment. A scores 3.70× and the plot-only baseline 2.58×.

**Co-rating rewards the release year by itself:** random pairs that only share a year score 2.15× random. The year-matched score removes that (same-year random pairs: 1.07×); the gate still uses the plain score until the spec changes (eval-runs E9). Every run is logged in [eval-runs.md](eval-runs.md). MovieLens is used only locally for evals and never published ([ADR 0001](adr/0001-open-data-only.md)).

## Step 7: Publish

`make publish` runs `make evals`, then `moviegraph publish` (`publish/release.py`, built 2026-12-26, not yet run against R2 or a production database). It sends results to two places, both tagged with the run's `run_id`.

1. **Checks** (all refuse; `--dry-run` stops after them): every gate threshold passes on the run's `eval_scores` (the variant's latest run in `data/runs/`, or `--run`); the config hashes equal today's; the measured inputs (similars, cluster assignments, the clusters table, `reasons.parquet`, movie documents and their embeddings) are no newer than the run; `data/site/<variant>/` has one movie and one graph file per film, one cluster file per cluster, and a `map.json` newer than those inputs. On 2026-12-26 the dry run on E40 refuses with one problem only: `judge_human_agreement: missing`.
2. **R2** (`publish/to_r2.py`, boto3 on R2's S3 API): every JSON file under `<bucket>/<run_id>/`, gzipped (`Content-Encoding: gzip`), `Cache-Control: public, max-age=31536000, immutable`. A rerun skips files whose ETag (MD5 of the gzipped bytes) already matches, so an interrupted upload resumes. After a count check it writes `<run_id>/_manifest.json` (file counts, bytes, a digest), the completion marker.
3. **Neon** (`publish/to_postgres.py`): in one transaction, drops and recreates the four data tables from `contracts/schema.sql`, COPYs the same rows as the dev load with the real `run_id`, unmarks every `pipeline_runs` row and inserts this run marked published. `pipeline_runs` is never dropped. When a run is already published, the database holds the old and new tables until the commit (2 × 198 MB of tables; Neon showed 0.23 GB used for one copy on 2026-12-26, against the free tier's 0.5 GB); when none is (the first publish, over the dev tables), the old tables are dropped and committed first, so the peak is one copy. The sizes before, at the peak and after are printed. `reason_evidence` stays empty, as in the dev load (nothing reads it).
4. The local `run.json` gets `published: true`, `published_at` and `cdn_prefix`.

Settings in the repo-root `.env`: `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET`, `R2_PUBLIC_BASE` (the bucket's public URL) and `NEON_DATABASE_URL`.

- **Neon (Postgres + pgvector):** the tables are loaded with `COPY`. The schema is [`contracts/schema.sql`](../contracts/schema.sql).
- **Cloudflare R2 (static JSON):** one file per film, the cluster files, `map.json` and the 2-hop graph files. Their shapes are the JSON Schemas in [`contracts/json/`](../contracts/json/), each with a sample in `samples/`.

| Published table | Holds | Read by |
| --- | --- | --- |
| `movies` | Title, year, genres, people, overview, Wikipedia link, series, popularity, cluster IDs, map position | Search results; also exported to JSON |
| `similar_movies` | 50 candidates per film: rank, score, `block_scores`, reason labels, reason sentence and its evidence | Exported to per-film JSON |
| `clusters` | Name, description, parent, size, keywords, 10 representative QIDs | Exported to cluster JSON |
| `movie_docs` | Document text, reception summary, 384-dim bge-small embedding (HNSW index) | The search API route |
| `pipeline_runs` | Run ID, weights version, model versions, prompt fingerprints, scores, `published` | Audit and the write-up |
| `graph_edges` | Source, target, score, reason, cluster-crossing flag | Not in `schema.sql`: the edges are published only inside the graph JSON |

Each side switches atomically: Neon at the commit, the pages when `NEXT_PUBLIC_CDN_BASE` (Vercel) is set to `<R2_PUBLIC_BASE>/<run_id>` and the site redeploys. Older prefixes stay in R2 as a rollback (point the variable back). Between the commit and the redeploy, pages read the previous run's JSON while search reads the new tables. A change to a published shape means updating the contract, its sample, `web/lib/types.ts` and the pipeline writer together.

## Step 8: Serving in the Next.js app

The Node app on Vercel only serves results; nothing is computed per visit except one search query. There is no LLM at request time in v1.

| Page or route | Reads | How |
| --- | --- | --- |
| `/movie/[qid]` | `movie/<qid>.json` on R2 | `lib/cdn.ts` fetches it, cached for 24 hours |
| Weight sliders on the movie page | The 50 candidates' `block_scores` in that JSON | Built (2026-12-26): four slider groups (`lib/blocks.ts`); untouched they show the stored top 20, moved they re-rank with `lib/reweight.ts` |
| `/cluster/[id]` | `cluster/<id>.json` on R2 | Built (2026-12-26): name, LLM description, shared themes, parent or sub-clusters, typical films, every member film (60 shown, then "Show all"), and a link to `/graph?cluster=<broad id>`, which lights that cluster and frames it |
| `/about` | Nothing (static) | Built (2026-12-26): how similars, reasons, clusters and search are made, the gate table copied from eval-runs E40 (update it with each published run), its threats, and the CC BY-SA / CC0 credits |
| `/graph` | `map.json`, then `graph/<qid>.json` on click | Built (2026-12-26): Sigma.js 4 (`components/MovieMap.tsx`, `lib/graph.ts`). The full map draws the 2,000 films at their UMAP positions, coloured by broad cluster and sized by log pageviews; hover lights a film's links, a toggle shows the 68 bridge films, the legend picks one cluster. `?focus=<qid>` (a click, a map search result or the movie page's link) draws that film's 2-hop file in a radial layout: the film, its top 5 on a ring, each second-hop film beside the first-hop film it is most similar to. Hovering a line shows the pair's reason; the side panel lists the top 5 with their reasons as text. A qid with no file falls back to the full map |
| `/api/search?q=` | `movie_docs` + `movies` on Neon | The only server code (below) |

**Search** (`web/app/api/search/route.ts`, `lib/search/`; built 2026-12-26, the same as the Python search the evals measured):

1. Rejects queries under 2 or over 200 characters; limits each IP to 30 a minute in production (in memory, per server instance).
2. Parses the query (`lib/search/parse.ts`), a port of `pipeline/src/moviegraph/search`. It reads "like <title>" (with a port of Python's `difflib` close matching), genre words and years. The rules are `lib/search-rules.json`, generated from `config/search.yaml` by `moviegraph search-parity`; a pipeline test fails if they drift. `npm run check:search-parse` runs the shared cases (`contracts/search_parse_cases.json`, in CI) and, locally, Python's own parses of 77 queries (`data/search/parity.json`): all match.
3. Embeds the search text in Node with transformers.js (`lib/embed.ts`: `Xenova/bge-small-en-v1.5`, CLS pooling, normalized). Checked against the pipeline's `bge_small`: cosine 1.000000 and the same top 50 on three queries. The model files (fp32 `onnx/model.onnx`, 133 MB, and the tokenizer) are fetched before `npm run dev` and `npm run build` by `scripts/fetch-model.mjs` into the git-ignored `web/models/`, at a pinned revision (`ea104dac`) with each SHA-256 checked, and the embedder never downloads at request time (`allowRemoteModels: false`). `next.config.ts` bundles them with the search route, plus onnxruntime-node's Linux x64 runtime, which the file tracer misses because transformers.js loads it with `createRequire`; other platforms' binaries, onnxruntime-web and the local download cache are excluded. Traced size on Windows 191 MB (model 134, runtime 46, transformers.js 8); Vercel's function limit is 250 MB.
4. Runs one SQL query on Neon (`lib/search/run.ts`). It takes the top 50 searchable films by cosine, with the genre and year filters, minus the reference film, then adds the reference's first 20 stored similars that pass the filters. With a reference, the score is 0.5 × cosine to the query + 0.5 × cosine to the reference's document. The top 10 are returned. The scan is exact (ordering by an expression the HNSW index cannot serve): about 50 ms on 8,546 rows, and exactly the Python top 50, where the index at pgvector's default `ef_search` (40) returned 80% of them.
5. Returns JSON with `s-maxage=86400`, so identical queries are cached for 24 hours.

`npm run check:search-results` (needs `npm run dev` and the database) compares the route's top 10 with Python's: 77 of 77 identical, median 78 ms, p95 101 ms from the dev machine (2026-12-26). All four pages are built.

**Development database:** `moviegraph dev-db` loads `contracts/schema.sql` and the active variant's tables into the database in `NEON_DATABASE_URL`: 10,000 movies, 243 clusters, 8,546 movie documents and 500,000 similar-movie rows without the evidence JSON, 197 MB. It skips the eval gate, tags rows `dev-<time>` and marks nothing published, so it is not the publish step. It refuses to touch existing tables without `--replace`. `web/next.config.ts` reads the repo-root `.env`, so the database URL lives in one file.

## Running it end to end

A full run, from `pipeline/` with Ollama running. Long LLM jobs resume where they stopped, so they can be split over several sessions.

```bash
uv run moviegraph ingest                                  # catalog
uv run moviegraph llm-job themes --hours 2                # LLM themes
uv run moviegraph llm-job reception_summary --hours 2     # critics' summaries
uv run moviegraph llm-job premise --hours 2.5             # kind, premise, tone
uv run moviegraph features --variant hybrid               # blocks + combine
uv run moviegraph similars --variant hybrid               # 50 candidates per film
uv run moviegraph evals    --variant hybrid               # scores + run record
uv run moviegraph clusters                                # milestone 4
uv run moviegraph cluster-table                           # the published clusters table, after the names
uv run moviegraph graph                                   # edges, bridges, map.json and the 2-hop files
make reasons HOURS=1.5                                    # milestone 5
make publish                                              # evals, then moviegraph publish (gated)
uv run moviegraph publish --dry-run                       # only the gate, freshness and completeness checks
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
| Evals: co-rating (plain and year-matched), `co-rating-ci`, must-include pairs, genre coherence, coverage, same-director/year/country shares, spot-check, run registry, gate | Built |
| Clustering, 2D map | Built; DBCV and size checks pass on B9 (noise check dropped, eval-runs E22) |
| Cluster names, `clusters` table export | Built; v9 names; no false claims (E39); `clusters_table.parquet` rebuilt 2026-12-26 |
| Graph: edges, bridges, `map.json`, 2-hop files | Built (2026-12-24); 40,303 edges, 417 bridge films; reasons joined into the edges (2026-12-26) and the JSON moved to `data/site/<variant>/` |
| Site JSON: `movie/<qid>.json`, `cluster/<id>.json` (`moviegraph site-json`) | Built (2026-12-26); 10,000 movie files (49,021 of the 50,000 top-5 candidates with a reason), 243 cluster files; contracts `movie` and `cluster`; served locally by `npm run data` in `web/` |
| LLM reasons and judge | Stubs (milestone 5) |
| Search parser, eval set, web route | Built (2026-12-26): Python search and the 60-query eval (E40); the web route ports the parser and retrieval and matches Python on 77 of 77 queries; home-page search box; dev database loaded (`moviegraph dev-db`) |
| Publish to Neon and R2, live site | Publish built (2026-12-26): `moviegraph publish` with gate, freshness and completeness checks, R2 sync under `<run_id>/`, Neon load in one transaction; tested with a fake R2 client, not yet run for real (the gate fails on `judge_human_agreement`, and the R2 bucket and Vercel project are not set up) |
