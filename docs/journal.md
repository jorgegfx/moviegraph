# Project journal

Where the project stands against the plan. Scope, thresholds and exit checks live in [spec.md](spec.md) ("Milestones and decisions"); this file only tracks progress. Newest log entry first.

## Status

**Current (2026-12-26, end of session 2):** the web app is built and checked locally; `moviegraph publish` is built; the search route is ready for Vercel. R2 is ready (credentials, public `r2.dev` URL in `.env`, CORS checked from both origins). Vercel project `moviegraph-explorer` exists with `NEON_DATABASE_URL`; nothing deployed. The gate's last open check, `judge_human_agreement`, is now computed by `moviegraph evals` (`gate_agreement`), judge v3 has run on the 200 label sentences (197 valid), and the label page v3 is ready. Judge v4 passes `judge_human_agreement` (0.975 on a fresh 200 of production reasons, Claude labels, E43); With v4 also on the production 1,000, `reason_faithfulness` is 0.958 and all 10 gate checks pass (E44).
**Next:** the site is live at https://moviegraph-explorer.vercel.app (published 2026-12-27, run `20261227-121021-llm_embedding_style_blend`). Remaining: About page numbers; spec note on AI labels (user's approval); commit; Neon password reset.

| Step | Covers (spec milestone) | Status | Notes |
| --- | --- | --- | --- |
| 0. Setup | Before milestone 1 | Done | Spec decisions, GPU, MovieLens 25M, spot-check list |
| 1. Data and baseline | 1 | Done | Includes the eval harness (co-rating, genre coherence, coverage) and a local run registry |
| 2. Feature engineering | 2 | Done | Connects the LLM queue to Ollama; themes benchmark (100 films, 2 models) picked the model; the `reason` benchmark moves to step 5; measures writer-style coverage |
| 3. LLM embeddings | 3 | Done (2026-12-22) | 20 variants scored; B9 (blend of premise v3 and v5, with style blocks) is the working base: best co-rating (E17) and best dev recall@20 on 110 must-include pairs, 91 blind (E18); by eye B7 to B9 have plateaued at about 37 of 47 (E16); comedy is the weak spot; co-rating rewards release year (E9) |
| 4. Groups | 4 | Exit check passes again (2026-12-26): names v9, false membership claims 0 (E39); name fit reported, raw judge 0.912, uncalibrated | Clustering and 2D map built on B9 (E22): DBCV 0.44 and size pass; noise check dropped (spec 2026-12-23); sub-clusters settled (E23); cluster names: v1 0.894, v2 0.788, v4 0.871 (equal to v1 within noise), gate 0.90 (E24–E26); gated on the human-calibrated fit since 2026-12-24: 0.907, pass (E27), challenged 2026-12-25: a second review would set 13 of the 60 labels to `n`, giving 0.774, FAIL; names v5 (F36) judge 0.894, FAIL (E32); v6 with duplicate regeneration (F37) 0.903 on the raw judge share (E33); on 53 AI-drafted labels the user accepted, the calibrated fit is 0.423, FAIL (E34); next: names v7 or the judge's question; `clusters` table export built |
| 5. Reasons and eval gate | 5 | Exit check passed (2026-12-25); open items | Reason faithfulness PASS: 967 of 1,000 supported, 95% low 0.954 (E31), with reason v7, evidence without per-film premise lines (F35), and the copied-name and mixed-line checks with a retry (F34). History: v5 0.691 (E28), v7 0.925 (E29), with the retry 0.9494 (E30). Open: `judge_human_agreement` left unmeasured by the user's decision (2026-12-26; no human labels; the reasoning judge agrees 0.906 with the AI-assisted labels, F28), so the full gate cannot pass yet; the eval harness in CI. The margin is 3 sentences |
| 6. Search, graph, publish (Python) | 6, back half of 7 | Built; publish blocked by the gate | Graph (2026-12-24), search v1 and its checks PASS (E40), web search route matching Python 77/77, `moviegraph publish` (R2 + Neon, gated; dry run on E40 refuses only on `judge_human_agreement: missing`). R2 credentials checked; public URL and CORS still to set |
| 7. Web, write-up | 7 | In progress (2026-12-26) | Web plan steps 1–5 built locally: site JSON and a dev CDN, the movie page, search (embedding parity checked: cosine 1.000000), the graph page, the cluster and about pages. Step 6: deployed 2026-12-27 (gate passed, E44) |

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

### Step 2 checklist

