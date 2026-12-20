# Similarity eval runs

Every run of `moviegraph evals`, which scores one variant's similar-movie lists, with what changed since the run before. Newest first. These are the numbers behind the A vs. B vs. C comparison, the project's headline result. LLM benchmarks are in [benchmarks.md](benchmarks.md), and conclusions about the LLMs in [llm-findings.md](llm-findings.md).

Each run has a folder `data/runs/<run_id>/` (local only) holding `run.json`, with config versions, models and every score, and `spotcheck.md`, the top 10 for the 50 spot-check titles. `uv run moviegraph runs` lists them.

## Method

| | |
| --- | --- |
| Pipeline | `uv run moviegraph features --variant X && uv run moviegraph similars --variant X && uv run moviegraph evals --variant X`, from `pipeline/` |
| Similars | Exact cosine kNN over the combined vector (per-block vectors L2-normalized and scaled by √weight); top 50 per film, excluding the film itself and films in the same series group (`similarity/series.py`) |
| Co-rating agreement | For each top-10 pair with both films in MovieLens 25M, the Jaccard overlap of the users who rated each film ≥ 4, averaged over pairs. Divided by the same mean over random pairs drawn for the same source films (`numpy` generator, seed 0). Implementation and rationale: `pipeline/evals/metrics/similars.py`. Spec threshold: ≥ 3× random |
| Genre coherence | Share of top-10 pairs that share at least one top-level genre (`config/genres.yaml`), over films that have a genre. Threshold: ≥ 0.8 |
| Coverage | Share of films with a full list of 20 similars. Threshold: ≥ 0.99 |
| Spot-check | Top 10 for the fixed 50 titles (`pipeline/evals/datasets/spotcheck_50.csv`), read by eye |
| Determinism | Embeddings are cached by text hash, kNN is exact and the random pairs are seeded, so rerunning one configuration gives the same scores. Score differences between runs therefore come from configuration or data changes, not noise. How sensitive the score is to the choice of random pairs (the seed) is not yet measured (see "Open") |

**Embedding speed:** `BAAI/bge-base-en-v1.5` embedded 9,999 plot texts in 118 s on the RTX 5060 Ti (about 85 texts/s, log `features-20261220-081910.log`). Before that, PyTorch was the CPU build; its speed was not recorded.

## Runs

| Run | Variant | Catalog | Change since previous run | Co-rating × random | Genre coherence | Coverage | Films in MovieLens | Top-10 pairs scored |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `20261220-144146-hand_built_exact` | hand_built_exact | ingest v4 | Director and cast without SVD (exact TF-IDF space); weights v3 | 3.418 | 0.999 | 1.000 | 7,110 | 54,599 |
| `20261220-141502-hand_built` | hand_built (A) | ingest v4 | Seven blocks with LLM themes; first variant A run | **3.700** | 0.999 | 1.000 | 7,110 | 55,475 |
| `20261220-103623-plot_only` | plot_only | ingest v4 | Studio Ghibli Feature Films (Q104830727) added to `series_ignore` | 2.577 | 0.802 | 1.000 | 7,110 | 54,190 |
| `20261220-103558-plot_only` | plot_only | ingest v4 | First run on the full v4 rebuild | 2.566 | 0.802 | 1.000 | 7,110 | 54,186 |
| `20261220-083039-plot_only` | plot_only | partial v4 | Series grouping turned on (1,840 films in 588 groups) | 2.604 | 0.801 | 1.000 | 7,118 | 54,344 |
| `20261220-083001-plot_only` | plot_only | partial v4 | Catalog rebuilt with v4 Wikidata stages (`mul` labels, all P179 series, sequel links, P31 classes); no series grouping yet | 2.579 | 0.801 | 1.000 | 7,118 | 54,359 |
| `20261220-082145-plot_only` | plot_only | ingest v3 | First baseline | 2.582 | 0.806 | 1.000 | 6,859 | 51,921 |

**Catalog:**
- **"Partial v4"** means only the Wikidata and catalog stages were rerun with v4 code, so the candidates were still v2: Akira and Spirited Away were missing.
- **The full v4 rebuild** finished at 08:38 and adds 97 anime films.

**Configs:** all runs used genres v1 and the `bge-base-en-v1.5` plot embedding. The `weights.yaml` version was 2 for every run except `hand_built_exact` (v3).

**Raw parts of the score** (mean Jaccard, top-10 pairs / random pairs):

| Run | Top-10 pairs | Random pairs |
| --- | --- | --- |
| `hand_built_exact` | 0.0267 | 0.0078 |
| `hand_built` | 0.0287 | 0.0077 |
| plot_only, 10:36 | 0.0197 | 0.0076 |
| plot_only, 08:21 | 0.0205 | 0.0079 |

## Findings

### E1. The plot embedding alone gives about 2.6× random and misses the 3× gate

- **Evidence:** five plot-only runs across three catalog states scored between 2.566 and 2.604.
- **By eye:** the lists are plot-driven (Jaws → shark films, Seven Samurai → Kurosawa). They miss when plots match but tone differs (Mad Max: Fury Road → Beavis and Butt-Head Do America).
- **Status:** the user reviewed the spot-check of `103623` and judged it OK, so milestone 1 passed and this run is the baseline (2.58×).

