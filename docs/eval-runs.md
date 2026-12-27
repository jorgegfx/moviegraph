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
| Must-include pairs | `uv run moviegraph pairs <variants...> --baseline <variant>` (`evals/run.py` `pair_eval`, measures in `evals/metrics/pairs.py`): for 58 hand-picked (source, target) pairs in `pipeline/evals/datasets/must_include_pairs.csv`, the share whose target ranks in the source's top 5 (recall@5), top 20 (recall@20) or anywhere in the 50 candidates (found@50), in the default ranking. Paired bootstrap over source films, 1,000 resamples. Dev split (28 pairs) while tuning; the test split (30) is held out until the step 3 pick. No threshold |
| Spot-check | Top 10 for the fixed 50 titles (`pipeline/evals/datasets/spotcheck_50.csv`), read by eye |
| Determinism | Embeddings are cached by text hash, kNN is exact and the random pairs are seeded, so rerunning one configuration gives the same scores. Score differences between runs therefore come from configuration or data changes. Whether a difference is larger than the measurement's own uncertainty is a separate question: see E6 and `moviegraph co-rating-ci` |
| Year-matched co-rating | `co_rating_vs_year_matched` in every run from 2026-12-21 09:30, and `co-rating-ci --year-matched`: the same score, but each random partner is drawn from films released within 2 years of the source film. Random pairs that only share a year score 2.15× on the plain score and 1.07× on this one (E9), so this one measures agreement beyond period. The gate still uses the plain score (spec) |
| Uncertainty | `uv run moviegraph co-rating-ci <variants...> --baseline <variant>` (`evals/run.py` `uncertainty`, measures in `evals/metrics/similars.py`): the score for random-pair seeds 0–19; a bootstrap over source films (1,000 resamples, random pairs from seed 0, 95% percentile interval); and the paired difference from the baseline on the source films both score, with the same resample for both. Output: `data/evals/co_rating_uncertainty-<timestamp>.json` |

**Embedding speed:** `BAAI/bge-base-en-v1.5` embedded 9,999 plot texts in 118 s on the RTX 5060 Ti (about 85 texts/s, log `features-20261220-081910.log`). Before that, PyTorch was the CPU build; its speed was not recorded.

## Runs

