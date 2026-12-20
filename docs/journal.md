# Project journal

Where the project stands against the plan. Scope, thresholds and exit checks live in [spec.md](spec.md) ("Milestones and decisions"); this file only tracks progress. Newest log entry first.

## Status

**Current:** Step 1 (data and baseline), in progress: first full ingest done (config v2); rebuild with config v3 pending.
**Next:** rebuild with config v3 (`uv run moviegraph ingest --force`, ~30–60 min); check the spot-check fills; then the MovieLens join and eval harness.

| Step | Covers (spec milestone) | Status | Notes |
| --- | --- | --- | --- |
| 0. Setup | Before milestone 1 | Done | Spec decisions, GPU, MovieLens 25M, spot-check list |
| 1. Data and baseline | 1 | In progress | Includes the eval harness (co-rating, genre coherence, coverage) and a local run registry |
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

## Log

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