### E2. Leaving same-series films out of the lists costs no measured agreement

- **Evidence:**
  - Turning on series grouping (`083001` → `083039`) moved co-rating from 2.579 to 2.604, and genre coherence from 0.8013 to 0.8014.
  - Ignoring the Ghibli "series" (`103558` → `103623`), so that Ghibli films can appear in each other's lists again, moved co-rating from 2.566 to 2.577. Spirited Away's list gained Ponyo.
- **Interpretation:**
  - One might expect sequels to be easy wins for co-rating, since fans rate a whole franchise. Here, leaving them out did not lower the score: it rose slightly.
  - So the spec's choice, sequels in a separate "Same series" row, has no measured cost.
  - Both changes are about 1% of the score.
- **Caveat:** the score uses one fixed draw of random pairs, and its sensitivity to the seed is unmeasured. Differences of about 0.01–0.03 may be within that uncertainty.

### E3. Hand-built features (variant A) lift co-rating from 2.58× to 3.70× random

- **Evidence:** `hand_built` against `103623`. The blocks and their weights:

  | Block | Weight | Encoding |
  | --- | --- | --- |
  | plot | 0.40 | bge-base |
  | genre | 0.15 | multi-hot |
  | themes | 0.15 | LLM themes, TF-IDF, SVD 128 |
  | director | 0.10 | min 2 films, SVD 64 |
  | writer style | 0.10 | — |
  | cast | 0.05 | top 5, min 3 films, SVD 64 |
  | era | 0.05 | — |

  - Co-rating rose from 2.577 to 3.700, so variant A passes the 3× gate.
  - The top-10 Jaccard rose from 0.0197 to 0.0287, while the random baseline stayed at 0.0077.
- **Block coverage:**
  - plot 10,000 films; genre 9,637; themes 10,000; director 7,835; writer style 6,865 (69%); cast 8,698; era 10,000.
  - SVD keeps 34% of the variance for themes, 14% for director and 7% for cast.
- **Genre coherence near 1 (0.999) is partly circular:** the genre block (weight 0.15) is built from the same top-level genres the metric checks. It no longer separates variants that include a genre block.
- **By eye:** directors now group (Kurosawa, Hitchcock, Chaplin, Ghibli). Weak lists: Breathless (Pulp Fiction, The Hate U Give) and Singin' in the Rain (Sex and the City).
- **Status:** the user reviewed the spot-check and judged it good, so milestone 2 passed.
- **Open:** the contribution of each block is unknown, because all six were added at once (see llm-findings F5 for themes).

### E4. SVD on the director and cast IDs helps (a negative result for the exact space)

- **Evidence:** `hand_built_exact` is variant A with `svd_dims: null` for director (1,886 dimensions) and cast (3,909 dimensions). It scored 3.418, against 3.700 with SVD 64.
  - Top-10 lists share 7.2 of 10 films with `hand_built`.
  - Genre coherence and coverage are unchanged.
- **Mechanism:**
  - In the exact space, two films score above 0 on these blocks only if they share a person. In the top 10, the mean cast score dropped from 0.158 to 0.017 and the mean director score from 0.22 to 0.13.
  - SVD gives partial credit to people who work in the same circles, and MovieLens users reward that.
- **By eye:** the spot-check barely moved; Breathless and Singin' in the Rain are still weak.
- **Decision:** keep SVD 64. `hand_built_exact` stays in `weights.yaml` as the recorded experiment.

## Record-keeping gaps (found 2026-12-20, fixed for future runs)

- **Changes without a version bump:** adding Ghibli to `series_ignore`, between `103558` and `103623`, changed `weights.yaml` without bumping its version, so both runs say weights v2. Run records now also store a SHA-256 of each config file (`config_hashes`), so such a change shows even without a bump.
- **LLM inputs not recorded:** the `hand_built` runs used LLM themes, but `prompt_fingerprints` was empty and `model_versions` named only the embedding model. Records now include the prompt fingerprint and Ollama tag for each LLM-built block (themes; and themes plus reception_summary for the movie document), and the writer-style embedding model.
- **What to assume for the two `hand_built` runs:** themes came from prompt v2 (`4c22dc7fa6f91fe6`) on `llama3.1:latest`, queue fingerprint `02ff674b8710ad6e`, the only themes output ever produced (benchmarks.md, themes full run).
- **What the records still cannot show:** they name the prompt and model configured at eval time, not the ones that actually produced the stored LLM outputs. The two match as long as the job was rerun after the last prompt or model change.

## Open

- **Seed sensitivity of co-rating:** rescore the existing similars with several random-pair seeds to put an interval on each score. This decides whether differences like E2's (≈ 0.01–0.03) mean anything.
- **Leave-one-out ablation of variant A's blocks** (E3, llm-findings F5).
- **Variants B (`llm_embedding`), B-base (`llm_embedding_base`) and C (`hybrid`):** these wait on the reception summaries (step 3).