- [x] Blocks: genre, director, cast, era, writer style, themes (code + tests)
- [x] LLM runner: queue on Ollama with 4 workers, `llm-job`, `benchmark`
- [x] Ollama check and themes benchmark for both candidates; pick a model (`config/models.yaml`)
- [x] Themes for all 10k films (user's terminal)
- [x] Variant A scored (`--variant hand_built`); writer-style coverage measured (69%)
- [x] Exit check: co-rating agreement > 2.58× (3.70×)
- [x] Spot-check of variant A reviewed by eye (user)

### Step 3 checklist

- [x] Code: `reception_summary` job (prompt v2), movie documents, `movie_doc` block, variants B, B-base and C in `weights.yaml` v4
- [x] `reception_summary` benchmark on both candidates
- [x] Pick `summary_model` (user: `llama3.1:latest`)
- [x] Reception summaries for the 8,546 films with a Reception section (user's terminal): 8,545 done, 1 failed
- [x] Variants B (`llm_embedding`), B-base (`llm_embedding_base`) and C (`hybrid`) scored
- [x] Co-rating uncertainty: `co-rating-ci` (seed spread, bootstrap, paired differences) (E6)
- [x] User's spot-check of C: about half the lists fail (director dominance, title words) (E7)
- [x] Fix variants: title, people, country, era, director cap (E8); spec decision and contracts for "More from this director"
- [x] User's spot-check of B without title, capped: about 28 of 47 right (E9)
- [x] Year pull measured; year-matched co-rating added; `year` and `cast` switches (B2–B4) (E9)
- [x] `premise` job built; v1 benchmarked (F12); v2 written
- [x] `premise` v2 benchmark (spot-check 50 + random 100) (F13)
- [x] Decide: drop `structure` from the joined premise line before the full run (user: yes; nationality words accepted, T11)
- [x] `premise` full run, 10k films (user's terminal): 10,000 done, 0 failed, 1.8 h
- [x] B5 (`llm_embedding_premise`) and B6 (`llm_embedding_premise_block`) scored, plain and year-matched (E10)
- [x] User's spot-check of B6: about 34 of 47 right (E11); director row built from the catalog
- [x] Premise v3 (style) benchmarked (F14), run in full (10,000, 0 failed); B7 and ablation B7a scored (E12)
- [x] User's spot-check of B7: about 36 of 47 right (E13); director row leaves out the main list; `director_ignore`
- [x] Must-include pairs: 58 pairs, `moviegraph pairs`, dev split scored for A, B3, B6, B7 (E14)
- [x] Premise v4 (comedy kind) benchmarked (F15)
- [x] Premise v5 (subject and comedy kind) benchmarked (F16)
- [x] Premise v5 full run (10,000, 0 failed); B8 scored against B7 on co-rating and dev pairs (E15)
- [x] User's spot-check of B8: about 37 of 47, flat against B7 (E16)
- [x] v3 + v5 blend (B9) scored: best co-rating, +0.091 over B7 (E17)
- [x] B9 the working base (user, E17); 151 blind pairs added, dev 110 (E18)
- [x] Genre-overlap re-rank (the user's fix 3) on B9: no gain, not adopted (E19)
- [ ] Decide: co-rating gate on the year-matched score? (spec change)
- [x] Winner picked: B9, cap 2 (`active_variant`, weights v15); test split scored once (E20); contracts on B9's blocks
- [x] Spec decision entry for the pick (spec.md, Decisions 2026-12-22)
- [x] Spot-check of the winner reviewed by eye: about 38 of 47 (user, E21)

## Log

### 2026-12-27 (README and link previews)

- README: the "scaffolding" status replaced with the v1 status, a link to the live site and its About page, the release's headline checks (E44), and how to run the web app. The feature list now says only the top 5 matches get a sentence.
- Link previews: generated Open Graph cards with `next/og` (`app/opengraph-image.tsx` for the site, `app/movie/[qid]/opengraph-image.tsx` per film with its top 4 similar films; shared look in `lib/og.tsx`), `metadataBase`, a `summary_large_image` Twitter card, and per-movie title and description. Checked live with a crawler user agent: tags present, images 200 `image/png` 1200×630; the longest title in the catalog fits.

### 2026-12-27 (About page, CI, analytics)

- About page: a Source code section linking https://github.com/jorgegfx/moviegraph (public, checked); check numbers updated to E44 (faithfulness 95.8%, judge agreement 97.5% with the labels named as an AI assistant's); a Privacy section.
- CI: web-ci confirmed passing (GitHub runs on "First release", and locally: typecheck, contracts, search parse 8/8 and 77/77). pipeline-ci removed at the user's request (pipeline checks run by hand); CLAUDE.md updated.
- Analytics: Cloudflare Web Analytics (free, no cookies), the beacon in `app/layout.tsx` with `next/script`, production deploy only (`VERCEL_ENV`). Checked in the browser: the beacon's post to `cloudflareinsights.com/cdn-cgi/rum` returns 204 (the first post, made minutes after the site was added, failed with a CORS error).

### 2026-12-27 (site live on Vercel)

- `NEXT_PUBLIC_CDN_BASE` set in Vercel production (public `r2.dev` base + run prefix `20261227-121021-llm_embedding_style_blend`); production deploy of `moviegraph-explorer` (user's approval): https://moviegraph-explorer.vercel.app
- Two fixes on the way: (1) the first deploy failed with "No Output Directory named public": the project had no framework preset (made without import); `web/vercel.json` now sets `"framework": "nextjs"`. (2) `/api/search` returned 500, "Cannot find module .../onnxruntime-common/dist/cjs/index.js": onnxruntime-node's dependency is loaded with createRequire too, so `next.config.ts` lists `onnxruntime-common` (package.json, dist/cjs) by hand.
- Smoke test: `/`, `/about`, `/graph`, `/cluster/0`, `/movie/Q132351` all 200; the movie page shows similar films with reasons from the CDN; the map renders (a few seconds to load `map.json`), no console errors; search "heist movies in the 90s" parses years 1990–1999 and returns heist/crime films; cold search 3–4 s, warm 0.2–0.3 s. The build log shows `fetch-model: Xenova/bge-small-en-v1.5@ea104dac ready`.
- Next: About page numbers; spec note on AI labels (user's approval); commit; Neon password reset.

### 2026-12-27 (published to R2 and Neon)

- `make publish` (user's approval): evals rerun, gate passes; R2 run prefix `20261227-121021-llm_embedding_style_blend`, 20,244 files sent; Neon loaded in one transaction: 10,000 movies, 500,000 similar rows, 198 MB. One file fetched back from the public `r2.dev` URL: 200, `application/json`.
- Next: `NEXT_PUBLIC_CDN_BASE` = public base + run prefix in Vercel production; `vercel deploy --prod` from `web/`; smoke test.

### 2026-12-27 (gate passes with judge v4 throughout)

- The user ran judge v4 on the production 1,000. `moviegraph evals` (E44): `reason_faithfulness` 0.958, `judge_human_agreement` 0.975; all 10 gate checks pass. v3 and v4 agree on 971 of the 1,000 verdicts.
- Next: `publish --dry-run`, `make publish`, `NEXT_PUBLIC_CDN_BASE` in Vercel, deploy, smoke test; spec note on AI labels (user's approval).

### 2026-12-27 (judge v4 passes the agreement check)

- Option 1 (user): judge_reason v4 written; a fresh label set of 200 production reason v7 sentences (outside the judge's 1,000) labelled blind by Claude (196 `y`, 4 `n`); the old set kept as `reason_labels_reason_v4.csv`. `moviegraph evals` (E43): `judge_human_agreement` **0.975, PASS**. On the old set v4 0.895 vs v3 0.870 (F51).
- Blocking publish: `reason_faithfulness` 0.954 is judge v3's. Next: the user runs `uv run moviegraph llm-job judge_reason --hours 2` (v4 on the production 1,000, about 40 min at 1,500 an hour), then `moviegraph evals`; if faithfulness is still ≥ 0.95, publish.

### 2026-12-27 (AI labels from Claude; agreement 0.870)

- **Decision (user):** the user cannot review the 200 reason sentences ("I'm not a movie expert") and asked for an AI review. Claude labelled the 200 from the evidence and sentence only (131 `y`, 69 `n`, notes "AI label (Claude): …") and merged them. `judge_human_agreement` now measures the judge against Claude, not a human, a departure from the spec's eval table not yet written into the spec.
- `moviegraph evals` (E42): agreement **0.870, FAIL** (5 false accepts, 18 false rejects, 3 no verdict); the other 9 pass. The judge mostly rejects near-synonym wording (F50). Labels not revised after seeing the disagreements.
- Next: the user's call. (a) judge_reason v4 (accept same-meaning wording; state the both-films rule), benchmark it, and score it on a fresh set of labels; (b) a spec decision on the check (threshold or what it measures; spec edit needs the user's approval).

### 2026-12-27 (labels merged; judge-human agreement fails)

- The user's 200 reason labels (v3 page) are all `y` with no notes. Claude flagged that this matches the unused v2 pass; the user chose to merge as is. `moviegraph evals` (E41): `judge_human_agreement` 0.585, FAIL (80 judge rejects the user accepts, 3 no verdict); the other 9 checks pass. Publish stays blocked.
- Claude read 5 random judge rejects against their evidence: all 5 claim for "both" a genre or tone given for one film, so the judge looks right there (F49). Next: the user's call between relabelling (both-films rule) or another route.
- The user chose to relabel. Label page v4 built (`data/labels/reason_labels.html`, storage key `reason-labels-v4`, export `reason_labels_v4_export.csv`; no judge verdicts on the page). The v3 labels (200 `y`) are kept in `data/labels/reason_labels_v3_merged.csv`, and `evals/datasets/reason_labels.csv` is blank again, so `judge_human_agreement` reads as unmeasured until the v4 merge.

### 2026-12-26 end of session 2 (labels pending): where to resume

Nothing of Claude's is running (the judge runs finished; no servers; no browser tabs). Last commit `ed7d5df setup vercel app`; uncommitted since: the label page v3 and `gate_agreement` (`pipeline/evals/metrics/label_page.py`, `reason_labels.py`, `evals/run.py`, `tests/test_evals.py`), the datasets README, and docs (journal, benchmarks, llm-findings). `.env` gained `R2_PUBLIC_BASE` (not in git).

**Services:**

| Service | State |
| --- | --- |
| Neon | Dev data (run id `dev-…`), 0.23 GB of 0.5 GB, pooled URL |
| R2 | Bucket `moviegraph` empty; `R2_PUBLIC_BASE` = the `r2.dev` URL; CORS allows `localhost:3000` and `moviegraph-explorer.vercel.app` (GET, HEAD), checked |
| Vercel | `moviegraph-explorer` (team `jworkdev`), `web/` linked, `NEON_DATABASE_URL` for Production; no deployment |
| Gate | E40: 9 of 10 pass; `judge_human_agreement` waits on labels (now computed; judge v3 verdicts in place, at most 0.985) |

**Resume:**
1. The user labels the 200 rows on `C:\Users\jorge\dev\moviegraph\data\labels\reason_labels.html` (progress is saved in the browser under `reason-labels-v3`; the page shows no judge verdict and no AI label; calls must be the user's own) and exports `reason_labels_v3_export.csv`.
2. Claude merges: `uv run moviegraph label-page --merge <export path>` (refuses unless every row is `y` or `n`). Sanity check before trusting it: time spent and the `y`/`n` split (the v2 pass was 200 `y` in 94 s and was not used).
3. `uv run moviegraph evals`: an eval-runs row (E41) with `judge_human_agreement`, false accepts and rejects, the human supported share; only then report the judge's accept share (withheld so far, benchmarks 2026-12-26). Also `uv run moviegraph reason-labels --judge …` for the full breakdown, and a finding in llm-findings.
4. If every check passes: `uv run moviegraph publish --dry-run`, then `make publish` (evals rerun, R2 upload of about 20,500 files under `<run_id>/`, Neon in one transaction; dev tables dropped first since nothing is published). It prints `NEXT_PUBLIC_CDN_BASE`.
5. `cd web; npx vercel@latest env add NEXT_PUBLIC_CDN_BASE production`, then `npx vercel@latest deploy --prod`; check the `fetch-model` line and the `/api/search` size (estimated 205–210 MB of 250).
6. Smoke test https://moviegraph-explorer.vercel.app (movie page and sliders, search "like Arrival", `/graph`, `/cluster/2`, `/about`, a missing film), update the About page numbers if the run changed them, record the release.

**If agreement fails (< 0.90):** report the disagreements by kind before any change; options then are the user's (judge prompt work, a spec decision). Do not tune the judge on these labels without saying so: they would stop being a held-out check.

**Open, not blocking:** weak search queries; evals in CI; map light-mode and phone checks; optional Neon trim to 20 similars; optional custom domain for R2 (`r2.dev` is rate-limited); the user may reset the Neon password.

### 2026-12-26 (judge v3 run on the 200 label sentences)

- With the user's approval, judge_reason v3 (the gated judge) ran on the 200 label sentences: two benchmark runs, 384 s and 367 s; 197 of 200 valid verdicts (3 hit the token limit and count as disagreements, so agreement is at most 0.985). `gate_agreement` picks both runs. The judge's accept share is withheld until the user's labels are merged (benchmarks 2026-12-26). Next: the user's labels, `--merge`, `moviegraph evals`.

### 2026-12-26 (label page v3; judge_human_agreement wired into evals)

- The user chose to label the 200 reasons themselves (instead of the spec change).
- **Found:** `moviegraph evals` never computed `judge_human_agreement`; only `evals/gate.py` named it, so it was always "missing". And the only judge verdicts on the 200 labelled sentences are judge_reason **v1** (reasoning on, F28: `judge_reason-qwen3_8b-think-20261224-123650/130343.jsonl`); the gated judge is **v3** (fingerprint `ed877fab034006da`, reasoning on through `prompt_options`), which has never been run on them. Scoring the labels against v1 would measure the wrong judge.
- **Built:**
  - `evals/metrics/reason_labels.py` `gate_agreement`: uses only judge benchmark runs whose fingerprint and `prompt_options` equal the gated judge's, over every labelled row; a row without a valid verdict counts as a disagreement. Reported only when all 200 rows are labelled and judged at least once, otherwise left missing (the gate fails). Wired into `moviegraph evals` beside `reason_faithfulness`. One new test; 129 tests and ruff pass.
  - The label page is v3: the same page (rule stated, per-film shading, no judge verdict, no AI label) with fresh saved progress (`reason-labels-v3`) and export (`reason_labels_v3_export.csv`), so neither earlier pass reloads from the browser. Generated: `data/labels/reason_labels.html`, 200 rows; checked that the rows hold only films, evidence and the shading.
- **Next:** the user labels (about an hour); `uv run moviegraph label-page --merge <path to reason_labels_v3_export.csv>`; judge v3 on the same 200 sentences (two benchmark runs, about 6 min each; needs the user's approval); then `moviegraph evals`.

### 2026-12-26 (R2 CORS in effect; R2 ready)

- The user saved the full CORS policy. Retested with a throwaway file (deleted; bucket empty): `http://localhost:3000` and `https://moviegraph-explorer.vercel.app` both get their origin back in `Access-Control-Allow-Origin`, and the preflight answers 204 with `GET, HEAD`; another origin (`https://example.com`) gets no header and a 403 preflight. R2 is ready for `make publish`; the gate is the only blocker left.

### 2026-12-26 (R2 CORS: not in effect yet)

- The user shared their CORS policy: `localhost:3000` only, GET only. Tested twice, 30 s apart, with throwaway files (deleted; bucket empty): no `Access-Control-Allow-Origin` on GET even for `http://localhost:3000`, and the preflight returns 403. So the policy is not active on the bucket's public URL (likely not saved, or not yet propagated). Needed: the Vercel origin added, GET and HEAD, then a retest.

### 2026-12-26 (R2 public URL set; CORS still missing)

- The user enabled the bucket's public development URL (`r2.dev`); Claude added it to `.env` as `R2_PUBLIC_BASE` (no other line read or printed).
- Checked with a test file (uploaded gzipped, fetched publicly, deleted; bucket empty again): HTTP 200, the body decoded, `Content-Encoding: gzip` and `Content-Type: application/json` kept. No `Access-Control-Allow-Origin` header for either `http://localhost:3000` or the Vercel origin, so the CORS rule is not set yet; without it the map page cannot load `map.json` or the neighbourhood files in the browser.
- Threat: `r2.dev` URLs are rate-limited by Cloudflare and meant for development; a custom domain is better for the live site, and switching later needs only `R2_PUBLIC_BASE` and `NEXT_PUBLIC_CDN_BASE` changed (the files stay).

### 2026-12-26 end of session (deploy prep): where to resume

Nothing is running; all servers Claude started are stopped and its browser tabs closed. The user committed everything through `ed7d5df` ("setup vercel app"); checked that no model files, `.vercel`, `.env` or `data/` were committed. Only this journal entry and the Vercel entry below are uncommitted.

**Done today (web and deploy, newest last in the log below):** site JSON and a local CDN; movie page; search route (parity 77/77); graph page; images measured and dropped (user: no images, ADR 0001 unchanged); cluster and about pages; `moviegraph publish` (R2 + Neon, gated, drops unpublished dev tables first to save Neon space); R2 credentials verified (write, read, delete); Vercel name chosen and project created; search route bundled for Vercel.

**State of each service:**

| Service | State | Missing |
| --- | --- | --- |
| Neon | Dev data loaded (`dev-…` run id), 198 MB, Neon shows 0.23 GB of 0.5 GB; URL is the pooled one | Nothing until `make publish` |
| Cloudflare R2 | Bucket `moviegraph`, empty; token can write objects (cannot read bucket settings) | Public access, `R2_PUBLIC_BASE` in `.env`, CORS rule (Cloudflare was down) |
| Vercel | Project `moviegraph-explorer` (team `jworkdev`), `web/` linked, `NEON_DATABASE_URL` for Production; no deployment | `NEXT_PUBLIC_CDN_BASE` after publish; first deploy |
| Gate | E40: 9 of 10 checks pass | `judge_human_agreement` (user's decision pending) |

**Resume in this order:**
1. Cloudflare → R2 → `moviegraph` → Settings: enable public access (custom domain preferred, `r2.dev` is rate-limited); copy the URL, no trailing slash, into `R2_PUBLIC_BASE` in the repo-root `.env`. CORS policy:
   `[{"AllowedOrigins": ["http://localhost:3000", "https://moviegraph-explorer.vercel.app"], "AllowedMethods": ["GET", "HEAD"], "AllowedHeaders": ["*"], "MaxAgeSeconds": 86400}]`
2. Gate decision (the user's): (a) label about 200 reasons with their own calls (Claude builds a fresh label page; AI-copied labels do not count), or (b) a spec edit that reports `judge_human_agreement` without gating it (ask first; `attrib -R`, edit, `attrib +R`; `evals/gate.py` in step), or (c) stay blocked.
3. `make publish` from `pipeline/` (runs evals, then `moviegraph publish`; `uv run moviegraph publish --dry-run` checks first). Expect about 20,500 files to R2 under `<run_id>/`, then Neon in one transaction. It prints `NEXT_PUBLIC_CDN_BASE=<R2_PUBLIC_BASE>/<run_id>`.
4. `cd web; npx vercel@latest env add NEXT_PUBLIC_CDN_BASE production` (that value), then `npx vercel@latest deploy --prod`. In the build log, check the `fetch-model` line and that `/api/search` stays under 250 MB (estimated 205–210 MB on Linux; not yet confirmed).
5. Smoke test on https://moviegraph-explorer.vercel.app: a movie page and its sliders, a search ("like Arrival"; the first is slow while the model loads), `/graph` (map, click, hover), `/cluster/2`, `/about`, a missing film. Then record the release (eval-runs, journal) and update the About page's numbers if the run changed them.

**Open items (not blocking):** weak search queries (black and white, time loop, some "like" queries) need parser rules and a re-pool; evals in CI; light-mode and phone-width checks of the map; optional Neon trim to 20 similars per film (contract and spec change); the user may reset the Neon password, since it was shared in this conversation through an editor selection.

**Standing rules** (unchanged): ask before any LLM command and run long ones in the user's terminal; document every finding with evidence; `docs/spec.md` read-only unless approved; commit only when asked (leave `web/tsconfig.tsbuildinfo` out); never print `.env` values.

### 2026-12-26 (Vercel project created, not deployed)

- The user created `moviegraph-explorer` with the Vercel CLI (no Git import, no deploy), linked `web/` to it and added `NEON_DATABASE_URL` (the pooled dev-database URL) for Production. Checked: `web/.vercel/project.json` names the project; `vercel env ls` lists the one variable, value hidden. The CLI wrote `web/.gitignore` (`.vercel`, `.env*`) and staged it.
- Still to do before the first deploy: R2 public access and CORS, the gate, `make publish`, then `NEXT_PUBLIC_CDN_BASE` and `vercel deploy --prod` from `web/`.

### 2026-12-26 (search route prepared for Vercel)

- **Found:** transformers.js loads `onnxruntime-node` with `createRequire`, so Next's file tracer left the runtime out of the search route: on Vercel, search would have failed with a missing module. The model came along only by accident, from transformers.js's download cache in `node_modules`, and at request time Vercel's read-only file system would have stopped a download.
- **Fix:**
  - `web/scripts/fetch-model.mjs` (run by `predev` and `prebuild`) fetches the four model files into the git-ignored `web/models/` at revision `ea104dac`, checking pinned SHA-256s. The model is the same file the parity check used: its hash equals the Hub's LFS oid and the cached copy's.
  - `lib/embed.ts` reads only from there (`allowRemoteModels: false`, `dtype: fp32`).
  - `next.config.ts` lists the model and onnxruntime-node's Linux x64 files for `/api/search`, and excludes the other platforms' binaries, onnxruntime-web, the old cache and sharp's wasm build.
- **Measured:** the route's traced files total 191 MB on a Windows build (model 133.8, onnxruntime-node 46.2, transformers.js 7.5, Next 1.6). On Vercel's Linux build sharp's libvips replaces the Windows binary; estimated 205–210 MB against the 250 MB limit. Not yet confirmed on Vercel itself.
- **Checked:** with the old download cache moved away, `check:search-results` gives 77 of 77 identical top 10 (median 78 ms, p95 115 ms); the first query, which loads the model, took 2.2 s. typecheck and `next build` pass.

### 2026-12-26 (Vercel project name: moviegraph-explorer)

- The user is choosing the Vercel name before setting up R2's public access and CORS. Checked by plain requests to `<name>.vercel.app`: `moviegraph`, `movie-graph` (someone else's Next.js app) and `filmgraph` are taken; `moviegraph-app`, `moviegraph-explorer`, `moviegraph-demo`, `moviegraph-web` and others answer `DEPLOYMENT_NOT_FOUND`. That shows no live deployment, not that the name is free; Vercel's import screen is the final check.
- **Decision (user): `moviegraph-explorer`** (site address `https://moviegraph-explorer.vercel.app`). The R2 CORS rule allows GET and HEAD from it and from `http://localhost:3000`. Not yet created on Vercel; Cloudflare was down, so R2's public access and CORS are still to do.

### 2026-12-26 (R2 credentials checked)

- The user filled the R2 settings in the repo-root `.env`. Checked without printing values: account id, key id, secret and bucket (`moviegraph`) set; `R2_PUBLIC_BASE` empty.
- With the publish client (`publish/to_r2.py`): the bucket is reachable and empty; a test object was written gzipped with its headers kept, read back and deleted (bucket empty again). Reading the bucket's CORS settings is denied, as expected for an object-only token, so CORS has to be set in the Cloudflare dashboard.
- Still needed before a publish: the bucket's public URL in `R2_PUBLIC_BASE`, a CORS rule for GET (the map page fetches `map.json` and the graph files from the browser), and the gate decision.

### 2026-12-26 (publish code: R2 and Neon, gated)

- The user asked for the deploy steps, then for the R2 and Neon publish code to be written while they set up the accounts and decide on the gate (label reasons, change the spec, or stay blocked).
- **`moviegraph publish`** (`publish/release.py`, `to_r2.py`, `to_postgres.py`; `make publish` runs evals first). It refuses unless every gate check passes on the run, the run's inputs are unchanged since it started, and the site JSON is complete and newer than those inputs. Then R2 (gzipped JSON under `<run_id>/`, resumable by ETag, manifest last), then Neon (one transaction; `pipeline_runs` keeps its history), then the local run record. There is no flag to skip the gate.
- **Switching:** Neon at the commit; the pages when Vercel's `NEXT_PUBLIC_CDN_BASE` points at `<R2_PUBLIC_BASE>/<run_id>` and the site redeploys (new `.env` key `R2_PUBLIC_BASE`). Old prefixes are the rollback. Threat: for the minutes between the commit and the redeploy, search reads the new tables while pages read the old JSON.
- **Storage:** the user reports 0.23 GB used in Neon for the dev load. Measured: the database is 198 MB: `similar_movies` 115 MB (96 heap, 19 index; 500,000 rows), `movie_docs` 65 MB (doc text 24 MB, embeddings 13 MB, HNSW index 17 MB), `movies` 9 MB. A publish over a live run would hold two copies until the commit, about 0.43 GB of the 0.5 GB. So when no run is published yet (the first publish, over the dev tables), the loader now drops and commits the old tables first, and the peak stays at one copy. Later publishes still peak at two copies. Option, not taken: Neon only needs the first 20 similars per film (the search route's limit; the pages read all 50 from R2), which would cut 300,000 rows; that is a contract and spec change.
- **Checks:** 6 new tests (fake R2 client: gzip, headers, resume, manifest last; gate missing or failing; stale inputs, changed config, incomplete site; the schema keeps `pipeline_runs`); 128 tests and ruff pass. The dry run on the real data (E40) refuses with one problem only, `judge_human_agreement: missing`, so the freshness and completeness checks pass on the real files. Not yet run against R2 or a production database. boto3 added to the pipeline dependencies (already in the environment, 1.45.5).

### 2026-12-26 (web step 5: the cluster and about pages)

- **`/cluster/[id]`:** name, size and level, the LLM-written description, the shared themes (`top_keywords`), a "Part of" link for a sub-cluster or the list of sub-clusters for a broad one, the typical films, then every member most viewed first (60, then "Show all"). A credit line says the name and description were written by a local model. Non-numeric or unknown ids give a not-found page.
- **`/graph?cluster=<id>`** (the cluster page's "Show on the map"; a sub-cluster links to its broad parent, since the map colours broad clusters): lights that cluster, opens the legend and moves the camera to it. Choosing a cluster in the legend does the same; clearing it zooms back out.
  - Found in Chrome: with every title of a lit cluster forced on, the cluster was an unreadable blob. Titles are now forced only for a hover and for bridges; a lit cluster keeps Sigma's label density.
- **`/about`:** how the similar films (the four default slider groups), reasons (Llama 3.1 8B writes, Qwen3 8B checks a 1,000 sample), clusters, the map and search are made; the gate table from E40 with `judge_human_agreement` shown as not measured; the threats (AI-drafted search queries and pooled grades, listed-only nDCG 0.24; an LLM judge without measured human agreement; co-rating is not similarity); credits (Wikidata CC0, Wikipedia CC BY-SA 4.0, MovieLens offline only, no TMDB or IMDb data, no posters and why).
  - The numbers are copied by hand from eval-runs E40 and have to be updated with each published run. Claims checked against the records before writing: test recall@20 0.554 against 0.330 on 112 held-out pairs (E20, not 110 as first drafted); style is the film movement or tradition from the premise prompt, not tone words (first draft was wrong).
- Checked in Chrome: cluster 2 (broad, 504 films, 9 sub-clusters), cluster 100 (sub, "Part of Modern Horror Anthologies"), `/graph?cluster=2`, `/cluster/9999` and `/cluster/abc`, `/about`; no console errors. typecheck and `next build` pass. Next: step 6, deploy, blocked by the gate.

### 2026-12-26 (film images measured; the user keeps the site without them)

- The user asked whether the site can show each film's image, if that is legal. ADR 0001 says "No posters"; any images need a decision recorded there first.
- **Measured on Wikidata** (one-off script, not in the repo; Commons files only, which are freely licensed by Commons policy):
  - Film poster (P3383): 44 of the top 2,000 films (2.2%), 260 of 10,000 (2.6%), almost all from before 1970, when US posters often entered the public domain.
  - Poster or any image (P18): 424 of 2,000 (21.2%), 1,516 of 10,000 (15.2%). By eye these are often not posters: trailer frames, cast photos at premieres, title logos (e.g. "Men in black 3.svg", "Time Travel Method-2.svg").
  - Licences, random 50 of those files: public domain 23, CC BY-SA (1.0–4.0) 20, CC BY (2.0–4.0) 6, CC0 1. CC BY and BY-SA need per-image credit (author, licence, link).
- **Not usable:** the posters on English Wikipedia are non-free files used under Wikipedia's own fair-use policy; that claim does not pass to reusers, and the CC BY-SA licence of the text does not cover them. TMDB images are excluded by ADR 0001 (AI clause) and are studio-copyrighted. Not legal advice.
- **Decision (user, same day): keep the site without images.** ADR 0001 stands unchanged.

### 2026-12-26 (web step 4: the graph page)

- **`/graph`** (`components/MovieMap.tsx`, `lib/graph.ts`, `app/graph/page.tsx`), Sigma.js 4.1.2 with graphology, loaded in the browser only.
  - **Full map:** the 2,000 films of `map.json` at their UMAP positions, coloured by broad cluster (hues a golden angle apart) and sized by log pageviews; 2,159 edges, cross-cluster ones a shade darker.
  - **Interactions:** hovering a film lights it and its links and dims the rest; hovering a line shows the pair's reason and score in the side panel; "Show bridge films" leaves only the 68 bridges lit, with labels; the cluster legend (66, by size) lights one cluster.
  - **Neighbourhood:** `?focus=<qid>` (from a click, the panel's search or the movie page's "Show on the map") loads `graph/<qid>.json` and draws it radially: the film at the centre, its top 5 on a ring, each second-hop film beside the first-hop film it is most similar to. UMAP positions are not used here, because neighbours can sit far apart on the full map. The panel lists the top 5 with their reasons as text, so the view does not depend on the canvas.
  - **Search on the map:** the panel calls `/api/search`; a result opens that film's neighbourhood.
- **Sigma 4 differences found while building:** node sizes are in graph units by default (`itemSizesReference: "positions"`), which drew 2,000 overlapping discs; set to `"screen"`. Sigma clears its container on teardown, so a React child inside it crashed the page on the first click ("removeChild"); Sigma now gets an empty div of its own.
- **Fixed during the Chrome check:** the hover state of the clicked film carried into the new graph and dimmed the outer ring; it is now reset on every rebuild. A qid with no graph file (e.g. Q1) now shows a note and the full map instead of an empty canvas.
- **Checked in Chrome** (dark mode): full map, hover, bridges toggle, click to The Odyssey (2026) with its top 5 (Ulysses, The Return, both Clash of the Titans, Hercules) and their reasons, edge hover ("The Odyssey and Ulysses · 0.87"), map search "like Arrival" to Sphere's neighbourhood, Sphere's movie page link, and Q1. Not checked: light mode and a phone-width layout (CSS has a one-column rule under 760 px). The first map search after a server start is slow (the embedder loads); later ones are fast.
- typecheck and `next build` pass. Next: step 5, the cluster and about pages.

### 2026-12-26 (web step 3: search in the web route, matching the evaluated search)

- **Dev database.**
  - The user pointed to the Neon database in the repo-root `.env`. Checked first: it was empty, with pgvector available.
  - With the user's approval, `moviegraph dev-db` (new, `publish/dev_db.py`) created `contracts/schema.sql` and loaded 10,000 movies, 243 clusters, 8,546 movie documents and 500,000 similar-movie rows (no evidence JSON) in 27 s; 197 MB.
  - It is not the gated publish: rows are tagged `dev-<time>`, nothing is marked published, and it refuses existing tables without `--replace`.
- **Retrieval measurements.**
  - pgvector HNSW at its default `ef_search` (40) returned only 80% of the exact top 50 (min 76%). With `ef_search` 200 it returned 99.2%.
  - A forced exact scan returns 100% in about 54 ms, so the route uses the exact scan. A first "exact" try with `enable_indexscan = off` still used the index; that result was discarded.
  - The transformers.js query embedding equals the pipeline's `bge_small` (cosine 1.000000, same top 50, on three queries).
- **Web search** (`lib/search/parse.ts`, `lib/search/run.ts`, `app/api/search/route.ts`): a TypeScript port of the Python parser, including `difflib` close matching for "like <title>", and the Python retrieval in one SQL query.
  - Rules in `lib/search-rules.json`, generated by the new `moviegraph search-parity`; a pipeline test fails on drift.
  - Parity: shared cases 8/8; Python's parses 77/77; route top 10 equal to Python's on 77 of 77 queries; median 78 ms, p95 101 ms.
  - Per-IP limit (30 a minute, production only, in memory) and a 24-hour CDN cache header.
- **Home page:** a search box (`components/Search.tsx`), the query in the URL, the understood filters shown as chips, and example queries. Checked in Chrome: "romantic comedies from the 1980s" reads as comedy, romance, 1980–1989 and lists Heartburn, Say Anything..., Tootsie and Pretty in Pink.
- **Config and CI.**
  - `web/next.config.ts` reads the repo-root `.env`, with the same rules as `settings.load_env`, so the database URL stays in one file. Next's `loadEnvConfig` did not work there, because Next had already loaded its env.
  - `lib/db.ts` is lazy, so a build without the URL does not fail.
  - web CI: Node 24 (built-in type stripping for the `.ts` check scripts) and `check:search-parse`; it now also runs on `pipeline/config/search.yaml` changes.
- 122 tests, ruff, typecheck, contracts and the parse checks pass. Next: step 4, the graph page.

### 2026-12-26 (web step 2: the movie page)

- Built the movie page (`web/app/movie/[qid]/page.tsx`).
  - **Content:** title, genres, broad cluster (linked), Wikipedia overview, outbound Wikipedia / TMDB / IMDb links and a "Show on the map" link (the graph page reads `?focus=`, step 4). Then the top 20 similar films with reason sentences and labels, the "Same series" and "More from this director" rows, and a CC BY-SA / CC0 credit. A not-found page for qids outside the catalog.
  - **Sliders** (`components/Similars.tsx`, `lib/blocks.ts`): four sliders (Overall description 60, Premise 25, Style 10, Era 5). Each splits evenly over its blocks, so the defaults equal B9's six weights. Untouched sliders show the pipeline's stored top 20, the order the evals measured, and checked to keep the director cap (no film has more than 2 same-director entries). A moved slider re-ranks the 50 in the browser (`reweight`), and Reset restores the defaults.
  - **Data and styles:** `lib/cdn.ts` returns null on 404. Plain CSS (`app/globals.css`), light and dark, a narrow column; a top nav (MovieGraph, Map, About).
- **Checked in Chrome (dev, local CDN).**
  - Arrival renders; the page responds in about 85 ms locally.
  - Era to 100 drops 2001: A Space Odyssey (1968) and lifts 2011–2023 films.
  - The Godfather shows Part II and III under Same series.
- **Fixes found in testing:**
  - The director row repeated the series films; the exporter now leaves them out (test updated).
  - `serve-data.mjs` sent its 200 header before reading the file, so a missing file reset the connection instead of returning 404; it now reads first.
- 121 tests, ruff and typecheck pass. Next: step 3, search in the web route.

### 2026-12-26 (web step 1: site JSON and a local CDN)

- Web plan agreed with the user: (1) local data first, (2) the movie page, (3) search in the route, (4) the graph page, (5) the cluster and about pages, (6) deploy, which is blocked by the gate while `judge_human_agreement` is unmeasured.
- **Step 1 done.**
  - `moviegraph site-json` (`pipeline/src/moviegraph/site`) writes `data/site/<variant>/movie/<qid>.json` (10,000) and `cluster/<id>.json` (243), with a new contract `contracts/json/cluster.schema.json`, its sample and `ClusterFile` in `web/lib/types.ts`.
  - `graph` now writes map.json and graph/ into the same folder, so it is what R2 will serve as is.
  - The reason sentences are joined into the graph edges and the movie candidates: one per undirected pair, so either direction counts. Before, the edges matched on direction and had none; now 49,021 of the 50,000 top-5 candidates have a reason.
  - `make site`.
- **Local CDN.** `npm run data` serves the folder on :3001 (it refuses non-JSON and paths outside the folder); `web/.env.local` sets `NEXT_PUBLIC_CDN_BASE`. `npm run dev` rendered the Arrival page from it.
- **Pre-existing faults fixed.**
  - `check:contracts` failed on every schema: the default Ajv build lacks the draft 2020-12 meta-schema the schemas declare. It now uses `ajv/dist/2020`.
  - `typecheck` failed, since `next-env.d.ts` had never been generated. It now runs `next typegen && tsc --noEmit`, and `next-env.d.ts` is git-ignored as Next.js recommends.
  - `.env*.local` is git-ignored.
- `npm run check:site` validated map.json, all 243 cluster files and 200 each of the movie and 2-hop files: all valid. 121 tests and ruff pass.
- Next.js 16's first `next dev` reformatted `tsconfig.json` (jsx `react-jsx`, `allowJs`, `.next` type paths) and wrote `web/AGENTS.md`, its agent notes: read the version's docs in `node_modules/next/dist/docs/` before writing Next code. Left for the user to keep or drop.

### 2026-12-26 (decision: AI-drafted search set counts; evals E40, search PASS)

- **Decision (user):** the search checks count toward the gate with the AI-drafted queries and the listed and pooled AI grades. The spec records it (user-approved edit, 2026-12-26): the search row now reads "60 queries with graded relevant movies (AI-drafted, with pooled AI grades; Decisions 2026-12-26)", with a decision bullet under Decisions (2026-12-26).
- Ran `moviegraph evals`: run `20261226-123928` (eval-runs E40). `search_ndcg10` 0.632 PASS, `search_grounding` 1.000 PASS, every earlier check unchanged and PASS. 9 of 10 gate checks pass; `judge_human_agreement` is unmeasured, so the full gate cannot pass and publishing stays blocked.
- Next for search: parser rules and a re-pool for the weak queries (black and white, time loop, "like <title>"), so the bar is not held by a narrow margin alone; the web route still has to apply the parse rules (`contracts/search_parse_cases.json`).

### 2026-12-26 (pooled grades: search nDCG@10 0.632, listed-only 0.237)

- **Decision (user):** pool the grades. Claude graded all 483 films that the 60 queries return in their top 10 but whose lists did not grade them (`evals/datasets/search_pool_grades.csv`). These are AI grades, with each query's films sorted by title and no rank shown. Grades: 166 at 3, 128 at 2, 86 at 1, 93 at 0, 10 blank (unknown films, count 0).
- `evals/metrics/search.py`: `search_ndcg10` uses the listed and pooled grades together; `search_ndcg10_listed` (the lists only, a lower bound) is kept beside it; `search_ndcg10_source` says which. A test was added; 119 pass, ruff passes.
- **Result:** nDCG@10 **0.632** (bootstrap 95% 0.572–0.689), listed-only 0.237, grounding 1.0. The mean clears 0.6 but the interval does not; 24 of 60 queries are below 0.6.
- **Weakest queries:** black and white classics about love 0.00 (no black-and-white signal anywhere); time loop movies 0.07 (time travel returned instead); old friends reunite after a funeral 0.21; a hitman who wants to quit 0.21; a murder mystery like Knives Out 0.22; social horror like Get Out 0.22; creature features with giant monsters 0.26; films like Mad Max: Fury Road 0.26. The "like <title>" queries are weak as a group.
- **Threats to validity:**
  - (1) The queries, the lists and the pooled grades are all one AI's, not hand-written (spec). Grading a system's own results tends to be lenient: the pooled score is likely an upper estimate, and the listed-only score a lower one.
  - (2) Claude had seen the ranked results of six queries before grading (four in the diagnosis, and "animated films for kids" and "musicals").
  - (3) The pool is from one system, so later changes need re-pooling.
- Not yet an `evals` run. Whether this counts toward the gate's "60 hand-written queries" is the user's call (a spec question).

### 2026-12-26 (search queries AI-drafted; first score nDCG@10 0.237, grounding 1.0)

- **Decision (user):** Claude drafts both the 60 search queries and their grades (spec: hand-written). They are recorded as AI-drafted in `evals/datasets/search_queries.csv` and its README. They were written before any search was run on them, and the six queries already tried were left out. 569 graded films (36 of 605 dropped: not in the catalog or not searchable).
- **First score** (offline v1 search, active variant): grounding 1.0 (by construction); **nDCG@10 0.237** (median 0.191, bootstrap 95% 0.185–0.288). Below the 0.6 bar. 10 queries score 0. Highest: con artist movies 0.76, family dramas about addiction 0.74, 70s paranoid thrillers 0.73.
- **Why, from reading six zero-score queries** (this was a diagnosis only; no grade was changed after seeing results):
  - (1) **Short grade lists.** "animated films for kids" returned Robots, Peter Pan, Monsters University, Ponyo, Bolt; "musicals" returned An American in Paris, Funny Girl, White Christmas, Hamilton. These are relevant but unlisted, so they count 0. nDCG with about 10 listed films per query is a lower bound.
  - (2) **Real retrieval misses.** "time loop movies" returned time-travel films (Looper, Back to the Future, Timecop) and not Groundhog Day, Edge of Tomorrow or Palm Springs. "black and white classics about love" returned colour films: the document has no black-and-white signal and the parser no rule for it. "superhero movies with a dark tone" got superhero films but not The Dark Knight or Logan.
- Not an `evals` run (no registry entry). Open: how to make the grades fair to unlisted relevant films (pooled grading of the returned top 10, the standard method, but it means grading after seeing results), and whether to improve retrieval.

### 2026-12-26 (step 6: search v1 in Python, grounding, nDCG scorer)

- Built `pipeline/src/moviegraph/search` (spec "Natural-language search", steps 1-2, v1):
  - **Parser.** Rules for "like <title>" (exact title, else a difflib match ≥ 0.85, the most popular film winning ties), genre words (`config/search.yaml`) and year patterns.
  - **Retrieval.** bge_small query embedding, cosine over the active variant's movie documents for the 8,546 films with a Reception section, filters, the top 50 candidates. A reference adds its 20 precomputed similars; the score is then 0.5 query + 0.5 reference.
  - **Results.** The top 10 are returned.
  - **Grounding.** `search.grounding` gives the share of returned titles among the candidates: 1.0 in v1 by construction, kept so a later rerank cannot add films.
  - **Queries.** The query model loads once and stays out of the movie-document embedding cache; 0.01 s per query after loading.
- Six sample queries gave plausible results ("90s crime thrillers": A Perfect Murder, Cape Fear, Heat, Carlito's Way, Seven, Fargo, L.A. Confidential; "heist movies": The Italian Job, Heist, The Asphalt Jungle, Ocean's films). Weak: "movies similar to The Godfather, but funnier" (Parenthood, The Royal Tenenbaums, Delivery Man), because "funnier" carries no genre rule.
- `evals/metrics/search.py`: nDCG@10 (gain 2^grade − 1, grades 1–3) and mean grounding over `evals/datasets/search_queries.csv`. Wired into `evals/run.py`, which runs only when the file exists. Shared parse cases in `contracts/search_parse_cases.json`, which the web route must also pass; it does not apply the rules yet. Tests added; 118 pass, ruff passes.
- Open: the 60 queries with graded relevant films. The spec says hand-written; who writes them is the user's decision.

### 2026-12-26 (decision: judge-human agreement left unmeasured)

- **Decision (user):** the `judge_human_agreement` check stays unmeasured. No spec change: the threshold (≥ 0.90 on 200 human labels) stays, and the gate reports it as "not measured yet". The full gate therefore cannot pass, and publishing is blocked, until this is revisited. `reason_labels.csv` stays blank; the four page exports in the user's Downloads are not merged and not recorded as labels. The labelling page and its modes stay in the repo for a later attempt.
- The only evidence on the judge's agreement remains the AI-assisted labels: the reasoning judge agrees 0.906 with them (llm-findings F28), and they are not human labels.

### 2026-12-26 (page v2 export: 200 `y` in 94 s; not merged)

- `reason_labels_v2_export.csv`: 200 of 200 `y`, no notes; page rebuilt 12:16:03, export 12:17:37, under half a second a row. It includes the Pink Panther 2 / Diabolik sentence, an `N` under the rule the user approved, and all 15 judge rejections as `y`. Not merged: at that pace the export records the key, not a judgement. `reason_labels.csv` stays blank; none of the four exports (first pass, recheck, judged 15, v2) is merged.
- Across three passes the labels come out almost all `y`, fast. Claude raised with the user whether 200 careful human labels are realistic. A decision is pending: make judge agreement a reported measure against the AI-labelled copy (spec edit), keep a smaller human check (about 30 rows, with a note on every row), or leave it unmeasured.

### 2026-12-26 (the judge's 15 rejections: a rule mismatch; page v2 with the "both films" rule)

- The user marked all 15 judge rejections `y` (about 8 s a row, no notes). Claude read them against the evidence: in about 12, the sentence says of both films what the evidence gives for one ("Both films are international crime comedies with lighthearted and absurd tones", all from A's line). The judge looks wrong on 3: The Fog / The Ward, Daddy Day Care / Are We Done Yet?, Humint / Project Y. That is Claude's reading, not a label. Conclusion: the first pass applied "the words are in the evidence", not the rule (the evidence states each claim for the films it is said of). The page's word-matching shading likely encouraged that reading; Claude's mistake for not making the rule explicit.
- **Decision (user):** "Both films are X" needs evidence of X for both films. Page v2 (`moviegraph label-page`, same file `data/labels/reason_labels.html`) states the rule at the top and shades each word by whose line holds it: both or shared (green), A only (blue), B only (purple), none (amber). It has its own saved progress and export (`reason_labels_v2_export.csv`), so no earlier answer is loaded. The datasets README records the clarified rule. 113 tests and ruff pass.
- None of the three earlier exports is merged. Next: the user relabels the 200 on page v2.

### 2026-12-26 (recheck: same pace, all `y`; a page of the judge's 15 rejections)

- Recheck (`reason_labels_recheck_export.csv`): 40 of 40 `y`, no notes, about 1 min 50 s (page 12:09:10, export 12:10:58), the same pace as the first pass. It matches the first pass on 39; the one change is Dark Skies / Poltergeist, `n` → `y`. The judge rejected 3 of the 40. At the same pace the recheck cannot show whether a slower pass gives the same answers. Not merged.
- At the user's choice: `moviegraph label-page --judged` writes `data/labels/reason_labels_judged.html` with the 15 sentences the judge rejected (judge runs `…115627`, `…115912`), each with the judge's unsupported claims shown, and its own export (`reason_labels_judged_export.csv`). These rows will be recorded as decided with the judge's verdict in view. Test added; 113 tests and ruff pass.

### 2026-12-26 (blind 40-row recheck page for the reason labels)

- At the user's choice: `moviegraph label-page --recheck 40` writes `data/labels/reason_labels_recheck.html`: 40 random rows of the 200 (seed 20261226) in their own order, with their own saved progress and export (`reason_labels_recheck_export.csv`), so neither the first pass nor any judge verdict is shown. It adds one instruction: find the evidence line for each claim, said of the right film. `label_page.compare` scores the recheck against the first pass. Test added; 112 tests and ruff pass.
- Next: the user rechecks the 40; Claude compares the two passes, then either merges the first pass with that evidence or proposes relabelling.

### 2026-12-26 (reason labels from the page: not merged yet)

- The user labelled the 200 reasons on the page. Export `reason_labels_export.csv`: 198 `y`, 2 `n` (rows 1 and 20 of the page), no notes; the page was built at 11:55 and the export saved at 12:04, about 3 s a row.
- Scored on a scratch copy, not merged: judge agreement 0.915 (over the 0.90 bar), but the judge and the labels agree on no unsupported reason. The judge's 15 rejections are all labelled `y`, and the 2 `n` labels are judged supported (unsupported precision and recall 0). At 99% `y`, labelling every row `y` would score the same agreement, so this value does not show that the judge agrees with a person on the cases that matter. For comparison: the AI-labelled copy has 69 `n` (F25), and the judge rejects 15.
- `reason_labels.csv` is unchanged; the user decides how to proceed.

### 2026-12-26 (a local page for the 200 reason labels)

- At the user's request, to make the manual task faster without AI labels: `moviegraph label-page` (`evals/metrics/label_page.py`) writes `data/labels/reason_labels.html`. It shows one row at a time (films, evidence, sentence), with keys Y/N, a note field and arrows, and saves to the browser's localStorage. "Export CSV" downloads the labels, and `--merge` writes them into `reason_labels.csv`. It shows no judge verdicts and does not read the AI-labelled copy. The only aid is word matching (sentence words shaded by whether their stem is in the evidence), described in the datasets README. Test added; 111 tests and ruff pass.
- Next: the user labels the 200; then `--merge`, `moviegraph reason-labels` (judge agreement) and wiring `judge_human_agreement` into the gate.

### 2026-12-26 (every measured gate check passes; step 4's name check closed)

- The user ran `make names` (cluster_name v9 in full) and the judge: 2 false claims left (eval-runs E38). Claude made the retry check run the full claim check and added a code repair for a rename that fails twice (llm-findings F48; tests added, 110 pass, ruff passes). The user ran `--recheck`, `cluster-table` and the judge again.
- **E39: every measured gate check passes**: co-rating 3.973, genre 0.947, coverage 1.000, DBCV 0.444, largest cluster 0.074, false name claims 0, reason faithfulness 0.954. Name fit is reported, raw judge 0.912, uncalibrated: the 53 labels belong to v6's names.
- Still not measured: `judge_human_agreement` (the 200 reason labels), `search_ndcg10`, `search_grounding`. Known weak spots: two bland repaired names ("Drama Films", "Romance Comedies"); 4 repeated names; descriptions are not claim-checked.

### 2026-12-26 (cluster_name v9: false claims fed back; 12 of 14 fixed)

- cluster_name v9 (`181b027a5cbfa466`) = v6 + the `rejected` line, set in the duplicate round for each cluster whose first name has a false claim (`cluster_names.false_claims`, using the gate's check). The benchmark on the 14 such clusters fixes 12 (llm-findings F47). `cluster_names.check` now retries a rename that keeps a rejected word. Tests added; 109 pass, ruff passes.
- The prompt file is v9, so the next `llm-job cluster_name` renames every cluster (225+ items, a few minutes with llama3.1). Production names are still v6.
- Next, in the user's terminal: `uv run moviegraph llm-job cluster_name --hours 0.5`, then the judge on the new names, `moviegraph cluster-table`, and `moviegraph evals`.

### 2026-12-26 (name gate: membership claims checked by code; E37: 12 false claims, FAIL)

- User approved Claude's recommendations. In the spec: the sentence about the new labels corrected (they are the earlier AI drafts the user accepts), and a second decision. The name check gates on membership claims checked by code (`cluster_name_false_claims_max` = 0); the calibrated fit is reported without a threshold, because at 53 labels it passes 0.90 only if every labelled name fits. The gate table has the new row "Cluster name claims", and the old row is marked reported. Spec back to read-only.
- `evals/metrics/name_claims.py` (llm-findings F46): on the 53 labels it flags 0 of 23 `y` and 6 of 30 `n`, each for the fault in the label note. It is wired into `evals/run.py` and `gate.py`, with tests updated and one added; 107 tests and ruff pass.
- E37: 12 of 217 names have a false claim, FAIL. Every other measured check passes.
- **Next (approval):** rename the 12, feeding each false claim back to the namer, as the duplicate-name round does. This needs a prompt version with a line for rejected claims and a short llama3.1 run of 12 items.

### 2026-12-26 (labels under the new rule: AI drafts accepted again; evals E36: name fit 0.423, FAIL)

- The user filled `cluster_name_labels.csv`. Claude found every label and note identical to the AI drafts in `cluster_name_labels_8of10.csv`, minus the "AI draft:" prefix, and flagged it. The user said they agree with the file as is. Recorded as AI drafts the user accepts under the new rule (datasets README, eval-runs E36). The file is left as the user saved it.
- **Correction:** the spec decision of 2026-12-26 says the labels under the new rule are "the user's own, written blind". That does not hold for this sheet. The spec sentence is not yet edited, because the spec is read-only and an edit needs the user's approval.
- `moviegraph evals` (E36): `cluster_name_fit` 0.423, FAIL, the same as E34, because no label changed. Every other measured check passes.

### 2026-12-26 (decision: a cluster name is a fair summary; new blind label sheet)

- **Decision** (user approved; spec "Decisions (2026-12-26)" and the gate table row): a name fits when the name and description are true of at least 6 of the 10 titles and no word is false for most of them; a claim of membership (franchise, studio, series, country, language, film industry, film movement) needs 8 of 10. The 0.90 bar and the calibrated lower bound are unchanged. **The rule was changed after seeing the results** (F36–F45); under the earlier rule (8 of 10 for every word) the check failed at 0.423 (eval-runs E34), and that stays the recorded result for that rule.
- Spec edited with `attrib -R`, then set back to read-only.
- Labels: the AI-drafted labels moved with `git mv` to `cluster_name_labels_8of10.csv`. A new blank `cluster_name_labels.csv` holds the same 53 rows, reshuffled (seed 20261226), with `fits` and `note` emptied and `sampled_by` judge v1 (it matches `name_fit.parquet`). The README gives the new rule with examples.
- Gate fix: without calibrated labels, `name_labels.gate_value` no longer reports the raw judge share as `cluster_name_fit` (0.903, which would have passed with the blank sheet); the value is now missing and the gate fails. Tests updated plus one new; 106 pass, ruff passes.
- **Next:** the user labels the 53 under the new rule, with their own calls; then `moviegraph evals`, an eval-runs row, and step 4's status.

### 2026-12-26 (sub-level sweep: smaller clusters are not tighter)

- At the user's request: `cluster_coherence.sweep_sub`, five sub-level settings on the cached UMAP, nothing written. Tight share 0.22 at production's 217 clusters, 0.28 at 697; a film and its 9 nearest popular neighbours are about as coherent (0.785) as a typical cluster's titles (0.780) (llm-findings F45). 105 tests and ruff pass.
- Conclusion across F36–F45: with the current label rule (8 of 10 titles) and the 0.90 bar, name fit is limited by the vector space, not by the namer, judge or cluster settings. Step 4's name-fit check needs the user's decision at spec level.

### 2026-12-26 (loose clusters get bad names)

- At the user's request: `evals/metrics/cluster_coherence.py`. The coherence of a cluster's 10 shown titles separates the 53 name labels: AUC 0.79 (95% CI 0.66–0.90); labelled names fit 0.13 below 0.87 and 7 of 7 at 0.89 and above; only 47 of 217 clusters are that tight (llm-findings F44). The representatives are no worse than their clusters, so the issue is cluster tightness, not which titles are shown. Test added; 104 tests and ruff pass.
- This reopens step 4's sub-level settings for the name-fit check. Next (approval): an offline sweep of the sub-level settings with coherence, DBCV and size side by side.

### 2026-12-26 (cluster_name v8: little change; prompt back to v6)

- v8 = v6 + theme shares, on the same 53 clusters: 11 names identical to v6, most labelled faults remain, "Classics" added 4 times (llm-findings F43). Not run in full. The prompt file is back to v6, so the work tree matches production (225 items, fingerprint `d61470097baa9ac3`); theme shares are shown only for v7 and v8 (`SHARE_VERSIONS`). 103 tests and ruff pass.
- Four namer versions (v5–v8) and four judge versions have not moved the name-fit gate. A decision for the user: how to proceed on step 4's name fit (see the reply of 2026-12-26).

### 2026-12-26 (cluster_name v7 benchmarked: primes countries and periods)

- The user ran v7 on the 53 labelled clusters. "American" in 20 names (v6: 3), era words 11 (v6: 5), several false against the years; the movement and Bollywood names it targeted mostly stay (llm-findings F42). `country_words` added to `cluster_name_measures`. Not run in full; production names are still v6.
- Next (approval): v8 = v6 + theme shares only, the same 53 clusters.

### 2026-12-26 (cluster_name v7 written)

- At the user's request: cluster_name v7 (`d84d2a526bc38923`): themes with their member share, and the 8-of-10 bar for every word of the name and description, aimed at the label causes (llm-findings Appendix A). `benchmark_items --source` gives the 53 labelled clusters, so v7's names can be set beside the labelled v6 names. Test added; 103 tests and ruff pass.
- The production names are still v6; `make` or `llm-job cluster_name` would now rename every cluster with v7.
- Next (approval): benchmark v7 on the 53 labelled clusters (a few minutes).

### 2026-12-26 (name judge v4 not kept; v1 restored)

- The user ran v4 on the 53 labelled names. Agreement 0.620 against v1's 0.720 on the same 50; too strict, it rejects 16 of 22 good names, often over a description word (llm-findings F41; benchmarks.md).
- v1 restored as planned: prompt and schema from `6bb1be6`, the `models.yaml` line removed; fingerprints match the production verdicts. The per-prompt `num_ctx`, the 600 s timeout and `benchmark_items --source` stay. 102 tests and ruff pass. Gate unchanged: `cluster_name_fit` 0.423, FAIL.
- Three judge versions (v2 out of tokens, v3 0.49, v4 0.62) and a metadata measure (F39) have not beaten v1. Next is the user's decision on how to check names (see the reply of 2026-12-26).

### 2026-12-25 (where to resume)

- **Gate now:** six of seven measured checks pass. `cluster_name_fit` fails: 0.423, calibrated on the 53 AI-drafted v6 labels the user accepted (eval-runs E34). Reason faithfulness passes, 0.954 (E31). The search checks and `judge_human_agreement` are not measured.
- **Uncommitted:** judge_cluster_name v4 (prompt, schema, `postprocess`, `benchmark_items --source`, `export` columns), the per-prompt `num_ctx` in `ollama_client.py` and its 600 s timeout, `models.yaml` `prompt_options.judge_cluster_name`, `evals/metrics/name_coverage.py` (unused, F39) with its test, and these docs.
- **Careful (resolved 2026-12-26: v1 restored):** the judge prompt file was v4 while `name_fit.parquet` held v1's verdicts.
- **Next step, awaiting approval:** v4 on the 53 labelled names, about 20 min: `uv run moviegraph benchmark --prompt judge_cluster_name --n 53 --source evals/datasets/cluster_name_labels.csv`. Keep v4 only if its agreement is clearly above v1's 0.717. Otherwise restore v1 (the prompt, schema and job from git, and remove the `models.yaml` line).
- **Then:** if v4 holds, its full run on 217 names in the user's terminal (about 1 h), and evals. Before that, the labels need `sampled_by` handling: they were drawn on v1, so under v4 the gate will mark them stale and fall back to v4's raw share. A new blind sample on v4's verdicts would restore calibration. After that, the names (v7: theme shares; F39 says metadata can disprove franchise, country and language words, but not subjects).
- **Still open from before:** the user's review of the 200 reason labels, then `judge_human_agreement` in the gate; the eval harness in CI; joining the reasons into the graph edges and publish.

### 2026-12-25 (name judge v4: reasoning with an 8,192 context, 7 of 8 valid)

- At the user's request: judge_cluster_name v4 = v2's rule with reasoning, `max_tokens` 7000, `num_ctx` 8192 for this prompt only (`prompt_options`; the Ollama client now puts a per-prompt `num_ctx` into the model options, and its request timeout is 600 s, up from 180). `benchmark_items` can take the label CSV as its items (`--source`). 102 tests and ruff pass.
- Benchmark on the same 8 names (`judge_cluster_name-qwen3_8b-20261225-212117.jsonl`): 7 valid, 1 out of tokens; 51–153 s each; the model now takes 9.9 GB (was 7.5). It rejects "Marvel Cinematic Universe Films" ("false for 5 films") and "French New Wave Cinema" for the right reasons.
- `name_fit.parquet` still holds v1's verdicts: the gate is unchanged (0.423). If v4 is not kept, the prompt, schema, job and `models.yaml` go back to v1.
- Next (approval): v4 on the 53 labelled names (about 20 min) to measure agreement against v1's 0.717.

### 2026-12-25 (name coverage measure: fails validation)

- At the user's request: `evals/metrics/name_coverage.py`, which checks each name word against the 10 titles' Wikidata, Wikipedia and LLM data. On the 53 labels: AUC about 0.60, best agreement 0.667, below judge v1's 0.717 (llm-findings F39). Marked unused, with a test so the result can be rerun; 102 tests and ruff pass.
- Next, the user's call: judge v2 (reasoning on) with a larger Ollama context, first on the same 8 names (a few minutes); or labels for each name version.

### 2026-12-25 (judge v1 restored; labels tied to the judge that drew them)

- At the user's request: judge_cluster_name v1 restored from git (prompt, schema, job); `name_fit.parquet` re-exported from v1's queued verdicts, with no LLM run. The v3 test is removed. The gate now checks that the labels were sampled on the current judge: `name_fit.parquet` records `judge`, the label CSV records `sampled_by`, and a mismatch marks the labels stale. `cluster_name_labels.csv` got `sampled_by` = judge v1, its labels unchanged. 101 tests and ruff pass.
- `moviegraph evals` (`20261225-211037-llm_embedding_style_blend`): `cluster_name_fit` 0.423, FAIL, the valid value (eval-runs E35, E34).
- Next: the names. The labels' `n` calls are mostly a franchise, film industry, movement or "Classics" that holds for only part of the 10 titles.

### 2026-12-25 (stricter name judge: v2 runs out of tokens, v3 agrees 0.49; back to v1 proposed)

- At the user's request: judge_cluster_name v2 (the written rule, reasoning on) and v3 (a verdict per title, reasoning off, code counts at least 8 of 10).
  - v2 on 8 names: 4 used the whole 4,096 tokens with no answer. Claude stopped its full run before any item finished.
  - v3 on all 217: agreement with the 53 labels 0.49, against v1's 0.717. It says all 10 titles fit for 28 of 53 (llm-findings F38).
- `moviegraph evals` (`20261225-210557`): `cluster_name_fit` 0.321, FAIL, but not valid. The labels were sampled on v1's verdicts, and the gate code does not check which judge drew a sample (eval-runs E35).
- Next, the user's call: restore judge v1 (`git checkout` of its prompt and schema; its queued verdicts are reused, no LLM run); store the sampling judge with the labels so a judge change marks them stale; then the names.

### 2026-12-25 (v6 name labels: AI-drafted; calibrated fit 0.423, FAIL)

- The 53-name sample came back filled (23 `y`, 30 `n`), but every note starts "AI draft". Claude ran `name-labels` and `moviegraph evals` (`20261225-204256`): judge precision 0.625, calibrated fit 0.578, 95% low 0.423, FAIL (eval-runs E34). Every other measured check passes.
- The user accepted the 53 AI drafts as they are, without checking each row: recorded as AI drafts the user accepted (weaker than per-row human labels).
- Many `n` calls are facts from the titles (DC films in "Marvel Cinematic Universe Films"; one Hindi film in "Bollywood Blockbuster Action"), so the judge is much more lenient than the written rule either way.
- Next, the user's call: the fix on the names side (v7) or the judge's question (the written rule).

### 2026-12-25 (blind sample of v6 names written for labelling)

- At the user's request: the v4 labels moved to `pipeline/evals/datasets/cluster_name_labels_v4.csv` (`git mv`, staged), and `moviegraph name-labels --write` wrote a fresh blind sample of v6 names to `cluster_name_labels.csv`: 53 names (all 21 judge-rejected + 32 accepted, verdict hidden; 13 broad, 40 sub). The rule for `y` is written in the datasets README.
- Until it is labelled, `cluster_name_fit` stays on the raw judge share (0.903). Next: the user labels the 53; Claude reruns evals.

### 2026-12-25 (cluster_name v6 run: repeats 10 → 2; raw judge fit 0.903, PASS by one name)

- Claude ran v6 (217 + 8 regenerations, 66 s), the judge (208 new) and `moviegraph evals` (`20261225-202740`): `cluster_name_fit` 0.903 on the raw judge share, PASS; all seven measured checks pass (eval-runs E33).
- Names on 2+ clusters 10 → 2, sibling repeats 10 → 4 (llm-findings F37). Paired with v5 9 against 7 (p = 0.80): the gain in judge fit is noise, and resampling brought back "French New Wave Cinema" and "Pixar".
- The pass is uncalibrated and one name above the line. Next, the user's call: label a fresh sample of v6 names under a written rule (`moviegraph name-labels --write`), which restores the calibrated gate.

### 2026-12-25 (cluster_name v6 written: duplicate names regenerated)

- At the user's request: `cluster_name` v6 (`d61470097baa9ac3`), v5 plus a `taken` line shown only on a regeneration. Once every cluster has a name, clusters with equal names keep one (broad first, then the most popular); the others are named again, told the taken names (the duplicate, siblings, parent). `names.parquet` gets `base_name` (the first output), which duplicates are found on, so ids stay stable. One regeneration; leftovers are counted. Text in llm-findings Appendix A. 101 tests and ruff pass.
- Dry run on v5's names, no LLM: 10 items would be regenerated.
- Next (approval): the full run (all 217 again, since the fingerprint changes, plus about 10 regenerations; a few minutes), the judge, evals.

### 2026-12-25 (cluster_name v5 run: judge 0.894, gate FAIL by 0.006 on the raw share)

- Claude ran v5 and the judge on all 217 items (2 min) and `moviegraph evals` (`20261225-201240`): judge fit 0.894 (v4 0.871; paired 11 against 6, p = 0.33). The v4 labels are stale, so the gate uses the raw share: FAIL (eval-runs E32).
- About 6 of the 13 over-specific names fixed; era 28 → 22, anthology 5 → 1; but names on 2+ clusters 5 → 10 and sibling repeats 2 → 10 (llm-findings F36).
- `names.parquet` now holds v5. Next, the user's call: keep v5 or go back to v4; a sibling-name check with a retry for the repeats; then human labels on a fresh sample of the chosen names, under a written rule.

### 2026-12-25 (cluster_name v5 written: broader names)

- At the user's request: `cluster_name` v5 (`1473c92196181dab`). Facts, not a rule list (F19): new input lines for the 3 most common countries with shares and the series held by 2+ of the 10 titles. One plain bar: "a name … that fits at least 8 of the 10 titles"; example "Gritty crime thrillers" replaces "90s neo-noir crime". Text in llm-findings Appendix A. 100 tests and ruff pass.
- On the challenged clusters the new lines show the facts: "Spaghetti Western Classics" United States 90%, Italy 7%; "Fast and Furious Franchise" Fast & Furious 5 of 10. Gap: no language field, so "Bollywood" against Tamil, Telugu and Malayalam films is not visible.
- Next (approval): the full run on all clusters (`llm-job cluster_name`, a few minutes) and its judge (`llm-job judge_cluster_name`), then evals. The v4 labels go stale with new names, so the gate falls back to the raw judge share until new names are labelled.

### 2026-12-25 (cluster-name labels challenged: the name-fit pass may not hold)

- The user pasted a second review of the 60 cluster-name labels (all `y` since E27). It would change 13 to `n` and calls 8 more borderline. Claude checked the 13 against the titles in the CSV, and the claims hold. The judge had rejected 11 of them.
- What-if with repo code, labels unchanged: 13 to `n` gives `cluster_name_fit` 0.774, FAIL (needs 0.90); with the borderline 8 too, 0.706 (eval-runs E27, "Challenged").
- Open, the user's call: relabel the 60 under a written rule (the review suggests "at least 8 of 10 titles fit, and nothing in the name is false"). If the pass goes, the fix is on the names side (cluster_name v5: a franchise, studio, country or movement only when most of the cluster has it), not a change to the gate.
- The 200 reason labels are AI-assisted too (131 yes, 69 no, with notes), so the same caution applies to them before `judge_human_agreement` counts.

### 2026-12-25 (reason faithfulness PASSES: 967 of 1,000, low 0.954; step 5 exit check met)

- The user ran `make reasons HOURS=3` (25,381 pairs queued again, 403 to labels, 39,483 sentences) and the judge (637 new verdicts). Claude ran `moviegraph evals` (`20261225-193902`): 967 of 1,000 supported, 95% low 0.954 against 0.95, PASS. Every measured check passes (eval-runs E31).
- Paired with E30 on the fixed sample: 24 against 20 (p = 0.65), so the margin is thin: 3 sentences above the line.
- Step 5's exit check is met. Still open in the step: the user's review of the 200 reason labels, then `judge_human_agreement` in the gate; the eval harness in CI.

### 2026-12-25 (no per-film premise lines: 0.973 against 0.957 on the 200 pairs)

- At the user's request: `evidence.render` no longer writes the premise lines; `moviegraph evidence` rerun; 99 tests and ruff pass. Prompt reason v7 unchanged.
- Benchmark on the same 200 pairs, run by Claude: 0.973 against v7's 0.957 with the same checks applied, paired 7 against 4 (p = 0.55, not significant). None of the 5 rejections uses premise text (llm-findings F35; benchmarks.md).
- Caveat: `reasons.parquet` still holds the v7 sentences, but its evidence now renders without premises. Do not rerun the judge on it before the full run.
- Next: the full run in the user's terminal (`make reasons HOURS=3`; every pair is queued again because the evidence hash changes, about 2 h). Then the judge on the same 1,000 sample (about 40 min) and evals.

### 2026-12-25 (faithfulness 0.963, low 0.9494: FAIL by one sentence)

- The user ran the judge (34 min, 979 new verdicts); Claude ran `moviegraph evals` (`20261225-131657`): 963 of 1,000 supported, 95% low 0.9494 against 0.95, FAIL (eval-runs E30). Every other measured check passes.
- The sample is a new random 1,000 (hash-chosen), so it is not paired with E29. It stays fixed from here: no reseeding to cross the line.
- Of the 37 rejections, about 16 give premise text to both films. Next, the user's choice: the premise-line change (E29 option 2), benchmarked first, then a recheck of the full file on the same sample.

### 2026-12-25 (mixed-line retry run; stable judge sample)

- The user approved. The judge sample is now chosen by a hash of the pair (`judge_reasons.sample`), so pairs leaving the file no longer reshuffle it. 99 tests and ruff pass.
- Claude ran `llm-job reason --recheck --hours 0.5` (5 min): 891 of 1,182 rewritten and clean, 291 to labels. 39,559 sentences remain, none flagged (llm-findings F34).
- Next: the judge on the new 1,000 sample (979 to judge, about 40 min, the user's terminal), then `moviegraph evals`. The sample differs from E29's, so this run is not paired with it.

### 2026-12-25 (check for mixed-up evidence lines, tested offline)

- At the user's request: `reasons.mixed_lines` and `reasons.check` (a listed value under another line's word, such as "comedy style" when comedy is a genre). The runner calls a job's optional `check(output, inputs)` in queue runs and benchmarks, and the queue retries a failed check once. `llm-job --recheck` puts done items that fail the check back in the queue (`WorkQueue.recheck`). 98 tests and ruff pass.
- Offline, no LLM: it flags 18 of E29's 59 rejected sentences and 21 of the 941 accepted, mostly real mix-ups the judge let through. It flags 1,182 of the 39,850 production sentences (llm-findings F34). Expected sample result about 957, low about 0.94: not enough alone.
- Open: the judge sample is drawn from `reasons.parquet` with a seed. Pairs whose retry fails twice leave the file and reshuffle the sample, so a stable sample (chosen by a hash of the item id) is proposed.

### 2026-12-25 (reason v7 judged: faithfulness 0.941, low 0.925, FAIL)

- The user ran `uv run moviegraph llm-job judge_reason --hours 1.5` (38 min); Claude ran `moviegraph evals` (`20261225-121919`): 941 of 1,000 supported, 95% low 0.925 against 0.95, FAIL (eval-runs E29). Every other measured check passes.
- Of the 59 rejections: 24 mix up lines ("comedy style", "the wuxia genre"), 14 spread premise text to both, 9 add framing, 6 add a kind word, 6 are doubtful judge calls.
- The lower bound needs about 964 supported: about 23 of the 53 real failures to remove.
- Next, the user's choice (options in the reply of this date): a check for mixed-up lines with a retry, dropping the per-film premise lines, or filtering every sentence with the judge.

### 2026-12-25 (full reason v7 run done)

- The user ran `make reasons HOURS=3` (log `data/logs/llm-reason-20261225-092316.log`): 39,850 sentences in 2 h 2 min; 328 pairs (0.8%) failed the copied-line-name check on both attempts and keep their labels (llm-findings F33).
- Word checks against v5's full run: one-film tone 0.08% (was 0.75%), over 25 words 0.8% (was 1.9%), unlisted names 1.1% (was 3.1%).
- Next: the judge on the 1,000 sample (`uv run moviegraph llm-job judge_reason --hours 1.5`, about 1 h, the user's terminal), then `moviegraph evals`.

### 2026-12-25 (back to reason v7, with a retry on copied line names)

- The user approved going back to v7:
  - `prompts/reason.md` restored from git (v7, `4f85084ef3ae178a`);
  - the evidence lines are named "Shared …" again;
  - `moviegraph evidence` rerun. All 200 v7 benchmark item ids are found again, so the evidence text is identical.
- Kept from v8: `reasons.postprocess` rejects a sentence that copies "Shared <line>" (`LINE_NAME`), and the queue retries it once. If the retry fails too, the pair keeps its reason labels.
  - On v7's 200 sentences it catches 10, of which the judge accepted 8 ("classified as Shared genres: drama"). So it mainly improves readability: about +1% faithfulness at most.
- 96 tests and ruff pass. Items for a full run: 40,178 (125 pairs share nothing).
- Next, the user's choices:
  - the full v7 run (`make reasons HOURS=3`, about 2 h) and judge (`uv run moviegraph llm-job judge_reason --hours 1.5`, about 1 h);
  - the gate question: a calibrated estimate, a point estimate, or judging every reason (llm-findings F31, F32). At v7's 0.935 a 1,000 sample's lower bound would be about 0.918.

### 2026-12-25 (reason v8: worse, 0.854; back to v7 proposed)

- The user approved v8: line names "Both films' …", rules for plain wording, and a `postprocess` retry on copied "Shared" names.
- Benchmark on the same 200 pairs: **0.854** against v7's 0.935, paired 9 against 25 (p = 0.009), a negative result (benchmarks.md, llm-findings F32).
- The writer merged per-film premises into "both" more often, and its sentences got longer.
- 96 tests pass.
- **Code left at v8 for now:**
  - the evidence parquet is rebuilt with v8 names;
  - `prompts/reason.md` is v8.
- **Proposed:**
  - restore v7's evidence names and prompt text;
  - keep the `postprocess` retry, which targets 3 of v7's 13 failures;
  - then decide on the gate.

### 2026-12-25 (reason v7 scored: judged support 0.935 on the same 200 pairs)

- The v7 judge run of 12-24 had been cut off when the session ended, with no output. Ollama was restarted by the user, and the run was redone (08:23–08:30).
- v7 0.935 (0.892–0.962) against v6 0.87 and v5 0.78. Paired against v6: 20 against 7, p = 0.019 (benchmarks.md, llm-findings F31).
- The remaining 13 rejections are wording slips: line names copied ("Shared style"), "dramas" added, framing added. 2 are doubtful judge calls.
- A 1,000 sample passes the 0.95 lower bound only at about 96.4% supported; v7 would land near 0.918.
- Decision for the user:
  - reason v8 for the wording slips (and a `postprocess` retry on sentences containing "Shared"), and/or
  - a spec change to gate on a judge-calibrated estimate.
- Full runs only after that.

### 2026-12-24 (end of session: reason v7 written, its judge benchmark running; resume here)

- The user approved reason v7.
- **v7:**
  - A "Shared style" line replaces the per-film style lines (`evidence.pair`, `render`); `has_shared` counts a shared style.
  - The prompt forbids an added "focus, purpose or effect" (Appendix A).
  - Tests added; 95 tests, ruff and prompts pass.
  - `moviegraph evidence` was rerun, so the evidence parquet is v7. 125 of 40,303 pairs share nothing (v6: 599). The seeded benchmark sample is checked to be the same 200 pairs.
- **Writer v7 on the 200 pairs:** done, 200 / 200 valid (`reason-llama3.1_latest-20261224-194237.jsonl`, `…-194259.jsonl`).
- **Judge v3 (reasoning on) on them:** started in the background at 19:43. If it finished, the two newest `judge_reason-qwen3_8b-20261224-19*.jsonl` after 19:43 hold it.
- **Next session:**
  1. Score v7 against v5 (0.78) and v6 (0.87) on the same pairs, paired as in F30. If the judge files are missing, rerun `uv run moviegraph benchmark --prompt judge_reason --n 100 --source ../data/llm/benchmarks/<each v7 file>`.
  2. Record it: a benchmarks.md section and index row, finding F31, and the Appendix B rows (now marked pending).
  3. If v7 nears 0.95: the full runs in the user's terminal, `make reasons HOURS=3` (39,000-odd items, about 2 h) and then `uv run moviegraph llm-job judge_reason --hours 1.5` (about 1 h). Then `moviegraph evals`.
- **State on disk:** `data/llm/reasons.parquet` and `reason_faithfulness.parquet` are still v5 (E28, 0.691). The evidence is v7.
- **Still open for the user:**
  - their own review of the reason labels;
  - wiring `judge_human_agreement` into the gate;
  - whether the label CSVs are committed (spec: model outputs stay out of git);
  - catalog years (P577: Dangerous Animals, Sky Force);
  - the eval harness in CI (part of step 5).

### 2026-12-24 (reason v6: judged support 0.78 → 0.87 on the same 200 pairs)

- The user approved reason v6.
- **Evidence:**
  - Premise lines lose their kind; a "Shared kind" line shows the words both films' kinds have (`evidence.split_kind`, `shared_kind`).
  - Pairs that share nothing get no LLM item (`has_shared`; 599 of 40,303), and their reason labels stand in.
  - `reasons.benchmark_items` keeps every pair, so the seeded benchmark sample stays the same.
- **Prompt:** the last instruction line is reworded (Appendix A); `moviegraph evidence` was rerun. The v5 evidence is backed up in the scratchpad only, since it can be rebuilt from git.
- **Tests:** 94 pass.
- **Benchmark** (benchmarks.md, llm-findings F30): judge v3 with reasoning on: v5 0.78, v6 **0.87** (0.816–0.910); paired 31 against 13, p = 0.0096.
- **Remaining:** per-film style lines given to both, near-identical style names the judge rejects, and added framing.
- **Proposed next:**
  - reason v7 with a "Shared style" line, and the same benchmark;
  - only then the full runs.

### 2026-12-24 (first reason faithfulness: 0.691, FAIL)

- The user ran `llm-job judge_reason` (1,000 done, 56 min). `moviegraph evals` run `20261224-185545-…`: reason_faithfulness **0.691** (720 / 1,000 supported, 95% low), FAIL against 0.95; every other measured check passes (eval-runs E28).
- Most failures: one film's premise kind given to both (41% of the rejected sentences contain such a word, 3.8% of the accepted). Pairs with nothing shared (3.2%) get a refusal instead of a sentence.
- Step 5 stays In progress. Proposed next, pending the user:
  - Reason v6: evidence shows the premise kind only where the two films' kinds overlap ("Shared kind"), as v5 did for the tone.
  - No LLM sentence for pairs with nothing shared (a template or no reason).
  - Writer and judge benchmark on the same 200 pairs (about 15 min).
  - Then the full runs again (about 2 h + 1 h).

### 2026-12-24 (full reason v5 run done: 40,303 sentences)

- `make reasons HOURS=3`, run by the user, finished: 40,303 done, 0 failed, in 2 h 2 min (about 19,800 an hour); output `data/llm/reasons.parquet`.
- Measures (llm-findings F29):
  - mean 16.8 words; 1.9% over 25 words;
  - one-film tone words 0.75% under the new stricter `one_film_tone_unlisted`, 1.4% under the old measure;
  - the remaining failure is one film's premise kind given to both.
- Measure code:
  - added `tone_words_unlisted` and `one_film_tone_unlisted`;
  - added a stopword list to the tone words ("of" had come in from multi-word tones);
  - test added; 93 tests pass.
- `judge_reasons.build_items` checked: 1,000 distinct items from the production reasons.
- Next: `uv run moviegraph llm-job judge_reason --hours 1.5` in the user's terminal (about 1 h), then evals.

### 2026-12-24 (Claude's review of the AI-assisted reason labels)

- At the user's request, Claude reviewed the 200 rows of `movie_similarity_validated.csv`. It read all 47 rows where the labels disagree with the judge (reasoning on) or the tone check, or where the labeller wrote "Borderline", against their evidence.
- The rule used: "both X" needs X on both films' lines or in a shared field. Spelling variants count as the same word. A word in the other film's premise kind or style counts.
- Changes (applied with the user's approval; each row's note records the old value and why):
  - to `no`: rows 27, 34, 49, 75, 115, 123 and 172, where one film's word or claim is given to both;
  - to `yes`: row 112, a paraphrase of the shared themes revenge and justice.
- After the changes (131 yes, 69 no): labelled supported 0.685 → 0.655; reasoning judge agreement 0.890 → **0.906** (false accepts 4, false rejects 14; 191 judged); tone check 0.865 → 0.885. The spec's agreement check (≥ 0.90) would pass on these labels, once they count as human labels.
- Threat: this is a second AI's review, so it is not the human review the spec requires.
- Bug found and fixed: the tone check compared raw strings (llm-findings F26 correction). Test added; 92 tests pass.

### 2026-12-24 (faithfulness gate on a 1,000 sample; reasoning on for the reason judge)

- The user approved both decisions.
- **Spec** (edited with approval; read-only flag set back):
  - The faithfulness check judges a random 1,000 of the production reasons, gated on the 95% lower bound (Wilson).
  - The judge runs with reasoning on (Decisions 2026-12-24; eval table row).
- **Config:**
  - `models.yaml` `llm.prompt_options: judge_reason: {think: true}`, applied after `tag_options`. Other qwen3 prompts keep `think: false`.
  - The option is part of that prompt's queue fingerprint; prompts without one keep theirs.
  - `weights.yaml` v19: `reasons.judge_sample: 1000`, `judge_seed: 0`.
- **Code:**
  - `judge_reason` v3 (`ed877fab034006da`): v1's text, `max_tokens` 4096 (9 of 200 ran out at 2048).
  - `models.yaml` `reasons_model: llama3.1:latest` (was the placeholder; every reason benchmark used it).
  - `judge_reasons.build_items` samples the 1,000.
  - `judge_reasons.faithfulness()` gives the gate's `reason_faithfulness`, which `evals/run.py` reports.
  - `benchmark --think` now overrides the per-prompt option.
  - Test added; 91 tests, ruff, prompts pass.
- **Order now** (the full runs go in the user's terminal):
  1. The full reason v5 run (`make reasons HOURS=3`, about 3 h).
  2. The judge on its sample (`uv run moviegraph llm-job judge_reason --hours 1.5`, about 1 h).
  3. `moviegraph evals`.
- `judge_human_agreement` is not wired yet. It needs the user's review of the labels, then a judge v3 run on the 200 labelled sentences.

### 2026-12-24 (judge with reasoning on: agreement 0.890)

- `moviegraph benchmark` gains `--think/--no-think` and `--max-tokens` (run-only overrides, recorded in the summary and the file name). 90 tests, ruff pass.
- Judge v1 with qwen3 reasoning on the 200 labelled v4 sentences (benchmarks.md, llm-findings F28):
  - agreement **0.890** (no reasoning: 0.730); false accepts 2, false rejects 19; catches 56 of 58 failures;
  - 9 of 200 used the whole 2048-token budget and gave no answer;
  - about 1,070 an hour (all 40,303 reasons: about 38 h).
- Decisions for the user:
  - review the labels (borderline rows first; the judge is now stricter than the labels);
  - gate faithfulness on a judged random sample, not every reason (spec change);
  - adopt the reasoning judge, which means a way to turn on `think` for `judge_reason` only (config change);
  - then the full reason v5 run (about 3 h, user's terminal).

### 2026-12-24 (reason v5: shared tone only; one-film tone claims 63 → 5)

- **Evidence change:** the evidence (`similarity/evidence.py`) keeps each film's tone list in the JSON (`tones`) and shows only the words both films share ("Shared tone: …"). Premise lines lose their own "Tone:" part. Evidence rebuilt. Prompt `reason` v5 (`e4dad275b93e006c`, v4's text).
- **Measure:** `one_film_tone` (`reason_measures`, from the evidence JSON) recomputed for every version: v2 11, v3 27, v4 63 in 200.
- **Judge:** `judge_reason.md` restored to v1 (v2 not adopted; v2's text is in Appendix A).
- **Runs:** reason v5 on the same 200 pairs plus judge v1 (benchmarks.md, llm-findings F27). One-film tone 63 → **5** (3 of them false hits of the check); invented tones 2 → 1; judge supported 0.925 → 0.955. 90 tests, ruff pass.
- Waiting on the user:
  - v5 as the working prompt;
  - next, a better judge for the kind and plot claims (qwen3:8b with thinking, scored against the v4 labels);
  - the full reason run (about 3 h, in the user's terminal).

### 2026-12-24 (judge v2: a negative result; a rule-based tone check does better)

- `judge_reason` v2 (`a0f3e93f53f9ae42`: claim by claim, one film's word is not shared) on the 200 labelled v4 sentences: agreement **0.705** (v1 0.73). Not adopted. Benchmarks.md, llm-findings F26, Appendix A (judge v1 and v2 text).
- A word-level tone check needs no LLM (`llm_outputs.one_film_tone_words`, `moviegraph reason-labels --check tone|judge+tone`). It agrees with the labels on **0.855**; about 6 of its 14 false rejects look like label errors. Test added; 90 tests, ruff pass.
- Waiting on the user:
  - reason v5, where the evidence gives only shared tone words;
  - then the judge: try qwen3:8b with thinking, or make rule checks part of the faithfulness gate (a spec change).
  - The labels still need the user's review (F25).

### 2026-12-24 (reason labels scored: AI-assisted labels, judge agreement 0.73)

- The user supplied labels for the 200 rows, made by an AI assistant: `pipeline/evals/datasets/movie_similarity_validated.csv` (`yes`/`no` plus notes; other columns unchanged except CRLF line endings in `evidence`). The scorer now accepts `yes`/`no` and takes `--labels <file>`; 89 tests, ruff pass.
- Scored (llm-findings F25):
  - labelled supported 137/200 (0.685, 95% 0.62–0.75);
  - judge 0.925; agreement **0.73** (spec ≥ 0.90); 51 false accepts and 3 false rejects; the judge catches 12 of 63 failures.
  - Main failure: one film's tone word given to both.
  - 14 rows are flagged for evidence errors: v3 styles, two years and two formats.
- **Not yet human labels:** the spec asks for human labels, so these count once the user has reviewed them, starting with the 19 rows noted "Borderline".
- Proposed next:
  - judge v2, a claim-by-claim check, scored against these labels;
  - reason v5 with only shared tone words in the evidence;
  - checking the flagged years (Dangerous Animals, Sky Force) in the catalog.
- Catalog check: `films.parquet` has Dangerous Animals (Q133885811) as 2005 and Sky Force (Q122909399) as 2024. A 2025-era QID with a 2005 year points at the ingest's choice of publication date (P577), not at the LLM. Not investigated further yet.

### 2026-12-24 (reason label file written: 200 v4 sentences)

- `moviegraph benchmark --seed` added. Reason v4 on 100 new pairs (seed 1, none shared with seed 0), then judged: 92 supported. Over all 200 v4 sentences, 185 (0.925). Benchmarks.md, F24 update.
- `evals/metrics/reason_labels.py` and `moviegraph reason-labels`. `--write` made `pipeline/evals/datasets/reason_labels.csv`: 200 sentences, shuffled, each with its evidence and with no judge verdict. It is not stratified by the judge, so any judge version can be scored against it. Without `--write`, it scores the human faithfulness share (with a 95% interval), judge agreement (spec ≥ 90%), false accepts and false rejects. All 200 item ids match a judge verdict. Test added; 89 tests, ruff pass. README section in `evals/datasets/`.
- **Git question for the user:** the spec keeps model outputs out of git (Data licensing), but `cluster_name_labels.csv`, already committed, holds LLM names. `reason_labels.csv` holds LLM sentences and premise lines. Not committed by Claude; the user decides.
- Waiting on the user: fill `supported` (y/n) for the 200 rows.

### 2026-12-24 (reason v4 benchmarked and judged)

- Reason v4 (`42096af50268e874`: "both" only for what both films' lines state) on the same 100 pairs, then judged (benchmarks.md, llm-findings F24). Judged supported 91 → 93; mean words 17.3; none over 25 words (v3: 7).
- The judge made 3 clear errors in that one run (two supported sentences rejected, one failure accepted that the v3 run had rejected). The gain is within judge noise: human labels come before any more prompt tuning.
- Proposed (waiting on the user): v4 as the working prompt; 100 more v4 sentences on new pairs (seed 1) plus their judge run, so 200 v4 sentences make the label file.

### 2026-12-24 (reason judge built; first faithfulness reading 0.91)

- `llm/jobs/judge_reasons.py` (`judge_reason`): judges production reasons (`data/llm/reasons.parquet` → `reason_faithfulness.parquet`) or a saved reason benchmark (`benchmark --prompt judge_reason --source <file>`, new `--source` option). Measures `llm_outputs.judge_reason_measures` and a `bench-report` branch. Test added; 88 tests, ruff pass.
- `judge_reason` v1 (qwen3:8b) on the 100 reason v3 sentences (benchmarks.md, llm-findings F23): **91 supported** (spec ≥ 95%); 22 s. Of the 9 rejections, 5 look right, mostly "Both are <kind>" where only one film's premise has that kind; 4 are borderline.
- Proposed (waiting on the user): reason v4 against that pattern; the labelling file for the 200 human labels that calibrate the judge.

### 2026-12-24 (reason v3 benchmarked)

- Reason v3 on the same 100 pairs (benchmarks.md, llm-findings F22): signal-label restating 86 → 4; 17,098 per hour; over 25 words 2 → 7; one invented claim (The Klansman "during the American Civil War era", on a pair with no shared genre, theme or person); 28 sentences list the shared genres and themes.
- Proposed (waiting on the user): keep v3 as the working prompt; build the faithfulness judge job (`judge_reason` v1 on `qwen3:8b`) and run it on these 100 sentences; then the labelling tool for the 200 human labels.

### 2026-12-24 (reason v2 benchmarked; v3 written)

- The user approved the spec decision and the benchmark. Spec edited with approval (Similars step 4; Decisions 2026-12-24: reason evidence ranks blocks by standardized similarity; read-only flag set back). `reasons.block_rank: standardized`; evidence rebuilt.
- Reason v2 on 100 random pairs, llama3.1 (benchmarks.md, llm-findings F21): 100 valid, 13,334 per hour (the 40,303 items in about 3 h), mean 20 words, no names outside the evidence. **86 of 100 restate the signal labels** ("share similar style and premise").
- Measures in repo code: `llm_outputs.reason_measures` (`signal_parrot`, `unlisted_names`, word counts), `moviegraph bench-report` branch.
- Reason v3 (`d9223860ea76f6ee`): the evidence drops the "Strongest signals" line. Separately, "same era" now needs the films within 5 years: era ranks in the top 2 for half of all candidates, 58% of them more than 5 years apart. 87 tests, ruff, prompts pass.
- Next: benchmark v3 on the same 100 pairs (needs the user's approval); then the reason judge job and the labelling tool.

### 2026-12-24 (step 5 started: reason evidence, labels and the reason job)

- **Evidence and labels built:** `similarity/evidence.py` and `moviegraph evidence` (also run by `make similars`) write `data/similars/<variant>-evidence.parquet`.
  - Every one of the 500,000 candidate pairs gets its top 2 block kinds and up to 3 short `reason_labels`.
  - The top 5 (50,000 pairs) also get the evidence JSON for `reason_evidence`: titles and years, the top blocks, the premise lines or styles behind them, and shared genres, themes and people with their role.
- **Reason job built:** `llm/jobs/reasons.py` (`moviegraph llm-job reason`). A pair in both films' top 5 gets one sentence, so there are 40,303 items, not 50,000. The item id hashes the evidence. Prompt `reason` v2 takes the rendered evidence as its one input (llm-findings Appendix A; v1, the scaffold, was never run). Settings in `weights.yaml` `reasons` (v18). Tests added; 86 tests, ruff, `moviegraph prompts` pass.
- **Finding:** the spec's rule for evidence blocks ("top two blocks by weighted contribution") is degenerate on B9.
  - All 50,000 top-5 pairs get the movie document plus a premise block, because the document has 0.60 of the weight.
  - So nearly every pair's labels are "similar story and themes, similar premise", and the evidence always shows the premises.
  - Ranking blocks instead by how unusual their cosine is for the pair ((cos − mean) / sd over the candidate pairs) separates pairs. The first block is premise for 18,676 pairs, movie document 15,608, style 14,222, era 1,494.
  - Both rules are in `reasons.block_rank`, which defaults to the spec's `weighted`. Switching is the user's call (a spec change).
- **In the evidence of the top-5 pairs:** 72% share a theme, 81% a genre, 11% a person. 2,325 pairs (4.6%) share none of these, so their only evidence is the premise lines.
- Waiting on the user:
  - the block-ranking rule;
  - approval of the first reason benchmark (`reasons_model` is not chosen yet).

### 2026-12-24 (step 4 done; graph built)

- **Step 4 is done:** milestone 4 is "done when the cluster checks pass", and every cluster check passes (DBCV 0.444, largest cluster 7.45%, calibrated name fit 0.907; run `20261224-093748-…`).
- **Graph built** (spec "Graph view", step 6's graph part, done early): `graph/edges.py`, `bridges.py`, `export.py`, `moviegraph graph`; settings in `weights.yaml` `graph` (v17: the bridge thresholds). New contracts `contracts/json/map.schema.json` and `graph.schema.json` with samples, `web/lib/types.ts` (`GraphNode`, `GraphEdge`, `MapFile`, `NeighbourhoodFile`) and `lib/cdn.ts` (`getMap`, `getNeighbourhood`). Tests added; 83 tests, ruff pass. The samples, the real `map.json` and all 10,000 real 2-hop files validate against the schemas with Ajv's 2020-12 build. `npm run check:contracts` itself still fails on the known Ajv draft 2020-12 loader, and typecheck on the known `next` fetch option in `lib/cdn.ts`.
- **B9 results:** 40,303 edges (9,697 mutual, 26% cross-cluster, one component); 417 bridge films; `map.json` 2,000 films and 2,159 edges (539 KB); 10,000 2-hop files, median 23 films, max 31 (79 MB).
- **Choices made from measurements** (pipeline.md "Graph"):
  - The 2-hop files follow each film's own top 5 (at most 31 films, the spec's "about 30"), not the undirected edges (median 64, max 546).
  - Betweenness is exact (6.5 min): sampled sets were unstable (Jaccard 0.66 with the exact set at 500 sources, 0.84 at 2,000).
  - Bridges need betweenness in the top 5%, because 41% of films reach 3+ clusters.
- **Observations:**
  - **Hubs:** some films sit in very many top-5 lists. The Boogeyman (2023) has degree 135 and The Perks of Being a Wallflower 110; betweenness correlates with degree at 0.65. This kNN "hubness" is a similarity-quality question, unmeasured so far.
  - **Isolated map films:** 368 of the 2,000 map films (18%) have no edge on the map, because their top 5 are outside the 2,000. It is open for step 7 whether the map should add edges for them.
  - **Clusters and neighbours disagree:** Heat (cluster 38, "Neo-Noir Crime Classics") has all five of its top 5 in other clusters.
- `graph_edges` stays Parquet plus static JSON: the site reads the graph from the CDN, so no Postgres table was added to `contracts/schema.sql`.
- Next: step 5, reasons and the eval gate (the `reason` prompt and job, the faithfulness judge, 200 human labels; build the labelling tool early).

### 2026-12-24 (clusters table export built)

- `clustering/naming.py` (was a stub) builds the published `clusters` table (contracts/schema.sql, no shape change) from `clusters.parquet` and `names.parquet`, checked to belong to the same clustering; `moviegraph cluster-table`, also run by `make names`; test added; 81 tests, ruff pass.
- B9: `data/clusters/llm_embedding_style_blend/clusters_table.parquet`, 243 rows (66 broad, 177 sub), 10 keywords and 10 representatives each, 211 distinct names: 26 shared by an unsplit broad cluster and its identical sub-cluster, 4 names repeated across different clusters ("Social Justice Dramas" ×3, "Underdog Sports Dramas" ×3 including one parent and its sub, "Action Revenge Thrillers", "Bollywood Action Blockbusters").
- Open for the site (step 7): whether to show the sub-cluster of an unsplit broad cluster, since it repeats the parent. Writing the table to Neon is `publish/to_postgres.py` (milestone 7).
- Next: the graph (`graph/edges.py`, `bridges.py`, `export.py`).

### 2026-12-24 (cluster-name check passes: gated on the calibrated fit)

- The user approved gating the name-fit check on the human-calibrated estimate. Spec edited with approval (check row; Decisions 2026-12-24; read-only flag set back). `evals/metrics/name_labels.py` `gate_value` (the 95% lower bound; falls back to the raw judge share when labels no longer match the current names), used by `evals/run.py`; test added; 80 tests, ruff pass.
- Evals run `20261224-093748-…`: `cluster_name_fit` **0.907 PASS** (raw judge 0.871). Every check measured so far passes. v4 names are kept. Eval-runs E27 decision, pipeline.md tables.
- Next: the `clusters` table export (name, description, size, top keywords, representative QIDs), then the graph.

### 2026-12-24 (judge calibration scored: the user accepts every sampled name)

- The user's verdict on the 60-name blind sample: all names fit (set to `y` at the user's request). `moviegraph name-labels`: agreement 0.53, judge precision 1.0, fit among judge-rejected 1.0, calibrated fit **1.0** (95% low 0.907, above the 0.90 gate). Eval-runs E27, F20 update, threat T13 (one blanket verdict, not per-row labels).
- Waiting on the user: gate the check on the calibrated estimate (spec change, needs approval) or keep the raw judge share (0.871, FAIL).

### 2026-12-24 (judge calibration: blind label file written)

- The user agreed to calibrate the name judge. New `evals/metrics/name_labels.py` and `moviegraph name-labels` (`--write` makes the blind sample; without it, scores agreement and a stratified, labeller-corrected fit share with a 95% interval); test added; 79 tests, ruff pass.
- Wrote `pipeline/evals/datasets/cluster_name_labels.csv`: 60 v4 names (all 28 rejected + 32 random accepted, seed 0, shuffled, verdict hidden; 13 broad, 47 sub). Threat: a few rejected names were already named in chat (E26), so the blind is partial for those.
- Waiting on the user: fill `fits` (y/n) for the 60 rows, then `moviegraph name-labels` scores it.

### 2026-12-24 (cluster_name v4 run in full: 0.871, equal to v1 within noise)

- v4 full run, judge and evals (run `20261224-080923-…`; eval-runs E26, benchmarks.md, F20 update): name fit **0.871** (v1 0.894, gate 0.90); repeated names 15 → 5. Identical broad prompts in v1 and v4 flip 6 of 66 verdicts on resampling: the v1–v4 gap is noise, and 0.90 sits within about two noise widths. Prompt tuning against this judge is now chasing noise.
- Waiting on the user: how to settle the name-fit check (calibrate the judge with the user's labels; or less noisy names/judging).

### 2026-12-24 (cluster_name v4 benchmarked: best on every proxy but "anthology")

- On the same 41 items (benchmarks.md "cluster_name v4", llm-findings F20): era words 8 (v1 9, v2 14, v3 17), brand words 0, same-as-parent 0, sibling repeats 2, "anthology" 3 (v1 5). The parent name alone ends repeats; the rule lines were the harm.
- Waiting on the user: full run and judge (about 2 min).

### 2026-12-24 (cluster_name v4 written)

- The user committed (`435654b`) and asked for v4: v1's text plus, for sub-clusters only, the parent name and "Do not repeat the name …"; no rule lines (fingerprint `f34ed8ce99dafd23`; llm-findings Appendix A). A broad cluster's prompt renders identical to v1's. 78 tests pass.
- Next: benchmark on the same 41 items, with the user's approval; then full run and judge if the era and brand counts stay near v1's.

### 2026-12-23 (end of session 6: where to resume)

Nothing is running. **Step 4 (groups) is in progress: clustering is done and passes; cluster names are being tuned.** Last commit `43b527f` ("Step 4"); everything after it is **uncommitted**:
- Noise-check decision: `docs/spec.md` (Decisions 2026-12-23, checks table), `evals/gate.py` (key removed).
- Sub-clusters: `weights.yaml` v16 (`clusters.sub`: `leaf`, `min_samples: 1`), `clustering/umap_hdbscan.py` (`broad_split`, `sub_largest`, `noise_share`).
- Cluster names: `llm/jobs/cluster_names.py`, new `llm/jobs/judge_cluster_names.py` (untracked: add it), `llm/runner.py` (jobs registered; re-enqueue rounds; benchmark hook `benchmark_items`; rows keep `inputs`), `llm/prompts/cluster_name.md` (now **v3**), `models.yaml` (`judge_model: qwen3:8b`), `evals/run.py` (`cluster_name_fit`), `evals/metrics/llm_outputs.py` (`cluster_name_measures`, `cluster_name_rows`, `BRAND_WORDS`, `ERA_WORDS`), `cli.py` (bench-report branch), tests.
- Docs: eval-runs (E22 decision, E23–E25, two run rows), benchmarks.md (four cluster_name sections), llm-findings (F17–F19, Appendix A cluster_name v1–v3 and judge v1, Appendix B rows), pipeline.md, this journal.
- Leave `web/tsconfig.tsbuildinfo` out of the commit. 78 tests and ruff pass.

State of the evidence:
- **Clusters** (B9, `data/clusters/llm_embedding_style_blend/`): 66 broad (DBCV 0.444, largest 7.45%: both pass; noise 34.9%, reported, not gated), 177 sub-clusters, 40 of 66 broad clusters split (E22, E23).
- **Gate,** last evals run `20261223-094108-llm_embedding_style_blend`: everything measured passes except `cluster_name_fit`.
- **Cluster names** (243 clusters → 217 LLM items; judge `judge_cluster_name` v1 on qwen3:8b, unchanged throughout):

  | Version | Change | Result |
  | --- | --- | --- |
  | v1 | scaffold | full run: **fit 0.894** (gate 0.90); 15 names repeat (sub named like parent or siblings), "anthology" misused, franchise names (E24, F17) |
  | v2 | rule lines + parent name + sibling titles + "set apart" | full run: **0.788**: made-up decades and franchises (E25, F18) |
  | v3 | v1 + parent name + one rule listing decades/franchises/countries | benchmark only (41 items): era words 9 → 17, "American" in 7 names; not run in full (F19) |

- Lesson so far: with llama3.1 8B, rules that list categories to avoid prime them; only the parent name with "do not repeat it" helped (same-as-parent 4 → 0).
- `names.parquet` and `name_fit.parquet` hold **v2's** names and judgements; v1's outputs are still in the queue (`cluster_name` fingerprint `1631ff7549da7357`).

**Proposal waiting for the user's answer:** cluster_name **v4** = v1's text unchanged + for sub-clusters only, the parent name ("This group is part of a larger group named …") and "Do not repeat the name …"; no rule lines. Benchmark on the same 41 items (`uv run moviegraph benchmark --prompt cluster_name --n 100`, about 20 s; compare with v1–v3 via `cluster_name_measures` and the queue). If era and brand counts stay near v1's, full run + judge (`uv run moviegraph llm-job cluster_name --hours 0.1`, then `llm-job judge_cluster_name --hours 0.1`, about 2 min), then `moviegraph evals`. If v4 still misses 0.90, next suspect: the example "90s neo-noir crime" (a decade, in every version).

Next session, in order:
1. Ask the user to commit (Claude commits only when asked; include the untracked `judge_cluster_names.py`).
2. Ask for the v4 decision above; run it with approval; record (benchmarks.md, llm-findings Appendix A, eval-runs).
3. Once the name fit passes: the user's by-eye review of the named clusters (the judge is uncalibrated; guard against tuning to one judge), and write the `clusters` table export (name, description, size, top keywords, representative QIDs).
4. Then the graph (`graph/edges.py`, `bridges.py`, `export.py`).

Still open from before: co-rating gate on the year-matched score; the browser re-rank gap (missing blocks) and one slider per premise/style pair; the web CI failures (`lib/cdn.ts`, Ajv draft 2020-12).

### 2026-12-23 (cluster_name v3 benchmarked: worse, not run in full)

- v3 (v1 text + parent name + one rule listing decades, franchises, countries; benchmarks.md, llm-findings F19): on 41 clusters, era words 9 (v1) → 17, "American" in 7 names; the rule primes what it forbids. Not run in full. `cluster_name_measures` now counts `era_words`; the benchmark set is the 21 sibling sub-clusters plus 20 random items.
- The live prompt file is v3; `names.parquet` still holds v2's names. Proposed next: v4 = v1 text + parent name and "do not repeat it" only.

### 2026-12-23 (cluster_name v2 run in full: worse, 0.788)

- v2 in full and judged (eval-runs E25, benchmarks.md, llm-findings F18 update): name fit **0.788** against v1's 0.894. Repeats are fixed, but sub-cluster names now claim decades and franchises the titles don't share (era-word names 14 → 40, half fit). Negative result. `names.parquet` holds v2; v1's outputs are still in the queue.
- Waiting on the user: what to try next (Claude's proposal: a v3 without the "set apart" push).

### 2026-12-23 (cluster_name v2 written and benchmarked)

- v2 (benchmarks.md "cluster_name v2"; llm-findings F18; text in Appendix A): franchise or industry only if every title shares it, no "anthology", sub-clusters see the parent name and siblings' top 3 titles. Sub-clusters are named in a second round once their parent has a v2 name (runner re-enqueues while new items appear). New measure `cluster_name_measures` (`bench-report`). 78 tests, ruff pass.
- On 21 sibling sub-clusters: same-as-parent 2 → 0, sibling repeats 7 → 2, "anthology" 4 → 0; by eye 17 → 16 of 21 fit: v2 invents distinguishing details ("Vietnam War Classics" for Black Hawk Down).
- Waiting on the user: v2 full run and judge, compared with v1's 0.894.

### 2026-12-23 (cluster names v1 run in full; name fit 0.894, just under the gate)

- The user approved the full run and `qwen3:8b` as `judge_model` (`models.yaml`). Built the name-fit judge job (`llm/jobs/judge_cluster_names.py`, `moviegraph llm-job judge_cluster_name`); `moviegraph evals` reports `cluster_name_fit`.
- cluster_name v1: 217 items in 56 s; judge 217 in 61 s. **Name fit 0.894** (FAIL, ≥ 0.90; about 2 items short). Evals run `20261223-093018-llm_embedding_style_blend`: every other measured check passes. Eval-runs E24, benchmarks.md, llm-findings F17 update and the judge prompt in Appendix A.
- Failures: franchise or studio names the titles don't all share (MCU, DCEU, Ghibli), "anthology", over-narrow themes. 15 names repeat across clusters (sub-cluster named like its parent or siblings).
- Waiting on the user: cluster_name v2 (franchise only if all titles share it; no "anthology"; sub-clusters see parent and sibling names).

### 2026-12-23 (cluster names: job built, v1 benchmarked)

- `llm/jobs/cluster_names.py` built and registered (`moviegraph llm-job cluster_name`, `make names`): inputs are TF-IDF themes (document frequency over films; over clusters gave the same generic themes everywhere), top 3 genres with shares, the 10 most popular core members; cache by membership (Jaccard ≥ 0.8 keeps the name); an unsplit broad cluster's only sub-cluster shares its name. 243 clusters → 217 LLM items. 77 tests, ruff pass.
- Benchmark of `cluster_name` v1 on 20 random clusters (benchmarks.md; llm-findings F17; text in Appendix A): 20/20 valid, 11 s; about 16 of 20 fit by eye. Errors: "anthology" misused twice, a Telugu label on a mixed group, two over-narrow names.
- Waiting on the user: full run of v1 (217 items, under a minute) or a v2 first. The name-fit judge needs a `judge_model` in `models.yaml`.

### 2026-12-23 (sub-cluster level settled)

- Sub level switched to HDBSCAN `leaf`, `min_samples: 1` (`weights.yaml` v16; eval-runs E23): 40 of 66 broad clusters split (was 13), 177 sub-clusters, median 46 films, largest 205. By eye the splits are real (family films into animation, fantasy epics, Disney musicals, dog films; sci-fi into robots, space survival, Alien-style horror, Dune, Star Wars). `measures.json` gains `broad_split` and `sub_largest`.
- Next: the `cluster_name` prompt for 243 clusters (benchmark with the user's approval).

### 2026-12-23 (noise check dropped: the cluster checks pass)

- The user committed step 4 so far (`43b527f`) and chose option 1 for the noise check: drop it, keep DBCV as the quality check. Spec Decisions 2026-12-23 (spec edited with approval, read-only flag set back), `evals/gate.py` key removed, `measures.json` key renamed `noise_share`; eval-runs E22 decision recorded.
- `moviegraph clusters` rerun on B9: 66 broad clusters, DBCV 0.444 (pass), largest 7.45% (pass), noise 34.9% (reported); 86 sub-clusters. 76 tests and ruff pass.
- Next: settle the sub-cluster level, then the `cluster_name` prompt (benchmark with the user's approval).

### 2026-12-22 (end of session 5: where to resume)

*Superseded by "end of session 6" above.*

Nothing is running. **Step 3 is done; step 4 (groups) is in progress, waiting on one user decision.** Last commit `6b9fbc7` ("B8 79% benchmark"); everything after it is **uncommitted**:
- Step 3 close: `weights.yaml` (v15, `active_variant: llm_embedding_style_blend`, B9g variants, `clusters:` section), contracts on B9's blocks (`contracts/json/movie.schema.json`, `samples/movie.json`, `contracts/schema.sql`, `web/lib/types.ts`), `docs/spec.md` (Decisions 2026-12-22).
- Genre re-rank (not adopted): `similarity/knn.py`, `tests/test_similars.py`.
- Spot-check rank line: `evals/run.py`, `tests/test_evals.py`.
- Step 4: `clustering/umap_hdbscan.py`, `clustering/map2d.py`, `cli.py` (`clusters`, `cluster-sweep`), `evals/run.py` (`cluster_scores`), tests.
- Docs: eval-runs (E19–E22), pipeline.md, this journal.
- `web/tsconfig.tsbuildinfo` is a build artifact from `npm run typecheck`: leave it out of the commit.
- 76 tests and ruff pass.

State of the evidence:
- **Step 3 winner:** B9 `llm_embedding_style_blend`, `active_variant` and in the spec. Co-rating 3.973 (E17); test recall@20 0.554 against 0.330 for A (E20); the user's spot-check about 38 of 47, the best by eye (E21).
- **Step 4 so far** (eval-runs E22): `moviegraph clusters` on B9 with the spec's settings (UMAP 10 dims, cosine, `n_neighbors=30`; HDBSCAN `min_cluster_size=15`) gives 66 broad clusters, 86 sub-clusters, DBCV 0.444 (pass), largest cluster 7.45% (pass), **noise 34.9% (fail, < 25% needed)**. Outputs in `data/clusters/llm_embedding_style_blend/` (assignments, clusters, map, measures, the cached UMAP projections, the sweep file `sweep-20261222-123710.json`).
- **The conflict:** 40 settings swept (`moviegraph cluster-sweep`), none passes all three checks. Settings with noise under 25% have DBCV 0.14–0.20; epsilon merging makes giant clusters. Noise is not thin data (31–39% in every year band, same with or without Reception, same plot length): it is the films between dense groups. Every film still gets a cluster through soft assignment. The two DBCV implementations (`validity_index`, `relative_validity_`) disagree by up to 0.4.
- **By eye** (Claude, 14 of 66 clusters): mostly coherent (animation and family, superhero, Christmas, satire comedy, Hitchcock and mystery, Indian sports dramas); clusters made mostly of soft members are looser.

**The open decision (asked at the end of the session, not answered yet):** how to handle the noise check.
1. Keep the spec's settings and change the noise check: drop it and keep DBCV as the quality check (cleaner), or relax it to < 40%. A spec change (ask before editing; read-only) plus `evals/gate.py` `noise_share_max`. Claude's recommendation.
2. Keep searching: UMAP 5 or 20 dims, `min_dist`, or clustering on the `movie_doc` block alone. The same trade-off is expected.
3. Keep the thresholds and leave the gate failing (publish stays blocked).

Next session, in order:
1. Ask the user to commit (Claude commits only when asked), and for the noise-check decision above.
2. Apply it: spec entry and gate change for option 1, or the extra sweep for option 2. Settle the sub-cluster level too (86 sub-clusters, many broad clusters not split).
3. Cluster names: a new `cluster_name` prompt (`llm/prompts/cluster_name.md` + schema) and job (`clustering/naming.py`): top TF-IDF keywords (themes), dominant genres and the 10 most popular titles per cluster → a 2–5 word name and a one-line description; cache names until membership changes by more than 20%. Benchmark it first, with the user's approval; the full run is about 150 clusters (minutes, not hours).
4. Cluster-name fit check (LLM judge on the 10 representative titles, ≥ 90%) and the user's by-eye review of the named clusters.
5. Then the graph (`graph/edges.py`, `bridges.py`, `export.py`).

Still open from before: co-rating gate on the year-matched score; the browser re-rank gap (missing blocks) and one slider per premise/style pair on the site; the web CI failures (`lib/cdn.ts`, Ajv draft 2020-12).

### 2026-12-22 (step 3: user's spot-check of B9)

- User's review: about 38 of 47 right, the best by eye (B8 37, B7 36); the blend kept most of B7's and B8's wins (eval-runs E21).
- The reported director-row bug is not one: M, Contempt, Sunset Boulevard, Ace in the Hole, Casino and Mean Streets are at ranks 6 to 16 of B9's main lists, which the director row leaves out; the spot-check showed only the top 5. The report now names such films with their rank (`spotcheck_report`; test added, 74 tests pass).
- Corrected in E21: the blend is one vector scored over the whole catalogue, not an intersection of lists; the "v4" run is B7 (premise v3); the numeric benchmark exists (E18, E20).
- Open: the user's suggestion to tune the v3/v5 split, on dev pairs and co-rating only.

### 2026-12-22 (step 4 started: clustering built; the noise check can't be met)

- Built `moviegraph clusters` (UMAP to 10 dims, HDBSCAN broad and sub levels, soft assignment of noise, 2D map; `clustering/umap_hdbscan.py`, `map2d.py`; settings in `weights.yaml` `clusters`) and `moviegraph cluster-sweep`. `moviegraph evals` adds the cluster checks when they exist. 76 tests pass, ruff passes.
- On B9 with the spec's settings: 66 broad clusters, DBCV 0.444 (pass), largest 7.45% (pass), noise 34.9% (fail, < 25% needed); 86 sub-clusters.
- Sweep of 40 settings (eval-runs E22): none passes all three; settings with noise under 25% have DBCV 0.14 to 0.20. Noise is spread evenly over years, Reception and plot length: films between dense groups.
- Waiting on the user: how to handle the noise check (E22). Cluster names (LLM) come after.

### 2026-12-22 (end of session 4: where to resume)

*Superseded by "end of session 5" above: step 4 started after this entry.*

Nothing is running. **Step 3 is done.** Last commit `6b9fbc7` ("B8 79% benchmark"); the afternoon's work is **uncommitted**: the genre re-rank (`similarity/knn.py`, `tests/test_similars.py`), the spot-check rank line (`evals/run.py`, `tests/test_evals.py`), `weights.yaml` v15 (`active_variant`, B9g variants), the contracts on B9's blocks (`movie.schema.json`, its sample, `schema.sql`, `web/lib/types.ts`), `docs/spec.md` (Decisions 2026-12-22), eval-runs (E19, E20), pipeline.md and this journal. `web/tsconfig.tsbuildinfo` is a build artifact left by `npm run typecheck`: leave it out of the commit. 74 tests, ruff and `moviegraph prompts` pass.

State of the evidence:
- **Step 3 winner:** B9 `llm_embedding_style_blend`, now `active_variant` and in the spec (Decisions 2026-12-22): movie_doc 0.60, premise v3 and v5 0.125 each, style v3 and v5 0.05 each, era 0.05, director cap 2. Latest run `20261222-112220-llm_embedding_style_blend`.
- **Scores:** co-rating 3.973 (+0.091 over B7), year-matched 1.868 (E17); must-include recall@20 on the test split, scored once: B9 0.554, B8 0.509, B7 0.473, B6 0.446, B3 0.393, A 0.330, C 0.321 (E20). Gate checks measured so far pass (co-rating ≥ 3.0, genre coherence 0.947 ≥ 0.8, coverage 1.0).
- **Negative results:** premise v4 and v5 comedy kinds (F15, F16) and the genre re-rank (E19) did not move comedy (comedy pairs about 0.4 to 0.5). By eye, B6 to B8 levelled off at 34 to 37 of 47 (E16).
- **Evaluation:** 222 must-include pairs (110 dev, 112 test; 180 chosen blind). The test split has now been used for the step 3 pick; later tuning stays on dev.
- **The user's spot-check of B9** is optional: `data/runs/20261222-112220-llm_embedding_style_blend/spotcheck.md` (B8's review, E16, covers nearly the same lists).

Next session, in order:
1. Ask the user to commit the afternoon's work (Claude commits only when asked).
2. Step 4 (groups; spec "Clusters" and milestone 4): `clustering/umap_hdbscan.py`, `naming.py`, `map2d.py` are stubs. UMAP to 10 dimensions (cosine, `n_neighbors=30`) and HDBSCAN (`min_cluster_size=15`, two levels) on B9's film vectors, soft assignment of noise, a 2D UMAP for the map, then LLM cluster names (a new prompt and job; benchmark first, with the user's approval). Done when the cluster checks pass (spec, eval table): DBCV > 0.3, noise share < 25% before soft assignment, largest broad cluster < 10% of films, cluster-name fit ≥ 90% (LLM judge on the 10 representative titles).
3. Open decisions for the user: co-rating gate on the year-matched score (spec change); the browser re-rank gap (missing blocks; pipeline.md step 5), and one slider per premise/style pair on the site instead of one per version.

Known issues, not blocking: web CI (`lib/cdn.ts` typecheck, Ajv draft 2020-12); series grouping misses spin-offs (Ewok films); T11 nationality words and T12 country in style; other guest-director credits may exist; the spot-check shows only the top 5, so director films ranked 6–20 look missing from the director row (E16); a one-seed paired co-rating interval can be off by about ±0.03 (E19).

### 2026-12-22 (step 3: winner picked, B9; test split scored)

- Decision (user): close step 3 with B9 `llm_embedding_style_blend`, director cap 2, no genre re-rank.
- Test split scored once (112 pairs, 89 blind): B9 recall@20 0.554, the best; B7 0.473 (−0.080, −0.151 to −0.018), B6 0.446, B3 0.393, A 0.330, C 0.321; B8 0.509 within noise (eval-runs E20).
- `active_variant: llm_embedding_style_blend` (weights v15). Contracts switched to B9's six blocks together: `movie.schema.json` (required `block_scores`), its sample (values consistent with B9's weights), `schema.sql` comment, `web/lib/types.ts` `BlockName`. The sample validates with Ajv 2020-12 and the old seven-block shape is rejected; `npm run typecheck` fails only on the known `lib/cdn.ts` error, `check:contracts` only on the known Ajv draft 2020-12 loader.
- spec.md, with the user's approval: new "Decisions (2026-12-22)" entry (B9 as the step 3 winner, must-include pairs as an evaluation, no genre re-rank); read-only flag cleared and set back.

### 2026-12-22 (step 3: genre-overlap re-rank tried on B9, not adopted)

- New setting `similars.genre_rerank: w` (`knn.genre_rerank`, test added; 73 tests pass, ruff passes): candidates re-ordered by score + w × genre Jaccard before the cap. Variants B9g1, B9g2, B9g5 (w 0.01, 0.02, 0.05; weights v14).
- Result (eval-runs E19): w 0.01 and 0.02 change nothing measurable (co-rating and year-matched intervals span 0; dev recall@20 +0.009, one pair; comedy +1 pair of 17). w 0.05 is worse (blind recall@20 0.473 → 0.407). Top-level genres are too coarse to separate comedy kinds.
- Proposed: don't adopt; B9 stays the base. Noted: a one-seed paired co-rating interval can disagree in sign with the seed means (±0.03).
- Next: the user decides; see the updated resume list below.

### 2026-12-22 (end of session 3: where to resume)

*Superseded by "end of session 4" above: the step 3 pick and the commit `6b9fbc7` came after this entry.*

Nothing is running. Last commit `b143d67` ("freeze v3 premise"); everything from today is **uncommitted**: docs (benchmarks, eval-runs, journal, llm-findings, pipeline), `weights.yaml` v13, the pair set and its README, `llm_outputs.py`, `features/blocks.py`, `publish/run_registry.py`, the premise prompt v5 and `jobs/premise.py` docstring, `tests/test_evals.py`. 72 tests and ruff pass.

State of the evidence:
- **Working base:** B9 `llm_embedding_style_blend` (user's decision): movie_doc 0.60, premise v3 and v5 0.125 each, style v3 and v5 0.05 each, era 0.05, cap 2. Latest run `20261222-112220-llm_embedding_style_blend`. Co-rating 3.973 (+0.091 over B7, 95% +0.001 to +0.193), year-matched 1.868 (+0.074, +0.043 to +0.110) (E17).
- **Must-include pairs:** 222 pairs, 110 dev (91 chosen blind by Claude, 19 from the user's reviews) and 112 test, never scored. Dev recall@20: A 0.227, B3 0.409, B6 0.482, B7 0.509, B8 0.491, B9 0.545; intervals about ±0.06 (E18). Judge close variants on the blind pairs and co-rating, not on the review pairs, which favour the reviewed variant.
- **By eye the variants have plateaued:** B6 34, B7 36, B8 37 of 47 (E16). The user prefers numbers from now on.
- **Comedy is the weak spot:** comedy pairs 0.41 for B7, B8 and B9; premise v4 and v5 comedy kinds did not move them. v5 also tags 685 of 6,689 non-comedies with a comedy kind (F16).
- **Premise data:** frozen snapshots `premise-v2`, `-v3`, `-v5.parquet` (each with a `.json` record); `premise.parquet` holds v5. Blocks can reuse a builder under another name (`builder:`), so blends need no new code.

Next session, in order:
1. Ask the user to commit today's work (Claude commits only when asked).
2. ~~Genre-overlap re-rank on B9~~: done, no gain (E19).
3. Open decisions for the user: co-rating gate on the year-matched score (spec change); the browser re-rank formula gap (pipeline.md, step 5).
4. Step 3 pick: score the test split once, set `active_variant`, update the contracts' `block_scores` (they still list variant A's blocks), record the decision in spec.md (ask first; it is read-only).

Known issues, not blocking: web CI (typecheck, Ajv draft 2020-12); series grouping misses spin-offs (Ewok films); T11 nationality words and T12 country in style; other guest-director credits may exist; the spot-check shows only the top 5, so director films ranked 6–20 look missing from the director row (E16).

### 2026-12-22 (step 3: B9 is the working base; 151 blind pairs)

- Decision (user): B9 `llm_embedding_style_blend` is the working base, on co-rating (E17). `active_variant` is still set at the step 3 pick.
- 151 blind pairs added (origin "claude"; written before any check, checked only for catalog presence, duplicates and series): 222 pairs, 110 dev (91 blind) and 112 test.
- Dev split, 110 pairs: B9 recall@20 0.545, the best; B7 0.509 (−0.036, −0.093 to +0.018), B8 0.491 (−0.054, −0.109 to 0.000), B6 0.482. On the 91 blind pairs B7 drops to 0.407: its earlier lead came from the user's reviewed pairs. Comedy pairs stay at 0.41 for B7–B9 (E18).
- Next: the genre-overlap re-rank on top of B9, judged on co-rating and the 110 dev pairs.

### 2026-12-22 (step 3: pairs from the B8 review; B9 blends premise v3 and v5)

- 16 pairs from the user's B8 review added to `must_include_pairs.csv` (74 pairs: 35 dev, 39 test; all resolve).
- New block setting `builder:` (`features/blocks.builder_of`) and per-block premise fingerprints in the run record (`run_registry._premise_fingerprint`; tests added, 72 pass, ruff passes). B9 `llm_embedding_style_blend` (weights v13): both premise versions at half weight.
- B9 co-rating 3.973, +0.091 over B7 (95% +0.001 to +0.193); year-matched +0.074 (+0.043 to +0.110). Dev pairs: B7 leads (recall@5 0.457, B9 0.314; @20 0.771, B9 0.743), but the user pairs were picked from B7's and B8's lists, and on the 16 blind pairs every premise variant scores 0.50–0.62 (eval-runs E17).
- Next: the user decides on B9 as the base, and whether to make the pair benchmark fair (more pairs, chosen blind) before using it between close variants.

### 2026-12-22 (step 3: user's spot-check of B8)

- User's review: about 37 of 47 right (B7 36), flat; about 8 lists better and 8 worse (eval-runs E16). The user wants a numeric benchmark to decide from now on, and suggested blending two premise versions.
- Checked: the director-row changes the review credits to v5 date from the 2026-12-21 fix and apply to every variant; M and Contempt are missing from the director rows because they sit at #8 and #14 of the main lists, not because of a bug.

### 2026-12-22 (step 3: premise v5 full run, B8 scored)

- The user ran `uv run moviegraph llm-job premise --hours 2.5`: premise v5 over all 10,000 films, 0 failed, 08:18–10:07, 5,511/h. Frozen as `data/llm/premise-v5.parquet` + `.json` (benchmarks.md, "premise v5 full run").
- New `llm_outputs.premise_rows`: splits the stored joined lines back into fields so `premise_measures` measures a full run with the benchmark code (test added; 71 tests pass, ruff passes). At full scale v3 → v5: comedies with a comedy kind 27% → 61%, distinct kinds 34% → 47%, non-comedies with a comedy kind 193 → 685 of 6,689, bare comedy kinds 433 → 783 (F16 updated).
- B8 `llm_embedding_style_v5` added (weights v12): B7's blocks and weights on `premise-v5.parquet`. Movie documents identical to B7's. Co-rating 3.892 (B7 3.883; paired +0.009, −0.087 to +0.108); year-matched 1.848 (1.795; +0.052, +0.018 to +0.091, seed means +0.021); dev recall@20 0.643 (0.714; −0.071, −0.259 to +0.078); 19 of 28 pairs move, both ways (eval-runs E15).
- Next: the user's spot-check of B8.

### 2026-12-22 (docs: how block vectors are made and what `Combined` holds)

- pipeline.md, "How weights and vectors become similarities": added a plain-language intro to the three kinds of block vector, the missing `style` row, a B7 worked example (blocks, texts, 384 + 384 + 384 + 2 = 1,154 dims, 63 films without a style), and a table of each `Combined` field's readers (`weights` is read only by tests) plus the row-order rule `knn` relies on. Line references refreshed; weights.yaml version corrected to 11; the "B-style variants are not affected" claim corrected, since B7's style block misses 63 films.
- Correction, same day: the first version of the B7 example showed the premise line at the top of B7's movie document. It isn't there: B7's `movie_doc` doesn't set `premise: true` (checked in `data/features/llm_embedding_style/movie_docs.parquet`); only B5 does. Fixed in pipeline.md.

### 2026-12-22 (step 3: premise v5 benchmarked)

- Premise v5 (`bc0b951adfc97826`): no "body-swap comedy" example; kind asks for subject and, for comedies, the kind of comedy. Benchmarked with the user's approval (benchmarks.md, llm-findings F16).
- Comedies with a comedy kind 11 of 15 and 18 of 36 (v4: 10, 16); bare comedy kinds 3 and 10 (v4: 5, 14); Everything Everywhere and Back to the Future keep "multiverse" and "time travel". Non-comedies tagged "black comedy" rise to 11 of 64 random.
- New measures `comedy_kind_bare` and `kind_example_echo`. 70 tests and ruff pass.
- Next: the user decides on the v5 full run (about 1.8 h in the user's terminal; B7's input is frozen); then B8 (B7's weights on v5) against B7.

### 2026-12-21 (end of session 2: where to resume)

Nothing is running. All work is committed by the user (`3492f64` "premise v4"), except this entry. 69 tests, ruff and `moviegraph prompts` pass.

State of the evidence:
- **Working base:** B7 `llm_embedding_style`, about 36 of 47 right (E13), co-rating 3.883 and year-matched 1.795 (E12). Latest run `20261221-204012-llm_embedding_style`.
- **The style block's gain is real but may be partly country** (B7a ablation, same-country share 85.3% to 88.9%; llm-findings T12).
- **Must-include pairs, dev split** (E14): recall@20 A 0.21, B3 0.43, B6 0.68, B7 0.71. B7 gains movement pairs, loses premise pairs. The test split has not been scored and should stay unscored until the step 3 pick.
- **Premise v4** (F15) gives comedies a comedy kind twice as often, but drops the subject from the kind and copies the "body-swap comedy" example. Not run in full.

**Hazard, fixed:** the v3 output is frozen as `data/llm/premise-v3.parquet` (record `premise-v3.json`), and B7 and B7a read it (`premise_file`, weights v11). Both rebuild identically (500,000 rows, same order, score difference 0.0), and B7's run record (`20261221-210244-llm_embedding_style`) has the v3 fingerprint. A premise full run can now overwrite `premise.parquet` safely.

Next session, in order:
1. ~~Freeze the v3 output~~: done (see above).
2. Write premise v5: drop the "body-swap comedy" example; ask kind for both the subject and, for comedies, the kind of comedy. Run the two benchmarks (`benchmark --prompt premise --spotcheck`, then `--n 100`; about 2 minutes; the user approves first). Compare v3, v4 and v5 in `bench-report`: comedy kind share, non-comedies, forbidden words, example echo, and whether Everything Everywhere and Back to the Future keep "multiverse" and "time-travel".
3. If v5 is clean, the user runs `uv run moviegraph llm-job premise --hours 2.5` from `pipeline/` (about 1.8 h), then a B8 variant on it is scored: `features`, `similars`, `evals`, `co-rating-ci` plain and `--year-matched` against B7, and `moviegraph pairs ... --baseline llm_embedding_style` (dev split).
4. The genre-overlap re-rank (the user's fix 3), judged the same way.
5. Then the step 3 pick with the user: score the test split once, set `active_variant`, update the contract's `block_scores`, record the decision in spec.md (ask first).

Open user decisions: whether the co-rating gate should use the year-matched score; whether to keep the spec's sentence on the browser re-rank formula.

Known issues are listed in the previous end-of-session entry below; new since then: director credits need hand exclusions (`similars.director_ignore`), Bicycle Thieves' neorealist neighbours (Umberto D., Rome, Open City) are not in the catalog.

### 2026-12-21 (step 3: premise v4 benchmarked)

- Premise v4 (`17a6537c3d10e9e3`): `kind` must name the kind of comedy for comedies. Benchmarked with the user's approval on 50 spot-check and 100 random films (benchmarks.md, llm-findings F15).
- Comedies with a comedy kind: 5 to 10 of 15 (spot-check), 10 to 16 of 36 (random); non-comedies with one: 0 and 2 to 7 of 64.
- But the kind loses its subject and copies the "body-swap comedy" example (Everything Everywhere, Back to the Future). Proposed: v5 before any full run.
- New measures `comedies`, `comedy_kind_share`, `comedy_kind_noncomedy` (`premise_measures`, bench-report passes the catalog's comedies). `FORBIDDEN` no longer counts "black comedy"; recounted for every run (only v4 changed). 69 tests and ruff pass.

### 2026-12-21 (step 3: must-include pairs filled and scored)

- The user asked Claude to fill the pair set: 58 pairs, 26 from the user's B6 and B7 reviews and 32 chosen by Claude without looking at the variants' lists (`origin` column). 28 dev, 30 test, split by source film.
- New: `evals/metrics/pairs.py` (resolve, ranks, recall, paired bootstrap over source films), `evals/run.py` `resolve_pairs` and `pair_eval`, command `moviegraph pairs` (`--resolve`, `--split dev|test|all`). 2 new tests; 67 tests and ruff pass. All 58 pairs resolve; none in the same series.
- Dev split, recall@20: A 0.21, B3 0.43, B6 0.68, B7 0.71 (B7 minus B6 within noise). On the Claude pairs B6 leads (0.62 against 0.50); on the user pairs B7 (1.00 against 0.75), and those were mostly picked from B7's praised lists. B7 gains movement pairs and loses premise pairs (eval-runs E14).
- Next: premise v4 (comedy kind in the style), judged on the dev pairs and co-rating; then the re-rank.

### 2026-12-21 (step 3: director exclusions, pair template, B7 as working base)

- The user agreed with Claude's recommendations: B7 is the working base for experiments (journal only; `active_variant` and the spec entry wait for the step 3 pick); the must-include-pairs evaluation comes before premise v4 and the re-rank.
- `similars.director_ignore` (weights v10): Sin City/Tarantino and The Greatest Story Ever Told/Lean no longer count as same-director (`knn.py` `drop_ignored_directors`, used by `similars` and `evals`). B7 rerun `20261221-204012-llm_embedding_style`: scores identical; Pulp Fiction → Sin City stays #1 but is no longer flagged. New test; 65 tests and ruff pass.
- Pair template `pipeline/evals/datasets/must_include_pairs.csv` with the user's three examples (Arrival → Contact, The Godfather → Goodfellas, Groundhog Day → Palm Springs); columns and split rule in `evals/datasets/README.md`.

### 2026-12-21 (step 3: user's spot-check of B7, director row leaves out the main list)

- The user's review of B7: about 36 of 47 right, the best so far (B6: 34). Gains on Arrival, Blade Runner, 2001, Breathless, Schindler's List, A Separation; comedy lists lose their kind of humour (Dr. Strangelove, Groundhog Day, Everything Everywhere, City Lights). Full record: eval-runs E13.
- **Fixed:** the director row no longer repeats the main list (`director_row(exclude=...)`, the top 20). 0 repeats over the 48 spot-check rows. New test; 64 tests and ruff pass. B7 rerun for the report (`20261221-200717-llm_embedding_style`, same scores).
- **Not fixed, needs the user:** "primary director only". Wikidata has no qualifiers on Sin City's or Greatest Story's credits; a first-listed rule drops 975 real co-director pairs (Delicatessen, the Coens, Airplane!), so it was reverted.
- Metropolis's silent films are in its list (Sunrise #20, Nosferatu #29), below the report's top 5; Bicycle Thieves' neorealist films are not in the catalog.

### 2026-12-21 (step 3: premise v3 full run, B7 scored)

- The user ran premise v3 in full: 10,000 of 10,000 films, 0 failed, 17:34–19:23 at 5,505/h (benchmarks.md). Style named for 99.4%, 91% of them a country or region.
- B7 (style block 0.10): co-rating 3.883, +0.208 over B3 (+0.106 to +0.307); year-matched 1.795, +0.065 (+0.026 to +0.102). Same-country share 88.9%.
- Ablation B7a (`llm_embedding_premise_v3`, weights v9): the v3 premise without style scores 3.656, level with B6. The gain is the style block's (+0.227, +0.098 year-matched).
- By eye, the target films get movement neighbours back (Breathless, A Separation, Bicycle Thieves); Metropolis still has no silent films, City of God has one Brazilian film.
- Recorded: eval-runs E12 and rows, llm-findings F14 update and T12 (country shortcut), benchmarks "premise v3 full run".
- Next: the user's spot-check of B7.

### 2026-12-21 (step 3: style block and B7 ready for the premise v3 run)

- The user agreed: run v3 in full, with style as its own block.
- `data/llm/premise.parquet` (v2) was copied to `premise-v2.parquet`, with a record `premise-v2.json` (fingerprint `8b011005502dc321`, queue `f66a066dd094dccf`).
  - B5 and B6 now read the copy (`premise_file: premise-v2.parquet`, weights v8), and their run records take the fingerprint from it.
  - Check: B6 rebuilt from the copy gives identical similars (500,000 rows, score difference 0.0).
- New `style` block (`features/blocks.py` `style_block`): the v3 style alone, with "none" films left out. `premise_block` cuts the style off the line.
- New variant B7 `llm_embedding_style`: movie_doc 0.60, premise 0.25, style 0.10, era 0.05, cap 2.
- 63 tests, ruff and `moviegraph prompts` pass.
- Next: the user runs `uv run moviegraph llm-job premise --hours 2.5` from `pipeline/` (about 1.9 h; v3 queues every film again), then Claude scores B7 against B6: co-rating plain and year-matched, same-country share, and the target films (Breathless, Bicycle Thieves, Metropolis, A Separation, City of God).

### 2026-12-21 (step 3: premise v3 with a style field, benchmarked)

- The user chose option 2: a style and origin field in the premise prompt. Wrote v3 (`262333ea00e1c6fc`): `structure` is replaced by `style` (movement, school or national tradition, "none" by default; the only field allowed to name a country or period), and the title is forbidden. Style examples describe no spot-check film (T9).
- Code:
  - `postprocess` appends "Style: <style>." unless the answer is "none".
  - `premise_measures` gains style measures (named share, distinct share, example echo, title words) and leaves style out of the forbidden-word count.
  - `bench-report` takes columns from every row, so v2 and v3 runs share one table.
  - 61 tests, ruff and `moviegraph prompts` pass.
- Ran both benchmarks with approval ([benchmarks.md](benchmarks.md), [llm-findings.md](llm-findings.md) F14). 150 of 150 answers are valid.
  - **Target films get the right movement:** Breathless "French New Wave", Bicycle Thieves "Italian Neorealism", Metropolis "German Expressionist", A Separation "Iranian New Wave".
  - **But "none" is ignored:** 98–100% of films get a style, and 95% name a country or region (half "American" or "Hollywood"). Movement names are applied by country (Amélie and District 13 "French New Wave").
- Proposed, waiting on the user: run v3 in full (about 1.9 h, user's terminal), but split style into its own small block instead of embedding it in the premise line. Its weight then caps the country pull. Measure same-country share and spot-check the target films.

### 2026-12-21 (step 3: user's spot-check of B6, director row fixed)

- The user reviewed B6's spot-check ([eval-runs.md](eval-runs.md) E11). About 34 of 47 lists are right, the best so far (no-title capped: 28; C: 17).
  - The premise block fixed time loops, multiverse, sci-fi horror, noir, epics and Die Hard-style premises.
  - It lost film movement and origin: Breathless, City of God, A Separation, Bicycle Thieves, Metropolis, Amélie.
- Claude's checks of the review's claims:
  - **Title leak:** not from the premise line. It comes from character and place names in the plot ("Amélie" 20 times, "Metropolis" the city), and it was already there in earlier runs, so a prompt rule won't fix it.
  - **Se7en and Zodiac:** in the catalog, but scored just under #50.
  - **Catalog limits:** 7 Iranian films, 5 Italian ones from 1943–55, 20 silent films.
- **Fixed:** the spot-check's "More from this director" row is now built from the catalog by score (`similarity/knn.py` `director_row`, as the spec decided), not from the 50 candidates. 48 of 50 titles have a row, against 28. New test; 60 tests and ruff pass. B6 was rerun to rebuild its report (`20261221-163026-llm_embedding_premise_block`, same scores).
- Next fix waiting on the user's choice: a style/origin line in premise v3 (prompt, benchmark, then a 1.8 h full run), or cheaper tries first (the country block, masking the film's own title in its document).

### 2026-12-21 (step 3: premise full run, B5 and B6 scored)

- The user ran `llm-job premise --hours 2.5`: 10,000 of 10,000 films done, 0 failed, 1.8 hours at 5,563 films/hour ([benchmarks.md](benchmarks.md), "premise full run").
- Scored B5 (premise in the document) and B6 (premise as a 0.30 block), and ran `co-rating-ci` plain and year-matched against B3 ([eval-runs.md](eval-runs.md) E10).
  - Year-matched: B5 −0.095 and B6 −0.050 against B3, both outside noise. Plain: B5 −0.144, and B6 −0.048 (within noise).
  - Genre coherence: B6 0.946, the best of the three; B5 0.929.
  - Same-country share falls slightly (87.6% → 85%), so the nationality words in the premise lines (T11) show no measurable pull.
- By eye, on 10 flagged titles: Arrival (Contact, Close Encounters), Pulp Fiction (Reservoir Dogs, True Romance), Mad Max (The Book of Eli, The Postman) and Groundhog Day (Palm Springs, 50 First Dates, About Time) improve. A Separation and Amélie are unchanged. Everything Everywhere in B5 swaps family films for multiverse superhero films.
- Co-rating and the eye disagree again, so the user's spot-check decides. Claude recommends reviewing B6 first: `data/runs/20261221-162216-llm_embedding_premise_block/spotcheck.md` (B5: `20261221-162155-llm_embedding_premise`).

### 2026-12-21 (code walkthrough: weights, vectors and similarity scores)

- At the user's request, added the section "How weights and vectors become similarities" to [pipeline.md](pipeline.md#how-weights-and-vectors-become-similarities), with line references. It covers block builders, embeddings and caching, combine, kNN, block scores and the browser re-rank. Linked from pipeline.md's Combine and Step 3 paragraphs and from CLAUDE.md.
- Found while writing it: "the score is the weighted sum of block cosines" (spec, CLAUDE.md, pipeline.md) holds only when both films have every block.
  - The exact score is Σ √(p_ib · p_jb) · cos_b, with per-film redistributed weights. New test: `test_score_with_a_missing_block_uses_both_films_weights`.
  - In A, only 5,552 of 10,000 films have all seven blocks, and 38% of stored pairs have both films complete. On the other pairs, Σ w · cos is off by 0.074 on average.
- **Consequence for the site:** `web/lib/reweight.ts` uses Σ w · cos with a missing block scored as 0. So at default sliders it doesn't reproduce the pipeline's list for A or C.
  - A simulation on A's stored candidates keeps 14.1 of the top 20 on average. B through B5 are unaffected (every film has their blocks).
  - Measured with a scratch script, so not yet evidence: it needs a repo measure.
  - The fix needs per-block presence flags in the published JSON (a contract change). Open; it matters only if A or C wins.
- spec.md's Combination paragraph stated the same claim without the condition. With the user's approval, the condition and the exact formula were added. The read-only flag was cleared for the edit and set again. The paragraph also says the browser re-rank must use the same formula.
- Also noted in the walkthrough: after SVD, the director and cast cosines can be negative (down to −0.67 in A), and the era block averages 0.97 across stored pairs, so it barely separates films.

### 2026-12-21 (step 3: premise v2 benchmark)

- The 2026-12-21 work was committed by the user.
- With the user's approval, ran `benchmark --prompt premise --spotcheck` and `--n 100` ([benchmarks.md](benchmarks.md), [llm-findings.md](llm-findings.md) F13).
  - 150 of 150 answers are valid, at 5,539 films/hour, so the full run takes about 1.8 hours.
- Fixed:
  - No premise copies its example. Groundhog Day now has its own sentence.
  - "Nonlinear" fell from 74% to 38% of spot-check films, and from 42% to 22% of random ones.
- Not fixed:
  - About 12 of the 20 spot-check answers other than "linear" are still wrong.
  - Forbidden nationality and war words: 7 of 50 and 6 of 100. Some are the premise itself (Nazi, Black in Get Out), most are leaks ("Brazilian slum", "Scottish clan leader").
- **User's decision:** leave `structure` out of the joined line, and accept the nationality words as a known limitation (llm-findings T11).
  - Done in `jobs/premise.py` `postprocess`, before the full run, because the queue stores only the joined line. The prompt is unchanged (v2, `8b011005502dc321`).
  - The test was updated, and an empty-tone case added. 58 tests, ruff and `moviegraph prompts` pass.
  - `same_country_share` in B5 and B6 will show whether the nationality words pull lists toward one country.

### 2026-12-21 (end of session: where to resume)

Nothing is running. Nothing from 2026-12-21 is committed (pipeline code, tests, configs `weights.yaml` v7 and `models.yaml`, contracts, `spec.md`, all docs; new untracked files: `llm/jobs/premise.py`, `llm/prompts/premise.md` and `.schema.json`, `web/package-lock.json`). 58 tests, ruff and `moviegraph prompts` pass.

State of the evidence:
- **Best lists, by the user:** `llm_embedding_notitle_cap` (no title, cap 2), about 28 of 47 right.
- **Base for the next step:** `llm_embedding_noyear_era` (B3: no title, no year, era 0.05, cap 2). By Claude's reading it removes the year pull. It has not been reviewed by the user.
- **Still failing:** premise, tone and structure (Arrival, Eternal Sunshine, Everything Everywhere, Pulp Fiction, Groundhog Day partly), cast or country identity (Everything Everywhere, A Separation, City of God, Amélie), single bad picks (Barbie under Pan's Labyrinth).
- **Measure validity:** co-rating rewards the release year alone (2.15× random for same-year random pairs). Every eval now also reports `co_rating_vs_year_matched`. The gate is unchanged.

Next session, in order:
1. Commit the 2026-12-21 work (ask first).
2. Run the `premise` v2 benchmarks (`benchmark --prompt premise --spotcheck`, then `--n 100`; about 2 minutes, ask first). Compare with v1 in `bench-report`: "nonlinear" share, forbidden words, example echo. If v2 is clean, record it in benchmarks.md and llm-findings.md.
3. The user runs `uv run moviegraph llm-job premise --hours 2.5` from `pipeline/` in their own terminal (~2 h at 5,100 films/hour).
4. Score B5 and B6 (`features`, `similars`, `evals`), then `co-rating-ci ... --year-matched --baseline llm_embedding_noyear_era`. Give the user the better one's spot-check.
5. Then the user's fix 3: a small genre and keyword overlap term in a re-rank, for single bad picks.
6. Pick the winner and cap setting with the user; set `active_variant`, update the contract's `block_scores` (it lists only A's seven blocks), record the decision in spec.md (ask first).

Known issues, not blocking:
- Web CI fails before and after this work: `npm run typecheck` (`lib/cdn.ts` passes `next` to `fetch` without Next.js types loaded) and `npm run check:contracts` (default Ajv can't load the draft 2020-12 meta-schema; `ajv/dist/2020` validates the sample).
- Series grouping misses spin-offs (the Ewok films under Star Wars).
- Director credits include guest and uncredited directors; Wikidata marks neither (eval-runs E13). Known cases are listed by hand in `similars.director_ignore`; others may exist.
- Biopics about the director (Chaplin, Hitchcock) sit in the main list.
- Premise lines still carry some nationality and war words (llm-findings T11); accepted for now.
- The browser re-rank (`reweight.ts`) doesn't reproduce the pipeline's ranking when a film misses a block (pipeline.md, "How weights and vectors become similarities", step 5). This matters for A and C, not for B–B5.
- ~~The spot-check's "More from this director" line lists same-director candidates~~: fixed 2026-12-21. `director_row` builds it from the catalog. The publish writer that uses it for the site is not written yet.

### 2026-12-21 (step 3: premise v1 benchmark)

- With the user's approval, ran `benchmark --prompt premise --spotcheck` and `--n 100` ([benchmarks.md](benchmarks.md), [llm-findings.md](llm-findings.md) F12): 150 of 150 valid, 5,094 films/hour, so the full run takes about 2 hours.
- `kind` is specific and names what the spot-check missed (time loop, multiverse, memory erasure, first contact). `structure` says "nonlinear" for 74% of spot-check films. 5 of 50 answers echo the prompt's examples (Groundhog Day word for word), and 6 of 50 use a forbidden nationality or war word.
- New measures `premise_measures` in `evals/metrics/llm_outputs.py`; `bench-report` reports them. 58 tests pass.
- Prompt v2 written (`8b011005502dc321`): examples that describe no spot-check film, "linear" as the default structure, and how to drop a nationality. Not run yet; v1 will not get a full run.

### 2026-12-21 (step 3: user's review of B without title; year pull; premise job built)

- The user reviewed `llm_embedding_notitle_cap`. About 28 of 47 lists are right (C: 17); title leakage is mostly gone, and the cap works.
- New problems the user found: lists filled from one release year; cast or country identity over genre; premise, tone and structure missed (Arrival got worse). The user's fixes, in order: strip the year, embed premise and tone, re-rank with a genre and keyword term. Full review in [eval-runs.md](eval-runs.md) E9.
- Checked against the data:
  - Year pull confirmed: 14.1% of top-10 pairs from the same year (plot_only 2.6%, random 2.2%).
  - **Co-rating itself rewards the year:** random pairs that only share a release year score 2.15× random.
  - New measures: `co_rating_vs_year_matched` in every eval (random partners within 2 years; same-year random pairs then score 1.07×), `co-rating-ci --year-matched`, and same-year and same-country shares.
  - The ranking holds on the year-matched score, and B without title still leads (1.99).
- New switches `year` and `cast` (weights v6):
  - B2 (no year) removes the year pull (2.9%) but loses 0.30 year-matched.
  - B3 (plus era 0.05) wins back 0.09 and, by eye, fixes the year lists (Groundhog Day → Palm Springs first).
  - B4 (no cast) does not fix Everything Everywhere and costs the most, so it is dropped.
- `premise` job built (prompt v1, `premise_model` = llama3.1:latest), with the `premise` block and the document's `premise: true` switch. New variants B5 and B6 (weights v7). `benchmark --spotcheck` runs on the 50 spot-check films. 57 tests pass; ruff and `moviegraph prompts` pass.
- No LLM was called (agreed 2026-12-20: report each LLM command first).

### 2026-12-21 (step 3: fixes for the spot-check failures)

- The user approved: fix variants, and a director cap in the spec.
- Code (weights v5):
  - Movie-document switches `title` and `people`. Documents are now written per variant to `data/features/<variant>/movie_docs.parquet`.
  - New `country` block.
  - `same_director` column and `similars.director_cap` in similars; any `similars` setting can be overridden per variant.
  - Same-director measures in every `evals` run.
  - The spot-check lists "More from this director".
  - 52 tests pass; ruff passes.
- Spec (read-only flag cleared and restored) and contracts updated together:
  - Spec: a "More from this director" row built from the catalog like "Same series", plus the optional cap, decided 2026-12-21.
  - Contracts: `movies.director_qids` and `similar_movies.same_director` (`schema.sql`); `more_from_director`, `director_cap` and the candidates' `same_director` (`movie.schema.json`, sample, `types.ts`); `reweight.ts` applies the cap after re-weighting.
  - The publish writer is still a stub, so no writer changed.
- Results in [eval-runs.md](eval-runs.md) E8:
  - Title out: +0.84 in B (4.26×, best so far), +0.16 in C.
  - People line out: −0.37. Country: +0.13. Era 0.10: no change.
  - Cap: −0.36 in C, −0.08 in B.
  - By Claude's reading, B without title fixes most of the flagged genre and theme lists. The capped C fills its lists with weak picks.
- Web checks fail before and after these changes, so they predate them:
  - `npm run typecheck`: `lib/cdn.ts` passes `next` to `fetch`, but no Next.js types are loaded.
  - `npm run check:contracts`: the script's default Ajv build can't load the draft 2020-12 meta-schema.
  - The new sample validates with Ajv 2020. `npm install` was run here for the first time (`web/package-lock.json` is new and untracked).
- Found: the Ewok films are outside Star Wars' series group.

### 2026-12-21 (step 3: user's spot-check of C fails about half the lists)

- The user reviewed C's spot-check: 17 lists good, 9 dominated by the director, 5 acceptable, the rest bad. Full review and checks in [eval-runs.md](eval-runs.md) E7.
- Checked against the data:
  - Director dominance is real (18.3% of C's top-10 pairs share a director; A 13.3%, B-base 3.6%). C counts the director twice: in the movie document's text and in the director block.
  - Thin metadata is not: the flagged films have normal plot and summary lengths. They have coarse genres (2 top-level genres) and no country signal.
  - A Separation has no Farhadi neighbours because no other Farhadi film is in the catalog.
- Co-rating rewards director grouping, so E6's confirmed lead for C does not settle the choice. No winner yet.

### 2026-12-21 (step 3: co-rating uncertainty)

- New `moviegraph co-rating-ci <variants> --baseline X`: co-rating for random-pair seeds 0–19, a bootstrap over source films, and paired differences from the baseline. Measures in `evals/metrics/similars.py`, one new test; 49 tests pass, ruff passes. `co_rating` itself is unchanged (same scores).
- Ran it on all six variants against A ([eval-runs.md](eval-runs.md) E6): the seed SD is 0.016–0.033; the bootstrap 95% interval is about ±0.1.
- **C beats A:** +0.163, paired 95% interval +0.065 to +0.257 (above 0 in 99.8% of resamples). B-base ties A (−0.009, −0.114 to +0.104). B and `hand_built_exact` are clearly below A. E2's 0.01–0.03 differences are noise.
- The recommendation stays C; the user's spot-check review is next.

### 2026-12-21 (step 3: variants B, B-base and C scored)

- Ran `features`, `similars` and `evals` for the three LLM variants here (weights v4): B 1 min 14 s, B-base 2 min, C 16 s (all cached).
- Movie documents: mean 967 tokens, 9,652 of 10,000 (97%) cut at 512 tokens, at the end of the plot.

  | Run | Variant | Co-rating × random | Genre coherence | Coverage |
  | --- | --- | --- | --- | --- |
  | `20261221-082346-hybrid` | C | **3.865** | 0.999 | 1.000 |
  | `20261220-141502-hand_built` | A | 3.700 | 0.999 | 1.000 |
  | `20261221-082330-llm_embedding_base` | B-base | 3.691 | 0.900 | 1.000 |
  | `20261221-082125-llm_embedding` | B | 3.420 | 0.847 | 1.000 |

- All three pass the gate. The lists differ far more than the scores: A and B-base share 0.8 of 10 top films, A and C share 3.2.
- Spot-check by eye: C fixes A's weak Breathless and Singin' in the Rain lists and gives five Ghibli films for Spirited Away. B matches title words (Mad Max: Fury Road → *Fury*, *Max Payne*). Written up in [eval-runs.md](eval-runs.md) E5 and [llm-findings.md](llm-findings.md) F11.
- Recommendation: C. Still to do: the user's spot-check review (`data/runs/20261221-082346-hybrid/spotcheck.md`), then `active_variant` and the spec.md decision (ask first). The seed-sensitivity check would show whether the 0.165 lead over A is outside noise.

### 2026-12-20 (end of day: where to resume)

Stopped after the reception summaries. Nothing is running. Docs changes since commit `e13e502` (benchmarks.md, llm-findings.md F10, journal, pipeline.md status) are not committed yet.

Next session, in order:
1. Commit the docs changes (ask first).
2. Score the LLM variants, each with `uv run moviegraph features --variant X`, then `similars`, then `evals` (from `pipeline/`): `llm_embedding` (B), `llm_embedding_base` (B on bge-base, comparison only), `hybrid` (C). The `features` log reports how many movie documents are cut at 512 tokens; record that.
3. Add each run to [eval-runs.md](eval-runs.md) and compare with A (`hand_built`: co-rating 3.70× random, genre coherence 0.999).
4. Checks that need no GPU: co-rating seed sensitivity (rescore with other random-pair seeds for error bars) and a themes ablation (A with themes weight 0, for F5).
5. Optional: B with and without the "Critics:" line (Q5), to measure what the summaries add.
6. Recommend a winner; the user reviews its spot-check, then set `active_variant` and record the decision in spec.md (read-only: ask first). That closes step 3.

### 2026-12-20 (reception summaries done)

- The user ran `llm-job reception_summary --hours 2`: 16:45 → 18:11, 5,924 films/hour, 8,545 done, 1 failed (*Street Fighter II: The Animated Movie*, empty after postprocessing on both tries). Output in `data/llm/reception_summary.parquet`.
- Checked the output: one row per film, no nulls, 15–129 words (mean 74.7). The automatic measures match the v5 samples except generic filler (9.9% against 5–7 in 100). Recorded in [benchmarks.md](benchmarks.md) and [llm-findings.md](llm-findings.md) F10.

### 2026-12-20 (pipeline overview doc)

- New [pipeline.md](pipeline.md) explains every stage from ingest to the Next.js site, with a diagram ([img/pipeline.svg](img/pipeline.svg)) and a table of what is built and what is still a stub. Linked from `CLAUDE.md` and README.

### 2026-12-20 (all benchmarks documented)

- The user asked for every benchmark to be documented.
- [benchmarks.md](benchmarks.md) gains three things:
  - An index of every LLM measurement.
  - The full themes run as a production benchmark: 1 h 30 min, 6,694 films/hour, 48% faster than the sample benchmark's estimate, 0 failures.
  - The 2026-12-19 Ollama speed check, marked as weak evidence because its command was not kept.
- New [eval-runs.md](eval-runs.md) records all 7 similarity eval runs: what changed between each, every score and four findings (E1–E4). Writing it up, I found that co-rating *rose* slightly when same-series films were left out, so leaving them out has no measured cost.
- Two record-keeping gaps were found and fixed for future runs:
  - Adding Ghibli to `series_ignore` changed `weights.yaml` without a version bump, so runs now also store a SHA-256 of each config file.
  - The `hand_built` runs did not record that they used LLM themes; `run.json` now lists the prompt fingerprint and Ollama tag for each LLM-built block, and the writer-style model.
- `CLAUDE.md` and README link eval-runs.md. 48 tests pass; ruff passes.

### 2026-12-20 (LLM: noise runs and qwen on v5)

- Ran three more llama runs and one qwen run on reception_summary v5, the same 100 films ([benchmarks.md](benchmarks.md), [llm-findings.md](llm-findings.md) F6, F7, F9).
- **Noise:** across 4 identical llama runs, unsupported pacing came out at 19, 30, 29 and 25 (SD 5.0). Single-run differences under ~10 in 100 are noise.
- **Correction:** the reported "~45% fewer unsupported pacing claims in v5" rested on its best run. v5 averages 25.8 against v2's single 34: plausibly better, not established. The drop in quoting (53–63 against 72–78) holds.
- **qwen on v5:** 47% source words, 58 unsupported pacing claims, 22 generic filler. Better than its v2 run, still far behind llama. The `summary_model` choice is unchanged.

### 2026-12-20 (LLM research record)

- The user asked for research-grade documentation of every LLM finding. New [llm-findings.md](llm-findings.md) holds:
  - F1–F9: numbered findings, each with a status, its evidence and caveats.
  - The setup shared by all runs, including model digests and quantization.
  - Definitions of the automatic measures and their blind spots.
  - Threats to validity (T1–T8), and open questions with planned experiments (Q1–Q7).
  - The exact text and fingerprint of every prompt version. v2–v4 of `reception_summary` were never committed, so that table is their only record.
- The measures moved from throwaway scripts into `pipeline/evals/metrics/llm_outputs.py`. New `moviegraph bench-report` recomputes them from the saved run files and reproduces every number in benchmarks.md.
- Benchmark files now also record the prompt fingerprint, decoding settings, seed, Ollama version, model digest and quantization (`OllamaClient.server_info`).
- `CLAUDE.md` now says to record every LLM observation in llm-findings.md the day it is made; README links it. 47 tests pass; ruff passes.
- Not yet run: run-to-run variance (Q1) and qwen on prompt v5 (Q2), both cheap (~1 min a run).

### 2026-12-20 (step 3: reception_summary benchmark)

- The user chose `llama3.1:latest` as `summary_model` (prompt v5, fingerprint `79970d740c9509c8`).
- 100 films each, details in [benchmarks.md](benchmarks.md). Both models produce valid output at ~5,100–5,800 films/hour. `llama3.1` stays closer to the source (69% vs 44% of content words appear in the Reception text), and makes about half as many pacing claims with no support in the text (34 vs 65).
- Prompt iterated on llama: v3 and v4 led the model to write "pacing was not mentioned"; v5 ("describe the film as critics saw it ... as far as the text discusses them") cut unsupported pacing claims to 19. Postprocess now drops such sentences and trims a last sentence cut off by `max_tokens`. 46 tests pass; ruff passes.

### 2026-12-20 (step 3: code for reception summaries and movie documents)

- `reception_summary` job: queues the 8,546 films with `has_reception` (Reception ≥ 100 words), most popular first; output `data/llm/reception_summary.parquet`. Prompt v2 adds "ratings" to what to ignore and asks for the summary alone; postprocess drops a "Here is a summary...:" preamble anyway. `benchmark` now also reports mean words for text prompts.
- Movie documents (`features/movie_docs.py` → `data/features/movie_docs.parquet`, columns as in the `movie_docs` contract minus the embedding): title and year, Wikidata genre labels (up to 8, "heist film" → "heist"), director, writers, top-5 cast, LLM themes, reception summary, plot. The plot goes last because bge reads 512 tokens at most, so truncation only cuts the end of the plot; the `features` log reports how many documents are cut. Films without a summary get a document without one (spec).
- `weights.yaml` v4: variant C's director block had no `min_films`/`svd_dims`, so it would have used the exact space that lost on 2026-12-20; it now uses A's settings (min 2 films, SVD 64), and writer style excludes the film itself. New `llm_embedding_base` (B on `bge_base`), the spec's larger comparison; search stays on `bge_small`.
- 44 tests pass; ruff and `moviegraph prompts` pass.

### 2026-12-20 (step 2 done)

- The user reviewed the spot-check of run `20261220-141502-hand_built` and judged it good: milestone 2's exit check passes. Baseline for milestone 3: variant A (`hand_built`), co-rating 3.70× random, genre coherence 0.999.

### 2026-12-20 (step 2: no-SVD experiment for director and cast)

- New variant `hand_built_exact` in `weights.yaml` (v3): variant A with `svd_dims: null` for director (1,886 dims) and cast (3,909 dims). Run `20261220-144146-hand_built_exact`: co-rating **3.418×** vs 3.700× with SVD 64; genre coherence 0.999, coverage 1.000 unchanged. Top-10 lists share 7.2 of 10 films with `hand_built`.
- Why it is worse: in the exact space two films score above 0 only if they share a person, so the director and cast blocks contribute little to the top 10 (mean top-10 cast score 0.158 → 0.017, director 0.22 → 0.13). SVD gives partial credit to people who work in the same circles, and MovieLens users reward that. Spot-check lists barely move (Breathless and Singin' in the Rain still weak).
- Decision: keep SVD 64 in `hand_built`; `hand_built_exact` stays in the config as the recorded experiment.
- `id_tfidf_block` passes `lowercase=False`, which silences the sklearn "Upper case characters" warning (no change in output). 42 tests pass; ruff passes.

### 2026-12-20 (step 2: variant A scored, exit check passed)

- Themes run finished in the user's terminal: 10,000 of 10,000 films, 6–12 themes each (mean 10.7), 12,531 distinct themes, 4,904 on ≥ 2 films. Most common: redemption (3,415), self discovery, deception, betrayal, revenge. Near-synonyms stay separate ("revenge" 1,802 / "vengeance" 1,341); a merge list is a cheap fix if the block needs it.
- `features --variant hand_built` block coverage: plot 10,000; genre 9,637; themes 10,000 (SVD 128 keeps 34% of variance); director 7,835 (1,886 IDs, SVD 64 keeps 14%); writer style 6,865 (69%); cast 8,698 (3,909 IDs, SVD 64 keeps 7%); era 10,000.
- Run `20261220-141502-hand_built` vs baseline `20261220-103623-plot_only`:

  | Metric | plot_only | hand_built | Threshold |
  | --- | --- | --- | --- |
  | co_rating_vs_random | 2.577 | **3.700** | ≥ 3.0 |
  | genre_coherence | 0.802 | 0.999 | ≥ 0.8 |
  | coverage | 1.000 | 1.000 | ≥ 0.99 |

- Exit check passed (3.70× > 2.58×), and co-rating now passes the spec's 3.0 gate too. Genre coherence near 1 is partly circular: the genre block (weight 0.15) is built from the same top-level genres the metric checks.
- Spot-check by eye (first pass): directors now group (Kurosawa, Hitchcock, Chaplin, Ghibli for Spirited Away); weaker lists: Breathless (Pulp Fiction, The Hate U Give), Singin' in the Rain (Sex and the City). User review pending.
- Harmless sklearn warning "Upper case characters found in vocabulary" on director/cast: with a callable analyzer no lowercasing happens; silenced later the same day.

### 2026-12-20 (step 2: themes model chosen)

- The user chose `llama3.1:latest` for themes. Set as a new key `themes_model` in `models.yaml` (not `summary_model`, which also drives reception summaries and cluster names, not benchmarked yet); `themes` prompt v2 (fingerprint `4c22dc7fa6f91fe6`) points at it, text unchanged. `docs/benchmarks.md` records the decision.
- Themes job now treats hyphens as spaces ("self-discovery" = "self discovery"), since the benchmark showed both spellings; done before the full run, so no stored output changes.
- New doc [benchmarks.md](benchmarks.md): setup, commands, results and decision for each LLM benchmark (aggregates and short quotes only; per-film outputs stay out of git). Linked from the README and `CLAUDE.md`.
- 42 tests pass; ruff and `moviegraph prompts` pass. Not committed yet.

### 2026-12-20 (step 2: themes benchmark)

- Ollama 0.40.25 up with `llama3.1:latest` and `qwen3:8b` (the user checked `/api/tags`).
- `benchmark --prompt themes --n 100`, same seeded sample, 4 workers:

  | Model | Films/hour | Valid JSON | Output tokens (mean / max of 120) | Themes/film | Theme uses shared by ≥ 2 films |
  | --- | --- | --- | --- | --- | --- |
  | llama3.1:latest | 4,509 | 100% | 52.9 / 73 | 10.7 | 63% |
  | qwen3:8b | 4,470 | 100% | 60.0 / 75 | 9.7 | 62% |

- Either does the 10k films in ~2.2 h. By eye: llama's themes are more concrete ("water scarcity", "food as love", "hunting obsession") but sometimes join two themes ("loyalty and betrayal"); qwen leans on generic themes ("moral ambiguity" in 24 of 100 films) and once produced an alliterative list ("reconnecting, recklessness, retribution, revelation ..."). Both mix "self discovery" and "self-discovery".
- Outputs: `data/llm/benchmarks/themes-*-20261220-*.jsonl`. Model choice pending with the user.
- Results written up in [benchmarks.md](benchmarks.md) (aggregates and short quotes only; per-film outputs stay out of git).

### 2026-12-20 (step 2: blocks and LLM runner, code only)

- Agreed with the user: code first, then report each command before running it. No model was called.
- Blocks in `features/blocks.py`: genre (multi-hot over the 21 top-level genres; the mapping moved to `features/genres.py`, evals import it), director and cast (TF-IDF over IDs with `min_films`, then SVD to `svd_dims`; `svd_dims: null` keeps the exact space, and the log reports the variance SVD keeps), writer style (mean plot embedding of the writers' other films), themes (TF-IDF over LLM themes, SVD 128), era.
- Era: the spec's single 0–1 number can't work as a block, because L2-normalizing a one-number vector always gives 1. The year is a point on a quarter circle instead (1910–2030): same year → cosine 1, opposite ends → 0. Proposed to the user; easy to change.
- Possible issue to measure when the blocks run: SVD to 64 dims over thousands of director or cast IDs (most with 2–3 films) may keep little of the signal; the log line shows how much.
- LLM: the queue runs handlers in a thread pool (`parallel: 4` in `models.yaml`), and its fingerprint includes the Ollama tag, since the prompt fingerprint names only the model key. The Ollama client sends `num_ctx` and per-tag options (`think: false` for `qwen3:8b`) and returns token counts. Themes job: plot cut to 900 words, themes lowercased and de-duplicated, results in `data/llm/themes.parquet`.
- `moviegraph benchmark --prompt themes --n 100 --model <tag>`: a random sample, no queue, no retries; reports items/hour, valid-JSON share, output tokens and how often `max_tokens` (120) was hit, and saves every output to `data/llm/benchmarks/`. It runs on `themes`, not `reason` as the spec plans, because reasons need evidence from milestone 5; rerun on `reason` then.
- 42 tests pass; ruff and `moviegraph prompts` pass.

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
