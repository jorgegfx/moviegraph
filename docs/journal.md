# Project journal

Where the project stands against the plan. Scope, thresholds and exit checks live in [spec.md](spec.md) ("Milestones and decisions"); this file only tracks progress. Newest log entry first.

## Status

**Current:** Step 1 done (milestone 1 exit check passed 2026-12-20). Step 2 (feature engineering) not started.
**Next:** step 2: the remaining six blocks of variant A (genre, themes, director, writer style, cast, era), with themes via the LLM queue on Ollama; the 500-item benchmark to pick the model; writer-style coverage. Exit check: co-rating agreement beats the baseline's 2.58×.

| Step | Covers (spec milestone) | Status | Notes |
| --- | --- | --- | --- |
| 0. Setup | Before milestone 1 | Done | Spec decisions, GPU, MovieLens 25M, spot-check list |
| 1. Data and baseline | 1 | Done | Includes the eval harness (co-rating, genre coherence, coverage) and a local run registry |
| 2. Feature engineering | 2 | Not started | Connects the LLM queue to Ollama and runs the 500-item benchmark; measures writer-style coverage |
| 3. LLM embeddings | 3 | Not started | Variants A, B and C scored |
| 4. Groups | 4 | Not started | |
| 5. Reasons and eval gate | 5 | Not started | 200 human labels needed; build the labeling tool early |
| 6. Search, graph, publish (Python) | 6, back half of 7 | Not started | Offline search eval; first gated run in Neon and R2 |
| 7. Web, write-up | 7 | Not started | Includes the Python vs transformers.js embedding parity test |

### Step 0 checklist

- [x] Resolve spec inconsistencies (see 2026-12-19 log entry)
- [x] Confirm Ollama runs on the RTX 5060 Ti (CUDA 12.8+) and pull two candidate 7–9B instruct models
- [x] Download MovieLens into `data/` and pin the version
- [x] Write the fixed 50-title spot-check list (`pipeline/evals/datasets/spotcheck_50.csv`)

### Step 1 checklist

- [x] Ingest (first full run, config v2)
- [x] Full rebuild with ingest v4 (anime and silent classes, release-year filter, mul labels, series links)
- [x] MovieLens join (QID → movieId via IMDb ID)
- [x] Genre mapping (`config/genres.yaml` v1)
- [x] Plot-only baseline: `features` → `similars` (exact top-50, series excluded)
- [x] Eval harness: co-rating agreement, genre coherence, coverage, spot-check report
- [x] Local run registry (`data/runs/<run_id>/run.json`, `moviegraph runs`)
- [x] Spot-check reviewed by eye on the rebuilt catalog (exit check)

## Log

### 2026-12-20 (step 1 done)

- The user reviewed the spot-check of run `20261220-103623-plot_only` and judged it OK: milestone 1's exit check passes. Baseline for milestone 2: co-rating 2.58× random, genre coherence 0.801.

### 2026-12-20 (step 1: v4 catalog and baseline)

- 08:38 full rebuild (ingest v4) from the user's terminal finished: 18,685 requests, 0 retries, 0 warnings. 10,000 films; reception ≥ 100 words 85%; IMDb ID 9,998; 1,379 in a series; spot-check 50/50 QIDs known. 97 anime films now in the catalog; the silent-film class added none to the top 10k. 3 titles keep a "(film)" suffix (no label on Wikidata).
- Spot-check found one more studio catalogue modelled as a series, "Studio Ghibli Feature Films" (Q104830727), which kept all 23 Ghibli films out of each other's lists; added to `series_ignore`. Spirited Away now lists Ponyo.
- Baseline on the v4 catalog (run `20261220-103623-plot_only`): co-rating 2.58× random (FAIL), genre coherence 0.801 (PASS), coverage 1.00 (PASS); 7,110 films matched in MovieLens. Series groups: 1,847 films in 588 groups. Akira → Ghost in the Shell 2, Jin-Roh, Metropolis (2001).

### 2026-12-20 (step 1: candidates query fix)