| Run | Variant | Catalog | Change since previous run | Co-rating × random | Genre coherence | Coverage | Films in MovieLens | Top-10 pairs scored |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `20261227-120423-llm_embedding_style_blend` | B9 | ingest v4 | Judge v4 re-run on the production 1,000 (`llm-job judge_reason`, run by the user): `reason_faithfulness` **0.958 (PASS)**, share 0.970; `judge_human_agreement` 0.975. All 10 gate checks pass with one judge behind both judge checks (E44) | 3.973 | 0.947 | 1.000 | 7,108 | |
| `20261227-090709-llm_embedding_style_blend` | B9 | ingest v4 | Judge v4; a fresh label set of 200 production reason v7 sentences, AI labels from Claude made blind (196 `y`, 4 `n`): `judge_human_agreement` **0.975 (PASS)**. `reason_faithfulness` 0.954 is still judge v3's (E43) | 3.973 | 0.947 | 1.000 | 7,108 | |
| `20261227-083653-llm_embedding_style_blend` | B9 | ingest v4 | No pipeline change; the 200 reason labels replaced by AI labels from Claude at the user's request (131 `y`, 69 `n`): `judge_human_agreement` **0.870 (FAIL)**, 5 false accepts, 18 false rejects, 3 no verdict. 9 of 10 checks pass (E42) | 3.973 | 0.947 | 1.000 | 7,108 | |
| `20261227-074456-llm_embedding_style_blend` | B9 | ingest v4 | No pipeline change; the user's 200 reason labels (v3 page, all 200 `y`) merged and `judge_human_agreement` measured for the first time with judge v3: **0.585 (FAIL)**, 0 false accepts, 80 false rejects, 3 no verdict. 9 of 10 checks pass (E41) | 3.973 | 0.947 | 1.000 | 7,108 | |
| `20261226-123928-llm_embedding_style_blend` | B9 | ingest v4 | The search checks are measured for the first time (offline v1 search; AI-drafted queries, listed + pooled AI grades): `search_ndcg10` **0.632 (PASS)**, listed-only 0.237; `search_grounding` 1.000 (PASS). Every measured check passes; `judge_human_agreement` not measured (E40) | 3.973 | 0.947 | 1.000 | 7,108 | |
| `20261226-112854-llm_embedding_style_blend` | B9 | ingest v4 | After `llm-job cluster_name --recheck`: the retry check now runs the full claim check, and a rename that fails twice is repaired by code ("Romance Comedies", "Drama Films"). `cluster_name_false_claims_max` **0 (PASS)**. **Every measured check passes**; name fit reported, raw judge 0.912, uncalibrated (E39) | 3.973 | 0.947 | 1.000 | 7,108 | |
| `20261226-112537-llm_embedding_style_blend` | B9 | ingest v4 | Names: cluster_name v9 run in full, with false claims fed back in the rename round (F47, F48), then judge v1. `cluster_name_false_claims_max` **2 (FAIL)**: Italian Neo-Realist Revival, Tamil Romantic Comedies (E38). Every other measured check passes | 3.973 | 0.947 | 1.000 | 7,108 | |
| `20261226-110317-llm_embedding_style_blend` | B9 | ingest v4 | No ranking or name change. The name check is now the code check of membership claims (`cluster_name_false_claims_max`, spec Decisions 2026-12-26); the calibrated name fit is reported, 0.423 (E36). **12 names with a false claim (FAIL)**. Every other measured check passes (E37) | 3.973 | 0.947 | 1.000 | 7,108 | |
| `20261226-104448-llm_embedding_style_blend` | B9 | ingest v4 | No ranking or name change. Name-fit rule changed (spec Decisions 2026-12-26: a fair summary of most titles, at least 6 of 10; membership claims 8 of 10). `cluster_name_labels.csv` relabelled for the new rule: the user kept every label and note of the earlier AI drafts, which makes them AI drafts the user accepted under the new rule (E36). Gate no longer falls back to the raw judge share. `cluster_name_fit` **0.423 (FAIL)**, as E34. Every other measured check passes | 3.973 | 0.947 | 1.000 | 7,108 | |
| `20261225-211037-llm_embedding_style_blend` | B9 | ingest v4 | No ranking or name change. Name judge back to v1 (its queued verdicts, no LLM run). The gate now marks labels stale when they were sampled on another judge (`sampled_by`, E35). `cluster_name_fit` **0.423 (FAIL)**, the valid value again, as in E34. Every other measured check passes | 3.973 | 0.947 | 1.000 | 7,108 | |
| `20261225-210557-llm_embedding_style_blend` | B9 | ingest v4 | No ranking or name change. Name judge now v3 (a verdict per title; llm-findings F38). `cluster_name_fit` **0.321 (FAIL)**, but not a valid estimate: the 53 labels were sampled on judge v1's verdicts (E35). Every other measured check passes | 3.973 | 0.947 | 1.000 | 7,108 | |
| `20261225-204256-llm_embedding_style_blend` | B9 | ingest v4 | No ranking or name change. `cluster_name_labels.csv` filled for the 53 v6 names, but every note reads "AI draft": AI-drafted labels, accepted by the user without a per-row check. Calibrated on them: **0.423 (FAIL)** (E34). Every other measured check passes | 3.973 | 0.947 | 1.000 | 7,108 | |
| `20261225-202740-llm_embedding_style_blend` | B9 | ingest v4 | No ranking change. Cluster names now v6, with duplicate names regenerated (llm-findings F37). `cluster_name_fit` is the raw judge share (labels stale): **0.903 (PASS**, by 1 name) (E33). Every measured check passes | 3.973 | 0.947 | 1.000 | 7,108 | |
| `20261225-201240-llm_embedding_style_blend` | B9 | ingest v4 | No ranking change. Cluster names now v5 (llm-findings F36); the v4 labels no longer match, so `cluster_name_fit` is the raw judge share: **0.894 (FAIL**, needs 0.90) (E32). Reason faithfulness 0.954 PASS as before | 3.973 | 0.947 | 1.000 | 7,108 | |
| `20261225-193902-llm_embedding_style_blend` | B9 | ingest v4 | No ranking or name change. Reasons: v7 with evidence without per-film premise lines, plus the line checks and retry: 39,483 sentences (llm-findings F35). Judge on the same hash-chosen 1,000 as E30 (992 pairs kept). Supported 967 of 1,000, 95% low **0.954 (PASS**, needs 0.95) (E31). Every measured check passes | 3.973 | 0.947 | 1.000 | 7,108 | |
| `20261225-131657-llm_embedding_style_blend` | B9 | ingest v4 | No ranking or name change. Reasons: v7 plus the mixed-line retry, 39,559 pairs (llm-findings F34). Judge sample now chosen by a hash of the pair, a new random 1,000 (not paired with E29). Supported 963 of 1,000, 95% low **0.9494 (FAIL**, needs 0.95, one sentence short) (E30). Every other measured check passes as before | 3.973 | 0.947 | 1.000 | 7,108 | |
| `20261225-121919-llm_embedding_style_blend` | B9 | ingest v4 | No ranking or name change. Reasons now reason v7 on 39,850 pairs (llm-findings F33); judge v3 (qwen3, reasoning on) on the same seeded 1,000 sample of the new file. Supported 941 of 1,000, 95% low **0.925 (FAIL**, needs 0.95) (E29). Every other measured check passes as before | 3.973 | 0.947 | 1.000 | 7,108 | |
| `20261224-185545-llm_embedding_style_blend` | B9 | ingest v4 | No ranking or name change. First `reason_faithfulness`: reason v5 on all 40,303 pairs, judge v3 (qwen3, reasoning on) on a random 1,000. Supported 720 of 1,000, 95% low **0.691 (FAIL**, needs 0.95) (E28). Every other measured check passes as before | 3.973 | 0.947 | 1.000 | 7,108 | |
| `20261224-093748-llm_embedding_style_blend` | B9 | ingest v4 | No ranking or name change. `cluster_name_fit` now the 95% lower bound of the human-calibrated fit (spec Decisions 2026-12-24, E27): **0.907 (PASS)**; raw judge 0.871. Every measured check passes. Other scores as before | 3.973 | 0.947 | 1.000 | 7,108 | |
| `20261224-080923-llm_embedding_style_blend` | B9 | ingest v4 | No ranking change. Cluster names v4 (E26): cluster_name_fit 0.871 (FAIL; v1 0.894, v2 0.788). Other scores as before | 3.973 | 0.947 | 1.000 | 7,110 | |
| `20261223-094108-llm_embedding_style_blend` | B9 | ingest v4 | No ranking change. Cluster names v2 (E25): cluster_name_fit 0.788 (FAIL; v1 0.894). Other scores as the previous run | 3.973 | 0.947 | 1.000 | 7,110 | |
| `20261223-093018-llm_embedding_style_blend` | B9 | ingest v4 | No ranking change. First run with the cluster checks (weights v16; E22, E23) and cluster names (E24): 66 broad, 177 sub clusters, DBCV 0.444, largest 7.45%, noise 34.9% (reported), cluster_name_fit 0.894 (FAIL, ≥ 0.90). Year-matched 1.868 | 3.973 | 0.947 | 1.000 | 7,110 | |
| `20261222-115215-llm_embedding_blend_genre5` | B9g5 | ingest v4 | B9 with the genre re-rank, w 0.05 (weights v14); 73.5% of B9's top-20 entries kept. Year-matched 1.851 | 4.032 | 0.987 | 1.000 | 7,110 | |
| `20261222-115213-llm_embedding_blend_genre2` | B9g2 | ingest v4 | B9 with the genre re-rank, w 0.02; 86.3% of B9's top-20 entries kept. Year-matched 1.879 | 3.947 | 0.971 | 1.000 | 7,110 | |
| `20261222-115211-llm_embedding_blend_genre1` | B9g1 | ingest v4 | New setting `similars.genre_rerank`: candidates re-ordered by score + w × genre Jaccard before the cap; B9 with w 0.01; 92.7% of B9's top-20 entries kept. Year-matched 1.881 | 3.951 | 0.961 | 1.000 | 7,110 | |
| `20261222-112220-llm_embedding_style_blend` | B9 | ingest v4 | New variant: B7 and B8 blended (weights v13): movie_doc 0.60, premise v3 and v5 0.125 each, style v3 and v5 0.05 each, era 0.05, cap 2, via the new block `builder:` setting. Score = mean of B7's and B8's formulas on 98.3% of stored pairs (the rest involve a missing style block). Year-matched 1.868; same-country 89.0%; same-director 2.85% | 3.973 | 0.947 | 1.000 | 7,110 | |
| `20261222-101547-llm_embedding_style_v5` | B8 | ingest v4 | New variant: B7's blocks and weights on premise v5 (`premise-v5.parquet`, fingerprint `bc0b951adfc97826`; weights v12). Movie documents identical to B7's (all 10,000 from the embedding cache); premise and style blocks re-embedded; style for 9,892 films (B7: 9,937). Year-matched 1.848 (B7 1.795); same-country 88.7% (88.9%); same-director 2.75% (2.69%) | 3.892 | 0.944 | 1.000 | 7,110 | |
| `20261221-210244-llm_embedding_style` | B7 | ingest v4 | Premise and style blocks read the frozen snapshot `premise-v3.parquet` (weights v11), since the prompt file is now v4. Similars identical to before (500,000 rows, same order, score difference 0.0; B7a too); run record has the v3 fingerprint `262333ea00e1c6fc` | 3.883 | 0.945 | 1.000 | 7,110 | |
| `20261221-204012-llm_embedding_style` | B7 | ingest v4 | `similars.director_ignore` for Sin City/Tarantino and Greatest Story/Lean (weights v10, E13). Pulp Fiction → Sin City (#1) no longer flagged same-director; scores identical | 3.883 | 0.945 | 1.000 | 7,110 | |
| `20261221-200717-llm_embedding_style` | B7 | ingest v4 | Same as B7 below; rerun only to rebuild the spot-check's director row without the main list's films (E13). Scores identical | 3.883 | 0.945 | 1.000 | 7,110 | |
| `20261221-200005-llm_embedding_premise_v3` | B7a (ablation) | ingest v4 | B6's weights on premise v3, style cut off and not embedded (weights v9) | 3.656 | 0.945 | 1.000 | 7,110 | |
| `20261221-195917-llm_embedding_style` | B7 | ingest v4 | B6 on premise v3, style as its own block (movie_doc 0.60, premise 0.25, style 0.10, era 0.05; weights v8) | 3.883 | 0.945 | 1.000 | 7,110 | |
| `20261221-163026-llm_embedding_premise_block` | B6 | ingest v4 | Same as below; rerun only to rebuild the spot-check's director row from the catalog (E11). Scores identical | 3.630 | 0.946 | 1.000 | 7,108 | |
| `20261221-162216-llm_embedding_premise_block` | B6 | ingest v4 | B3 with the premise line as its own block (movie_doc 0.65, premise 0.30, era 0.05; weights v7, premise v2) | 3.630 | 0.946 | 1.000 | 7,108 | |
| `20261221-162155-llm_embedding_premise` | B5 | ingest v4 | B3 with the premise line first in the document (weights v7, premise v2) | 3.533 | 0.929 | 1.000 | 7,110 | |
| `20261221-093145-llm_embedding_nocast` | B4 | ingest v4 | B2 without cast names in the document (weights v6) | 3.260 | 0.936 | 1.000 | 7,110 | |
| `20261221-093047-llm_embedding_noyear_era` | B3 | ingest v4 | B2 plus a separate era block 0.05 | 3.676 | 0.942 | 1.000 | 7,110 | |
| `20261221-093024-llm_embedding_noyear` | B2 | ingest v4 | B without title, cap 2, and no year in the document | 3.477 | 0.942 | 1.000 | 7,110 | |
| `20261221-091208-llm_embedding_notitle_cap` | B, no title, cap 2 | ingest v4 | `director_cap: 2` on the variant below (weights v5) | 4.177 | 0.918 | 1.000 | 7,110 | |
| `20261221-091101-hybrid_cap` | C5 | ingest v4 | C4 with `director_cap: 2` | 3.408 | 0.999 | 1.000 | 7,110 | |
| `20261221-091046-hybrid_era` | C4 | ingest v4 | C3 with era 0.10 (movie_doc 0.45) | 3.765 | 0.999 | 1.000 | 7,110 | |
| `20261221-091030-hybrid_country` | C3 | ingest v4 | C2 plus country 0.10 (movie_doc 0.50) | 3.779 | 0.999 | 1.000 | 7,110 | |
| `20261221-091014-hybrid_nopeople` | C2 | ingest v4 | C1 without the director/writer/cast line in the document | 3.654 | 1.000 | 1.000 | 7,110 | |
| `20261221-090916-hybrid_notitle` | C1 | ingest v4 | C without the title line ("Released <year>." instead) | 4.024 | 0.999 | 1.000 | 7,110 | |
| `20261221-090900-llm_embedding_notitle` | B, no title | ingest v4 | B without the title line | **4.260** | 0.918 | 1.000 | 7,110 | |
| `20261221-091102-hybrid`, `-091103-hand_built`, `-091104-llm_embedding` | C, A, B | ingest v4 | Rescored only, to add the same-director measures (same lists, same scores) | — | — | — | — | |
| `20261221-082346-hybrid` | hybrid (C) | ingest v4 | First C run: movie document (bge-small, 0.60) plus genre, director, writer style and era as in A | **3.865** | 0.999 | 1.000 | 7,110 | 56,704 |
| `20261221-082330-llm_embedding_base` | llm_embedding_base (B-base) | ingest v4 | B with bge-base (768 dims) instead of bge-small | 3.691 | 0.900 | 1.000 | 7,110 | 60,843 |
| `20261221-082125-llm_embedding` | llm_embedding (B) | ingest v4 | First B run: one bge-small embedding of the movie document (weights v4, reception summaries prompt v5) | 3.420 | 0.847 | 1.000 | 7,110 | 57,511 |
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

**Configs:** all runs used genres v1. Every run before 2026-12-21 used the `bge-base-en-v1.5` plot embedding. The `weights.yaml` version was 2 for every run before `hand_built_exact` (v3); the 2026-12-21 runs used v4 (hash `c8c0340c4e005a1b`).

**Movie documents (B, B-base, C):** mean 967 tokens; 9,652 of 10,000 (97%) go over 512 tokens and are cut at the end of the plot. 8,545 documents include a reception summary.

**Embedding speed, movie documents:** bge-small embedded 10,000 documents in about 40 s, bge-base in about 103 s (logs `features-20261221-082013.log`, `features-20261221-082131.log`). Each full B run (features, similars, evals) took 1–2 min; C took 16 s because every embedding was cached.

**Raw parts of the score** (mean Jaccard, top-10 pairs / random pairs):

| Run | Top-10 pairs | Random pairs |
| --- | --- | --- |
| `hybrid` | 0.0304 | 0.0079 |
| `llm_embedding_base` | 0.0283 | 0.0077 |
| `llm_embedding` | 0.0263 | 0.0077 |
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
- **Update 2026-12-21 (E6):** the seed alone moves the plot-only score by SD 0.016 (range 2.572–2.614), and the bootstrap interval is ±0.06. Both changes here (+0.025, +0.011) are within that noise. The conclusion becomes "no measurable effect either way", not "slightly better".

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

### E5. Variant C scores highest (3.87×); one embedding of the movie document reaches 3.42× (bge-small) and 3.69× (bge-base)

- **Evidence:** the three 2026-12-21 runs against `hand_built` (3.700):

  | Variant | Co-rating × random | Genre coherence |
  | --- | --- | --- |
  | C `hybrid` | **3.865** | 0.999 |
  | A `hand_built` | 3.700 | 0.999 |
  | B-base `llm_embedding_base` | 3.691 | 0.900 |
  | B `llm_embedding` | 3.420 | 0.847 |

  - All three pass the 3× gate.
  - C beats A by 0.165 (4.5%). C swaps A's plot and themes for the movie document and drops cast.
  - B with no hand-built blocks still beats the plot-only baseline by a wide margin (3.42 against 2.58), and the larger embedding model adds 0.27.
- **The lists differ much more than the scores do.** Mean shared films in the top 10:

  | | B | B-base | C |
  | --- | --- | --- | --- |
  | A | 0.60 | 0.82 | 3.20 |
  | B | | 2.42 | 1.53 |
  | B-base | | | 1.16 |

  A and B-base score within 0.01 of each other but share less than one film in ten. Co-rating cannot pick between lists that are this different, so the spot-check matters more than usual here.
- **By eye (spot-check, top 5):**
  - C fixes A's two weak lists: Breathless → Contempt, Alphaville, La Piscine; Singin' in the Rain → Hello, Dolly!, Seven Brides for Seven Brothers, Funny Face (A had Sex and the City third). Spirited Away gives five Ghibli films. Jaws still includes a Jurassic Park sequel (another franchise, so not excluded).
  - B and B-base group by subject: Jaws → Orca, Deep Blue Sea, Lake Placid, The Shallows. Breathless → Le Samouraï, The 400 Blows, Contempt (good).
  - **B matches title words.** Mad Max: Fury Road → Wrath of Man, *Fury* (2014), Doctor Strange in the Multiverse of *Madness*, Shazam! *Fury* of the Gods (B); *Fury*, *Max* (2015), The Rover, Warrior, *Max* Payne (B-base). The title is the first line of the document, so the embedding weighs it heavily. C keeps this out of its top 5 (Pacific Rim: Uprising, Rampage, Mortal Engines), but its Mad Max list is still weak.
- **Caveats:**
  - ~~The seed sensitivity of co-rating is still unmeasured.~~ Measured the same day (E6): C's lead over A holds (paired 95% interval +0.065 to +0.257); A and B-base cannot be told apart.
  - 97% of documents are cut at 512 tokens, so B sees only the start of most plots.
  - C changes three things at once against A (movie document for plot, no themes block, no cast), so this run does not say which of them helps.
- **Status:** C leads on co-rating (E6), but the user's spot-check review on 2026-12-21 failed about half its lists (E7), so no winner is picked yet.

### E6. Co-rating's uncertainty is about ±0.1; C's lead over A is outside it, B-base's tie with A is not

- **Evidence:** `moviegraph co-rating-ci hybrid llm_embedding_base llm_embedding hand_built hand_built_exact plot_only --baseline hand_built` (6 s; `data/evals/co_rating_uncertainty-20261221-084326.json`):

  | Variant | Seed 0 (reported) | Seeds 0–19: mean ± SD (range) | Bootstrap 95% | Minus A, paired 95% | Resamples above A |
  | --- | --- | --- | --- | --- | --- |
  | C `hybrid` | 3.865 | 3.909 ± 0.027 (3.865–3.961) | 3.766–3.970 | **+0.163** (+0.065 to +0.257) | 99.8% |
  | A `hand_built` | 3.700 | 3.708 ± 0.016 (3.682–3.743) | 3.598–3.801 | | |
  | B-base `llm_embedding_base` | 3.691 | 3.720 ± 0.033 (3.645–3.793) | 3.610–3.787 | −0.009 (−0.114 to +0.104) | 44.4% |
  | B `llm_embedding` | 3.420 | 3.445 ± 0.025 (3.384–3.501) | 3.335–3.509 | −0.280 (−0.393 to −0.177) | 0.0% |
  | `hand_built_exact` | 3.418 | 3.450 ± 0.024 (3.415–3.514) | 3.330–3.505 | −0.284 (−0.372 to −0.199) | 0.0% |
  | `plot_only` | 2.577 | 2.596 ± 0.016 (2.572–2.614) | 2.515–2.643 | −1.123 (−1.228 to −1.023) | 0.0% |

- **Two sources of uncertainty:**
  - **The random draw (seed):** SD 0.016–0.033. Small next to the next one.
  - **Which films are scored (bootstrap):** the 95% interval is about ±0.1 around each score. This is the one that matters when asking whether a variant would win on other films too.
- **Paired comparison:** most of the film-to-film variation is shared between variants, so the paired difference is tighter than the two separate intervals suggest. It uses one seed for both variants; adding the seed SD of both (about 0.04 combined) does not bring C's lower bound (+0.065) to 0.
- **Seed 0 runs low:** for every variant, seed 0 is below the 20-seed mean (by 0.008–0.044), and for C it is the lowest of the 20. The reported scores are therefore slightly conservative. The ranking does not change with the seed.
- **Conclusions:**
  - C beats A: confirmed.
  - B-base and A are tied on co-rating. The choice between them rests on the spot-check and on cost (B-base is one embedding, A needs seven blocks).
  - B (bge-small) and `hand_built_exact` are clearly below A; E4's negative result holds.
  - E2's differences of 0.01–0.03 are noise.
- **Not covered:** this is the uncertainty of the measurement on a fixed set of lists. Rebuilding the lists can also change them (e.g. a different LLM run for themes or summaries, F9), and that is not measured here.

### E7. The user's spot-check of C: about half the lists fail, mostly from director dominance and title words

- **Evidence:** the user's review of `20261221-082346-hybrid/spotcheck.md` (top 5, 50 titles), 2026-12-21.
  - **Good (17):** City Lights, Rashomon, Seven Samurai, Rear Window, The Searchers, Annie Hall, Pulp Fiction, Fargo, No Country for Old Men, Goodfellas, Spirited Away, Pan's Labyrinth, Parasite, 3 Idiots, Taxi Driver, Die Hard, Double Indemnity.
  - **Director matches, genre check fails (9):**
    - The Godfather: 5 of 5 Coppola, no mob films (Goodfellas expected).
    - The Dark Knight: 5 of 5 Nolan, no superhero films.
    - Schindler's List: 4 of 5 Spielberg, no Holocaust or WWII drama.
    - Blade Runner: 5 of 5 Ridley Scott, no noir or cyberpunk.
    - Titanic: 4 Cameron films; only A Night to Remember fits.
    - The Silence of the Lambs: Demme films, while Se7en, Zodiac and Manhunter are missing.
    - Groundhog Day: Ramis films, no time-loop films.
    - Arrival: 4 Villeneuve films; only Ex Machina fits.
    - Singin' in the Rain: Kelly and Donen films; How to Marry a Millionaire is not a musical; An American in Paris is missing (B-base had it first).
  - **Acceptable with one or two odd picks (5):** Casablanca, Jaws, The Shining, Akira, Toy Story.
  - **Bad:**
    - Metropolis: Metropolis (2001) by title; no silent-era neighbours.
    - Bicycle Thieves: The Wild One, The Great Santini; Umberto D and Rome, Open City missing.
    - Breathless: I Stand Alone, Absence of Malice; The 400 Blows and Jules and Jim missing.
    - 2001: A Space Odyssey: Sphere, Red Planet, Spartacus, Fear and Desire; Solaris or Interstellar expected.
    - Mad Max: Fury Road: generic 2015–2018 blockbusters.
    - Amélie: Lolita (1962); only Delicatessen fits.
    - Eternal Sunshine: French Kiss, Under the Tuscan Sun; Being John Malkovich, Adaptation, Her missing, so the writer signal is not working.
    - Everything Everywhere All at Once: Everything, Everything (title); Hulk and Dawn of the Planet of the Apes do not fit.
    - The Matrix: The Avengers (1998), Black Widow; Dark City and Ghost in the Shell missing.
    - Star Wars: two Star Trek films and Fantastic Four, apparently on the word "Star".
    - City of God and A Separation: half right.
- **The user's diagnosis:**
  - Director weight is too high: it helps when the director *is* the style (Kurosawa, Ghibli, the Coens) and hurts when the check is genre or theme.
  - Title words leak: Metropolis (2001), Everything, Everything, Knives Out under Get Out, The Big Heat under Heat, The Last Samurai, Star Trek.
  - Thin metadata yields generic neighbours.
  - Era and country carry almost no weight.
  - The score does not separate good lists from bad (Bicycle Thieves → The Wild One at 0.774), so it must not serve as a confidence threshold.
- **Checked against the data the same day:**
  - **Director dominance: confirmed.** Share of top-10 pairs with a shared director, and share of films with ≥ 5 of 10 same-director neighbours:

    | Variant | Pairs sharing a director | Films with ≥ 5 of 10 |
    | --- | --- | --- |
    | plot_only | 0.009 | 0.000 |
    | B `llm_embedding` | 0.026 | 0.006 |
    | B-base | 0.036 | 0.008 |
    | A `hand_built` | 0.133 | 0.073 |
    | C `hybrid` | **0.183** | **0.129** |

    C counts the director twice: the movie document's text says "Directed by …" (plus writers and cast), and the separate director block (0.10) adds it again. Writer style (0.10) adds the same people a third time when the director also writes.
  - **Title words: plausible, consistent with E5.** The title is the document's first line. The examples come from C and B alike.
  - **Thin metadata: not supported as stated.** The flagged films have normal plot lengths (Bicycle Thieves 518 words, Amélie 686, Breathless 287; catalog median 622), all have a reception summary, and the text before the plot is 116–159 words, as for the good lists (Pulp Fiction 157, Fargo 141). What some share is coarse genre data: Bicycle Thieves and Breathless have 2 top-level genres each, so the genre block (0.15) rewards any drama. Neorealism and the New Wave are movements, not genres, and nothing in the features encodes them except the text.
  - **Country:** 99.95% of catalog films have a country (P495), but no variant has a country block. Era is 0.05 in C.
  - **A Separation:** not a credits gap. About Elly and The Salesman are not in the 10k catalog (top 10k by pageviews); A Separation is the only Farhadi film, so no director neighbour is possible.
  - **Metropolis (2001):** adapted from Tezuka's manga, which drew on Lang's film, so it is a real but weak link. The failure is that it ranks first, and nothing silent follows.
- **Implications:**
  - Co-rating rewards director grouping (MovieLens fans of a director rate their films), so it ranks C first while the spot-check fails it. E6's confirmed lead is a lead on a measure that partly rewards this failure mode.
  - The genre coherence metric (0.999) cannot see these failures either.
  - No winner yet; step 3 stays open.

### E8. Taking the title out of the movie document is the largest gain so far; the fixes for C trade co-rating for fewer director lists

- **Setup (weights v5):**
  - New movie-document switches `title` and `people`.
  - A `country` block (TF-IDF over P495 countries with 2+ films: 72 countries, 9,989 films).
  - `similars.director_cap`, which can be set per variant.
  - New measures in every `evals` run: `same_director_share` (top-10 pairs sharing a director) and `director_dominated_share` (films with ≥ 5 of 10 same-director neighbours).
  - C's fixes form a ladder, one change per step, so each step's effect can be read alone.
- **Evidence:** `co-rating-ci` with C as the baseline (`data/evals/co_rating_uncertainty-20261221-091120.json`; the `_cap` B run against B without title, same day):

  | Variant | Co-rating | Minus C, paired 95% | Same-director pairs | Films ≥ 5 of 10 same director | Genre coherence |
  | --- | --- | --- | --- | --- | --- |
  | B, no title | **4.260** | +0.397 (+0.285 to +0.513) | 0.050 | 0.018 | 0.918 |
  | B, no title, cap 2 | 4.177 | (−0.082 against B, no title: −0.157 to −0.003) | 0.037 | 0.000 | 0.918 |
  | C1 no title | 4.024 | +0.163 (+0.072 to +0.261) | 0.189 | 0.137 | 0.999 |
  | C (before) | 3.865 | | 0.183 | 0.129 | 0.999 |
  | C3 + country | 3.779 | −0.084 (−0.177 to +0.006) | 0.155 | 0.098 | 0.999 |
  | C4 + era 0.10 | 3.765 | −0.099 (−0.192 to −0.004) | 0.159 | 0.103 | 0.999 |
  | C2 no people line | 3.654 | −0.209 (−0.300 to −0.117) | 0.151 | 0.094 | 1.000 |
  | B (before) | 3.420 | −0.444 | 0.026 | 0.006 | 0.847 |
  | C5 cap 2 | 3.408 | −0.457 (−0.559 to −0.362) | 0.092 | 0.000 | 0.999 |
  | A (for reference) | 3.700 | | 0.133 | 0.073 | 0.999 |

- **Step effects:**

  | Step | Co-rating |
  | --- | --- |
  | Title out | +0.84 in B; +0.16 in C |
  | People line out | −0.37 |
  | Country | +0.13 |
  | Era 0.05 → 0.10 | −0.01 (noise) |
  | Director cap | −0.36 in C; −0.08 in B |

- **Why taking the title out helps so much:** without it, B's lists come from content. With it, they partly come from shared title words (E5, E7). Documents get only 5 tokens shorter (967 → 962), so truncation does not explain the gain.
- **The people line, co-rating and the spot-check:** shared people are what MovieLens fans reward, so removing them costs co-rating but cuts director lists. The cap goes further and costs more, because co-rating partly rewards the failure the spot-check found (E7).
- **By eye** (top 5 of the 24 titles the user flagged, plus 4 good ones, read by Claude; the user has not reviewed these runs):
  - **B without title** fixes most genre and theme failures:
    - The Godfather → Donnie Brasco, Goodfellas, State of Grace.
    - Schindler's List → Son of Saul, Downfall, The Pianist, The Reader.
    - Blade Runner → Total Recall, The Matrix.
    - Bicycle Thieves → La Strada, Nights of Cabiria (and 1900).
    - Titanic → A Night to Remember first.
    - The Silence of the Lambs → Cape Fear, Mystic River.
    - The Matrix → Ghost in the Shell, Johnny Mnemonic.
    - Singin' in the Rain → An American in Paris second.
    - Metropolis → THX 1138, The City of Lost Children, Frankenstein (no title match, still no silent films).
    - The Dark Knight → Batman films. The superhero check passes, though Following is a Nolan film.
  - **Still weak in B without title:** Mad Max (YA dystopias), Arrival (Extinction, Oblivion), Groundhog Day (no time loops), Eternal Sunshine (romances), Everything Everywhere (films with Asian-American casts, not multiverse films), 2001 (Sphere, Capricorn One), Pulp Fiction (generic crime; no Tarantino film). Star Wars → two Ewok films.
  - **The capped C (C5)** holds two films by the director and fills the rest with weaker picks: The Godfather → The Conversation, Apocalypse Now, then Man on Fire and Bicycle Thieves; Titanic → Avatar: The Way of Water, The Abyss. It is weaker than B without title by eye.
  - **The cap on B** removes good picks where the director is the style: Seven Samurai loses Yojimbo and Kagemusha, City Lights loses Limelight. They would move to the director row.
- **Design consequence:** in B, few lists group by director, so a "More from this director" row filled from the 50 candidates would often be empty (Pulp Fiction has no Tarantino candidate). The row is therefore built from the catalog, like "Same series" (spec decision 2026-12-21).
- **Series grouping gap:** Star Wars → *Ewoks: The Battle for Endor* and *Caravan of Courage*. These films are not linked to Star Wars through P179 or P155/P156.
- **Caveats:**
  - B without title has the lowest genre coherence of the passing variants (0.918), because it has no genre block. That still passes the 0.8 gate.
  - The by-eye reading above is Claude's, on 28 titles; the user's review of B without title is pending.
  - Removing the title changes the search index: queries naming a film ("like Heat") cannot match on the title in the embedding. The spec's rule-based query parser handles "like <title>" before retrieval, so this should not matter, but search is unbuilt.
- **Status:** recommendation changes from C to B without title (`llm_embedding_notitle`), with or without the cap; the user decides after reviewing its spot-check.

### E9. The user's spot-check of B without title (capped): about 28 of 47 right; the release year pulls, and co-rating rewards the year

- **Evidence: the user's review** of `20261221-091208-llm_embedding_notitle_cap/spotcheck.md`, 2026-12-21.
  - About 28 of 47 lists are right, against about 17 for C. Title leakage is mostly gone. The cap works: at most 2 films by the director, the rest in "More from this director".
  - **Fixed:**
    - The Godfather (Donnie Brasco, Goodfellas, State of Grace).
    - Schindler's List (Son of Saul, The Pianist, Downfall).
    - The Dark Knight (Batman films).
    - Jaws (Orca, The Shallows, Deep Blue Sea).
    - Dr. Strangelove (Fail-Safe, Catch-22, MASH: the best list).
    - The Good, the Bad and the Ugly (Duck, You Sucker!, My Name Is Nobody, Django).
    - Akira (Ghost in the Shell, Evangelion).
    - Breathless (The 400 Blows, Le Samouraï).
    - Solid now: Lawrence of Arabia, Double Indemnity, Casablanca, Singin' in the Rain, The Searchers, The Shining, Back to the Future, Goodfellas, Rashomon.
    - Metropolis has no title leak, but still no silent films.
  - **Release year pulls:**
    - Groundhog Day → three 1993 films, no time loops.
    - Eternal Sunshine → The Forgotten, The Notebook, Closer (all 2004).
    - Mad Max → 2015 YA dystopias.
    - The Godfather → The Mechanic, Super Fly (1972).
  - **Cast or country identity over genre:**
    - Everything Everywhere → Asian-American films, not multiverse films.
    - A Separation → Indian films after two Iranian ones.
    - City of God → US hood films (Friday).
    - Amélie → French but not whimsical (Fat Girl).
  - **Premise, tone and structure missed:** Groundhog Day (time loops), Eternal Sunshine (memory erasure), Pulp Fiction (nonlinear crime; now generic 90s crime). Arrival got worse (Extinction, Oblivion, The Creator), and it is the spec's own search example.
  - **Single bad picks:** Barbie as the Princess and the Pauper (Pan's Labyrinth), Gladiator II (Star Wars), Ray Gunn and Subservience (Blade Runner). Heat has no heist films (Thief turns up under Taxi Driver).
  - **Series gap:** the Ewok films are spin-offs and belong in Same series.
  - **Debatable:** Chaplin (1992) and Hitchcock (2012), biopics *about* the director, probably belong in the director row.
  - **The user's next fixes, in order:** strip the year (and check country or ethnicity words) from the embedded text; embed premise and tone; re-rank with a small genre and keyword overlap term. The scores stay compressed (0.76–0.88; Barbie at 0.792), so no threshold.
- **Checked against the data the same day:**
  - **Year pull: confirmed.** Share of top-10 pairs from the same release year (random pairs: 2.2%):

    | plot_only | A | C | B | B no title | B2 no year | B3 no year + era |
    | --- | --- | --- | --- | --- | --- | --- |
    | 2.6% | 3.3% | 6.1% | 11.6% | 14.1% | 2.9% | 3.2% |

    Without the title, "Released 1993." became the document's first line.
  - **Country:** 87.5% of B-without-title pairs share a country, against 83.8% for plot_only, 77.9% for A and 53.9% for random pairs. Higher, but not by much; the identity matches the user saw come more from the text than from a country line (there is none).
  - **Co-rating rewards the year itself.** Random pairs with nothing in common but their release year score 2.15× random on co-rating (within 2 years: 2.04×; within 5: 1.88×), close to the plot-only baseline's 2.58×. MovieLens users rate the films of the period they were active in. Every co-rating comparison so far partly rewards matching on year. Hence the year-matched score (Method), on which same-year random pairs score 1.07×.
  - **Year-matched scores** (`co-rating-ci --year-matched`, `data/evals/co_rating_uncertainty-year_matched-20261221-093348.json`; paired against B without title, capped, 1.945):

    | Variant | Plain | Year-matched | Paired difference, year-matched (95%) |
    | --- | --- | --- | --- |
    | B, no title | 4.260 | **1.989** | +0.044 (+0.018 to +0.071) |
    | B, no title, cap 2 | 4.177 | 1.945 | |
    | C | 3.865 | 1.845 | −0.100 (−0.153 to −0.049) |
    | B-base | 3.691 | 1.759 | −0.185 |
    | A | 3.700 | 1.740 | −0.206 |
    | B3 no year + era | 3.676 | 1.730 | −0.214 (−0.249 to −0.181) |
    | B2 no year | 3.477 | 1.645 | −0.299 |
    | `hybrid_cap` | 3.408 | 1.630 | −0.314 |
    | B | 3.420 | 1.618 | −0.327 |
    | B4 no cast | 3.260 | 1.532 | −0.413 (−0.448 to −0.377) |
    | plot_only | 2.577 | 1.226 | −0.718 |

    - The ranking barely changes, and every gap stays outside noise.
    - The year line's gain is mostly *not* exact-year matching. B2 loses 0.30 even year-matched, and the separate era block (B3) wins back only 0.09. A plausible reading: "Released 1993." places the film in a period (decade, style, audience) more broadly than ±2 years. That fits the user's Metropolis point: era needs some signal, just not this one.
  - **By eye** (Claude, B3 and B4 on 20 flagged titles):
    - **B3 removes the year pull:**
      - Groundhog Day → Palm Springs, a time-loop film, first.
      - The Godfather → Donnie Brasco, Scarface (both), Carlito's Way.
      - Mad Max → Zardoz, Battlefield Earth.
      - A Separation adds It Was Just an Accident (Iranian).
    - **Still missing premise and tone:** Arrival (Sphere, The Cloverfield Paradox, Extinction), Eternal Sunshine (romances), Everything Everywhere (Joy Ride, Big World), Pulp Fiction (generic crime).
    - **B4 (no cast) does not fix Everything Everywhere:** the plot and themes carry the same identity signal. It costs the most co-rating, so it is dropped.
- **Decisions:**
  - B3 (no title, no year, era 0.05, cap 2) is the new base, pending the premise experiment.
  - A `premise` LLM job (kind, premise, tone, structure; no names, places, nationalities or years) is built and not yet run (llm-findings Q8). Variants B5 (premise line first in the document) and B6 (premise as its own block, 0.30) are in `weights.yaml` v7.
- **Open for the user:** should the gate's co-rating check move to the year-matched score? The 3× threshold was set for the plain score; year-matched values are about half as large, so the threshold would need resetting too. That is a spec change.

### E10. The premise line fixes several premise misses by eye, but lowers co-rating against B3

- **Runs:** B5 `20261221-162155-llm_embedding_premise` and B6 `20261221-162216-llm_embedding_premise_block`. Both are built on the premise v2 full run (llm-findings F13, `data/llm/premise.parquet`, 10,000 of 10,000 films) and scored against B3.
- **Evidence: measures** (`co-rating-ci`, seeds 0–19, 1,000 bootstrap resamples; files `data/evals/co_rating_uncertainty-20261221-162226.json` and `co_rating_uncertainty-year_matched-20261221-162231.json`):

    | Variant | Co-rating | minus B3 (paired 95%) | Year-matched | minus B3 (paired 95%) | Genre coherence | Same director | Same year | Same country |
    | --- | --- | --- | --- | --- | --- | --- | --- | --- |
    | B3 (base) | 3.676 | | 1.730 | | 0.942 | 3.5% | 3.2% | 87.6% |
    | B5 (premise in document) | 3.533 | −0.144 (−0.243 to −0.044) | 1.637 | −0.095 (−0.130 to −0.060) | 0.929 | 2.6% | 3.2% | 85.1% |
    | B6 (premise block 0.30) | 3.630 | −0.048 (−0.145 to +0.056) | 1.680 | −0.050 (−0.087 to −0.013) | 0.946 | 2.6% | 3.3% | 85.2% |
    | B no title, cap 2 | 4.177 | +0.499 (+0.405 to +0.599) | 1.945 | +0.214 (+0.181 to +0.249) | 0.918 | 3.7% | | |

  - Random same-country share is 53.9%, and random same-year share 2.25%.
  - Top-10 overlap with B3: B5 3.5 of 10, B6 4.7 of 10.
- **Evidence: by eye** (Claude, ten titles the user flagged in E9, top 10 of each):
  - **Better in both:**
    - Arrival: Contact and Close Encounters in both; B6 adds 2001 and 2010. B3 had Sphere, The Cloverfield Paradox and Extinction.
    - Pulp Fiction: B5 Reservoir Dogs; B6 True Romance and Natural Born Killers. B3 had generic crime.
    - Mad Max: Fury Road: The Book of Eli, Reign of Fire, Doomsday, The Postman, against B3's Divergent and War of the Worlds.
    - Groundhog Day: B5 Palm Springs, 50 First Dates, About Time, Kate & Leopold, Hot Tub Time Machine, all time-bending romantic comedies; B6 is milder.
  - **Shifted, not clearly fixed:**
    - Eternal Sunshine moves to memory-loss romances (The Vow, The Notebook, Wander Darkly). That matches the premise, but the sci-fi and the strange tone are still missing.
    - Everything Everywhere in B5 moves from Asian-American family films to multiverse superhero films (Quantumania, Doctor Strange in the Multiverse of Madness). The premise matches, the tone doesn't.
  - **Unchanged:** A Separation (Iranian and Indian family dramas) and Amélie (French romances). The country pull is not from the premise line.
  - **The Godfather:** B6 is the best of the three (Goodfellas, A Bronx Tale, The Irishman).
- **Reading:**
  - By eye, the premise line does what it was built for on the titles that lacked premise.
  - Co-rating disagrees: both variants lose to B3, B5 clearly, B6 only on the year-matched score.
  - The loss is not the year (same-year share is unchanged) and not country (same-country share falls slightly, so T11's nationality words show no measurable pull).
  - One plausible cause, untested: premise neighbours cross audiences. Contact and Close Encounters are rated by different MovieLens users than Arrival, and recent films are missing from MovieLens 25M altogether.
  - This is the second time co-rating and the user's eye disagree (B no title beat B3 on co-rating, but B3 fixed the year pull by eye). So the choice between B3, B5 and B6 rests on the user's spot-check.
- **Decision:** pending the user's spot-check. Claude would review B6 first: it costs less co-rating, keeps more of B3's lists, has the best genre coherence of the three, and gets most of B5's gains on these titles.

### E11. The user's spot-check of B6: about 34 of 47 right, the best so far; the premise costs film movement and origin

- **Evidence: the user's review** of `20261221-162216-llm_embedding_premise_block/spotcheck.md`, 2026-12-21. About 34 of 47 lists are right, against about 28 for B without title (capped) and about 17 for C.
  - **Fixed by the premise block:**
    - Groundhog Day: Palm Springs #1, the first time-loop match.
    - Everything Everywhere: multiverse films appear.
    - 2001: Solaris and Forbidden Planet.
    - Die Hard: Skyscraper and Passenger 57, matches by premise.
    - Alien: Life, Event Horizon and Virus.
    - The Shining: 1408 and The Haunting.
    - Taxi Driver: Drive, Nightcrawler and Collateral.
    - Double Indemnity: The Blue Dahlia, Gilda, Out of the Past and Body Heat.
    - Lawrence of Arabia: El Cid and Ben-Hur.
    - Pulp Fiction: True Romance (a Tarantino script). No Country gets The Counselor (a McCarthy script).
    - Arrival and Eternal Sunshine are partly fixed.
    - No single-year lists are left, and the single bad picks are gone (Barbie, Gladiator II, Friday).
  - **Worse or still wrong:** film movement, origin and style are lost.
    - Breathless now gets I Stand Alone, The Iceman and Carlito's Way; The 400 Blows and Contempt dropped out.
    - City of God gets US hood films.
    - A Separation gets Indian films after two Iranian picks.
    - Bicycle Thieves gets Italian films, but no neorealism.
    - Metropolis gets 1960s–70s dystopias and no silent films.
    - Amélie matches on setting, not whimsy.
  - **Smaller issues:**
    - Star Wars still lists the Ewok films.
    - Jaws gets only modern shark films.
    - City Lights gets Punch-Drunk Love.
    - Rear Window drifts to erotic thrillers.
    - Silence of the Lambs gets Gothika and Regression, with no Se7en or Zodiac.
  - **The user's claims, as reported:** the title leak came back (Metropolis (2001) under Metropolis, Little Amélie #1 under Amélie), and the director row disappeared for Breathless, The Godfather, The Shining and Alien.
- **Evidence: Claude's checks of those claims** (repo data, 2026-12-21):
  - **The title leak is not new and not from the premise line.**
    - Neither film's premise line contains a title, and B6's document has no title line.
    - The leak runs through the plot: "Amélie" appears 20 times in Amélie's document, because it's the heroine's name, and "Metropolis" is the city's name.
    - Little Amélie was already #4 in B without title and #2 in B3; Metropolis (2001) was #20 and #9. The premise block moved both up: B6 has them at #1 and #4.
    - A prompt rule against title words therefore cannot fix it.
  - **The director row was a report bug, now fixed.**
    - The spot-check listed only same-director films among the 50 candidates. The Godfather, The Shining and Alien had no row in B without title either: none of Coppola's 15, Kubrick's 12 or Scott's 29 other films was among the candidates.
    - Breathless lost its row because Contempt fell from #3 to outside the top 50.
    - The report now builds the row from the catalog, ranked by score (`similarity/knn.py` `director_row`), as the spec decided on 2026-12-21. Series members are left out. 48 of 50 spot-check titles now have a row, against 28 before.
    - Breathless gets Contempt and Alphaville; The Godfather, Rumble Fish and The Conversation; The Shining, Lolita and Eyes Wide Shut. New report: `20261221-163026-llm_embedding_premise_block/spotcheck.md`.
  - **Se7en and Zodiac are in the catalog and have premise lines,** but under Silence of the Lambs they score 0.767 and 0.737, below #50 (0.781). Manhunter (0.827) is left out because it is in the same series (Hannibal Lecter).
  - **The documents carry no movement or origin signal.**
    - Breathless's genres are "drama, crime"; A Separation's is "drama"; Bicycle Thieves' "drama, art".
    - Country is not in the movie document at all.
    - Metropolis has "silent" among its genres, and still gets no silent neighbours.
  - **The catalog limits what any fix can do.**
    - Iran: 7 films (A Separation, The Seed of the Sacred Fig, It Was Just an Accident, Taste of Cherry, Close-Up, Turtles Can Fly, F for Fake).
    - Brazil: 13 films (Elite Squad, Black Orpheus among them).
    - Italy 1943–55: 5 films (La Strada, but no Rome, Open City or Umberto D.).
    - Silent era: 20 films, including Nosferatu and The Cabinet of Dr. Caligari, so a Metropolis fix is possible.
- **The user's proposed next fixes:**
  1. A style and origin line in the premise output, such as "French New Wave" or "Iranian domestic drama".
  2. A prompt rule against title words. Not useful: see above.
  3. Blending with the no-title run.
  4. Base the director row on the director alone (done, as above), and catch spin-offs in series grouping.
  - The user would rerun the spot-check after fix 1.
- **Tension to note:** premise v2 forbids nationalities because the user found that country and ethnicity identity outweighed genre (E9). Fix 1 asks for origin back, as film style ("Iranian domestic drama"), not identity. A v3 prompt has to draw that line.
- **Decision:** B6 is the best variant so far by the user's review. Next fix pending the user's choice.

### E12. The style block (B7) gives the largest co-rating gain over B3, and puts the movement neighbours back on the target films

- **Runs:** B7 `20261221-195917-llm_embedding_style` and the ablation B7a `20261221-200005-llm_embedding_premise_v3`, both on the premise v3 full run (llm-findings F14, `data/llm/premise.parquet`, 10,000 of 10,000 films, queue fingerprint `d0c713d20f86c1df`). B7a has B6's weights with the style cut off and not embedded, so B7 minus B7a isolates the style block.
- **Evidence: measures** (`co-rating-ci`, seeds 0–19, 1,000 bootstrap resamples; files `data/evals/co_rating_uncertainty-20261221-195930.json` and `co_rating_uncertainty-year_matched-20261221-195935.json` against B3, `co_rating_uncertainty-20261221-200008.json` and `co_rating_uncertainty-year_matched-20261221-200011.json` against B7a):

    | Variant | Co-rating | Paired difference (95%) | Year-matched | Paired difference (95%) | Genre coherence | Same director | Same year | Same country |
    | --- | --- | --- | --- | --- | --- | --- | --- | --- |
    | B3 | 3.676 | | 1.730 | | 0.942 | 3.5% | 3.2% | 87.6% |
    | B6 (premise v2 block) | 3.630 | −0.048 vs B3 (−0.145 to +0.056) | 1.680 | −0.050 vs B3 (−0.087 to −0.013) | 0.946 | 2.6% | 3.3% | 85.2% |
    | B7a (premise v3, no style) | 3.656 | | 1.697 | | 0.945 | 2.6% | 3.2% | 85.3% |
    | **B7 (style block 0.10)** | **3.883** | +0.208 vs B3 (+0.106 to +0.307); +0.227 vs B7a (+0.130 to +0.322) | **1.795** | +0.065 vs B3 (+0.026 to +0.102); +0.098 vs B7a (+0.064 to +0.134) | 0.945 | 2.7% | 3.3% | 88.9% |
    | B no title, cap 2 (for reference) | 4.177 | | 1.945 | | 0.918 | 3.7% | | |

  - Random pairs: same country 53.9%, same year 2.25%.
  - The v3 premise line alone (B7a) scores level with B6: the gain is the style block's, not the new prompt's premise, kind or tone.
- **Evidence: by eye** (Claude, top 5 of the target films in `20261221-195917-llm_embedding_style/spotcheck.md`):
  - Breathless: Le Samouraï, The 400 Blows, Diabolique, Papillon, Last Tango in Paris. Director row Contempt, Alphaville.
  - Bicycle Thieves: Nights of Cabiria, La Dolce Vita, The Sicilian, La Strada, 1900. Italian, though Fellini rather than strict neorealism (the catalog has 5 Italian films from 1943–55, E11).
  - A Separation: The Seed of the Sacred Fig, The Stoning of Soraya M., It Was Just an Accident, Gargi, Dorothy.
  - Metropolis: THX 1138, On the Silver Globe, Frankenstein (1931), Fahrenheit 451, The City of Lost Children. Still no silent films.
  - City of God: Boyz n the Hood, Menace II Society, Elite Squad, Clockers, Fresh. Premise neighbours; one Brazilian film.
  - Amélie: Chocolat, Marie Antoinette, Midnight in Paris, The Umbrellas of Cherbourg, The Dreamers. The title leak (Little Amélie) is out of the top 5.
  - City Lights: The Kid and Modern Times at #1 and #2, then Under the Cherry Moon and What a Way to Go!.
- **Reading:**
  - Style, at weight 0.10, is the first change since the title removal that raises co-rating and fixes lists by eye together.
  - Same-country share rises 3.6 points (85.3% to 88.9%). Style is mostly a country label (91% of styles name a country or region, F14), so part of the gain may be MovieLens users co-rating films of one country, the same kind of shortcut as the year (E9). The country block in C3 (Wikidata P495, 0.10) did not raise co-rating (E8), so style carries more than country alone; how much more is untested.
  - The style comes from the model's knowledge of the film by title (llm-findings T10), not only from the given text.
- **Decision:** pending the user's spot-check of B7 (E13).

### E13. The user's spot-check of B7: about 36 of 47 right, the best so far; comedy lists lose their kind of humour

- **Evidence: the user's review** of `20261221-195917-llm_embedding_style/spotcheck.md`, 2026-12-21. About 36 of 47 lists are right, against about 34 for B6 (E11).
  - **Better:**
    - Arrival (the spec's search example): Another Earth, 2001, Solaris, Sphere; After the Dark is the one odd pick.
    - Blade Runner: Alphaville, Klute, 12 Monkeys, Upgrade, a sci-fi and noir bridge.
    - 2001: both Solaris films and Interstellar.
    - Breathless: The 400 Blows and Le Samouraï back, the Godard row back; Papillon still odd.
    - Alien: The Thing, both Body Snatchers. The Shining: In the Mouth of Madness. The Matrix: Equilibrium, Alita. Mad Max: The Rover, Doomsday.
    - Schindler's List: The Zone of Interest.
    - A Separation: three Iranian films. City of God: Elite Squad back, the rest US hood films.
    - Amélie: The Umbrellas of Cherbourg, Chocolat, Midnight in Paris, closer to whimsy; Delicatessen and The City of Lost Children in the director row.
    - The Dark Knight: Watchmen and Sin City.
  - **Worse: comedy lists lose their kind of humour.** The style describes a film's look more than its kind of comedy.
    - Dr. Strangelove: Spies Like Us and MacGruber (slapstick); MASH, Wag the Dog and Fail-Safe lost; In the Loop the one good new pick.
    - Groundhog Day: About Time out; Jersey Girl, In & Out, Father of the Bride Part II generic; 50 First Dates fair.
    - Everything Everywhere: CJ7 and Around the World in 80 Days, a Hong Kong comedy and cast drift; Doctor Strange in the Multiverse of Madness out.
    - City Lights: Under the Cherry Moon and Brief Encounter.
  - **One bad pick at the end:** Encanto (Pan's Labyrinth), Fast Five and Furious 7 (Die Hard; Passenger 57 lost), The Man Who Knew Too Much (Casablanca).
  - **The director row repeats the main list:** The Kid and Modern Times under City Lights; also Rashomon, Spirited Away, Fargo, Annie Hall, Parasite and about 15 more.
  - **Credit quirks:** Sin City counts as a Tarantino film (guest director), The Greatest Story Ever Told as a Lean film.
  - **Still failing:** Metropolis and Bicycle Thieves get no silent or neorealist films; the Ewok films stay in Star Wars' list; scores are compressed (Encanto's bad pick scores 0.795), so no threshold filters bad picks.
  - **The user's next steps:** (1) leave the main list out of the director row and use the primary director only; (2) add the kind of comedy to the style (satire, deadpan, slapstick, absurdist); (3) the genre-overlap re-rank (would drop Encanto's, Fast Five's and Breathless's odd picks); (4) a numeric evaluation: MovieLens co-ratings, or a hand-made set of about 50 must-include pairs (Arrival → Contact, The Godfather → Goodfellas, Groundhog Day → Palm Springs) scored as recall@5. The user would lock B7 as the base and do (4) next.
- **Evidence: Claude's checks**
  - **Director row repeats: fixed.** `director_row` takes `exclude`, and the spot-check passes each film's top 20 (the site's main list, spec). No row in the new report repeats its top 20 (checked over all 48 rows). City Lights' row is now A Countess from Hong Kong, Limelight, The Great Dictator. New report: `20261221-200717-llm_embedding_style/spotcheck.md`; scores unchanged. On the site, the row must also leave out the re-weighted top 20.
  - **Primary director: not fixed, Wikidata cannot tell.** The cached entities list Sin City's directors as Robert Rodriguez, Frank Miller, Quentin Tarantino, and The Greatest Story Ever Told's as George Stevens, David Lean, with no qualifiers on any credit. Claude tried "each film's first-listed director directed the other": it drops Sin City and Greatest Story, but also 975 of the 25,171 catalog pairs that share a director, nearly all real co-directions (Delicatessen lists Marc Caro first, so it leaves Amélie's row; The Big Lebowski and Drive-Away Dolls; Airplane! and The Naked Gun 2½; the Farrellys; most animation). Reverted. The user chose a hand-kept list instead: `similars.director_ignore` in `weights.yaml` (v10), run `20261221-204012-llm_embedding_style`.
  - **Silent and neorealist films** (by QID; a title lookup first hit the 2001 anime Metropolis):
    - Metropolis (1927, Q151599): M at #6, Sunrise at #20, Nosferatu at #29; Caligari, The Passion of Joan of Arc and Battleship Potemkin not in the 50. The silent films are in the catalog and in the list, only below the top 5 the report shows. Their styles say "German Expressionism", as Metropolis's does.
    - Bicycle Thieves: Umberto D., Rome, Open City, Shoeshine and La Terra Trema are not in the catalog. That one is a catalog gap.
- **Decision:** B7 is the best variant so far by the user's review and by co-rating (E12). The user proposes locking it as the base; whether that sets `active_variant` (a spec decision) is open.


### E14. Must-include pairs, dev split: B7 leads overall, but B6 leads on the pairs chosen blind

- **The set** (`pipeline/evals/datasets/must_include_pairs.csv`, README there): 58 pairs, filled by Claude at the user's request. 26 are pairs the user named in the B6 and B7 reviews (E11, E13); 32 Claude chose from general film knowledge before looking at any variant's list for them, then checked only that both films are in the catalog. Four first choices were not in the catalog and were replaced (Lost in Translation, Man with a Movie Camera) or retitled (Se7en is "Seven", "When Harry Met Sally" has no ellipsis). `moviegraph pairs --resolve`: all 58 resolve to one catalog film each, none in the same series. Kinds: premise 13, genre 13, movement 11, comedy 9, tone 8, people 4. Split by source film: 28 dev, 30 test.
- **Evidence** (`moviegraph pairs hand_built llm_embedding_noyear_era llm_embedding_premise_block llm_embedding_style --baseline llm_embedding_style`, dev split; `data/evals/must_include_pairs-dev-20261221-205215.json`):

    | Variant | recall@5 | recall@20 | found@50 | @5 minus B7 (95%) | @20 minus B7 (95%) | recall@20, user pairs (12) | recall@20, Claude pairs (16) |
    | --- | --- | --- | --- | --- | --- | --- | --- |
    | A (hand-built) | 0.071 | 0.214 | 0.321 | −0.321 (−0.518 to −0.107) | −0.500 (−0.704 to −0.286) | 0.25 | 0.19 |
    | B3 | 0.250 | 0.429 | 0.571 | −0.143 (−0.308 to 0.000) | −0.286 (−0.481 to −0.103) | 0.58 | 0.31 |
    | B6 | 0.321 | 0.679 | 0.857 | −0.071 (−0.300 to +0.173) | −0.036 (−0.241 to +0.154) | 0.75 | 0.62 |
    | **B7** | **0.393** | **0.714** | 0.786 | | | **1.00** | 0.50 |

  - By kind at recall@20 (A, B3, B6, B7): premise (7 pairs) 0.14, 0.29, 1.00, 0.71; movement (6) 0.33, 0.67, 0.50, 1.00; tone (8) 0.25, 0.38, 0.62, 0.62; comedy (3) 0.33, 0.33, 0.67, 0.67; genre (3) 0.00, 0.67, 0.67, 0.67; people (1) 0, 0, 0, 0.
  - Never found by any variant: This Is Spinal Tap → Best in Show, Taxi Driver → Joker, Being John Malkovich → Eternal Sunshine.
  - B7 loses premise pairs B6 had near the top: Arrival → Contact (#4 to #12), Groundhog Day → About Time (#2 to #16), Everything Everywhere → Doctor Strange in the Multiverse of Madness (#5 to #15), Speed → Unstoppable (#4 to #25), Heat → The Town (#42 to out). It gains movement pairs: Breathless → The 400 Blows (#13 to #2), A Separation → It Was Just an Accident (#29 to #3), City of God → Elite Squad (#34 to #3).
- **Reading:**
  - Both premise variants beat A and B3 clearly. A finds 3 of 28 in the top 5.
  - B6 and B7 are within noise of each other on 28 pairs.
  - The user pairs favour B7 by construction: 10 of the 12 come from the B7 review, mostly lists the user praised in B7. On the 16 Claude pairs, B6 leads (0.62 against 0.50). Neither half is a clean test: the user pairs were picked after seeing B7, the Claude pairs by someone who built the variants.
  - The breakdown matches the user's B7 review: style helps movement and costs premise (and comedy, E13).
- **Threats:** small (28 pairs, 26 source films; one pair moves recall by 0.036); one person's taste per origin; targets missing from MovieLens or recent films are not a factor here, but the default ranking is (the site re-weights).
- **Decision:** none yet. The set is the yardstick for premise v4 (comedy kind) and the re-rank, on the dev split; the test split waits for the step 3 pick.

### E15. B8 (premise v5) against B7: co-rating unchanged, a small year-matched gain; the comedy lists change but are not clearly better

- **Change:** B8 (`llm_embedding_style_v5`) is B7 with the premise and style blocks read from the premise v5 full run (benchmarks.md, "premise v5 full run"; llm-findings F16). The movie documents are the same texts as B7's, so the two differ only in what v5 wrote.
- **Evidence:**
  - `moviegraph co-rating-ci llm_embedding_style_v5 llm_embedding_style --baseline llm_embedding_style` (`data/evals/co_rating_uncertainty-20261222-101557.json`): B8 3.892, seeds mean 3.922 (sd 0.020); B7 3.883, seeds mean 3.887 (sd 0.028). Paired difference +0.009, 95% −0.087 to +0.108, above 0 in 58% of resamples.
  - Same with `--year-matched` (`co_rating_uncertainty-year_matched-20261222-101602.json`): B8 1.848, seeds mean 1.834 (sd 0.010); B7 1.795, seeds mean 1.813 (sd 0.009). Paired difference +0.052, 95% +0.018 to +0.091, above 0 in 99.9%.
  - `moviegraph pairs llm_embedding_style_v5 llm_embedding_style llm_embedding_premise_block --baseline llm_embedding_style`, dev split (`must_include_pairs-dev-20261222-101603.json`): recall@5 0.393 for both; recall@20 B8 0.643, B7 0.714 (−0.071, 95% −0.259 to +0.078); found@50 B8 0.821, B7 0.786. By kind at recall@20 (B8, B7): comedy (3 pairs) 0.33, 0.67; premise (7) 0.57, 0.71; movement (6) 1.00, 1.00; tone (8) 0.62, 0.62.
  - 19 of the 28 dev pairs change rank (B7 → B8; "out" = not in the 50), in both directions. Up (9): Speed → Unstoppable #25 → #3, Drive → Thief #36 → #10, Arrival → Contact #12 → #6, City of God → Elite Squad #3 → #1, Shaun of the Dead → Zombieland #6 → #4, The 400 Blows → Cléo from 5 to 7 #19 → #15, Requiem for a Dream → Trainspotting out → #30, Edge of Tomorrow → Source Code out → #42, Being John Malkovich → Eternal Sunshine out → #46. Down (10): Groundhog Day → About Time #16 → out, Her → Eternal Sunshine #5 → out, Some Like It Hot → Tootsie #12 → #37, Parasite → Burning #6 → #20, Blade Runner → 12 Monkeys #5 → #11, Everything Everywhere → Doctor Strange in the Multiverse of Madness #15 → #21, Cast Away → All Is Lost #12 → #16, Taxi Driver → Nightcrawler #1 → #3, 2001 → Solaris #2 → #3, Easy Rider → Five Easy Pieces #2 → #3.
  - Other measures barely move: genre coherence 0.944 (0.945), same-country 88.7% (88.9%), same-director 2.75% (2.69%), same-year 3.27% (3.25%).
  - Claude's look at the comedy lists the user flagged in E13 (top 10, B7 → B8): Some Like It Hot gains It Happened One Night, Silver Streak and Sabrina; Groundhog Day gains comedies with a fantasy premise (Ghost Town, The Secret Life of Walter Mitty, Multiplicity) and loses rom-coms; City Lights gains My Man Godfrey and Arthur; Dr. Strangelove loses the satires (MacGruber, Canadian Bacon, The Men Who Stare at Goats; In the Loop #2 → #10) and gains war films (Full Metal Jacket first, 1941, Kelly's Heroes); Everything Everywhere stays poor (Chinese action comedies, Freaky Friday).
- **Reading:**
  - On plain co-rating B8 and B7 are the same. The year-matched gain is the only interval clear of 0, but it is small and rests on seed 0: the seed means differ by +0.021, about two seed SDs, so the true gain is likely nearer +0.02 than +0.05.
  - The dev pairs can't separate the two: one pair moves recall@20 by 0.036, and the swings go both ways.
  - The comedy kind does what F16 aimed at in some lists (screwball for Some Like It Hot) and pulls Dr. Strangelove towards war films, where "black comedy" now sits on many non-comedies (685 of 6,689 at full scale, F16).
- **Threats:** the paired interval uses one seed; 28 dev pairs, 3 of them comedy; the comedy reading is Claude's, not blinded, and covers 8 lists; Wikidata's comedy genre (used for the F16 counts) is not a gold label.
- **Decision:** none yet. Waiting on the user's spot-check of B8 (`data/runs/20261222-101547-llm_embedding_style_v5/spotcheck.md`). B7 stays the reference until then.

### E16. The user's spot-check of B8: about 37 of 47 right, flat against B7; the by-eye review has hit its limit

- **Evidence:** the user's review of `data/runs/20261222-101547-llm_embedding_style_v5/spotcheck.md`, 2026-12-22. Lists judged right: hybrid 17, notitle_cap 28, B6 34, B7 36, B8 37 of 47.
  - Better than B7 (8 lists): Dr. Strangelove (MacGruber and Spies Like Us gone, MASH back), A Separation (four Iranian films, Persepolis added), Pan's Labyrinth (The Orphanage replaces Encanto), The Silence of the Lambs (Mr. Brooks), Casablanca (Allied), Rear Window (Blue Velvet), Pulp Fiction (Seven Psychopaths and Fargo replace Sin City).
  - Worse (about 8): Arrival (Extinction #1, Another Earth and Solaris out), Blade Runner (12 Monkeys and Upgrade out; The Terminator, Chappie), The Dark Knight (Watchmen out, drifts to crime films), Die Hard (Under Siege and Skyscraper out, Fast Five and Furious 7 lead), Titanic (A Night to Remember out), Everything Everywhere (all Chinese-language comedies), Amélie (The Umbrellas of Cherbourg out), Singin' in the Rain (An American in Paris out).
  - Still failing in every run: Metropolis, Bicycle Thieves, City of God; also Eternal Sunshine, Everything Everywhere, Groundhog Day (partly right).
- **Checks by Claude:**
  - **Director-row changes are not v5's.** The review credits v5 with the director row leaving out the main list and with Sin City and The Greatest Story Ever Told leaving the rows. Both were fixed for every variant on 2026-12-21 after the B7 review (`director_row` exclude and `similars.director_ignore`; E13, runs `200717` and `204012`). B7 rebuilt today shows the same rows. The fix is a hand-kept ignore list, not a primary-director rule (that rule dropped 975 real co-director pairs, E13).
  - **The reported missing director films are not a bug.** M (1931) is #8 in Metropolis's B8 list (B7: #6) and Contempt #14 in Breathless's (B7: #7), so the director row leaves them out as main-list films. The spot-check shows only the top 5, so a reviewer can't see ranks 6–20. Lang has only M and The Big Heat in the catalog, and Godard only Contempt and Alphaville.
  - The B7 count (36) was taken before the director-row fix; the counts judge the main list, so the comparison stands.
- **Reading:** B8 and B7 are flat by eye (37 against 36 of 47, one list), matching the numbers (E15: co-rating +0.009, dev pairs within noise). The user's conclusion: prompt changes now move errors between lists, and by-eye review can't tell versions apart.
- **Threats:** one reviewer, not blinded to the variant; the 47 lists overlap the titles the prompts and pairs were tuned on (T9).
- **Decision (user):** stop judging versions by eye; use the numeric benchmark. Open: which variant is the base, and whether to blend v3 and v5.

### E17. Blending premise v3 and v5 (B9) beats both on co-rating; the dev pairs can't judge it, because most user pairs were picked from one variant's lists

- **Change:** B9 (`llm_embedding_style_blend`) keeps B7's movie document and era and gives both premise versions half of B7's premise and style weight each. The user suggested blending two premise versions (E16); v4 has no full run, v3 and v5 do. Code: a block may set `builder:` to reuse another block's builder (`blocks.builder_of`), and the run record joins the premise fingerprints of all snapshots a variant reads (`262333ea00e1c6fc+bc0b951adfc97826`).
- **Pair set:** 16 pairs from the user's B8 review added as origin "user (B8 review)" (Blade Runner → 12 Monkeys was already in). Existing sources keep their split; the 6 new sources were shuffled with seed 0 and alternated. Now 74 pairs: 35 dev (29 source films), 39 test. All resolve.
- **Evidence:**
  - `moviegraph co-rating-ci llm_embedding_style_blend llm_embedding_style_v5 llm_embedding_style --baseline llm_embedding_style` (`data/evals/co_rating_uncertainty-20261222-112224.json`): B9 3.973, seeds mean 3.975 (sd 0.036); minus B7 +0.091, 95% +0.001 to +0.193, above 0 in 97.7%. Seed means: B9 − B7 = +0.088.
  - Same with `--year-matched` (`co_rating_uncertainty-year_matched-20261222-112229.json`): B9 1.868, seeds mean 1.860; minus B7 +0.074, 95% +0.043 to +0.110, above 0 in 100%. Seed means: +0.047. (B8: +0.052 and +0.021.)
  - `moviegraph pairs hand_built llm_embedding_noyear_era llm_embedding_premise_block llm_embedding_style llm_embedding_style_v5 llm_embedding_style_blend --baseline llm_embedding_style`, dev split, 35 pairs (`must_include_pairs-dev-20261222-112230.json`):

    | Variant | recall@5 | recall@20 | found@50 | @20 minus B7 (95%) | recall@20 by origin: Claude (16) / B7 review (10) / B8 review (7) |
    | --- | --- | --- | --- | --- | --- |
    | A | 0.086 | 0.200 | 0.343 | −0.571 (−0.756 to −0.345) | |
    | B3 | 0.229 | 0.429 | 0.600 | −0.343 (−0.543 to −0.133) | |
    | B6 | 0.286 | 0.600 | 0.857 | −0.171 (−0.385 to +0.062) | 0.62 / 0.70 / 0.29 |
    | **B7** | **0.457** | **0.771** | 0.829 | | 0.50 / 1.00 / 1.00 |
    | B8 | 0.371 | 0.629 | 0.800 | −0.143 (−0.293 to +0.029) | 0.50 / 0.80 / 0.57 |
    | B9 | 0.314 | 0.743 | **0.886** | −0.029 (−0.147 to +0.103) | 0.56 / 0.90 / 0.86 |

  - The 7 new dev pairs (ranks B7, B8, B9): Arrival → Another Earth 2, 26, 9; Arrival → Solaris 5, 9, 6; Blade Runner → Upgrade 2, out, 11; The Dark Knight → Watchmen 5, out, 21; Titanic → A Night to Remember 1, 6, 3; Casablanca → Allied 10, 4, 5; A Separation → Persepolis 6, 5, 6.
- **Reading:**
  - Co-rating, which no review touched (7,108 source films), puts B9 ahead of both B7 and B8. Plain, the gain barely clears 0; year-matched it is clearer. Mixing two premise versions helps more than either alone: their errors differ, so averaging cancels some (the user's guess in E16).
  - The dev pairs favour B7, but they are not a fair test between B7, B8 and B9. The 10 B7-review pairs were lists the user praised in B7, and 5 of the 7 B8-review dev pairs are films B7 found and B8 lost. Only the 16 Claude pairs were chosen without seeing any list, and on them recall@20 is 0.50 to 0.62 for every premise variant, with intervals far wider than the gaps.
  - So the must-include pairs as built can rank the big steps (A < B3 < premise variants) but not variants this close.
- **Threats:** one seed for the paired intervals (the seed means agree in direction); co-rating measures what MovieLens users watch together, not what a reader means by "similar"; the pair set's user pairs are selected on the variants' outputs.
- **Decision:** none yet. Proposed: B9 as the working base on co-rating; make the pair benchmark fair before using it to choose between close variants (more pairs, chosen blind).

### E18. With 91 blind dev pairs, B9 leads on recall@20 and B7's lead disappears: it came from the reviewed pairs

- **Change:** 151 pairs added to `must_include_pairs.csv`, origin "claude", written from film knowledge before any check. The only checks were catalog presence (title and year), the spot-check list, existing pairs and same-series. No variant's list or rank was read for them. Of 162 first picks: 8 duplicated existing Claude pairs and were dropped; 8 titles were missing from the catalog (Memories of Murder, Late Spring, Cries and Whispers, Jules and Jim, Band of Outsiders, Central Station, Immortal Beloved, Ringu), and their pairs were dropped or given a substitute (Autumn Sonata, Shoplifters, Hiroshima mon amour → The 400 Blows, The Motorcycle Diaries → Y tu mamá también); 3 catalog spellings or years were fixed; 3 pairs were dropped by `--resolve` as same-series (Hero → House of Flying Daggers, Amores perros → 21 Grams, A Nightmare on Elm Street → Friday the 13th). Now 222 pairs: dev 110 (91 blind, 19 from user reviews; 103 source films), test 112. New sources split by seed-0 shuffle and alternation; 2 new pairs share an existing source and keep its split.
- **Evidence** (`moviegraph pairs hand_built llm_embedding_noyear_era llm_embedding_premise_block llm_embedding_style llm_embedding_style_v5 llm_embedding_style_blend --baseline llm_embedding_style_blend`, dev split; `data/evals/must_include_pairs-dev-20261222-112819.json`):

    | Variant | recall@5 | recall@20 | found@50 | @20 minus B9 (95%) | Blind pairs (91): @5 / @20 | User pairs (19): @20 |
    | --- | --- | --- | --- | --- | --- | --- |
    | A | 0.136 | 0.227 | 0.364 | −0.318 (−0.430 to −0.198) | 0.154 / 0.231 | 0.21 |
    | B3 | 0.200 | 0.409 | 0.545 | −0.136 (−0.229 to −0.048) | 0.176 / 0.385 | 0.53 |
    | B6 | 0.264 | 0.482 | 0.691 | −0.064 (−0.163 to +0.036) | **0.242** / 0.462 | 0.58 |
    | B7 | **0.291** | 0.509 | 0.682 | −0.036 (−0.093 to +0.018) | 0.198 / 0.407 | **1.00** |
    | B8 | 0.264 | 0.491 | 0.682 | −0.054 (−0.109 to 0.000) | 0.209 / 0.440 | 0.74 |
    | **B9** | 0.273 | **0.545** | **0.718** | | 0.220 / **0.472** | 0.89 |

  - recall@20 by kind (pairs; A, B3, B6, B7, B8, B9): premise (34) 0.09, 0.35, 0.59, 0.47, 0.44, 0.50; comedy (17) 0.18, 0.35, 0.35, 0.41, 0.41, 0.41; tone (19) 0.11, 0.21, 0.37, 0.53, 0.42, 0.58; movement (14) 0.14, 0.64, 0.50, 0.79, 0.71, 0.79; people (14) 0.71, 0.57, 0.50, 0.29, 0.57, 0.50; genre (12) 0.42, 0.50, 0.50, 0.67, 0.50, 0.58.
- **Reading:**
  - The intervals are now about ±0.06 at recall@20, against ±0.2 with 28 pairs, so the benchmark can rank close variants.
  - B9 has the highest recall@20 and found@50. It is ahead of B8 at the edge of significance and level with B7 within noise. On the blind pairs alone, B7 drops to 0.407, below B6, B8 and B9: its lead in E14 and E17 came from the pairs the user picked from B7's lists (1.00).
  - With co-rating (E17), B9 is now first or tied first on both measures that no review shaped.
  - By kind: the style block (B7, B8, B9) helps movement and tone; B6 (premise v2, no style) is best on premise pairs; the hand-built A is best on people pairs (its director block). Comedy stays at about 0.4 for every premise variant: the v4 and v5 comedy kinds did not move it.
- **Threats:** the 91 blind pairs are one person's picks (Claude's), from general film knowledge that may share biases with the LLM that wrote the premises; Claude built the variants, though without seeing any list for these films. Per-kind counts are small (12 to 34). The test split (112) is untouched.
- **Decision:** the user made B9 the working base (2026-12-22), on co-rating (E17); this result agrees. `active_variant` is still set at the step 3 pick.

### E19. The genre-overlap re-rank does not help B9: flat at small weights, worse at 0.05, and it does not fix comedy

- **Change:** the user's fix 3 from the B7 review (E13). `similars.genre_rerank: w` re-orders each film's 50 candidates by score + w × Jaccard of the two films' top-level Wikidata genres, before the director cap (`knn.genre_rerank`; a candidate without genres gets the mean overlap of the film's other candidates). `score` stays the cosine. A B9 list spans about 0.054 from rank 1 to 50 (0.831 to 0.777), so w 0.01 moves a full genre match about 10 ranks and w 0.05 about the whole list. Variants B9g1, B9g2, B9g5 (w 0.01, 0.02, 0.05), same blocks as B9.
- **Evidence** (against B9; `co_rating_uncertainty-20261222-115219.json`, `co_rating_uncertainty-year_matched-20261222-115225.json`, `must_include_pairs-dev-20261222-115226.json`):

    | Variant | B9 top-20 kept | Co-rating (seed 0) | Minus B9 (95%) | Seed mean | Year-matched minus B9 (95%) | Dev recall@20 (110) | Blind @20 (91) | Comedy @20 (17) | Genre coherence |
    | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
    | B9 | | 3.973 | | 3.975 | | 0.545 | 0.473 | 0.41 | 0.947 |
    | B9g1 | 92.7% | 3.951 | −0.023 (−0.112 to +0.064) | 4.005 | +0.013 (−0.019 to +0.043) | 0.554 | 0.473 | 0.47 | 0.961 |
    | B9g2 | 86.3% | 3.947 | −0.027 (−0.127 to +0.062) | 3.998 | +0.011 (−0.019 to +0.041) | 0.554 | 0.462 | 0.47 | 0.971 |
    | B9g5 | 73.5% | 4.032 | +0.058 (−0.032 to +0.151) | 3.971 | −0.016 (−0.050 to +0.018) | 0.491 | 0.407 | 0.41 | 0.987 |

  - recall@5 is 0.264 to 0.273 for all four. found@50 is 0.718 for all, by construction (the re-rank only re-orders the same 50).
  - Pairs that cross rank 20 (B9, g1, g2, g5): up: Groundhog Day → About Time 32, 23, 15, 3; Napoleon Dynamite → Rushmore 22, 17, 15, 8; The Dark Knight → Watchmen 21, 19, 17, 14; Some Like It Hot → Tootsie 24, 24, 21, 17. Down: Before Sunrise → Once 3, 10, 16, 43; Anchorman → Talladega Nights 7, 11, 17, 31; A Separation → Persepolis 6, 8, 11, 32; Office Space → Clerks 14, 16, 19, 27; Gone Girl → Side Effects 12, 14, 16, 22.
- **Reading:**
  - At w 0.01 and 0.02 nothing measurable changes: every interval spans 0, and the dev pairs move by one pair (+0.009). The comedy gain (0.41 → 0.47) is one pair of 17.
  - At w 0.05 the dev pairs fall (blind recall@20 0.473 → 0.407; tone 0.58 → 0.42) and year-matched co-rating dips; the plain co-rating rise is seed 0 only (seed means 3.971 against 3.975).
  - Genre coherence rises with w by construction (it measures the same genres), so it is not evidence here.
  - Top-level Wikidata genres are too coarse to help comedy: they can't tell a sports comedy from a stoner comedy, and they push down cross-genre matches that the blind pairs count as right (Before Sunrise → Once, A Separation → Persepolis).
  - The single-seed paired interval and the seed means disagree in sign for B9g1 and B9g2 (seed 0 −0.023, seed means +0.030), so a paired interval from one seed can mislead by about ±0.03.
- **Threats:** the comedy and per-kind counts are small (12 to 34); the blind pairs are Claude's picks.
- **Decision (proposed, the user decides):** don't adopt the genre re-rank; B9 stays the base. The setting stays in the code, off by default (`genre_rerank: null`), as the record of a negative result.

### E20. The test split, scored once for the step 3 pick: B9 leads, ahead of B7, B6, B3, A and C

- **Run:** `moviegraph pairs hand_built hybrid llm_embedding_noyear_era llm_embedding_premise_block llm_embedding_style llm_embedding_style_v5 llm_embedding_style_blend --baseline llm_embedding_style_blend --split test` (`data/evals/must_include_pairs-test-20261222-115636.json`), 2026-12-22, after B9 was chosen on the dev split and co-rating (E17–E19). The first and only scoring of the test split; no setting was changed after it.
- **Evidence** (112 pairs from 99 source films; 89 blind, 23 from the user's reviews):

    | Variant | recall@5 | recall@20 | found@50 | @20 minus B9 (95%) | Blind (89): @5 / @20 |
    | --- | --- | --- | --- | --- | --- |
    | A (hand-built) | 0.223 | 0.330 | 0.473 | −0.223 (−0.324 to −0.118) | 0.247 / 0.348 |
    | C (hybrid) | 0.134 | 0.321 | 0.429 | −0.232 (−0.341 to −0.123) | 0.169 / 0.360 |
    | B3 | 0.214 | 0.393 | 0.545 | −0.161 (−0.250 to −0.072) | 0.191 / 0.371 |
    | B6 | 0.304 | 0.446 | 0.661 | −0.107 (−0.183 to −0.034) | 0.270 / 0.393 |
    | B7 | 0.250 | 0.473 | 0.634 | −0.080 (−0.151 to −0.018) | 0.225 / 0.438 |
    | B8 | **0.312** | 0.509 | 0.661 | −0.045 (−0.110 to +0.017) | **0.292** / 0.449 |
    | **B9** | 0.304 | **0.554** | **0.679** | | 0.270 / **0.494** |

  - recall@20 by kind (pairs; A, C, B3, B6, B7, B8, B9): premise (37) 0.30, 0.16, 0.41, 0.57, 0.54, 0.65, 0.68; comedy (14) 0.21, 0.29, 0.36, 0.36, 0.57, 0.50, 0.50; tone (12) 0.08, 0.08, 0.17, 0.33, 0.25, 0.42, 0.33; movement (9) 0.22, 0.22, 0.33, 0.11, 0.22, 0.44, 0.56; people (14) 0.71, 0.86, 0.57, 0.43, 0.50, 0.36, 0.57; genre (26) 0.38, 0.42, 0.42, 0.50, 0.50, 0.46, 0.50.
- **Reading:**
  - The test split agrees with the dev split and co-rating: B9 has the highest recall@20, overall and on the blind pairs, and is ahead of B7 and B6 with intervals clear of 0. B8 is level within noise; B8 and B9 tie at recall@5.
  - The headline result: one LLM-embedding variant with premise blocks (B9) finds about two-thirds more of the must-include pairs in the top 20 than the hand-built features (0.554 against 0.330). Hand-built and hybrid variants keep the edge on same-director pairs (0.71, 0.86), from their director blocks.
- **Threats:** the blind pairs are Claude's picks and Claude built the variants (E18); per-kind counts are small; the test split was written on the same day and by the same people as the dev split, so it guards against tuning on dev, not against shared taste.
- **Decision (user, 2026-12-22):** step 3 closes with B9 `llm_embedding_style_blend` as `active_variant` (weights v15), director cap 2, no genre re-rank. The contracts' `block_scores` now list B9's six blocks.

### E21. The user's spot-check of B9: about 38 of 47, the best by eye; the "missing" director films sit in the main list

- **Evidence:** the user's review of `data/runs/20261222-112220-llm_embedding_style_blend/spotcheck.md`, 2026-12-22. Lists judged right: hybrid 17, notitle_cap 28, B6 34, B7 36, B8 37, B9 38 of 47.
  - Back from B7 (B8 had lost them): Die Hard (Skyscraper, Under Siege), Titanic (A Night to Remember), Amélie (The Umbrellas of Cherbourg), Singin' in the Rain (An American in Paris).
  - Kept from B8: Dr. Strangelove (MASH, Catch-22, In the Loop; the best version in any run), The Silence of the Lambs (The Watcher, Mr. Brooks), Pan's Labyrinth (The Orphanage), Casablanca (Allied). New: Arrival under 2001.
  - Lost: Persepolis (A Separation), Blue Velvet (Rear Window), Seven Psychopaths (Pulp Fiction); Groundhog Day back to B7's weaker list.
  - Still failing: Metropolis, Bicycle Thieves, City of God, Eternal Sunshine, Everything Everywhere, Groundhog Day, The Dark Knight; Heat and Fargo end weakly.
- **Checks by Claude:**
  - **The reported director-row bug is not one.** Ranks in B9's lists: Metropolis → M #6, Breathless → Contempt #10, Double Indemnity → Sunset Boulevard #14 and Ace in the Hole #16, Goodfellas → Casino #11, Taxi Driver → Mean Streets #6. All are in the main list (top 20), which the director row leaves out by design (E13), and the spot-check showed only the top 5. In B8 they were also in the 50: M #8, Contempt #14, Ace in the Hole #8, Mean Streets #6; Casino #48 and Sunset Boulevard #31.
  - **The blend does not intersect candidate lists.** B9 is one vector per film (both premise and both style blocks concatenated, combine.py); every film is scored against all 10,000, and the score is the weighted sum of block cosines, the mean of B7's and B8's when every block is present (E17).
  - **Labels:** the "style (v4)" run is B7, on premise v3. v4 was only benchmarked, never run in full; B9 blends v3 and v5.
  - **The numeric benchmark already exists:** 222 must-include pairs scored as recall@5, @20 and found@50 (E18), and the test split was scored for the pick (E20; B9 recall@5 0.304, recall@20 0.554).
- **Fix:** the spot-check report now names the director's films that sit in the main list below the top 5, with their rank (`spotcheck_report`, test added; 74 tests pass). B9's regenerated report (`data/runs/20261222-122912-llm_embedding_style_blend/spotcheck.md`) has the line for 14 of the 47 titles.
- **Reading:** by eye B9 is the best so far (38 against 37 and 36), consistent with co-rating and the pairs, though one list is within by-eye noise, as the user notes.
- **Open (user's suggestion):** tune the v3/v5 split instead of 50/50. Possible on the dev pairs and co-rating only; the test split has been used for the pick (E20), so a re-tuned blend would have no untouched test.

### E44. With judge v4 on the production 1,000, faithfulness is 0.958 and all 10 gate checks pass

- Change: the user ran `uv run moviegraph llm-job judge_reason` with judge_reason v4 (queue fingerprint `a60c1fc8f73006b3`, done 2026-12-27 09:55) on the fixed hash sample of 1,000 production reasons. Nothing else changed since E43.
- Scores: `reason_faithfulness` 0.9575 (share supported 0.970, 1,000 judged); `judge_human_agreement` 0.975 (run `...-085144`). Gate: 10 of 10 PASS.
- v3 against v4 on the same 1,000 (queue outputs): both accept 954, both reject 17; v4 accepts 16 that v3 rejected and rejects 13 that v3 accepted (agreement 971 of 1,000). The flips were not read one by one.
- Threats: the agreement check rests on AI labels from Claude, not human labels (E42, E43); the fresh label set has only 4 unsupported sentences, so it says little about the judge's recall on bad sentences; the spec asks for human labels, and the note on that needs the user's approval.

### E43. Judge v4 on a fresh set of production reasons agrees 0.975 and passes; faithfulness must be re-judged with v4

- **Run:** `20261227-090709-llm_embedding_style_blend`, 2026-12-27.
- **What changed since E42:** judge_reason v4 (llm-findings Appendix A). `evals/datasets/reason_labels.csv` is now 200 production reason v7 sentences (hash sample seed 1, outside the judge's 1,000), labelled by Claude from evidence and sentence only before any judge saw them: 196 `y`, 4 `n` (notes "AI label (Claude)"). The old set (reason v4) is kept as `reason_labels_reason_v4.csv`.
- **Scores:** `judge_human_agreement` **0.975** (PASS; 200 judged, 0 false accepts, 5 false rejects). Every other check unchanged and PASS. On the old set, v4 0.895 against v3 0.870 (benchmarks 2026-12-27).
- **Reading:**
  - The 5 false rejects are readings of a genre or theme as a setting ("medieval setting", "prison settings", "set within a social hierarchy") and two calls where the judge looks wrong ("musical dramas" with musical and drama both shared).
  - The judge caught all 4 sentences Claude rejected.
- **Threats:**
  - Labels are Claude's, not human (journal 2026-12-27).
  - Only 4 negatives: the set measures false rejects well, false accepts hardly at all. On the old set, with 69 negatives, v4 accepts 6.
  - The set matches production (reason v7), which is easier than the v4 sentences of E41 and E42; the agreements are not comparable across sets.
  - Claude wrote v4 after seeing the old set's disagreements, so the old-set gain is not a clean test; the fresh set is.
  - `reason_faithfulness` (0.954) comes from judge v3 on the production 1,000. The gate now passes with two different judges; the faithfulness number must be redone with v4 before publish.
- **Status:** 10 of 10 checks pass as measured, but publish waits for the v4 production judging.

### E42. With AI labels from Claude the judge agrees on 0.870 and still fails; most disagreements are close paraphrases the judge rejects

- **Run:** `20261227-083653-llm_embedding_style_blend`, 2026-12-27.
- **What changed since E41:** nothing in the pipeline. The user said they could not review the 200 ("I'm not a movie expert") and asked for an AI review. Claude labelled the 200 from each row's evidence and sentence only (a text dump without judge verdicts or earlier labels), under the page's rule (a claim said of both films needs evidence for both; words may differ in form, not meaning). Export `data/labels/reason_labels_ai_claude_export.csv`, merged: 131 `y`, 69 `n`; every note starts "AI label (Claude)" and each `n` names the failed claim. The user's all-`y` pass is kept in `data/labels/reason_labels_v3_merged.csv`.
- **Scores:** every other check unchanged and PASS. `judge_human_agreement` **0.870** (≥ 0.90, FAIL; 0.883 over the 197 with a verdict). Supported share 0.655. False accepts 5 (the judge accepts 5 of the 69 Claude rejects), false rejects 18 (of 131), no verdict 3.
- **Reading:**
  - The 18 false rejects are mostly near-synonyms the judge will not take: "historical romance" for "period drama, romance"; "mainstream Hollywood blockbuster" for "Hollywood blockbuster"; "South Korean" for "Korean"; "comic book-inspired" for "comic book"; "tragic love drama" for "tragic romance". Some look like plain judge errors: #62 (both styles are British kitchen-sink realism, drama shared), #140 (B's style is "American animated comedy tradition"), #167 (both premises say road trip), #119 (ghost is a shared genre).
  - The 5 false accepts are a tone or detail given for one film only (#138 "adventurous", #170 "playful", #25 "lone", #196 "racial tensions") and #31 ("crime dramas" where only "crime" is shared).
  - So the judge errs mostly toward rejecting; `reason_faithfulness` (0.954) is then more likely an underestimate than an overestimate.
- **Threats:**
  - These are AI labels, not the human labels the spec asks for; the check is now judge-versus-Claude agreement. Recorded as the user's decision (journal 2026-12-27).
  - Claude had seen 5 judge rejects (F49) before labelling; 3 of those rows Claude also rejected, independently argued.
  - Claude marked about a dozen calls borderline while labelling (rows 8, 12, 25, 31, 67, 68, 72, 110, 115, 117, 127, 144, 158). Many of the 18 false rejects are among them, so the score moves with how strictly paraphrase is read. The labels were not revised after seeing the disagreements, which would bias toward the judge.
  - Agreement with the earlier AI-labelled copy (`movie_similarity_validated.csv`, 2026-12-24) is 196 of 200; that copy was not consulted. Both are Claude-family raters, so this is consistency, not independent confirmation.
- **Status:** 9 of 10 gate checks pass; publish blocked by `judge_human_agreement` (0.870 against 0.90).

### E41. Judge-human agreement is 0.585 and fails: the user marks all 200 reason sentences supported, the judge rejects 80

- **Run:** `20261227-074456-llm_embedding_style_blend`, 2026-12-27.
- **What changed since E40:** nothing in the pipeline. The user labelled the 200 sentences of `evals/datasets/reason_labels.csv` on the v3 page (no judge verdicts or AI labels shown; export `reason_labels_v3_export.csv`, 07:34) and they were merged (`label-page --merge`: 200 rows, 200 `y`, 0 `n`). `gate_agreement` reads judge v3 verdicts from the two benchmark runs of 2026-12-26 (benchmarks.md).
- **Scores:** every other check is unchanged and PASS. `judge_human_agreement` **0.585** (≥ 0.90, FAIL): human supported share 1.00; judge valid verdicts 197 of 200; 0 false accepts, 80 false rejects, 3 with no verdict (counted as disagreements).
- **Reading:** with every human label `y`, agreement equals the judge's accept share (117 of 200). All disagreement is the judge rejecting sentences the user accepts; the judge never accepts what the user rejects, because the user rejects nothing.
- **Threats:**
  - All-`y` labels with no notes cannot be told apart from pressing `y` straight through; an earlier pass (v2, 200 `y` in 94 s) was not used for that reason. Claude flagged this before the merge and the user chose to merge as is (journal 2026-12-27).
  - One labeller, no second rater, no measured time spent.
  - If the labels are right, the judge is too strict on this set; if some should be `n`, the judge's rejects may be partly right. This run cannot say which.
  - **Checked after the run:** in 5 judge rejects drawn at random (seed 3), every sentence says "both" about a genre or tone that the evidence gives for one film only (for example Wimbledon and The Dink, "both romantic comedies": B's premise says sports comedy). Under the both-films rule the user agreed to, all 5 are `n`, so the judge looks right and the labels look wrong in these cases (F49).
- **Status:** 9 of 10 gate checks pass; publish is blocked by `judge_human_agreement`.

### E40. The search checks pass on AI-drafted queries and pooled AI grades; judge-human agreement is the only unmeasured check

- **Run:** `20261226-123928-llm_embedding_style_blend`, 2026-12-26.
- **What changed since E39:** no ranking, clustering, name or reason change. Search v1 is built in Python (`moviegraph.search`: rule-based parse, bge_small retrieval over the 8,546 searchable films, top 50 candidates plus a reference's similars, top 10 returned). The search scorer (`evals/metrics/search.py`) reads `evals/datasets/search_queries.csv` (60 queries with about 10 graded films each) and `search_pool_grades.csv` (483 pooled films). All of these are AI-drafted, by the user's decision (journal 2026-12-26).
- **Scores:** every check of E39 is unchanged and PASS. `search_ndcg10` 0.632 (≥ 0.6, PASS; bootstrap 95% 0.572–0.689, which is not the gate's measure); listed-only 0.237; `search_grounding` 1.000 (PASS, by construction in v1). `judge_human_agreement`: not measured, by the user's decision.
- **Reading:** search clears its bar only narrowly. 24 of 60 queries are below 0.6; the weakest are "black and white" (0.00), "time loop" (0.07) and the "like <title>" queries.
- **Threats:**
  - The queries and all the grades are one AI's, not hand-written as the spec asks.
  - Pooled grades of a system's own results are likely lenient, so 0.632 is an upper estimate and 0.237 a lower one.
  - The pool covers this system only.
- **Status:** 9 of 10 gate checks pass; the full gate cannot pass while `judge_human_agreement` is unmeasured.

### E39. Every measured check passes: the claim gate is at 0 after a full-claim retry and a code repair of two names

- **Run:** `20261226-112854-llm_embedding_style_blend`, 2026-12-26.
- **What changed since E38:** `cluster_names.check` runs the gate's full claim check on renames, and `export` repairs a name whose rename failed twice (llm-findings F48). The user ran `llm-job cluster_name --recheck` (1 item re-queued), `cluster-table` and `llm-job judge_cluster_name`.
- **Scores:** co-rating 3.973, genre coherence 0.947, coverage 1.000, DBCV 0.444, largest cluster 0.074, `cluster_name_false_claims_max` 0, reason faithfulness 0.954: all PASS. Reported: name fit, raw judge 0.912 (no labels for v9's names, so uncalibrated); 53 of 217 names make a claim. Not measured yet: `judge_human_agreement`, `search_ndcg10`, `search_grounding`.
- **Reading:** step 4's gate check passes under the spec decision of 2026-12-26. Two names are code repairs ("Drama Films", "Romance Comedies"): true but bland.

### E38. cluster_name v9 in full: 2 of 217 names keep a false claim, FAIL

- **Run:** `20261226-112537-llm_embedding_style_blend`, 2026-12-26, after `make names` (v9) and `llm-job judge_cluster_name`, run by the user.
- **Scores:** `cluster_name_false_claims_max` 2 (Italian Neo-Realist Revival: italian 7/10, neo realist 0/10; Tamil Romantic Comedies: tamil 2/10). Every other measured check passes. The labels belong to v6's names, so they are stale (2 of 53 still match), and the name fit is reported uncalibrated: raw judge 0.912.
- **Cause and fix:** F48.

### E37. The gate's name check becomes the membership-claim check: 12 of 217 names claim a country, industry, franchise, studio or movement that fewer than 8 of their 10 titles have, FAIL

- **Run:** `20261226-110317-llm_embedding_style_blend`, 2026-12-26; no ranking, clustering or name change.
- **What changed:** the gate (spec Decisions 2026-12-26). `cluster_name_fit` (the calibrated 95% lower bound) is reported without a threshold; `cluster_name_false_claims_max` (`evals/metrics/name_claims.py`) is gated at 0. Why: on 53 labels the fit could pass 0.90 only if every labelled name fit (a bound of 0.903 at 32 of 32 accepted names right); see the spec decision.
- **Scores:** 60 of 217 names make a claim; 12 are false (llm-findings F46): Marvel Cinematic Universe Films, Tamil Romantic Comedies, Korean Melancholic Dramas, Japanese Anime Classics, Pixar's Whimsical Animated Classics, Bollywood Blockbuster Action, Bollywood Heist Thrillers, Bollywood Melancholic Romances, Italian Neo-Realist Masterpieces, French New Wave Cinema, Latin American Social Realism, Hong Kong Action Thrillers. Name fit 0.423 (reported). Every other measured check passes.
- **Reading:** a check the names can actually pass. These 12 can be renamed by feeding each false claim back to the namer, as the duplicate-name round does (F37).

### E36. Under the new name rule the labels are unchanged (the earlier AI drafts, accepted again by the user), so the check is unchanged: 0.423, FAIL

- **Run:** `20261226-104448-llm_embedding_style_blend`, 2026-12-26; no ranking, clustering, name or judge change.
- **What changed:** the rule for a fitting name (spec Decisions 2026-12-26), and the label sheet. The new sheet was written blank and reshuffled; the user filled it. Every one of the 53 `fits` values (23 `y`, 30 `n`) and all 30 notes match `cluster_name_labels_8of10.csv`, with the "AI draft:" prefix dropped. Claude flagged this; the user then said they agree with the file as is.
- **Status of the labels:** AI drafts written for the earlier 8-of-10 rule, which the user accepts as correct under the new rule. They were not relabelled row by row and not written blind. The spec decision's sentence "the labels under the new rule are the user's own, written blind" does not hold for this sheet (journal 2026-12-26).
- **Scores:** judge v1 agreement 0.717, precision 0.625 (20 of 32 accepted names fit), fit among rejected 0.143 (3 of 21); calibrated fit 0.578 (95% interval 0.423–0.710). `cluster_name_fit` **0.423, FAIL**. Every other measured check passes.
- **Reading:** the looser rule changed no label, so under these labels it is no easier to pass than the old one. The 30 `n` names fail on claims or subjects that hold for under half of the titles, or on false membership (llm-findings F36–F45), not on the 6-to-7-of-10 margin the rule change relaxed.
- **Threat:** the labels are AI judgements accepted twice under two rules. If some names that were `n` for 6–7 fitting titles now deserve `y`, this run understates the fit.

### E35. Name judge v3: agreement with the labels 0.49; the gate's calibrated 0.321 is not valid, because the label sample was drawn on judge v1's verdicts

- **Run:** `20261225-210557-…`. Names v6 unchanged; judge v3 on all 217 (llm-findings F38).
- **Result:** judge fit 0.779; on the 53 labels agreement 0.49, precision 0.444 (16 of 36 accepted labelled `y`), fit among rejected 0.41 (7 of 17). Calibrated 0.437, 95% low 0.321, FAIL.
- **Why the number is not valid:** `gate_value` treats the label sample as random within the current judge's accepted and rejected groups. The sample was drawn as all 21 names judge v1 rejected plus 32 it accepted, so under judge v3 those groups are not what was sampled. The estimate is only valid for the judge whose verdicts drew the sample. On v1's design (E34) it is 0.578, low 0.423. The gate code does not check this. A fix is to store the sampling judge's fingerprint with the labels and treat the labels as stale for another judge.
- **Done (2026-12-25, user-approved):** judge v1 restored from git; `name_fit.parquet` re-exported from its queued verdicts; `name_fit.parquet` now records the judge's prompt fingerprint (`judge`) and `write_sample` the sampling judge (`sampled_by`); `gate_value` treats labels with another `sampled_by` as stale. `cluster_name_labels.csv` got `sampled_by` = `9c89c548c299c33f` (judge v1, which drew it; labels unchanged). Run `20261225-211037-llm_embedding_style_blend`: 0.423, FAIL, as E34.

### E34. Calibrated on AI-drafted labels for the v6 names: judge precision 0.625, calibrated fit 0.578 (95% low 0.423), FAIL; the labels are not yet human labels

- **Run:** `20261225-204256-…`. Names and judge as in E33. The blind sample of 53 v6 names (21 judge-rejected, 32 accepted) came back filled: 23 `y`, 30 `n`. Every one of the 53 notes starts "AI draft", and 7 say "BORDERLINE".
- **Result** (`moviegraph name-labels`, `gate_value`): agreement with the judge 0.717; precision 0.625 (20 of the 32 judge-accepted names labelled `y`); fit among judge-rejected 0.143 (3 of 21). Calibrated fit 0.578 (0.423–0.710). The gate reads the file, so `cluster_name_fit` = 0.423, FAIL.
- **Status of the labels:** AI-drafted. The spec's calibration is on human labels, and the gate code cannot tell the difference. Until the user confirms each call as their own, this is a provisional estimate, not the human-calibrated value.
- **User decision (2026-12-25):** the user accepted the 53 AI drafts as they are, without checking each row ("record them as AI drafts I accepted"). They are the gate's labels, recorded as AI-drafted and user-accepted. That is weaker than per-row human labels, as E27's blanket verdict was.
- **Reading, with that caveat:**
  - Many of the `n` calls are plain facts from the titles, not taste: "Marvel Cinematic Universe Films" holding Supergirl, Superman and The Batman; "Bollywood Blockbuster Action" where only Sholay is Hindi; "Time Travel Sci-Fi Epic" with half Planet of the Apes; "French New Wave Cinema" with no New Wave film.
  - So the judge is far more lenient than the written rule (at least 8 of 10 titles fit, nothing false). Its raw share (0.871–0.903 across versions) overstates name quality. Even if a third of these `n` calls were wrong, the calibrated fit would stay well under 0.90.
  - The failures are mostly the pattern of E27 "Challenged": a franchise, industry, movement, era ("Classics") or a description claim ("true stories") that covers only part of the 10 titles.
- **Threats:** AI-drafted labels; one labeller; 53 of 217 names; the rule is stricter than the judge's prompt ("Does the name fit most of these films?").
- **Next (user decision):** the names side (a v7 that names what 8 of 10 share) or the judge (its question set to the written rule).

### E33. Cluster names v6: raw judge fit 0.903, PASS by one name; every measured check passes, but the name check is uncalibrated

- **Run:** `20261225-202740-…`. Names v6 (217 + 8 regenerations); judge v1, 208 new verdicts (benchmarks.md, "cluster_name v6 full run").
- **Result:** `cluster_name_fit` 0.903 (196 / 217), source `judge`, PASS. Reason faithfulness 0.954, PASS. All seven measured checks pass.
- **Reading:** the pass is one name above the line, and judge fit has moved between 0.871 and 0.903 across v1, v4, v5 and v6, which is within sampling noise (F37). The spec's gate for this check is the human-calibrated lower bound (Decisions 2026-12-24). The raw share applies only because the labels no longer match the names. The result should not be read as "names fixed" until a fresh sample of v6 names is labelled.
- **Next (user decision):** label a sample of v6 names; keep v6.

### E32. Cluster names v5: judge fit 0.894 (v4 0.871, paired p = 0.33); with the v4 labels stale the gate uses the raw share and fails by 0.006

- **Run:** `20261225-201240-…`. Names v5 on all 217 items; judge v1, 217 new verdicts (benchmarks.md, "cluster_name v5 full run").
- **Result:** `cluster_name_fit` 0.894, source `judge` (no current labels), FAIL. Every other measured check passes, reason faithfulness 0.954 included.
- **Reading:** v5 fixes about half the over-specific names and doubles repeats (F36). The gate result now depends on an uncalibrated judge: E27's labels, which raised it to 0.907, were for v4 names and are challenged.
- **Next (user decision):** see the journal.

### E31. Reason faithfulness passes: 967 of 1,000 supported (95% low 0.954 against 0.95) without the per-film premise lines; every measured check passes, by a margin of 3 sentences

- **Run:** `20261225-193902-…`.
  - Reasons: `make reasons HOURS=3` in the user's terminal, log `data/logs/llm-reason-20261225-170238.log`. Evidence without premise lines changed the item id of 25,381 pairs (the other 14,797 had no premise lines and kept theirs): 24,978 done, 403 failed both attempts (1.6%; failed checks: about 53% mixed lines, 27% kind values called a genre or theme, 20% copied line names, from a mid-run count of 389). `reasons.parquet`: 39,483 sentences. Pairs on labels: 695 failed plus 125 that share nothing, 2.0% of 40,303.
  - Judge: judge_reason v3, reasoning on, fingerprint `bd9d9dc34b78f37b`; 637 judged in the session, 363 reused (the sentence was unchanged); 0 unparsed; log `data/logs/llm-judge_reason-20261225-190200.log`.
- **Result:** 967 supported (0.967). Wilson 95% low 0.954. PASS. 964 is the least that passes, so the margin is 3 sentences.
- **Paired with E30 (the fixed sample works):** 992 of the 1,000 pairs are the same. 8 E30 pairs left for labels (7 of them had been supported, so their leaving did not help the score), and 7 new pairs came in (all 7 supported). On the 993 pairs with an earlier verdict: 24 pass only now, 20 only before (exact McNemar p = 0.65). The gain from 963 to 967 is not significant. The result is that v7 with the checks and without premise lines is at about 0.96–0.97, and on this sample that clears the bound.
- **What the judge rejects** (all 33 claims read, a rough sort): no premise plot or setting any more.
  - A kind or genre word not listed in that form, about 13: "dramas", "coming-of-age dramas", "disaster dramas", "action genres".
  - Nationality or era from a style, about 8: "Both are British films", "Both films are French", "from the Hollywood Golden Age", "set in the medieval period".
  - Framing added, about 8: "satirize social hierarchy", "exploring the futility of war", "often referred to as 'hood' films".
  - Tone words not listed, 3; people roles, 2 ("same director and writer, Lee Cronin").
  - Several of the nationality calls look too strict (E29, E30).
- **Threats:**
  - A margin of 3 sentences. A rerun of the writer or judge on the same pairs could land either side of 964. Judge noise is not measured on this sample.
  - `judge_human_agreement` is not in the gate yet: the 200 labels await the user's review. The judge's false accepts (F28: precision about 0.97 on the labels) mean the true share may be a little lower than 0.967.
  - The judge sample covers only pairs with a sentence. Pairs on labels are faithful by construction.
- **Step 5:** its exit check ("Done when reason faithfulness passes", spec) passes. Still open in the step: the judge calibrated on the 200 human labels, and the eval harness in CI.

### E30. Reason faithfulness with the mixed-line retry: 963 of 1,000 supported (95% low 0.9494 against 0.95), one sentence short; premise text given to both is now the largest failure group

- **Run:** `20261225-131657-…`.
  - Reasons: reason v7 after `llm-job reason --recheck`, 39,559 pairs (llm-findings F34).
  - Judge: judge_reason v3, reasoning on, fingerprint `bd9d9dc34b78f37b`, on the new hash-chosen 1,000 sample (`judge_reasons.sample`, seed 0); 979 judged in the session, 21 reused; 0 unparsed; 34 min; log `data/logs/llm-judge_reason-20261225-123655.log`.
- **Result:** 963 supported (0.963). Wilson 95% low 0.9494. FAIL by one sentence: 964 would give 0.9506.
- **Not paired with E29:** this is a different random 1,000. The change from 941 mixes the retry's effect with sampling noise (standard error of a share near 0.95 on 1,000 is about 0.007). F34 expected about 957, so 963 is in line with it, slightly above.
- **What the judge rejects** (Claude read all 37; a manual sort, roughly):
  - Premise text or setting given to both, or a "similar premise" claim, about 16: "survival on a tropical island", "a forbidden romance between a good girl and a bad boy", "sharing a similar premise of a rebellion against oppressive systems".
  - A kind word or nationality not listed as such, about 12, many of them doubtful judge calls: "Both films are French", "Soviet films", "British films" from a style; "Western dramas", "disaster dramas", "dramas".
  - Mixed-up lines with words the evidence does not list, which the check cannot see, about 6: "comedic tone", "sentimental themes", "romantic comedy genres", "the 1980s action style".
  - Other, about 3: people ("same director and writer, Lee Cronin"), framing ("similar in style").
- **Reading:**
  - The retry worked as F34 expected. The gap is now one sentence on this sample, but the gate is a lower bound, and this result is not a pass.
  - Choosing another seed or sample to get over the line would be sample shopping. The sample stays as it is: the next change must pass on this same 1,000.
  - The per-film premise lines are now the main source of failures. That is option 2 of E29.
- **Next (user decision):** see the journal.

### E29. Reason faithfulness with reason v7: 941 of 1,000 supported (95% low 0.925 against 0.95), up from 720; still FAIL, and the largest failure group is lines mixed up

- **Run:** `20261225-121919-…`.
  - Reasons: reason v7 on 39,850 pairs (llm-findings F33).
  - Judge: judge_reason v3 with reasoning on, queue fingerprint `bd9d9dc34b78f37b`, on the fixed 1,000 sample (seed 0) of the new `reasons.parquet`; 999 judged in the session (one sentence matched a v5 sentence and reused its verdict), 0 unparsed, 38 min. Log `data/logs/llm-judge_reason-20261225-113559.log`.
- **Result:** 941 supported (0.941). Wilson 95% interval low 0.925. FAIL. The 200-pair benchmark had 0.935 (F31), so it held at scale.
- **What the judge rejects** (Claude read all 59 with their evidence; a manual sort, not repo code):
  - Lines mixed up, 24: a genre called a style or theme ("comedy style", "LGBTQ themes", "family themes"), a style called a genre ("the Hong Kong wuxia genre", "the neo-noir genres"), a kind called a style or genre.
  - Plot or setting from a per-film premise line given to both, or invented, 14: "set in a school setting", "in a male-dominated setting", "documenting significant events … through multiple perspectives".
  - Framing added, 9: "common to American indie films", "characteristic of the Bollywood masala style", "despite being from different genres", "critique feminism" (for "feminist critique").
  - A kind word that no line lists, 6: "dramas" with no drama kind or genre (Taste of Cherry / Pyre, Masaan / October), "comic adaptations".
  - Doubtful judge calls, 6: "epic historical dramas" with kind "epic historical" and genre drama (Lawrence of Arabia / Spartacus); "a shared genre of drama and prison" with exactly those genres (Scum / Dog Pound); Polanski and Brach as writers of both, which the people line lists (Repulsion / The Tenant); "British films" from style "british" (Pillion / 9 Songs, Stardust / Krull), "Indian films" from "indian art house realism".
- **Reading:**
  - With the 6 doubtful calls counted as supported, the share is about 0.947. Its 95% low would still be 0.931. The gap is real writer error, not only judge strictness.
  - The lower bound needs about 964. That means removing about 23 of the 53 real failures.
  - Per-film tone and kind slips are gone (F33). What remains is the writer joining a value to the wrong line's category word, and per-film premise text spread to both.
- **Next (user decision):** see the journal.

### E28. Reason faithfulness fails: the judge supports 720 of 1,000 production reasons (95% low 0.691 against 0.95); most failures give one film's premise kind to both

- **Run:** `20261224-185545-…`.
  - Reasons: reason v5 on all 40,303 pairs (llm-findings F29).
  - Judge: judge_reason v3 with reasoning on, queue fingerprint `bd9d9dc34b78f37b`, on the fixed 1,000 sample (`reasons.judge_sample`, seed 0); 1,000 done, 0 unparsed; it ran from 1798154776 to 1798158132, 56 min.
- **Result:** 720 supported. Wilson 95% interval low 0.691. FAIL.
- **What the judge rejects:**
  - A reading of 25 rejections at random: most are right. The writer gives one film's premise kind to both, for example "Both films are sci-fi survival dramas" (After Earth / Skyline) and "Both are black comedy satires" (The Death of Stalin / Ali G Indahouse). It also adds framing such as "in a small coastal town" for both.
  - About 4 or 5 of the 25 look too strict. "Sharing styles of American indie realism" was rejected against "American independent realism" and "American indie realism". "Hindi" against "Bollywood" action cinema is a closer call.
  - That fits the judge's 14 false rejects on the 131 labelled-supported sentences (F28).
- **How much the premise kind explains:**
  - Scratch count, not yet in repo code: a word of only one film's premise kind (the text before the premise's first full stop), not in a shared or style line, appears in 115 of the 280 rejected sentences (41%) and in 27 of the 720 accepted (3.8%).
- **Pairs with nothing shared:**
  - 32 of the 1,000 pairs have no shared tone, genre, theme or person; 15 of them are rejected.
  - The writer then says so instead of writing a reason: "Neither film's premise states any shared characteristics, so there is no sentence to write." (The Whole Nine Yards / American Reunion).
- **Reading:**
  - The true supported share is likely near 0.75–0.78: 0.72, plus the judge's strict false rejects. That is far from 0.95 either way.
  - v5 removed one-film tone words by showing only the shared tone. The same failure now comes from the premise kind, which v5 still shows per film.
- **Next (user decision):** see the journal. In outline:
  - evidence and prompt v6: the premise kind shown only where it overlaps, like the tone;
  - no LLM sentence for pairs with nothing shared;
  - a benchmark on the same 200 pairs with the judge before any new full run.

### E27. Judge calibration: the user accepts all 60 sampled v4 names, including the 28 the judge rejected; judge precision 1.0, agreement 0.53, calibrated fit 1.0 (95% low 0.907)

- **Change:** none to names or judge. The user labelled the blind sample `pipeline/evals/datasets/cluster_name_labels.csv` (60 v4 names: all 28 judge-rejected, 32 random judge-accepted, seed 0, verdict hidden; 13 broad, 47 sub). The user's verdict, 2026-12-24: "I'm ok with names", all set to `y` (Claude wrote the 60 `y` values at the user's request).
- **Evidence** (`uv run moviegraph name-labels`, `evals/metrics/name_labels.py`):

    | Measure | Value |
    | --- | --- |
    | Labelled / judged | 60 / 217 |
    | Judge fit (raw) | 0.871 |
    | Agreement, judge vs user | 0.533 (32 / 60) |
    | Judge precision (accepted that the user accepts) | 1.0 (32 / 32) |
    | Fit among judge-rejected | 1.0 (28 / 28) |
    | Calibrated fit, est_fit | **1.0**, Wilson 95% low 0.907 |

- **Reading:** by the user's standard, every judge rejection in the sample is a false rejection, so the judge is stricter than the user, not the names weaker. The calibrated estimate's lower bound (0.907) clears the 0.90 gate. Consistent with E26's by-eye judge errors ("Modern Superhero Blockbusters", "Arthouse Drama Classics"), though E26 also listed rejections Claude judged right ("Fast and Furious Franchise" for a group holding two Die Hard films); the user accepts those too.
- **Threats:** the labels are one blanket verdict, not 60 separate per-row judgements; one labeller; the blind is partial (a few rejected names were quoted in chat in E26); the user's bar ("ok for browsing") may be looser than the spec's "fits the 10 representative titles"; 60 of 217 names labelled.
- **Decision (user, 2026-12-24):** the gate's `cluster_name_fit` is the calibrated estimate's 95% lower bound (spec Decisions 2026-12-24; `evals/metrics/name_labels.py` `gate_value`, which falls back to the raw judge share when the labels no longer match the current names). Run `20261224-093748-…`: 0.907, PASS; v4 names kept.
- **Challenged (2026-12-25):** a second review of the 60 labels, from film knowledge against the 10 titles shown, was pasted into the session by the user. It would change 13 to `n` ("Spaghetti Western Classics": 2 of 10 are; "Pixar Animated Classics" holds Zootopia and Fantastic Mr. Fox; "French New Wave Cinema": none is a New Wave film) and calls 8 more borderline. Claude checked the 13 against the titles in the CSV: the claims hold. The judge had rejected 11 of the 13. Repo code (`name_labels.gate_value` on a copy of the labels in memory; the CSV is unchanged):
  - as labelled: 0.907, PASS;
  - with the 13 as `n`: calibrated fit 0.895, 95% low **0.774**, FAIL; judge agreement 0.68;
  - with the 8 borderline also `n`: 0.835, low 0.706, FAIL.
  - Reading: the names are often too specific (a franchise, studio, country or movement that covers only part of the cluster), and the judge was mostly right where the blanket `y` overruled it. The E27 pass rests on labels that may not meet the spec's bar ("fits the 10 representative titles"). Status: open. The labels are the user's to decide; the review's calls are AI calls, so copying them would not make human labels.

### E26. Cluster names v4: fit 0.871, equal to v1 within sampling noise; repeats down from 15 names to 5; the 0.90 gate sits inside the noise

- **Change:** `cluster_name` v4 (llm-findings F20) in full: 66 broad items, then 151 sub-cluster items with v4 parent names (58 s; queue fingerprint `f622b27b201a8bb5`); the unchanged judge on the 213 new names (4 judgements reused: same name and description as an earlier version), 49 s. Benchmarks.md "cluster_name v4 full run".
- **Evidence** (run `20261224-080923-llm_embedding_style_blend`; all versions' outputs and judgements read from the work queue; word lists `llm_outputs.ERA_WORDS`, `BRAND_WORDS`):

    | All 217 items | v1 | v2 | v4 |
    | --- | --- | --- | --- |
    | Name fit | **194 (0.894)** | 171 (0.788) | 189 (0.871) |
    | Broad | 60 / 66 | 58 / 66 | 60 / 66 |
    | Sub | 134 / 151 | 113 / 151 | 129 / 151 |
    | Names with era words: fit | 29 / 32 | 35 / 57 | 20 / 28 |
    | Names with brand words: fit | 22 / 29 | 30 / 42 | 16 / 20 |
    | "Anthology": fit | 9 / 11 | 0 / 0 | 3 / 5 |
    | Names used by 2+ different items | 15 | 9 | **5** |

  - Sub-clusters of split broad clusters (`cluster_name_measures`, 151): same as parent 1, sibling repeats 2, distinct within parent 99.3%.
  - **Sampling noise, measured:** v4's prompt for a broad cluster is identical to v1's. Of the 66 broad items, 28 got the same name in both runs, and **6 verdicts flipped** (3 each way), one with the same name and only a different description ("Arthouse Drama Classics": rejected in v1, accepted in v4). So about 9% of verdicts change on resampling alone, and a 5-item gap over 217 (2.3 points) is within noise.
  - Judge rejections that look like judge errors (Claude, by eye): "Modern Superhero Blockbusters" ("not recent or big-budget", for Avengers: Endgame and Spider-Man: No Way Home), "Spaghetti Western Classics" (rejected on tone rather than on the films), "Arthouse Drama Classics" (the flip above). Rejections that look right: "Fast and Furious Franchise" (two Die Hard films), "Gotham City Dark Knights" (Watchmen), "Ocean's Team Heist", "Adulting is Hard", "Fang Frenzy Horror Saga".
- **Reading:** v1 and v4 name equally well by this judge; v4 has a third of v1's repeated names, which matters for browsing but the judge cannot see. The 0.90 threshold is about 1–2 sampling-noise widths above both; tuning the prompt against this judge is now chasing noise.
- **Threats:** one sampling per version; one judge, not calibrated against human labels, and sensitive to the description as well as the name; Claude's reading of judge errors is not a calibration.
- **Decision:** pending the user. `names.parquet` and `name_fit.parquet` hold v4.

### E25. Cluster names v2: name fit falls to 0.788; asking sub-clusters to stand apart makes the model claim decades and franchises the titles don't share

- **Change:** `cluster_name` v2 (llm-findings F18) run in full: 66 broad items, then 151 sub-cluster items in a second round with the v2 parent names (54 s); the unchanged judge (`judge_cluster_name` v1, qwen3:8b, temperature 0) on all 217 (53 s). Benchmarks.md "cluster_name v2 full run".
- **Evidence** (run `20261223-094108-llm_embedding_style_blend`; v1 and v2 outputs and judgements read from the work queue, fingerprints `1631ff7549da7357`, `796e9626f333347d`, judge `7d2173e757dc3eda`):

    | | v1 | v2 |
    | --- | --- | --- |
    | Name fit, all | 194 / 217 (0.894) | **171 / 217 (0.788)** |
    | Broad | 60 / 66 | 58 / 66 |
    | Sub | 134 / 151 | 113 / 151 |
    | Names with an era word (a decade, "classic", "modern", "recent", "retro", "golden age", "new wave"): fit | 12 / 14 | 21 / 40 |
    | Names with a franchise, studio, country or industry word: fit | 37 / 45 | 36 / 54 |
    | Names on 2+ different items | 15 | 9 |

  - Sub-clusters of split broad clusters (`cluster_name_measures`, 151): same as parent 0, sibling repeats 8, distinct within parent 97.4%, "anthology" 0. Broad: "anthology" 0.
  - Typical v2 failures: "70s and 80s Cop Thrillers", "90s and Early 2000s Holiday Comedies", "80s-90s Action Blockbusters" (Olympus Has Fallen), "Recent Indian Romantic Comedies", "Korean New Wave Cinema" (Chungking Express, The Last Emperor), "Scream Franchise" (Terrifier), "Godzilla Franchise" (Pacific Rim). The new rule "a franchise, studio or film industry only if every title belongs to it" is not followed: brand words rise.
- **Reading:** v2 fixes what it targeted (repeats and "anthology"), but the push to say what sets a sub-cluster apart makes the model pick an era or a franchise from a few titles; the judge, who sees the years, rejects about half of those. The rule against franchise names is ignored. A negative result for v2 as a whole.
- **Threats:** one sampling of each version (temperature 0.3), so a few items of the 23-item gap are noise; one uncalibrated judge; the era and brand regexes are a scratch breakdown (the brand list in `llm_outputs.BRAND_WORDS` is narrower).
- **Decision:** pending the user. `names.parquet` now holds v2's names; v1's are still in the queue.

### E24. Cluster names v1: name fit 0.894, just under 0.90; franchise and studio names are the main failure, and names repeat across parent and siblings

- **Change:** cluster names for all 243 clusters (`moviegraph llm-job cluster_name`, prompt v1 on llama3.1; 217 LLM items, 56 s) and the name-fit judge (`moviegraph llm-job judge_cluster_name`, prompt v1 on `qwen3:8b`, the new `judge_model`; 61 s). `moviegraph evals` adds `cluster_name_fit` from `data/clusters/<variant>/name_fit.parquet`. Benchmarks.md "cluster_name v1 full run"; llm-findings F17.
- **Evidence** (run `20261223-093018-llm_embedding_style_blend`): **cluster_name_fit 0.894** (194 of 217 named items fit), gate FAIL by 0.006 (about 2 items). The other measured checks pass.
  - **Judged not to fit, 23:** a franchise, studio or universe name the titles don't all share: "Marvel Cinematic Universe", "MCU Marvel Cinematic Universe", "DC Extended Universe", "Studio Ghibli Essentials" (Detective Pikachu, Doraemon), "Pixar Animated Comedies", "Fast and Furious Franchise" (two Die Hard films), "The Dark Knight Universe" (Watchmen), "Indiana Jones & Pirate Adventures": 8. "Anthology" misused: "Anime Sci-Fi Anthology", "Modern Horror Anthology": 2. A theme or movement narrower than the titles ("Social Justice Dramas", "Civil Rights Dramas", "Art House Dramas", "Arthouse Drama Classics", "Wuxia Action Dramas", "Indian Social Realism", "Southern American Drama", "Stoner Slapstick Comedies", "Retro Martial Arts Flicks", "Corporate Consequences Cinema", "Apocalypse Sci-Fi Blockbusters", "Dystopian Sci-Fi Satire", "Anime Sci-Fi Action"): 13.
  - **Repeated names:** 197 distinct names over 243 clusters; 26 repeats are by design (an unsplit broad cluster and its only sub-cluster), and 15 names are used by 2–4 different items: a sub-cluster named like its parent ("War Epic Dramas", "Heist Comedy Classics", "Dark Comedy Satire", 9 such pairs), siblings named alike (three "Rom-Com Revival" sub-clusters of broad 3, two "Modern Supernatural Horror", two "Underdog Sports Comedies"), and unrelated broad clusters ("Social Justice Dramas" for broad 35, 49 and 63). The name-fit judge does not see this: each name is judged alone.
- **Reading:** v1 names a group from its first few titles: a franchise or theme that fits those, not all ten. It never sees the parent or sibling names, so it cannot tell sub-clusters apart.
- **Threats:** the judge (qwen3:8b) is not calibrated against human labels (the spec's judge-agreement check is for reasons); one judge run, temperature 0; names are from one sampling (temperature 0.3), so a rerun could move the share by a few items around the threshold.
- **Decision:** pending the user. Proposed: a cluster_name v2 that (1) names a franchise, studio or film industry only if every title belongs to it, (2) drops "anthology" unless the films are anthologies, (3) for sub-clusters, gets the parent's name and the sibling names and must differ from them; benchmarked on the sub-clusters of a few split broad clusters, then a full run and the judge again.

### E23. Sub-clusters: HDBSCAN `leaf` with `min_samples` 1 splits 40 of 66 broad clusters (was 13)

- **Change:** the sub level (`weights.yaml` v16, `clusters.sub`) from `eom` with default `min_samples` (= `min_cluster_size`, 15) to `leaf` with `min_samples: 1`. Broad level unchanged (E22). New measures in `measures.json`: `broad_split` (broad clusters with 2+ sub-clusters) and `sub_largest`.
- **Evidence** (`two_level` on the cached B9 projection, sub `min_cluster_size` 15 unless noted; a scratch loop over repo functions; the chosen row reproduced by `moviegraph clusters`):

    | Sub setting | Broad split | Sub-clusters | Median | Largest | Largest unsplit broad | Soft within broad |
    | --- | --- | --- | --- | --- | --- | --- |
    | eom, default (before) | 13 / 66 | 86 | 86 | 455 | 268 | 29.1% |
    | leaf, default | 13 / 66 | 87 | 87 | 458 | | 30.2% |
    | leaf, ms 5 | 30 / 66 | 126 | 62 | 265 | | 40.6% |
    | eom, ms 3 | 37 / 66 | 140 | 56 | 422 | 183 | 34.7% |
    | leaf, ms 3 | 37 / 66 | 147 | 57 | 284 | 183 | 39.9% |
    | eom, ms 1 | 40 / 66 | 149 | 46 | 694 | 147 | 24.1% |
    | **leaf, ms 1 (chosen)** | **40 / 66** | **177** | **46** | **205** | **147** | 37.7% |
    | leaf, mcs 20 / 30 | 8 / 66, 7 / 66 | 81, 74 | 91, 102 | 504 | | 21.6%, 22.8% |
    | Ward, k = n / 60 (comparison, not density-based) | 34 / 66 | 166 | 59 | 144 | 87 | 0% |

  - The selection method alone changes nothing; `min_samples` is what lets HDBSCAN find structure inside an already dense cluster. `eom` with ms 1 keeps one 694-film sub-cluster; `leaf` caps the largest at 205.
  - By eye (Claude, 5 broad clusters, the 6 most popular films of each sub-cluster): broad 0 (family and animation, 745 films) splits into Pixar/Illumination animation, fantasy epics (Harry Potter, Lord of the Rings), witches and fairy tales (The Wizard of Oz, Coraline, Shrek), Disney musicals (Moana, Frozen, The Lion King), 1980s–90s live-action family (The Goonies, Free Willy), dog films. Broad 1 (science fiction) splits into Terminator-style robots, space survival (Interstellar, The Martian), Alien-style horror, Blade Runner and AI, Hunger Games dystopias, Dune, sci-fi comedy (Spaceballs, Men in Black), Star Wars and Avatar. Christmas (broad 20) splits into family comedy, Christmas classics (Elf, A Christmas Story), animated (Grinch, Polar Express) and romance (It's a Wonderful Life, You've Got Mail); satire comedy (broad 45) into spoof (Airplane!, The Naked Gun) and political satire (Dr. Strangelove, Borat). Hitchcock and mystery (broad 50, 41 films) stays whole.
- **Reading:** clear gain at the sub level; 26 broad clusters stay whole (up to 147 films), which is fine for display. 37.7% of films are soft-assigned to their sub-cluster.
- **Threats:** no numeric check exists for sub-clusters (the spec gates the broad level only); the by-eye look covers 5 of 66 broad clusters and only popular films. Ward's even split is not evidence of structure, so it is only a comparison.
- **Decision:** `leaf`, `min_samples: 1` for the sub level. 243 clusters to name (66 broad + 177 sub).

### E22. Clustering B9: no HDBSCAN or UMAP setting passes all three cluster checks; noise and DBCV pull against each other

- **Change:** step 4 built: `moviegraph clusters` (`clustering/umap_hdbscan.py`, `map2d.py`; tests added) on the active variant B9, and `moviegraph cluster-sweep` for the broad-level checks over a grid. Checks (spec, eval table; `evals/gate.py`): DBCV > 0.3, noise share before soft assignment < 25%, largest broad cluster < 10%; the spec also asks for about 30–60 broad clusters.
- **Evidence** (`moviegraph cluster-sweep`, `data/clusters/llm_embedding_style_blend/sweep-20261222-123710.json`; UMAP to 10 dims, cosine, `min_dist` 0, seed 0, about 90 s per projection, cached): 40 settings, UMAP `n_neighbors` 15, 30, 50, 100 × HDBSCAN (`min_cluster_size`, `min_samples`) (15, default), (15, 5), (30, 1), (30, 3), (40, 3) × selection `eom`, `leaf`. **None passes all three.** Selected rows:

    | n_neighbors | min_cluster_size, min_samples, method | Broad clusters | Noise | Largest | DBCV | relative_validity |
    | --- | --- | --- | --- | --- | --- | --- |
    | **30 (spec)** | **15, default (15), eom (spec)** | **66** | 34.9% | 7.0% | **0.444** | 0.133 |
    | 30 | 30, 1, eom | 67 | **23.3%** | 7.3% | 0.140 | 0.166 |
    | 30 | 30, 3, eom | 63 | 29.6% | 7.2% | 0.292 | 0.155 |
    | 15 | 30, 3, eom | 73 | 29.0% | 7.0% | 0.310 | 0.179 |
    | 15 | 40, 3, eom | 46 | 24.1% | 17.6% | 0.253 | 0.327 |
    | 100 | 15, default, eom | 40 | 32.9% | 16.1% | 0.544 | 0.415 |
    | 30 | 15, default, leaf | 87 | 51.3% | 2.6% | 0.545 | 0.177 |

  - Earlier exploratory sweeps (same repo functions, driven from a scratch script) also tried `cluster_selection_epsilon` 0.05 to 0.25: epsilon lowers noise but merges clusters (at 0.25, 4 to 18 clusters, the largest 32% to 70%) and lowers DBCV (for example 30, 3: 0.292 → 0.177 at 0.15). Settings that get noise under 25% have DBCV 0.03 to 0.20.
  - With the spec's settings (`moviegraph clusters`, `measures.json`): 66 broad clusters (smallest 23 films), noise 34.9%, largest 7.45%, DBCV 0.444; 86 sub-clusters (median 86 films), 29% of films soft-assigned within their broad cluster.
  - **Noise is not thin data:** noise share is 39% for films before 2000, 34% for 2000–2023 and 31% for 2024 on; 33% without a Reception section, 35% with; plot length medians 612 and 619 words for noise and clustered films. Noise films are the ones between dense groups.
  - **The two DBCV numbers disagree:** hdbscan's `validity_index` (full DBCV, noise excluded) and its fast `relative_validity_` differ by up to 0.4 and rank settings differently.
  - By eye (Claude, the 8 most popular films of 14 clusters): most clusters are coherent groups: big-franchise animation and family, superhero films, Christmas films, satire comedy (Tropic Thunder, Dr. Strangelove, Borat, Airplane!), classic mystery and Hitchcock, Indian sports dramas, vigilante action. Several follow a film industry (Malayalam, 1990s Bollywood). Clusters with many soft members are looser (#65: The Wolf of Wall Street, Margin Call, Once Upon a Time in Hollywood, Crash; 81% soft).
- **Reading:** the noise check and the DBCV check pull against each other on this catalogue: HDBSCAN can either leave a third of the films out of dense clusters (good DBCV) or take them in and blur the clusters (DBCV well under 0.3). The spec's own settings pass DBCV and cluster size but leave 35% noise; every film still gets a cluster for display through soft assignment.
- **Threats:** one UMAP seed; DBCV depends on which implementation is used; the by-eye look covers 14 of 66 clusters and only their most popular films.
- **Decision (2026-12-23, the user):** keep the spec's settings and drop the noise check from the gate; noise is still measured (`measures.json` key renamed `noise_share_max` → `noise_share`, since it is no longer a gate bound) and DBCV stays the quality check. Spec Decisions 2026-12-23; `evals/gate.py`. The sweep's `passes` column, recorded before the change, still includes noise.

## Record-keeping gaps (found 2026-12-20, fixed for future runs)

- **Changes without a version bump:** adding Ghibli to `series_ignore`, between `103558` and `103623`, changed `weights.yaml` without bumping its version, so both runs say weights v2. Run records now also store a SHA-256 of each config file (`config_hashes`), so such a change shows even without a bump.
- **LLM inputs not recorded:** the `hand_built` runs used LLM themes, but `prompt_fingerprints` was empty and `model_versions` named only the embedding model. Records now include the prompt fingerprint and Ollama tag for each LLM-built block (themes; and themes plus reception_summary for the movie document), and the writer-style embedding model.
- **What to assume for the two `hand_built` runs:** themes came from prompt v2 (`4c22dc7fa6f91fe6`) on `llama3.1:latest`, queue fingerprint `02ff674b8710ad6e`, the only themes output ever produced (benchmarks.md, themes full run).
- **What the records still cannot show:** they name the prompt and model configured at eval time, not the ones that actually produced the stored LLM outputs. The two match as long as the job was rerun after the last prompt or model change.

## Open

- ~~**Seed sensitivity of co-rating**~~: done 2026-12-21 (E6). Run `co-rating-ci` for every future comparison.
- **Run-to-run variance of LLM-built inputs:** rebuild themes or summaries a second time and rescore, to see how much the lists themselves move (E6, "Not covered").
- **Leave-one-out ablation of variant A's blocks** (E3, llm-findings F5).
- ~~**Title words in B (E5)**~~: done 2026-12-21 (E8): removing the title gives +0.84 in B.
- **What C's gain comes from (E5):** C with themes and cast added back, and C with the plot block instead of the movie document.
- **B without title on bge-base**, for comparison only (search stays on bge-small).
- **Genre and keyword overlap re-rank (E9, the user's fix 3):** after the premise experiment.
- **Biopics about the director** (Chaplin, Hitchcock) in the main list: treat "film about the director" as same-director? Needs Wikidata "main subject" (P921).
- **Ewok films and other spin-offs outside series grouping (E8):** check what Wikidata links them to Star Wars (P8345 media franchise?) and whether grouping should follow it.
- **What the reception summaries add (llm-findings Q5):** B with and without the "Critics:" line.