- 08:32 full rebuild (ingest v4) failed on its first request: the candidates SPARQL query returned a 200 whose JSON broke off at 55 MB, about 60 s in (the query service's limit; it appends its timeout error to the partial body). The "film" class alone now outruns the limit (46 MB in 61 s), though the same query passed on 2026-12-19.
- Fixes: one query per film class and last QID digit (60 queries, the largest ~16 s), merged by QID; the HTTP client retries a 200 whose body isn't valid JSON and never caches it.
- `--stage candidates --force` run here: 60 requests in 93 s, 0 retries, 166,201 candidates (v2: 164,605). Akira and Spirited Away are now candidates. The full rebuild reads these from the cache.

### 2026-12-20 (step 1: baseline and eval harness)

- torch was the CPU build. `pyproject.toml` now takes torch from the PyTorch cu132 index on Windows only (driver supports CUDA 13.5; Linux CI keeps PyPI). bge-base embeds the 10k plots in 2 min on the RTX 5060 Ti.
- New commands: `moviegraph features`, `similars`, `evals`, `runs`. A `plot_only` variant (plot block, bge-base, weight 1.0) is the milestone 1 baseline and the `active_variant` for now (`weights.yaml` v2). Blocks are stored per variant (`data/features/<variant>/`); embeddings are cached by text hash (`data/cache/embeddings/`).
- Eval package `pipeline/evals/` is now installed next to `moviegraph` and linted in CI. Co-rating agreement, as implemented: mean Jaccard of the ≥ 4-rating user sets over top-10 pairs, divided by the same for random pairs from the same sources. The spec leaves the pair score open, and "any user rated both ≥ 4" saturates on 25M ratings. Co-like counts are cached in `data/evals/`; the first count takes ~15 s.
- `config/genres.yaml` v1: every genre on ≥ 10 films mapped to the 21 top-level genres (combined genres map to both); anime and animated-film classes (P31) map to animation. 9,634 of 10,000 films get a genre.
- Spot-check found two ingest bugs, fixed in ingest v4 (code; config `version: 4`):
  - Many Wikidata items now have only a `mul` label, so 526 titles fell back to the article name ("Hamnet (film)"). Requests now ask for `en|mul`; 3 such titles remain.
  - Same-series films leaked into similars (Toy Story 4, Blade Runner 2049, Red Dragon): Toy Story's first P179 is "list of Pixar films", and Blade Runner has only P155/P156. Films now keep every P179 (`series_qids`) and sequel links (`sequel_qids`); `raw/series.parquet` adds each series' class and parent. `similarity/series.py` groups by connected component, skipping list articles and five studio catalogues listed in `weights.yaml` `similars.series_ignore` (Walt Disney Animation, DreamWorks Animation, DC Universe Animated Original Movies, Disney Renaissance, Family Classics). Result: 1,840 films in 588 groups; the largest are Marvel (61, includes Sony Spider-Man and Fox X-Men) and DC (54, includes the Lego films via Lego Batman), kept as franchises.
- P31 classes (`class_qids`) are now kept too, for the animation genre.
- `--stage wikidata --stage catalog --force` was run here (6 min, 750 requests, 0 retries), so the full rebuild reuses those responses. Candidates are still v2, so Akira and Spirited Away are still missing.
- Baseline (`plot_only`, run `20261220-083039-plot_only`): co-rating 2.60× random (FAIL, needs 3×), genre coherence 0.801 (PASS), coverage 1.00 (PASS); 7,118 films matched in MovieLens. This is the milestone 1 number milestone 2 must beat. Spot-check by eye: franchise leaks gone; lists are plot-driven (Jaws → shark films, Seven Samurai → Kurosawa) with misses where plots differ in tone (Mad Max: Fury Road → Beavis and Butt-Head Do America).

### 2026-12-19 (step 1: first ingest run)

- First run found 164,605 candidate films, then stalled on pageviews: Wikimedia rate-limits anonymous clients (bursts of 100 responses, then 11–47 s pauses, at about 2–3 requests/s). The 40k-request pageviews stage would have taken ~5 h.
- Changed (ingest config v2): a 60-day pageviews pre-filter over all candidates (action API `prop=pageviews`, 50 titles per request, ~3.7 requests per batch due to continuation) replaces the sitelinks pre-filter; the 12-month REST request runs only for the top 15k. Requests are paced to 3/s, with no 429s since.
- Each run now writes `data/logs/ingest-<timestamp>.log`, with progress, ETAs, every retry with its status and `Retry-After`, errors with tracebacks, and request and retry totals.
- Run restarted at 14:38; expected ~4 h.
- 20:37 first complete run (config v2): 10,000 films, reception ≥ 100 words 86%, IMDb ID 99.9%, 1,331 in a series, years 1913–2026; spot-check 48/50 (Akira and Spirited Away missing).
- Two gaps found and fixed in config v3, decided with the user: (1) anime films carry only "anime film" (Q20650540), and the class list doesn't follow subclasses, so all 702 were missing; added it and "silent film" (Q226730). TV films, short films, video albums and film projects stay out. (2) 377 catalog films had no release date (mostly unreleased films with pre-release buzz and sparse Wikidata); `require_release_year` now drops them (a preview on v2 data: 0 left without a year, 362 → 180 without a director). Candidates now keep a stable order, so a rebuild reuses cached pre-filter batches. Rebuild with `uv run moviegraph ingest --force`.
- 17:21 rerun from the user's terminal: both pageviews stages finished (`recent_views` 164,605 rows, `pageviews` 15,000 rows); the wikidata stage failed at 19:23 on `maxlag`. Wikidata's maxlag includes query-service lag, which was 348 s, so every retry was refused. Fixes: no `maxlag` on `wbgetentities` reads; maxlag retries now back off exponentially; a maxlag error that outlasts the retries is no longer cached (3 such cached responses deleted).
- ~16:04: Claude Code stopped the background run because system memory was critically low (not an ingest error). It had done 2,000 of 3,293 pre-filter batches, all cached in `data/cache/http.db`, so a rerun resumes from there. From now on, long runs go in the user's own terminal (`uv run moviegraph ingest` from `pipeline/`), where Claude Code's memory cleanup can't stop them.
- Ingest data flow documented in [ingest.md](ingest.md), linked from `CLAUDE.md`.

### 2026-12-19 (step 1: ingestion code)

- `moviegraph ingest` implemented: stages candidates → pageviews → wikidata → wikipedia → catalog, each writing `data/raw/*.parquet`; output `data/catalog/films.parquet`. Settings in `pipeline/config/ingest.yaml`.
- HTTP responses cached in `data/cache/http.db`, so runs resume and reruns make no requests (`--refresh` refetches).
- Design choices (differ from the spec's wording; spec left unchanged):
  - Pageviews are fetched only for the 40k candidates with the most Wikidata sitelinks (one request per article), not all ~200k films.
  - Film details come from the `wbgetentities` API (50 per request), not SPARQL batches of 500, because only it keeps the listed order of cast members.
  - Text is fetched for the top 12k by pageviews, so 10k remain after the Plot ≥ 100 words filter.
- The catalog stage fills the spot-check list's `qid` column automatically and reports titles it can't match.
- Fixed a scaffold bug: `moviegraph/__init__.py` imported a non-existent module, so no test could run. Lint now passes under ruff 0.17's default rules, and all 16 tests pass.

### 2026-12-19 (MovieLens and spot-check)

- MovieLens 25M downloaded to `data/movielens/ml-25m/` (`ml-25m.zip`, MD5 `6b51fb2759a8657d3bfcbfc42b592ada`, matches the published checksum). 62,423 films; ratings end November 2019.
- `links.csv` stores IMDb IDs as 7 digits without the `tt` prefix (`0114709`); Wikidata P345 uses `tt0114709`. The join in step 1 must add the prefix. Ignore its `tmdbId` column (ADR 0001).
- Download note: Windows' certificate store lacks the emSign root behind files.grouplens.org, so the default curl fails with `SEC_E_UNTRUSTED_ROOT`. `curl --cacert /mingw64/etc/ssl/certs/ca-bundle.crt` verifies the chain correctly.
- Spot-check list drafted: 50 films, 1927–2022, 13 countries, with series, same-director and genre-bridge cases. Reviewed and fixed as is; step 0 done.

### 2026-12-19 (later)

- Ollama found: version 0.32.5, with an update to 0.40.24 available. GPU: RTX 5060 Ti, 16 GB, driver 621.47.
- Models already pulled: `llama3.1:latest` (8B, candidate 1) and `nomic-embed-text` (not used; embeddings go through sentence-transformers).
- Ollama updated to 0.40.24 (verified).
- `OLLAMA_NUM_PARALLEL=4` set as a user environment variable; the server log confirms it after a restart. Set it from a non-admin shell: the admin window runs as a different account.
- Candidates: `llama3.1:latest` (8B) and `qwen3:8b`. Both run 100% on the GPU at about 7–7.5 GB each. Warm speed: 81 and 74 tokens/s for a 200-token generation. The step 2 benchmark picks the winner.
- Qwen3 needs `"think": false` in each request, or thinking uses up the token limit; add it to `llm/ollama_client.py` in step 2.

### 2026-12-19

- Repo scaffolded; `CLAUDE.md` added.
- Plan agreed: pipeline first, web last. Pieces moved earlier than the spec's milestones: the eval harness to step 1, the LLM queue and benchmark to step 2.
- Spec decisions recorded in spec.md: catalog ~10k films; 7–9B model for every LLM job; no popularity re-rank in v1; manual refresh for now; cluster representatives stored as text QIDs; no "rerank beats retrieval-only" search check in v1; writer-style coverage measured in step 2.
- Config updated to match: `models.yaml` (7–9B placeholders), `weights.yaml` (`similars.rerank.enabled: false`).
