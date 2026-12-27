# LLM benchmarks

Measurements used to pick the local model for each LLM job and to size the work-queue sessions. Newest first. Similarity eval runs (variants scored on MovieLens) are in [eval-runs.md](eval-runs.md). Conclusions across runs, measure definitions, threats to validity and the text of every prompt version are in [llm-findings.md](llm-findings.md); `uv run moviegraph bench-report` recomputes every measure from the saved run files. Each run is reproducible with the command shown; per-film outputs stay in `data/llm/benchmarks/` and are not committed (spec, Data licensing: model outputs stay out of git).

## Index of runs

Every LLM measurement made so far, newest first. Sample runs use `moviegraph benchmark`, and their files are in `data/llm/benchmarks/` (the run files are listed in [llm-findings.md](llm-findings.md), Appendix B). Production runs use `moviegraph llm-job` and are logged in `data/logs/`.

| Date | Kind | Prompt | Models | Items | Section |
| --- | --- | --- | --- | --- | --- |
| 2026-12-27 08:44 | Sample | judge_reason v4 (reasoning on) | qwen3 | 200 fresh (reason v7) + 200 old (reason v4) | [judge v4 on the fresh and old label sets](#2026-12-27-judge_reason-v4-on-the-fresh-v7-label-set-and-the-old-200) |
| 2026-12-26 16:07 | Sample | judge_reason v3 (reasoning on) | qwen3 | 200 (the reason label sentences) | [judge v3 on the 200 label sentences](#2026-12-26-judge_reason-v3-on-the-200-label-sentences) |
| 2026-12-26 11:07 | Sample | cluster_name v9 | llama3.1 | 14 (false-claim clusters) | [cluster_name v9, false claims](#2026-12-26-cluster_name-v9-on-the-14-false-claim-clusters) |
| 2026-12-26 08:49 | Sample | cluster_name v8 | llama3.1 | 53 (the labelled clusters) | [cluster_name v8, 53 labelled](#2026-12-26-cluster_name-v8-on-the-53-labelled-clusters) |
| 2026-12-26 08:40 | Sample | cluster_name v7 | llama3.1 | 53 (the labelled clusters) | [cluster_name v7, 53 labelled](#2026-12-26-cluster_name-v7-on-the-53-labelled-clusters) |
| 2026-12-26 07:47–08:04 | Sample | judge_cluster_name v4 | qwen3 (judge, `think: true`, `num_ctx` 8192) | 53 (the labelled v6 names) | [name judge v4, 53 labels](#2026-12-26-judge_cluster_name-v4-on-the-53-labelled-names) |
| 2026-12-25 21:16–21:21 | Sample | judge_cluster_name v4 | qwen3 (judge, `think: true`, `num_ctx` 8192) | 8 (the same as v2, v3) | [name judge v4](#2026-12-25-judge_cluster_name-v4-v2s-rule-reasoning-on-8192-context-the-same-8-names) |
| 2026-12-25 20:46–21:06 | Sample + production | judge_cluster_name v2, v3 | qwen3 (judge; v2 `think: true`) | 8 + 8; v3 on 217 | [name judge v2 and v3](#2026-12-25-judge_cluster_name-v2-rule-reasoning-on-and-v3-a-verdict-per-title-against-the-53-labels) |
| 2026-12-25 20:25–20:27 | Production | cluster_name v6; judge_cluster_name v1 | llama3.1; qwen3 (judge) | 217 + 8 regenerated; 208 judged | [cluster_name v6 full run](#2026-12-25-cluster_name-v6-full-run-duplicate-names-regenerated-and-name-fit-judge-production-queue) |
| 2026-12-25 20:10–20:12 | Production | cluster_name v5; judge_cluster_name v1 | llama3.1; qwen3 (judge) | 217 + 217 | [cluster_name v5 full run](#2026-12-25-cluster_name-v5-full-run-countries-and-series-shown-fits-at-least-8-of-the-10-titles-and-name-fit-judge-production-queue) |
| 2026-12-25 13:19–13:27 | Sample | reason v7 without premise lines; judge_reason v3 | llama3.1 (writer), qwen3 (judge, `think: true`) | the same 200 pairs | [no premise lines](#2026-12-25-reason-v7-without-the-per-film-premise-lines-the-same-200-pairs-with-the-line-checks) |
| 2026-12-25 09:03–09:13 | Sample | reason v8; judge_reason v3 | llama3.1 (writer), qwen3 (judge, `think: true`) | the same 200 pairs | [reason v8](#2026-12-25-reason-v8-line-names-both-films--plainer-rules-worse-than-v7-on-the-same-200-pairs) |
| 2026-12-24 19:42 – 12-25 08:30 | Sample | reason v7; judge_reason v3 | llama3.1 (writer), qwen3 (judge, `think: true`) | the same 200 pairs | [reason v7](#2026-12-25-reason-v7-shared-style-only-against-v5-and-v6-the-same-200-pairs-judged-with-reasoning-on) |
| 2026-12-24 18:58–19:16 | Sample | reason v6; judge_reason v3 on v6 and v5 | llama3.1 (writer), qwen3 (judge, `think: true`) | the same 200 pairs | [reason v6](#2026-12-24-reason-v6-shared-premise-kind-only-against-v5-the-same-200-pairs-judged-with-reasoning-on) |
| 2026-12-24 12:31–13:03 | Sample | judge_reason v1, reasoning on | qwen3 (judge, `think: true`) | the 200 labelled v4 sentences | [judge with reasoning](#2026-12-24-judge_reason-v1-with-qwen3-reasoning-on-the-200-labelled-v4-sentences) |
| 2026-12-24 12:15–12:16 | Sample | reason v5; judge_reason v1 | llama3.1; qwen3 (judge) | the same 200 pairs | [reason v5](#2026-12-24-reason-v5-shared-tone-only-the-same-200-pairs-judged) |
| 2026-12-24 12:09 | Sample | judge_reason v2 | qwen3 (judge) | the 200 reason v4 sentences | [judge_reason v2](#2026-12-24-judge_reason-v2-on-the-200-reason-v4-sentences) |
| 2026-12-24 11:58–11:59 | Sample | reason v4; judge_reason v1 | llama3.1; qwen3 (judge) | 100 new pairs (seed 1) | [reason v4, seed 1](#2026-12-24-reason-v4-and-its-judge-run-100-new-pairs-seed-1) |
| 2026-12-24 11:56 | Sample | reason v4; judge_reason v1 | llama3.1; qwen3 (judge) | the same 100 pairs | [reason v4](#2026-12-24-reason-v4-and-its-judge-run-the-same-100-pairs) |
| 2026-12-24 11:50 | Sample | judge_reason v1 | qwen3 (judge) | the 100 reason v3 sentences | [judge_reason v1](#2026-12-24-judge_reason-v1-on-the-100-reason-v3-sentences) |
| 2026-12-24 11:23 | Sample | reason v3 | llama3.1 | the same 100 pairs | [reason v3](#2026-12-24-reason-v3-the-same-100-pairs) |
| 2026-12-24 11:19 | Sample | reason v2 | llama3.1 | 100 random pairs | [reason v2](#2026-12-24-reason-v2-100-random-pairs-first-reason-benchmark) |
| 2026-12-24 08:07–08:09 | Production | cluster_name v4; judge_cluster_name v1 | llama3.1; qwen3 (judge) | 217 + 213 | [cluster_name v4 full run](#2026-12-24-cluster_name-v4-full-run-and-name-fit-judge-production-queue) |
| 2026-12-24 07:41 | Sample | cluster_name v4 | llama3.1 | 41 (same as v3) | [cluster_name v4](#2026-12-24-cluster_name-v4-41-clusters) |
| 2026-12-23 10:48 | Sample | cluster_name v3 | llama3.1 | 41 (21 sibling sub-clusters + 20 random) | [cluster_name v3](#2026-12-23-cluster_name-v3-41-clusters) |
| 2026-12-23 09:38–09:41 | Production | cluster_name v2; judge_cluster_name v1 | llama3.1; qwen3 (judge) | 217 + 217 | [cluster_name v2 full run](#2026-12-23-cluster_name-v2-full-run-and-name-fit-judge-production-queue) |
| 2026-12-23 09:37 | Sample | cluster_name v2 | llama3.1 | 21 sub-clusters of 4 broad clusters | [cluster_name v2](#2026-12-23-cluster_name-v2-sibling-sub-clusters) |
| 2026-12-23 09:27–09:30 | Production | cluster_name v1; judge_cluster_name v1 | llama3.1; qwen3 (judge) | 217 + 217 | [cluster_name v1 full run](#2026-12-23-cluster_name-v1-full-run-and-name-fit-judge-production-queue) |
| 2026-12-23 09:12 | Sample | cluster_name v1 | llama3.1 | 20 random clusters | [cluster_name v1](#2026-12-23-cluster_name-v1-20-random-clusters) |
| 2026-12-22 08:18–10:07 | Production | premise v5 | llama3.1 | 10,000 | [premise v5 full run](#2026-12-22-premise-v5-full-run-production-queue) |
| 2026-12-22 08:08–08:09 | Sample | premise v5 | llama3.1 | 50 spot-check + 100 random | [premise v5](#2026-12-22-premise-v5-subject-and-comedy-kind-spot-check-and-random-samples) |
| 2026-12-21 20:55–20:56 | Sample | premise v4 | llama3.1 | 50 spot-check + 100 random | [premise v4](#2026-12-21-premise-v4-comedy-kind-spot-check-and-random-samples) |
| 2026-12-21 16:54–16:56 | Sample | premise v3 | llama3.1 | 50 spot-check + 100 random | [premise v3](#2026-12-21-premise-v3-style-field-spot-check-and-random-samples) |
| 2026-12-21 17:34–19:23 | Production | premise v3 | llama3.1 | 10,000 | [premise v3 full run](#2026-12-21-premise-v3-full-run-production-queue) |
| 2026-12-21 14:25–16:13 | Production | premise v2 | llama3.1 | 10,000 | [premise full run](#2026-12-21-premise-full-run-production-queue) |
| 2026-12-21 13:10–13:12 | Sample | premise v2 | llama3.1 | 50 spot-check + 100 random | [premise v2](#2026-12-21-premise-v2-spot-check-and-random-samples) |
| 2026-12-21 09:39–09:41 | Sample | premise v1 | llama3.1 | 50 spot-check + 100 random | [premise v1](#2026-12-21-premise-v1-spot-check-and-random-samples) |
| 2026-12-20 16:45–18:11 | Production | reception_summary v5 | llama3.1 | 8,546 | [reception_summary full run](#2026-12-20-reception_summary-full-run-production-queue) |
| 2026-12-20 15:26–15:30 | Sample, repeats | reception_summary v5 | llama3.1 ×3, qwen3 ×1 | 100 each | [v5 repeat runs](#2026-12-20-reception_summary-v5-repeat-runs-and-qwen) |
| 2026-12-20 14:59–15:05 | Sample | reception_summary v2–v5 | llama3.1 ×4, qwen3 ×1 | 100 each | [llama3.1 vs. qwen3](#2026-12-20-reception_summary-prompt-llama31-vs-qwen3) |
| 2026-12-20 11:29–12:59 | Production | themes v2 | llama3.1 | 10,000 | [themes full run](#2026-12-20-themes-full-run-production-queue) |
| 2026-12-20 10:57–10:58 | Sample | themes v1 | llama3.1, qwen3 | 100 each | [themes: llama3.1 vs. qwen3](#2026-12-20-themes-prompt-llama31-vs-qwen3) |
| 2026-12-19 | Speed check | none (200-token generation) | llama3.1, qwen3 | 1 each | [Ollama speed check](#2026-12-19-ollama-speed-check-and-qwen3-thinking) |

## 2026-12-27: judge_reason v4 on the fresh v7 label set and the old 200

- **Why:** judge v3 agreed 0.870 with Claude's labels of the old 200 (E42), mostly by rejecting near-synonyms (F50). v4 states that same-meaning wording is fine and that a claim about both films needs evidence for both. Approved by the user (option 1, 2026-12-27).
- **Commands** (from `pipeline/`): `uv run moviegraph benchmark --prompt judge_reason --source ../data/labels/reason_v7_sample200.jsonl --n 200`, then the two old sources as on 2026-12-26 (`--n 100` each).
- **Setup:** judge_reason v4, fingerprint `3051ea8e6b0dedcc`, qwen3:8b Q4_K_M, reasoning on, temperature 0, 4 workers. The fresh source is 200 production reason v7 sentences (`data/llm/reasons.parquet`, hash sample seed 1, none in the judge's 1,000 production sample), labelled blind by Claude before this run (196 `y`, 4 `n`).
- **Results:**
  - Fresh: `judge_reason-qwen3_8b-20261227-085144.jsonl`, 200 valid, 0 token-limit hits, 473 s (about 1,520 an hour). Agreement **0.975** (0 false accepts, 5 false rejects).
  - Old: `…-085915.jsonl` and `…-090645.jsonl`, 198 of 200 valid (1 hit each). Against Claude's old labels: agreement 0.904 over the 198 judged (0.895 counting the 2 as disagreements; v3 0.883 and 0.870), 6 false accepts (v3 5), 13 false rejects (v3 18).
- **Decision:** v4 is the gated judge (current fingerprint); `judge_human_agreement` passes on the fresh set (E43). `reason_faithfulness` still comes from v3's production judgements and must be rerun with v4.

## 2026-12-26: judge_reason v3 on the 200 label sentences

- **Why:** the gate's `judge_human_agreement` compares the gated judge with the user's labels on the 200 sentences of `evals/datasets/reason_labels.csv` (reason v4, B9). The only earlier verdicts on them were judge v1 (F28); v3, the gated judge, had never seen them.
- **Commands** (from `pipeline/`, approved by the user):
  `uv run moviegraph benchmark --prompt judge_reason --source ../data/llm/benchmarks/reason-llama3.1_latest-20261224-115604.jsonl --n 100` and the same with `…-115848.jsonl`.
- **Setup:** judge_reason v3, fingerprint `ed877fab034006da`, qwen3:8b Q4_K_M (digest `500a1f06…`), reasoning on (`prompt_options`), temperature 0, 4 workers, Ollama 0.40.25.
- **Results:** `judge_reason-qwen3_8b-20261226-160751.jsonl` 100 items, 98 valid, 2 hit the token limit, 384 s (937 an hour); `…-161402.jsonl` 100 items, 99 valid, 1 hit the limit, 367 s (981 an hour). All 200 labelled sentences judged; 197 with a valid verdict. The 3 without one count as disagreements in `gate_agreement`, so agreement can be at most 0.985.
- **Withheld on purpose:** the judge's accept share and per-sentence verdicts are not written here or shown to the user until the user's labels are merged, so the labelling stays blind.
- **Decision:** these two runs are the gated judge's verdicts for `judge_human_agreement` (picked automatically by fingerprint and prompt options).

## 2026-12-26: cluster_name v9 on the 14 false-claim clusters

**Question:** told which membership claim is false, does the namer drop it?

| | |
| --- | --- |
| Command | `uv run moviegraph benchmark --prompt cluster_name --n 20 --source claims`, 2026-12-26 11:07, from `pipeline/`, run by Claude with the user's approval |
| Prompt | cluster_name v9 `181b027a5cbfa466` (llama3.1, temperature 0.3); items: every cluster whose cached first name has a false claim, with the `rejected` line (14) |
| Output | `cluster_name-llama3.1_latest-20261226-110717.jsonl` |

**Results:** 14 of 14 valid; 12 renames free of false claims, 2 keep the claim (Bollywood Style Heist Thrillers, Italian Art House Cinema) (F47).

**Decision:** keep v9; add a check that retries a rename keeping a rejected word. Full run in the user's terminal.

## 2026-12-26: cluster_name v8 on the 53 labelled clusters

**Question:** does the theme-share input alone (v7 without its rule sentences) improve v6's names?

| | |
| --- | --- |
| Command | `uv run moviegraph benchmark --prompt cluster_name --n 53 --source evals/datasets/cluster_name_labels.csv`, 2026-12-26 08:49, from `pipeline/`, run by Claude with the user's approval |
| Prompt | cluster_name v8 `1fd9b72971bcf5c2` (llama3.1, temperature 0.3); cached parent names, no `taken` line |
| Output | `cluster_name-llama3.1_latest-20261226-084914.jsonl` |

**Results** (v6 → v8, v7 in brackets): country words 12 → 15 [32], era words 5 → 9 [11], brand words 7 → 7 [9], sibling repeats 2 → 2 [0]; 11 names identical to v6; most labelled faults remain (F43).

**Decision:** not run in full; prompt file restored to v6.

## 2026-12-26: cluster_name v7 on the 53 labelled clusters

**Question:** do theme shares and the 8-of-10 rule for every word fix the causes of the `n` labels on v6 (eval-runs E34)?

| | |
| --- | --- |
| Command | `uv run moviegraph benchmark --prompt cluster_name --n 53 --source evals/datasets/cluster_name_labels.csv`, 2026-12-26 08:40, from `pipeline/`, run by the user |
| Prompt | cluster_name v7 `d84d2a526bc38923` (llama3.1, temperature 0.3); cached parent names, no `taken` line |
| Output | `cluster_name-llama3.1_latest-20261226-084004.jsonl` |

**Results** (v6's labelled names on the same clusters → v7; `cluster_name_measures`): country words 12 → 32 ("American" 3 → 20), era words 5 → 11, brand words 7 → 9, sibling repeats 2 → 0; 53 of 53 valid, 20 s. Several era words are false against the years; French New Wave, Neo-Realist, British Literary Adaptations and the Bollywood names stay (F42).

**Decision:** not run in full; v8 (theme shares only) proposed.

## 2026-12-26: judge_cluster_name v4 on the 53 labelled names

**Question:** does v4 (the written rule, reasoning on, 8,192 context) agree with the labels better than v1's 0.717 (llm-findings F40)?

| | |
| --- | --- |
| Command | `uv run moviegraph benchmark --prompt judge_cluster_name --n 53 --source evals/datasets/cluster_name_labels.csv`, 2026-12-26 07:47–08:04, from `pipeline/`, run by the user |
| Prompt | judge_cluster_name v4 `bea20dd548b08a5e`, `max_tokens` 7000; `think: true`, `num_ctx` 8192; 4 workers |
| Output | `judge_cluster_name-qwen3_8b-20261226-080411.jsonl` |

**Results:** 50 of 53 valid (3 hit the token limit); 17 min wall. Agreement 0.620 (31/50) against v1's 0.720 on the same 50; accepts 6 of 22 `y` names, rejects 25 of 28 `n` names; paired v4-only right 10, v1-only right 15, p 0.42 (F41).

**Decision:** not kept; v1 restored.

## 2026-12-25: judge_cluster_name v4 (v2's rule, reasoning on, 8,192 context), the same 8 names

**Question:** does a larger context let the reasoning judge finish (llm-findings F38)?

| | |
| --- | --- |
| Command | `uv run moviegraph benchmark --prompt judge_cluster_name --n 8`, 2026-12-25 21:16–21:21, from `pipeline/`, run by Claude with the user's approval |
| Prompt | judge_cluster_name v4 `bea20dd548b08a5e`, `max_tokens` 7000; `think: true`, `num_ctx` 8192 (`models.yaml` `llm.prompt_options`) |
| Output | `judge_cluster_name-qwen3_8b-20261225-212117.jsonl` |

**Results:** 7 of 8 valid (v2: 4); 51–153 s each; 9.9 GB in Ollama. Rejects Marvel Cinematic Universe Films (DC titles), French New Wave Cinema, Tough Cop Buddy Comedies, Zombie Apocalypse Comedies, Psychological Horror Dramas; accepts Urban Crime Dramas, Epic Fantasy Adventures (F40).

**Decision:** pending: the 53-label run decides.

## 2026-12-25: judge_cluster_name v2 (rule, reasoning on) and v3 (a verdict per title), against the 53 labels

**Question:** can the name judge apply the written label rule (eval-runs E34)?

| | |
| --- | --- |
| Commands | `uv run moviegraph benchmark --prompt judge_cluster_name --n 8` with v2, then with v3; `uv run moviegraph llm-job judge_cluster_name --hours 0.5` with v3, `moviegraph name-labels`, `moviegraph evals`, 2026-12-25 20:46–21:06, from `pipeline/`, run by Claude with the user's approval. A v2 full run (20:46) was stopped by Claude before any item finished |
| Prompts | v2 `74ad34d664e17780` (reasoning on, `max_tokens` 4096); v3 `09118ed529cf0406` (reasoning off, 600) |
| Output | `judge_cluster_name-qwen3_8b-20261225-210057.jsonl` (v2), `…-210151.jsonl` (v3); v3 in full: `name_fit.parquet`, queue `6bab78571b57d260` |

**Results:**
- v2: 4 of 8 ran out of the 4,096 tokens with no JSON, 28–120 s each. Not usable.
- v3: 217 of 217 valid, 3,356 an hour. Judge fit 0.779. On the 53 labels: agreement 0.49 (v1 0.717), precision 0.444, fit among rejected 0.41. Titles counted as fitting: mean 8.07 on `n` names, 8.43 on `y`; "all 10" on 28 of 53.

**Decision:** pending the user. v1 is recommended (F38).

## 2026-12-25: cluster_name v6 full run (duplicate names regenerated) and name-fit judge (production queue)

**Question:** does one regeneration with the taken names remove v5's repeated names (llm-findings F36)?

| | |
| --- | --- |
| Commands | `uv run moviegraph llm-job cluster_name --hours 0.1`, `uv run moviegraph llm-job judge_cluster_name --hours 0.1`, `uv run moviegraph evals`, 2026-12-25 20:25–20:27, from `pipeline/`, run by Claude with the user's approval |
| Prompts | `cluster_name` v6 (`d61470097baa9ac3`, queue `4f242e97b429f66a`); judge unchanged (queue `7d2173e757dc3eda`) |
| Output | `data/clusters/llm_embedding_style_blend/names.parquet` (now v6, with `base_name`), `name_fit.parquet`; logs `llm-cluster_name-20261225-202541.log`, `llm-judge_cluster_name-20261225-202648.log` |

**Results:**
- 66 broad + 151 sub + 8 regeneration items, 0 failed, 66 s. Judge: 208 new, 0 failed, 50 s.
- **Judge fit 0.903** (196 / 217; v5 0.894, v4 0.871). Paired with v5: 9 fit only under v6, 7 only under v5 (exact McNemar p = 0.80).
- The 207 first prompts render as v5's, but are sampled again (temperature 0.3), so most of the v5 against v6 difference is resampling, not the regeneration.
- Repeats: first-round duplicates 8 (v5: 10). After the one regeneration, 2 names are left on 2+ clusters ("Cyberpunk Action Thrillers", "Indian Romantic Comedies": the model gave the taken name again). Sibling repeats 4 (v5 10), same as parent 0 (v5 2), distinct share 0.991 (v5 0.977). Era words 19 (v5 22), brand words 16 (v5 18).
- Regenerated names, all accepted by the judge: "Social Justice Dramas" → "American Social Commentary", "Martial Arts Action Films" → "East Meets Western Blockbusters", "Indian Family Dramas" → "Indian Family Romantic Dramas", "Toxic Relationship Thrillers" → "Thrillers of Toxic Obsession".
- The 13 over-specific v4 names (by eye): fixed in v6, about 5 ("Classic Western Dramas", "Japanese Emotional Dramas", "Fast-paced Action Franchises", "Gritty Combat Drama Classics", "DC Superhero Blockbusters"). Resampling undid v5's fix of "French New Wave Cinema", and "Pixar" is back ("Pixar's Whimsical Animated Classics"). The judge rejects 7 of the 13.
- Gate: raw judge share (the labels are stale), 0.903, PASS. 195 of 217 would be 0.899, so the margin is 1 name.

**Decision:** pending the user.

## 2026-12-25: cluster_name v5 full run (countries and series shown, "fits at least 8 of the 10 titles") and name-fit judge (production queue)

**Question:** do broader names, prompted by facts rather than a rule list, fix the over-specific names a second review found in the v4 labels (eval-runs E27, "Challenged")?

| | |
| --- | --- |
| Commands | `uv run moviegraph llm-job cluster_name --hours 0.1`, `uv run moviegraph llm-job judge_cluster_name --hours 0.1`, `uv run moviegraph evals`, 2026-12-25 20:10–20:12, from `pipeline/`, run by Claude with the user's approval |
| Prompts | `cluster_name` v5 (`1473c92196181dab`, queue `91f87a489c8a3d55`); judge unchanged (queue `7d2173e757dc3eda`) |
| Output | `data/clusters/llm_embedding_style_blend/names.parquet` (now v5), `name_fit.parquet`; logs `llm-cluster_name-20261225-201036.log`, `llm-judge_cluster_name-20261225-201144.log` |

**Results:**
- 66 + 151 items, 0 failed, 67 s. Judge: 217 new, 0 failed, 50 s.
- **Judge fit 0.894** (v4 0.871, v1 0.894). Paired on all 217: 11 fit only under v5, 6 only under v4 (exact McNemar p = 0.33). Not significant.
- Name measures (`cluster_name_measures`, all 217; v4 in brackets): era words 22 [28], brand words 18 [20], "anthology" 1 [5], same as parent 1 [0], sibling repeats 10 [2]. Names on 2+ different clusters: 10 [5], mostly Indian clusters ("Indian Family Dramas", "Bollywood Action Blockbusters" twice under one parent) and "Cyberpunk Action Thrillers" twice under one parent.
- The 13 names the review would set to `n` (Claude, by eye against the titles):
  - Fixed, about 6: French New Wave Cinema → "Transgressive Romance Dramas"; Spaghetti Western Classics → "Classic Western Dramas"; Anime Drama Classics → "Japanese Emotional Dramas"; Fast and Furious Franchise → "Fast Lane Action Thrillers"; Pixar Animated Classics → "Beloved Animated Family Classics"; Gritty Vietnam War Dramas → "Gritty War Drama Classics".
  - Not fixed, 7: "Time Travel Action Flicks"; "Civil Rights Classics" and "Latin American Social Realism" (unchanged); "Italian Neo-Realist Dramas" (a new wrong movement); "Dark Fantasy Anime" (still holds non-anime); "DC Extended Universe Films" (still holds Superman 1978); "Tamil Romantic Comedies" (swaps one industry for another: Cocktail and Laapataa Ladies are Hindi). The judge rejects 5 of the 7.
- Gate: the v4 labels no longer match, so `cluster_name_fit` is the raw judge share, 0.894, FAIL (needs 0.90).

**Decision:** pending the user. names.parquet now holds v5; v4's names stay in the queue.

## 2026-12-25: reason v7 without the per-film premise lines, the same 200 pairs, with the line checks

**Question:** does removing the "Premise of A/B" lines from the evidence remove the largest remaining failure, premise text given to both (eval-runs E30)?

| | |
| --- | --- |
| Commands | `uv run moviegraph evidence`, then `uv run moviegraph benchmark --prompt reason --n 100 --seed 0`, the same with `--seed 1`, then `benchmark --prompt judge_reason --n 100 --source <each file>`, 2026-12-25 13:19–13:27, from `pipeline/`, run by Claude with the user's approval |
| Prompts | reason v7 `4f85084ef3ae178a`, unchanged (it does not mention premises); evidence without premise lines (`evidence.render`); llama3.1. judge_reason v3, reasoning on |
| Checks | the copied-name and mixed-line checks (`reasons.postprocess`, `reasons.check`) apply in benchmarks too. A benchmark does not retry, so a flagged sentence is dropped. For the comparison the same checks are applied to v7's saved sentences |
| Sample | the same 200 pairs (checked 100 + 100); 131 of them had premise lines under v7 |
| Output | writer `reason-llama3.1_latest-20261225-132116.jsonl`, `…-132137.jsonl`; judge `judge_reason-qwen3_8b-20261225-132435.jsonl`, `…-132725.jsonl` |

**Results:**
- Judged supported, among sentences that pass the checks: **180 / 185 = 0.973** (0.938–0.988), against v7's 176 / 184 = 0.957 (0.917–0.978).
- Paired on the 174 pairs judged under both: 7 pass only without premises, 4 only under v7 (exact McNemar p = 0.55). Not significant.
- Checked out by the line checks: 15 (7 copied names, 8 mixed lines), against 16 for v7.
- Writer: mean 17.0 words (v7 16.9); signal parrot 5 (v7 14).
- The 5 rejections (all read): none uses premise text. They are kinds or nationalities from a style ("American social realist dramas", "are both American films"), a style word called a genre ("American New Wave horror"), and a mixed list ("teen and drama comedies").
- What readers lose: on the 131 pairs that had premise lines, the v7 and new sentences are mostly alike or the same. v7 rarely used the premise when it was right.

**Decision:** pending the user. The direction holds, but 200 pairs cannot show a 1.6-point gain. The full run on the fixed 1,000 sample is the paired test.

## 2026-12-25: reason v8 (line names "Both films' …", plainer rules): worse than v7 on the same 200 pairs

**Question:** do renamed evidence lines and plainer rules remove v7's wording slips (llm-findings F31)?

| | |
| --- | --- |
| Commands | `uv run moviegraph benchmark --prompt reason --n 100 --seed 0`, the same with `--seed 1`, then `benchmark --prompt judge_reason --n 100 --source <each v8 file>`, 2026-12-25 09:03–09:13, from `pipeline/`, run by Claude with the user's approval |
| Prompts | reason v8 `84e601908ca49765` (llama3.1); judge_reason v3, reasoning on |
| Sample | the same 200 pairs (checked 100 + 100) |
| Output | writer `reason-llama3.1_latest-20261225-090331.jsonl`, `…-090355.jsonl`; judge `judge_reason-qwen3_8b-20261225-090840.jsonl`, `…-091306.jsonl` |

**Results:**
- Judged supported: **170 / 199 = 0.854** (0.799–0.897). One item used the whole token budget.
- That is lower than v7 (0.935) and level with v6 (0.87). Paired with v7: 9 pass only under v8, 25 only under v7 (exact McNemar p = 0.009).
- Writer: 200 valid, mean 18.3 words (v7: 16.9), 5 over 25 words (v7: 0). No sentence copied a line name.
- The 29 rejections (all read):
  - **Per-film premises merged into "both", 9 cases:** "sharing similar premises about stock market battles and corrupt brokerage schemes", "feature a wiener dog and competitive dog owners", "feature campy humor and spectacle". v7 had about 3.
  - **Lines mixed up, 7 cases:** "a thriller tone", "a fantasy and science fiction style", "family dynamics as part of their … genres".
  - **"Dramas" still added, 3 cases.**
  - **Doubtful judge calls, about 5:** "Both films are American" against "Both films' style: american"; "Both films are Indian cinema"; the Oliver! themes, listed word for word.
- The judge read the renamed lines too. So part of the drop may be the judge, not the writer (threats).

**Decision:** pending the user. v8 is not used.

## 2026-12-25: reason v7 (shared style only) against v5 and v6, the same 200 pairs, judged with reasoning on

**Question:** does replacing the per-film style lines with one "Shared style" line, plus a ban on an added "focus, purpose or effect", remove the failures left by v6 (llm-findings F30)?

| | |
| --- | --- |
| Commands | `uv run moviegraph benchmark --prompt reason --n 100 --seed 0`, then the same with `--seed 1` (2026-12-24, 19:42); `benchmark --prompt judge_reason --n 100 --source <each v7 file>` (2026-12-25, 08:23–08:30; the first attempt on 12-24 was cut off when the session ended and saved nothing), from `pipeline/`, run by Claude with the user's approval |
| Prompts | reason v7 `4f85084ef3ae178a` (llama3.1); judge_reason v3 `ed877fab034006da`, qwen3:8b, `think: true` |
| Sample | the same 200 pairs as v4–v6 (checked 100 + 100) |
| Output | writer `reason-llama3.1_latest-20261224-194237.jsonl`, `…-194259.jsonl`; judge `judge_reason-qwen3_8b-20261225-082650.jsonl`, `…-083036.jsonl` |

**Results:**

| | Judged supported | 95% interval | Paired against v7 (only v7 passes / only the other) |
| --- | --- | --- | --- |
| v5 | 156 / 200 = 0.78 | 0.718–0.832 | 41 / 10 (p < 0.001) |
| v6 | 174 / 200 = 0.87 | 0.816–0.910 | 20 / 7 (exact McNemar p = 0.019) |
| v7 | 187 / 200 = **0.935** | 0.892–0.962 | |

- Writer: 200 / 200 valid, mean 16.9 words, 0 over 25 words. None of the 200 pairs shares nothing.
- The 13 rejections, all read:
  - **The writer copies line names**, 3 cases: "with a Shared style and Shared genres of comedy", "fall under … the Shared genres of horror and ghost", "through shared genres of drama". 10 of the 200 sentences contain the word "Shared".
  - **"Dramas" added where no line says drama**, 3 cases: "Indian neo-noir dramas", "American neo-noir dramas", "Korean neo-noir dramas".
  - **Framing or plot added**, 3 cases: "through complex situations", "through a musical narrative", "a family's disastrous journey" (only A's premise).
  - **Labels mixed up**, 2 cases: "the genres of spy and surveillance" (surveillance is a theme); "tense themes".
  - **Strict or doubtful judge calls**, 2 cases: "American New Wave horror … movies" (both the style and the genre are shared); "a comedic style" with shared kind comedy.
- **What a 1,000 sample needs:** the Wilson 95% low bound reaches 0.95 only at about 964 supported. At v7's 0.935 the bound would be about 0.918, a fail.

**Decision:** pending the user.

## 2026-12-24: reason v6 (shared premise kind only) against v5, the same 200 pairs, judged with reasoning on

**Question:** does showing only the shared premise kind stop the writer from giving one film's kind to both, which was most of the full run's rejections (eval-runs E28)?

| | |
| --- | --- |
| Commands | `uv run moviegraph benchmark --prompt reason --n 100 --seed 0`, the same with `--seed 1`; then `benchmark --prompt judge_reason --n 100 --source <file>` on the two v6 files and on the two v5 files (`…-121507`, `…-121559`), from `pipeline/`, run by Claude with the user's approval |
| Prompts | reason v6 `0d1a9a931836acc5` (llama3.1); judge_reason v3 `ed877fab034006da`, qwen3:8b with `think: true` from `llm.prompt_options` |
| Sample | the same 200 pairs as reason v4 and v5 (`reasons.benchmark_items` keeps the pairs with nothing shared so the seeded sample is unchanged; checked 100 + 100) |
| Output | writer `reason-llama3.1_latest-20261224-185841.jsonl`, `…-185901.jsonl`; judge on v6 `judge_reason-qwen3_8b-20261224-190313.jsonl`, `…-190704.jsonl`; judge on v5 `…-191154.jsonl`, `…-191630.jsonl` |

**Results:**

| | Judged supported | 95% interval |
| --- | --- | --- |
| v5 | 156 / 200 = 0.78 | 0.718–0.832 |
| v6 | 174 / 200 = **0.87** | 0.816–0.910 |

- Paired on the same 200 pairs: 31 pass only under v6, 13 only under v5 (exact McNemar p = 0.0096).
- 2 of the 200 pairs share nothing; v6 gives them no sentence in production. Without them, v6 is 172 / 198 = 0.869.
- Automatic measures barely change (v6: mean 17.1 and 16.2 words; 0 and 1 over 25 words; one_film_tone_unlisted 0).
- The writer ran at about 15,000–19,000 an hour; the judge took about 4.5 min per 100, with no item at the token limit.
- **Remaining rejections** (20 of 26 read):
  - **Style lines:** one film's style given to both ("Indian melodramas and Bollywood melodramas", "Thai neo-realism style and British social realism style").
  - **Near-identical styles the judge treats as different:** "Korean" against "South Korean" neo-noir; "comic book-inspired" against "comic book"; "Mainstream Hollywood Blockbuster" against "Hollywood blockbuster".
  - **Added framing:** "with a focus on the consequences of these actions", "with a focus on pushing boundaries and high-stakes missions".
  - **Judge errors**, about 5 of the 20: "unrequited love" is a shared theme (The Scarlet Letter); "Australian New Wave" and "French New Wave" are both New Wave (Gallipoli / Paths of Glory).

**Decision:** pending the user. v6 is a clear gain but its interval stays well under the 0.95 gate.

## 2026-12-24: judge_reason v1 with qwen3 reasoning on, the 200 labelled v4 sentences

**Question:** does turning on qwen3's reasoning let the judge keep track of which film each word belongs to (llm-findings F26), and at what cost?

| | |
| --- | --- |
| Commands | `uv run moviegraph benchmark --prompt judge_reason --n 100 --source ../data/llm/benchmarks/reason-llama3.1_latest-20261224-115604.jsonl --think --max-tokens 2048`, then the same with `…-115848.jsonl` (new `--think/--no-think` and `--max-tokens` overrides), from `pipeline/`, run by Claude with the user's approval |
| Prompt | `judge_reason` v1 text; with `max_tokens` 2048 the fingerprint is `ced413a37fb1bfca`; qwen3:8b with `think: true` |
| Sample | the 200 reason v4 sentences of the label file |
| Output | `data/llm/benchmarks/judge_reason-qwen3_8b-think-20261224-123650.jsonl`, `…-think-20261224-130343.jsonl` |

**Results:** 191 of 200 valid; 9 used the whole 2048-token budget while reasoning (4 + 5) and gave no answer. About **1,070 per hour** (5.5 min per 100), with a mean of 698 and 733 output tokens. Against the AI-assisted labels (`moviegraph reason-labels --labels evals/datasets/movie_similarity_validated.csv --judge <both files>`):

| Judge | Judged | Says supported | Agreement | False accepts | False rejects | Catches unsupported |
| --- | --- | --- | --- | --- | --- | --- |
| v1, no reasoning | 200 | 0.925 | 0.730 | 51 | 3 | 12 / 63 |
| v1, reasoning on | 191 | 0.607 | **0.890** | **2** | 19 | **56 / 58** |
| tone check, no LLM (F26) | 200 | 0.690 | 0.855 | 15 | 14 | 48 / 63 |

- On the seed-0 half alone: agreement 0.896 with reasoning, 0.740 without, on the same 96 items.
- The 19 false rejects: 5 are rows the labeller marked "Borderline". Several others are strict but defensible. "A focus on the darker aspects of romance" (Fifty Shades Freed / 9½ Weeks) is not in the evidence. "British family-friendly cinema and British children's film tradition" (The Sheep Detectives / Babe: Pig in the City) was claimed for two different styles. "Mainstream Hollywood blockbusters" (Venom / Spider-Man 3) is a near-synonym call.

**Cost:** judging all 40,303 production reasons this way takes about 38 hours. A random sample of 1,000 takes about an hour.

**Decision:** pending the user.

## 2026-12-24: reason v5 (shared tone only), the same 200 pairs, judged

**Question:** if the evidence gives only the tone words both films share (each premise line loses its own "Tone:" list), does the most common unsupported claim, one film's tone given to both (llm-findings F25, F26), go away, without the model inventing tones?

| | |
| --- | --- |
| Commands | `uv run moviegraph benchmark --prompt reason --n 100 --model llama3.1:latest --seed 0`, the same with `--seed 1`, and `uv run moviegraph benchmark --prompt judge_reason --n 100 --source <each reason file>`, from `pipeline/`, run by Claude with the user's approval |
| Prompt | `reason` v5, fingerprint `e4dad275b93e006c` (the text is v4's; the evidence changed: `evidence.split_tone`, "Shared tone: … / none"); `judge_reason` **v1** (`b115cd46f4f7b79c`; v2's file was restored to v1, since v2 was not adopted) |
| Sample | the same 200 pairs as v4 (seeds 0 and 1; checked: 100 of 100 match each) |
| Output | `reason-llama3.1_latest-20261224-121507.jsonl`, `…-121559.jsonl`; `judge_reason-qwen3_8b-20261224-121531.jsonl`, `…-121624.jsonl` |

**Results** (`moviegraph bench-report`; `one_film_tone` now reads both films' tone lists from the evidence JSON, so it compares versions whether or not the tone is shown):

| 200 pairs (seeds 0 + 1) | v4 | v5 |
| --- | --- | --- |
| One film's tone word given to both (`one_film_tone`) | **63** | **5** |
| Judge v1: supported | 185 (0.925) | 191 (0.955) |
| Mean words (seed 0 / seed 1) | 17.3 / 17.6 | 18.2 / 16.7 |
| Over 25 words | 1 | 7 |
| Restates signal labels | 6 | 7 |
| `unlisted_names` | 3 | 5 |

- In 53% of the top-5 pairs the two films share no tone word ("Shared tone: none").
- Of v5's 5 `one_film_tone` hits, 3 take the word from another evidence line (the "gritty realism" style, "a dark secret" from the plot, the "family-friendly" style), so they are false hits of the check. Two look real ("quirky", "tragic").
- Invented tones: sentences with a common tone word that neither film's list has and that the evidence does not contain elsewhere: v4 2, v5 1 ("dramatic"). Counted by script, not repo code.
- v5's sentences are not labelled. The judge's 0.955 carries v1's leniency (agreement 0.73 on the v4 labels, F25).

**Decision:** pending the user. Proposed: v5 as the working prompt.

## 2026-12-24: judge_reason v2 on the 200 reason v4 sentences

**Question:** does a claim-by-claim judge prompt that says one film's genre, kind, tone or detail is not shared catch the failures the labels found (llm-findings F25)?

| | |
| --- | --- |
| Commands | `uv run moviegraph benchmark --prompt judge_reason --n 100 --source ../data/llm/benchmarks/reason-llama3.1_latest-20261224-115604.jsonl`, then the same with `…-115848.jsonl`, from `pipeline/`, run by Claude with the user's approval |
| Prompt | `judge_reason` v2, fingerprint `a0f3e93f53f9ae42`, `max_tokens` 200, on qwen3:8b (`think: false`); text: llm-findings Appendix A |
| Sample | the 200 reason v4 sentences of `reason_labels.csv` |
| Output | `data/llm/benchmarks/judge_reason-qwen3_8b-20261224-120906.jsonl`, `judge_reason-qwen3_8b-20261224-120929.jsonl` |

**Results**, scored with `uv run moviegraph reason-labels --labels evals/datasets/movie_similarity_validated.csv` (AI-assisted labels, not yet reviewed by the user):

| Check | Says supported | Agreement | False accepts | False rejects |
| --- | --- | --- | --- | --- |
| judge v1 | 0.925 | 0.730 | 51 | 3 |
| judge v2 | 0.920 | **0.705** | 53 | 6 |
| tone check (no LLM; `--check tone`) | 0.690 | **0.855** | 15 | 14 |
| judge v1 and tone check (`--check judge+tone`) | 0.665 | 0.850 | 13 | 17 |

- Judge v2 answers `{"supported": true, "unsupported_claims": []}` on sentences that give one film's tone to both (Tetris / Rising Sun: "suspenseful" is only Tetris's), as v1 does. The rule lines change nothing: the 8B model without thinking does not keep track of which film each word belongs to.
- The tone check (`llm_outputs.one_film_tone_words`) flags a sentence that uses a single-word tone that only one film's "Tone:" list has.
  - Of its 14 false rejects, 8 are rows the labeller marked "Borderline" and accepted as near-synonyms ("ominous" for "spooky").
  - About 6 are unflagged "yes" rows with a one-film tone word ("quirky", "tragic", "lighthearted"). By the labeller's own rule these look like label errors.

**Decision:** pending the user. Judge v2 is not adopted (negative result).

## 2026-12-24: reason v4 and its judge run, 100 new pairs (seed 1)

**Question:** a second sample of v4, so that 200 v4 sentences make the human-label file; does the judged share hold on new pairs?

| | |
| --- | --- |
| Commands | `uv run moviegraph benchmark --prompt reason --n 100 --model llama3.1:latest --seed 1` (new `--seed` option), then `uv run moviegraph benchmark --prompt judge_reason --n 100 --source ../data/llm/benchmarks/reason-llama3.1_latest-20261224-115848.jsonl`, from `pipeline/`, run by Claude with the user's approval |
| Prompt | `reason` v4 `42096af50268e874`; `judge_reason` v1 on qwen3:8b |
| Sample | 100 random pairs, seed 1; none of them in the seed 0 sample |
| Output | `data/llm/benchmarks/reason-llama3.1_latest-20261224-115848.jsonl`, `judge_reason-qwen3_8b-20261224-115912.jsonl` |

**Results:** 100 valid; 13,860 per hour; mean 17.6 words, 1 over 25; signal restating 2; `unlisted_names` 0. **Judge: 92 supported** (seed 0: 93). Over the 200 v4 sentences: 185 supported (0.925).

**Decision:** the 200 sentences are the label file `pipeline/evals/datasets/reason_labels.csv` (`moviegraph reason-labels --write`), waiting on the user's labels.

## 2026-12-24: reason v4 and its judge run, the same 100 pairs

**Question:** does one line against "Both are <kind>" for a kind only one premise has (F23) raise the judged faithfulness?

| | |
| --- | --- |
| Commands | `uv run moviegraph benchmark --prompt reason --n 100 --model llama3.1:latest`, then `uv run moviegraph benchmark --prompt judge_reason --n 100 --source ../data/llm/benchmarks/reason-llama3.1_latest-20261224-115604.jsonl`, from `pipeline/`, run by Claude with the user's approval |
| Prompt | `reason` v4, fingerprint `42096af50268e874`; `judge_reason` v1 on qwen3:8b (text: llm-findings Appendix A) |
| Sample | the same 100 pairs as v2 and v3 |
| Output | `data/llm/benchmarks/reason-llama3.1_latest-20261224-115604.jsonl`, `judge_reason-qwen3_8b-20261224-115627.jsonl` |

**Results** (`reason_measures`, `judge_reason_measures`):

| | v2 | v3 | v4 |
| --- | --- | --- | --- |
| Mean words | 20.0 | 19.9 | **17.3** |
| Over 25 words | 2 | 7 | **0** |
| Restates signal labels | 86 | 4 | 4 |
| `unlisted_names` | 0 | 1 | 3 |
| Judge: supported | (not judged) | 91 | 93 |

- Pair by pair against v3: 6 of v3's rejections are accepted in v4, 4 pairs are newly rejected, and 3 are rejected in both.
- `unlisted_names` 3 are not inventions: "Southern United States" (paraphrase of "a small Alabama town" and "the Confederacy", loosely supported), "Romantic Dramas" and "Disney-style Animated Fantasies" (capitalised words from the evidence).
- **Judge errors, clear by reading the evidence (3 in this run):**
  - The Fog / The Ward rejected, though every claim is in the evidence: the five genres, John Carpenter (director), American New Wave.
  - Daddy Day Care / Are We Done Yet? rejected for "directed by Steve Carr and share the style of mainstream American comedy". The evidence lists Steve Carr (director); the styles are "American mainstream family comedy" and "mainstream American comedy".
  - Humint / 12.12: The Day accepted, though it still says "both spy thrillers" (B is a political thriller) and "gritty" (A only). The v3 run rejected the same claim.
- Still wrong in v4 despite the new line: Sundarapandian / Vaseegara (one film's tone given to both), The Wild Robot / Ice Age: The Meltdown ("animated adventure dramas" again).

**Decision:** pending the user. The 91 → 93 difference is within the judge's own error, so it cannot decide v3 against v4. v4 is shorter, with none over 25 words. Proposed: v4 as the working prompt; human labels to calibrate the judge before any more prompt tuning.

## 2026-12-24: judge_reason v1 on the 100 reason v3 sentences

**Question:** what share of reason v3's sentences does the faithfulness judge accept (spec: >= 95% fully supported), and are its rejections right?

| | |
| --- | --- |
| Command | `uv run moviegraph benchmark --prompt judge_reason --n 100 --source ../data/llm/benchmarks/reason-llama3.1_latest-20261224-112302.jsonl`, from `pipeline/`, run by Claude with the user's approval |
| Prompt | `judge_reason` v1, fingerprint `b115cd46f4f7b79c`, on `qwen3:8b` (`judge_model`, `think: false`); text: llm-findings Appendix A |
| Sample | the 100 valid sentences of the reason v3 run, with the same evidence text the writer saw (`judge_reasons.benchmark_items`) |
| Output | `data/llm/benchmarks/judge_reason-qwen3_8b-20261224-115012.jsonl` |

**Results** (`judge_reason_measures`): 100 valid, 22 s (16,070 per hour), at most 48 output tokens (limit 120); **91 supported (0.91)**, 11 unsupported claims.

- Rejections Claude reads as right (5): "Both are X" where only one film's premise says X: The Stanford Prison Experiment / The Accused ("psychological dramas"; B is a social drama), Humint / 12.12: The Day ("spy thrillers"; B is a political thriller), The Wild Robot / Ice Age: The Meltdown ("animated adventure dramas"; B is a comedy), Bala / Do Aur Do Pyaar ("cringe comedies"; B is a romantic comedy), and The Klansman ("American Civil War era", F22).
- Borderline (4): The Right Stuff / Top Gun: Maverick ("emotional", "aerial action" are one film's each), Flushed Away / Ice Age: Continental Drift and Jab Tak Hai Jaan / Tum Bin (shared genres and themes called "styles"), The Pink Panther 2 / Diabolik ("heist comedies" for a crime comedy about a heist).
- The judge mostly quotes the whole sentence as the unsupported claim, rather than the part. On Humint it also listed two claims the evidence does state ("Korean neorealism", "betrayal").
- Accepted sentences were not checked for false accepts: that needs the human labels.

**Decision:** pending the user. Proposed: reason v4 targets the "Both are X" pattern; the labelling file for the 200 human labels comes next, to calibrate this judge.

## 2026-12-24: reason v3, the same 100 pairs

**Question:** without the "Strongest signals" line in the evidence, do the sentences stop restating labels, and what do they do instead?

| | |
| --- | --- |
| Command | `uv run moviegraph benchmark --prompt reason --n 100 --model llama3.1:latest`, from `pipeline/`, run by Claude with the user's approval |
| Prompt | `reason` v3, fingerprint `d9223860ea76f6ee` (text: llm-findings Appendix A) |
| Sample | the same 100 pairs as v2 (seed 0; checked: 100 of 100 match) |
| Output | `data/llm/benchmarks/reason-llama3.1_latest-20261224-112302.jsonl` |

**Results** (`reason_measures`, `moviegraph bench-report`):

| | v2 | v3 |
| --- | --- | --- |
| Valid | 100 | 100 |
| Per hour | 13,334 | 17,098 |
| Mean words | 20.0 | 19.9 |
| Over 25 words | 2 | 7 |
| Starts "Both" | 100 | 100 |
| Restates signal labels (`signal_parrot`) | **86** | **4** |
| Capitalised name absent from the evidence (`unlisted_names`) | 0 | 1 |

- By eye, v3 says what the films share instead of naming signals: "Both films are survival horror movies that feature tourists being stalked and killed by a serial killer in a remote location" (Wolf Creek, Dangerous Animals); "Both films are mainstream Hollywood blockbusters that share the genres of superhero and thriller, and the theme of vengeance" (Venom, Spider-Man 3).
- **One invented claim:** The Klansman (1974; premise: racial tensions in a small Alabama town) and Free State of Jones (an insurgency against the Confederacy): "…specifically during the American Civil War era". That is true of B only. The pair shares no genre, theme or person, so the evidence is only the two premises.
- **List-stuffing:** 28 sentences list the shared genres and themes ("share the genres of drama and comedy, and themes of feminist awakening and coming of age"; counted by a script, not in repo code). This accounts for most of the over-length sentences.
- Faithful to wrong evidence, as in v2: "Italian Neorealism" for Nine and 8½ (premise v3's style).

**Decision:** pending the user. Proposed: keep v3 as the working prompt and build the faithfulness judge (`judge_reason`) next, so that changes are measured by the judge rather than by eye; then the labelling tool for the 200 human labels.

## 2026-12-24: reason v2, 100 random pairs (first reason benchmark)

**Question:** does the reason prompt, given the evidence of `similarity/evidence.py` (blocks ranked by standardized similarity, spec Decisions 2026-12-24), write short, grounded sentences, and how fast?

| | |
| --- | --- |
| Command | `uv run moviegraph benchmark --prompt reason --n 100 --model llama3.1:latest`, from `pipeline/`, run by Claude with the user's approval |
| Prompt | `reason` v2, fingerprint `b2458fc5d89d8aa5` (text: llm-findings Appendix A) |
| Sample | 100 random items (seed 0) of the 40,303 unordered top-5 pairs of B9 |
| Output | `data/llm/benchmarks/reason-llama3.1_latest-20261224-111953.jsonl` |

**Results** (`reason_measures`, `moviegraph bench-report`): 100 valid, 27 s with 4 workers (**13,334 per hour**, so the 40,303 items take about 3 hours); mean 20.0 words, 2 over 25; all 100 start "Both"; no capitalised name absent from the evidence (`unlisted_names`); **86 of 100 restate the evidence's signal labels** (`signal_parrot`: "share similar style and premise", "similar story and themes", once "despite having different premises").

- By eye, the content is usually right and drawn from the evidence: "Both are horror movies from the same era that feature a serial killer targeting stranded tourists in a remote location" (Wolf Creek, Dangerous Animals); "Both films are erotic dramas that explore power dynamics in a romantic relationship" (Fifty Shades Freed, 9½ Weeks). The label restating is filler on top.
- Faithful to wrong evidence: "Hollywood-style action cinema" for Iru Mugan (Tamil) and War 2 (Hindi) copies premise v3's styles. The reason cannot be better than its evidence.
- "Same era" for 2016 and 2025: the era block ranks in the top 2 for half of all candidate pairs, 58% of them more than 5 years apart (`moviegraph evidence` output, by script).

**Decision:** reason v3 drops the "Strongest signals" line from the evidence (the top blocks still choose which premise and style lines appear) and the instruction that named it; the "same era" label needs the films within 5 years. Benchmark v3 on the same 100 pairs next (pending the user's approval).

## 2026-12-24: cluster_name v4 full run and name-fit judge (production queue)

**Question:** does v4 pass the name-fit check?

| | |
| --- | --- |
| Commands | `uv run moviegraph llm-job cluster_name --hours 0.1`, `uv run moviegraph llm-job judge_cluster_name --hours 0.1`, `uv run moviegraph evals`, from `pipeline/`, run by Claude with the user's approval |
| Prompts | `cluster_name` v4 (`f34ed8ce99dafd23`, queue `f622b27b201a8bb5`); judge unchanged (queue `7d2173e757dc3eda`) |
| Output | `data/clusters/llm_embedding_style_blend/names.parquet` (now v4), `name_fit.parquet` |

**Results:** 66 + 151 items, 0 failed, 58 s; judge 213 new, 0 failed, 49 s. **Name fit 0.871** (v1 0.894, v2 0.788). On broad clusters, where v1 and v4 send identical prompts, 6 of 66 verdicts flip between the two samplings. Breakdown: eval-runs E26.

**Decision:** pending the user.

## 2026-12-24: cluster_name v4, 41 clusters

**Question:** does v4 (v1's text; sub-clusters get only the parent name and "Do not repeat the name …"; no rule lines) keep v1's low era and brand counts while ending the parent repeats?

| | |
| --- | --- |
| Command | `uv run moviegraph benchmark --prompt cluster_name --n 100`, from `pipeline/`, run by Claude with the user's approval |
| Prompt | `cluster_name` v4, fingerprint `f34ed8ce99dafd23` (text: llm-findings Appendix A) |
| Sample | the same 41 items as v3 (`benchmark_items`); parent names are the cached v2 broad names |
| Output | `data/llm/benchmarks/cluster_name-llama3.1_latest-20261224-074111.jsonl` |

**Results** (`cluster_name_measures`; v1, v2 from the queue, v3 from its benchmark file, same items):

| | v1 | v2 | v3 | v4 |
| --- | --- | --- | --- | --- |
| Valid | 41 | 41 | 41 | 41 (16.3 s) |
| Era words | 9 | 14 | 17 | **8** |
| Brand words | 2 | 3 | 3 | **0** |
| "American" anywhere in the name | 0 | 0 | 9 | **0** |
| Same as parent | 4 | 0 | 0 | **0** |
| Sibling repeats | 7 | 2 | 4 | **2** |
| "Anthology" | 5 | 0 | 0 | 3 |

- (The v3 section counted 7 "American" names by hand; the substring count here also catches "American Pie Generation" and "Contemporary American Horror" twice.)
- By eye, v4 mostly keeps v1's names or makes them plainer: "Modern Superhero Blockbusters" (v1 "Marvel Cinematic Universe", with Superman and The Batman among the titles), "Demonic Possession Horror", "Prison System Dramas", "Indian Sports Biopics", "Family Animal Comedies". Still wrong: "Psychological Horror Anthology" twice and "Found Footage Horror Anthology" (the "anthology" habit of v1), "Vietnam War Trauma Films" (Saving Private Ryan), "Retro Horror Revival" (mostly 2017–2025). Two vaguer names: "Adulting is Hard", "Love in the Modern Age".

**Decision:** pending the user. Proposed: full run and judge.

## 2026-12-23: cluster_name v3, 41 clusters

**Question:** does v3 (v1's text; sub-clusters get only the parent name with "do not repeat it"; one rule: "name a decade, franchise, studio, country or film industry only if most of the titles share it") keep v2's fixes without v2's made-up eras and franchises (eval-runs E25)?

| | |
| --- | --- |
| Command | `uv run moviegraph benchmark --prompt cluster_name --n 100`, from `pipeline/`, run by Claude with the user's approval |
| Prompt | `cluster_name` v3, fingerprint `8f45f462fc4a58cc` (text: llm-findings Appendix A) |
| Sample | `cluster_names.benchmark_items`: the 21 sub-clusters of broad 2, 3, 13, 22, then 20 random other items (seed 0). Parent names are the cached **v2** broad names |
| Output | `data/llm/benchmarks/cluster_name-llama3.1_latest-20261223-104805.jsonl` |

**Results** (`llm_outputs.cluster_name_measures`, which now also counts `era_words`; v1 and v2 names for the same 41 items read from the work queue):

| | v1 | v2 | v3 |
| --- | --- | --- | --- |
| Valid | 41 | 41 | 41 (17.2 s) |
| Era words | 9 | 14 | **17** |
| Brand words (narrow list) | 2 | 3 | 3 |
| Same as parent | 4 | 0 | 0 |
| Sibling repeats | 7 | 2 | 4 |
| "Anthology" | 5 | 0 | 0 |

- "American" appears in 7 v3 names (v1 0, v2 0): "American Crime Dramas", "American Folk Horror", "American Sports Dramas", "American Family Dramas", "Contemporary American Horror" twice, "American Teenage Drama", "Contemporary American Rom-Com".
- Wrong eras by the years shown: "90s Romantic Comedies" twice (mostly 2024–2026 films, and 2005–1989 ones), "90s High School Rom-Coms" (2018 films), "New A24 Horror Era" (The Wicker Man, 1973), "90s Bollywood Family Dramas" (2001–2026 among them).
- Kept right: "Demonic Possession Horror", "Found Footage Horror", "Prison System Dramas", "Korean Thriller Cinema", "Indian Sports Biopics".

**Decision:** not run in full (Claude's call, reported to the user): worse than v1 on the measures that predicted v2's judge failures.

## 2026-12-23: cluster_name v2 full run and name-fit judge (production queue)

**Question:** does v2 raise the name fit above v1's 0.894?

| | |
| --- | --- |
| Commands | `uv run moviegraph llm-job cluster_name --hours 0.1`, then `uv run moviegraph llm-job judge_cluster_name --hours 0.1`, from `pipeline/`, run by Claude with the user's approval |
| Prompts | `cluster_name` v2 (`9eefb7f930efc730`, queue `796e9626f333347d`); judge unchanged (queue `7d2173e757dc3eda`) |
| Output | `data/clusters/llm_embedding_style_blend/names.parquet` (now v2), `name_fit.parquet` |

**Results:** 66 broad items, then 151 sub-cluster items in a second round (the runner's re-enqueue), 0 failed, 54 s; judge 217, 0 failed, 53 s. **Name fit 0.788**, down from 0.894. Breakdown and failures: eval-runs E25.

**Decision:** pending the user.

## 2026-12-23: cluster_name v2, sibling sub-clusters

**Question:** does v2 (franchise or industry only if every title shares it; no "anthology"; sub-clusters see the parent name and their siblings' top titles) stop the repeats and misuses of v1 (eval-runs E24) without hurting fit?

| | |
| --- | --- |
| Command | `uv run moviegraph benchmark --prompt cluster_name --n 100`, from `pipeline/`, run by Claude with the user's approval |
| Prompt | `cluster_name` v2, fingerprint `9eefb7f930efc730` (text: llm-findings Appendix A) |
| Model | `llama3.1:latest`, settings as v1 |
| Sample | all 21 sub-clusters of broad clusters 2 (horror), 3 (romantic comedy), 13 (war), 22 (sports): `cluster_names.benchmark_items`, chosen because their v1 names repeated. Parent names are the cached **v1** broad names |
| Output | `data/llm/benchmarks/cluster_name-llama3.1_latest-20261223-093715.jsonl` |

**Results** (`llm_outputs.cluster_name_measures`, the same 21 sub-clusters; v1 from `names.parquet`):

| | v1 | v2 |
| --- | --- | --- |
| Valid | 21 | 21 (12.9 s) |
| Same name as parent | 2 | **0** |
| Clusters sharing a name with a sibling | 7 | **2** |
| Distinct names within the parent | 81% | **95%** |
| "Anthology" | 4 | **0** |
| Franchise, studio or industry words | 0 | 0 |

- **By eye (Claude, each name against the top titles):** v1 about 17 of 21 fit on their own (the "anthology" names fail), v2 about 16 of 21. v2's new errors are invented specifics, from being pushed to tell siblings apart: "Vietnam War Classics" (Black Hawk Down, Fury, American Sniper), "Vietnam War Dramas" (Saving Private Ryan, The Thin Red Line with Apocalypse Now and Platoon), "Child Soldier Dramas" (The Act of Killing, The Killing Fields, No Other Land), "Midlife Crisis Dramedies" (The Terminal, Being John Malkovich, The Royal Tenenbaums; v1's "Indie Quirk Cinema" fits better), "Classic Haunted House Horror" for recent possession films. Better than v1: "Classic Catholic Horror" (The Exorcist, Rosemary's Baby, The Nun), "Found Footage Frenzy", "Asian Horror Revival" (The Ring, The Wailing, Incantation; v1 "Japanese Horror Anthology"), "Family Friendly Sports Comedies" (Cool Runnings, The Sandlot, The Mighty Ducks).
- The remaining sibling repeat: two romantic-comedy sub-clusters both "Modern Romantic Comedies".

**Decision:** pending the user. Proposed: v2 full run (broad first, then sub-clusters with v2 parent names) and the judge again, compared with v1's 0.894.

## 2026-12-23: cluster_name v1 full run and name-fit judge (production queue)

**Question:** do the v1 names pass the name-fit check (≥ 90%)?

| | |
| --- | --- |
| Commands | `uv run moviegraph llm-job cluster_name --hours 0.1`, then `uv run moviegraph llm-job judge_cluster_name --hours 0.1`, from `pipeline/`, run by Claude with the user's approval |
| Prompts | `cluster_name` v1 (`0e91b1de5fe99910`, queue fingerprint `1631ff7549da7357`, llama3.1); `judge_cluster_name` v1 (`9c89c548c299c33f`, queue fingerprint `7d2173e757dc3eda`, `qwen3:8b` with `think: false`) |
| Items | 217 LLM items for 243 clusters (unsplit broad clusters share their name with their sub-cluster) |
| Output | `data/clusters/llm_embedding_style_blend/names.parquet`, `name_fit.parquet` |

**Results:** names 217 of 217 done, 0 failed, 56 s (14,176/h); judge 217 of 217, 0 failed, 61 s (12,880/h). **Name fit 0.894** (194 of 217): fails the 0.90 threshold by about 2 items. Failures and repeated names: eval-runs E24.

**Decision:** pending the user (v2 proposed in E24).

## 2026-12-23: cluster_name v1, 20 random clusters

**Question:** does the scaffold `cluster_name` prompt give names that fit B9's clusters, before a full run over all of them?

| | |
| --- | --- |
| Command | `uv run moviegraph benchmark --prompt cluster_name --n 20`, from `pipeline/`, run by Claude with the user's approval |
| Prompt | `cluster_name` v1, fingerprint `0e91b1de5fe99910` (text: llm-findings Appendix A) |
| Model | `llama3.1:latest` (`summary_model`), temperature 0.3, `max_tokens` 80, 4 workers |
| Sample | 20 of the 243 clusters (66 broad + 177 sub, eval-runs E23), seed 0: 2 broad, 18 sub |
| Output | `data/llm/benchmarks/cluster_name-llama3.1_latest-20261223-091244.jsonl` |

**Results:**
- 20 of 20 valid JSON, 11.3 s wall (6,397 clusters/hour), mean 32.5 output tokens, none at the limit. A full run is under a minute.
- **By eye (Claude, each name against its 10 titles): about 16 of 20 fit well**, e.g. "Hindi Horror Comedies" (Stree 2, Bhool Bhulaiyaa), "Zombie Apocalypse Comedies" (Shaun of the Dead, Zombieland), "War Trauma Classics" (Apocalypse Now, Platoon, The Deer Hunter), "Galactic Space Opera Saga" (Star Wars), "Hong Kong Action Cinema" (Infernal Affairs, Hard Boiled; The Raid is Indonesian), "Faith-Based Dramas", "Modern Superhero Blockbusters".
- **Weak or wrong:**
  - "Anthology" used for groups that are not anthologies, twice: "Psychological Horror Anthology" (Split, The Village), "Apocalyptic Horror Anthology" (A Quiet Place, I Am Legend).
  - "Tollywood Action Blockbusters … from the Telugu film industry" for a mixed South Indian and Hindi group (Jailer 3 and Ghilli are Tamil, Simmba Hindi).
  - Too narrow for the titles: "Classic Hollywood RomCom" (All About Eve, Singin' in the Rain), "Holocaust Dramas" (Doctor Zhivago, The Brutalist).
- **Duplicate:** broad 55 (29 films, unsplit) and its only sub-cluster, which has the same members, were named separately: "Underdog Sports Dramas" and "Indian Sports Dramas". Fixed in the job: such a sub-cluster now shares its broad cluster's item and name (243 clusters, 217 LLM items).
- Sibling sub-clusters were not compared: the sample has no two sub-clusters of the same broad cluster side by side, so whether siblings get distinct names is untested.

**Decision:** pending the user. Proposed: run v1 on all 217 items, then score it with the name-fit judge (spec: ≥ 90%); a v2 (no "anthology" unless the films are anthologies; name the industry only when every title shares it) only if the judge or the user's review asks for it.

## 2026-12-22: premise v5 full run (production queue)

**Question:** does premise v5 complete over the whole catalog, and do the comedy-kind measures hold at full scale?

| | |
| --- | --- |
| Command | `uv run moviegraph llm-job premise --hours 2.5`, from `pipeline/`, in the user's own terminal |
| Prompt | `premise` v5, fingerprint `bc0b951adfc97826`; queue fingerprint `1e96d81130e2e027` |
| Model | `llama3.1:latest`, 4 workers, settings as in the v5 benchmark |
| Log | `data/logs/llm-premise-20261222-081844.log` |
| Output | `data/llm/premise.parquet`, frozen as `premise-v5.parquet` (+ `.json` record); v3 stays in `premise-v3.parquet` |

**Results** (`premise_measures` over the joined lines, split back into fields by the new `llm_outputs.premise_rows`; all 10,000 lines of both runs parse; comedies are the 3,311 catalog films with comedy among their top-level Wikidata genres)

| Measure | v3 full run | v5 full run |
| --- | --- | --- |
| Comedies with a comedy kind | 27% (of 3,311) | 61% |
| Comedies with a bare comedy kind ("absurdist comedy") | 433 | 783 |
| Non-comedies with a comedy kind | 193 of 6,689 (2.9%) | 685 (10.2%) |
| Kind contains a prompt kind example | 326 (106 "body-swap comedy") | 218 |
| Distinct kinds | 34% | 47% |
| Forbidden words (outside style) | 376 | 514 |
| Premise or tone example echo | 1,050 | 1,313 |
| Title words in the answer | 934 | 964 |
| Style named / names a place / American or Hollywood | 99% / 91% / 54% | 99% / 89% / 53% |
| Films with no style (left out of the style block) | 63 | 108 |

- **Completion:** 10,000 of 10,000 done, 0 failed, 08:18 to 10:07 (1.8 hours) at 5,511 films/hour.
- **Comedy words in kind (v5, first match):** romantic comedy 630, black comedy 621, absurdist 482, satire 327, cringe 244, slapstick 184, screwball 79 (v3: romantic comedy 506, satire 293, black comedy 101). "Cringe comedy" is new and frequent (320 kinds), mostly on broad studio comedies (Daddy's Home 2, American Wedding, Sisters).
- **Non-comedies:** 298 of the 685 are "black comedy". Top-level genres of the 685: drama 332, thriller 170, crime 118, action 118, horror 101; 97 have no Wikidata genre. Some are defensible (True Romance, Ace in the Hole, The House That Jack Built), many are not (Ilsa, She Wolf of the SS; Logan's Run "sci-fi action satire"; Dada "drama, romantic comedy"). Kinds have also become comma lists ("Black comedy, satirical thriller").
- **Reading:** the benchmark direction holds at scale: far more comedies named by kind, more distinct kinds, the body-swap echo gone. The cost is larger than the 100-film sample suggested: one non-comedy in ten now carries a comedy kind, and bare comedy kinds nearly doubled.
- **Use:** B8 (`llm_embedding_style_v5`) scored against B7 (eval-runs E15).

## 2026-12-22: premise v5 (subject and comedy kind), spot-check and random samples

**Question:** does v5 keep v4's comedy kinds without losing the subject (llm-findings F15)?

| | |
| --- | --- |
| Commands | `uv run moviegraph benchmark --prompt premise --spotcheck`, then `--n 100` (seed 0), from `pipeline/`. Run by Claude Code with the user's approval |
| Prompt | `premise` v5, fingerprint `bc0b951adfc97826`: the "body-swap comedy" example dropped; kind asks for subject and comedy kind together (llm-findings.md, Appendix A) |
| Model | As in v2 |
| Files | `data/llm/benchmarks/premise-spotcheck-llama3.1_latest-20261222-080827.jsonl`, `premise-llama3.1_latest-20261222-080938.jsonl` |

**Results** (`premise_measures`; `comedy_kind_bare` and `kind_example_echo` are new and recomputed for v3 and v4)

| Sample | Version | Films/hour | Comedies with a comedy kind | Bare comedy kind | Non-comedies with one | Kind example echo | Forbidden words | Distinct kinds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 50 spot-check | v3 | 4,146 | 5 of 15 | 1 | 0 of 35 | 1 | 6 | 96% |
| 50 spot-check | v4 | 4,193 | 10 of 15 | 5 | 0 of 35 | 3 | 8 | 96% |
| 50 spot-check | v5 | 4,109 | 11 of 15 | 3 | 0 of 35 | 1 | 6 | 100% |
| 100 random | v3 | 5,159 | 10 of 36 | 7 | 2 of 64 | 3 | 5 | 83% |
| 100 random | v4 | 5,272 | 16 of 36 | 14 | 7 of 64 | 2 | 9 | 79% |
| 100 random | v5 | 5,226 | 18 of 36 | 10 | 11 of 64 | 1 | 9 | 88% |

- **Subject back:** Everything Everywhere "Absurdist multiverse comedy", Back to the Future "time travel comedy", Spies Like Us "absurdist spy comedy".
- **Cost:** "black comedy" on 9 random non-comedies, mostly crime films (Blood Simple, No Sudden Move, Udta Punjab, Kennedy).
- **Still bare:** Groundhog Day "absurdist comedy"; City Lights "poor man romantic comedy".
- **Decision (proposed, the user decides):** run v5 in full and score B8 against B7 (llm-findings F16).

## 2026-12-21: premise v4 (comedy kind), spot-check and random samples

**Question:** does asking `kind` to name the kind of comedy (the user's fix 2 in eval-runs E13) give comedies a comedy kind without leaking it into non-comedies?

| | |
| --- | --- |
| Commands | `uv run moviegraph benchmark --prompt premise --spotcheck`, then `--n 100` (seed 0), from `pipeline/`. Run by Claude Code with the user's approval |
| Prompt | `premise` v4, fingerprint `17a6537c3d10e9e3`: v3 plus one sentence on the kind line (llm-findings.md, Appendix A) |
| Model | As in v2 |
| Files | `data/llm/benchmarks/premise-spotcheck-llama3.1_latest-20261221-205524.jsonl`, `premise-llama3.1_latest-20261221-205634.jsonl` |

**Results** (`moviegraph bench-report`; the comedy measures are new, `premise_measures` with the catalog's comedies by Wikidata top-level genre; forbidden words recounted without "black comedy")

| Sample | Version | Films/hour | Valid | Comedies with a comedy kind | Non-comedies with one | Forbidden words | Example echo | Distinct kinds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 50 spot-check | v3 | 4,146 | 50 | 5 of 15 | 0 of 35 | 6 | 15 | 96% |
| 50 spot-check | v4 | 4,193 | 50 | 10 of 15 | 0 of 35 | 8 | 16 | 96% |
| 100 random | v3 | 5,159 | 100 | 10 of 36 | 2 of 64 | 5 | 7 | 83% |
| 100 random | v4 | 5,272 | 100 | 16 of 36 | 7 of 64 | 9 | 9 | 79% |

- **Better:** Groundhog Day "absurdist comedy", Parasite "social satire, dark comedy", Fargo "black comedy, crime thriller", Silent Movie "slapstick comedy".
- **Worse:** the kind drops its subject and copies the example: Everything Everywhere "Absurdist body-swap comedy" (v3 "Multiverse sci-fi comedy"), Back to the Future "body-swap comedy" (v3 "Time-travel comedy").
- **Doubtful:** Amélie "deadpan romantic comedy", Singin' in the Rain "screwball comedy"; City Lights unchanged ("silent romantic comedy").
- **Decision (proposed, the user decides):** don't run v4 in full; try a v5 without the body-swap example that asks for subject and comedy kind together (llm-findings F15).

## 2026-12-21: premise v3 full run (production queue)

**Question:** does premise v3 complete over the whole catalog, and do the style answers look like the benchmark's?

| | |
| --- | --- |
| Command | `uv run moviegraph llm-job premise --hours 2.5`, from `pipeline/`, in the user's own terminal |
| Prompt | `premise` v3, fingerprint `262333ea00e1c6fc`; queue fingerprint `d0c713d20f86c1df` |
| Model | `llama3.1:latest`, 4 workers, settings as in the v3 benchmark |
| Log | `data/logs/llm-premise-20261221-173446.log` |
| Output | `data/llm/premise.parquet` (the v2 output is kept as `premise-v2.parquet`) |

**Results**
- **Completion:** 10,000 of 10,000 films done, 0 failed, from 17:34 to 19:23 (1.8 hours) at 5,505 films/hour.
- **Style** (computed with `features/blocks.py` `split_style` and `llm_outputs.STYLE_PLACE` over the joined lines):
  - Named for 9,937 of 10,000 films (99.4%); 32% of the named styles are distinct.
  - 91% name a country or region, 54% say American or Hollywood.
  - Most common: American New Wave 242, American independent cinema 185, Bollywood melodrama 154, French New Wave 152, American indie drama 138, American neo-noir 118 (and "American Neo-Noir" 114 more), British period drama 114, Hollywood Blockbuster 111.
  - "French New Wave" for 152 films and "American New Wave" for 242 are far more than those movements hold: the benchmark's finding that movement names are applied by country alone (llm-findings F14) holds at full scale.
- **Use:** B7 and the ablation B7a were scored on this output (eval-runs E12).

## 2026-12-21: premise v3 (style field), spot-check and random samples

**Question:** can a `style` field (film movement or national tradition) bring back what B6 lost (Breathless, Bicycle Thieves, Metropolis, A Separation, City of God; eval-runs E11) without putting a country on every film?

| | |
| --- | --- |
| Commands | `uv run moviegraph benchmark --prompt premise --spotcheck`, then `--n 100` (seed 0), from `pipeline/`. Run by Claude Code with the user's approval (option 2 of E11's follow-up) |
| Prompt | `premise` v3, fingerprint `262333ea00e1c6fc`: `structure` replaced by `style`, the title forbidden (llm-findings.md, Appendix A) |
| Model | As in v2 |
| Files | `data/llm/benchmarks/premise-spotcheck-llama3.1_latest-20261221-165456.jsonl`, `premise-llama3.1_latest-20261221-165609.jsonl` |

**Results** (`moviegraph bench-report`; style measures new in v3, defined in `evals/metrics/llm_outputs.py`)

| Sample | Version | Films/hour | Valid | Forbidden words (outside style) | Example echo | Distinct kinds | Style named | Distinct styles | Style names a country or region | Title words in answer |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 50 spot-check | v2 | 4,258 | 50 | 7 | 6 | 96% | | | | |
| 50 spot-check | v3 | 4,146 | 50 | 6 | 15 | 96% | 100% | 82% | 48 of 50 (27 American or Hollywood) | 5 |
| 100 random | v2 | 5,539 | 100 | 6 | 5 | 83% | | | | |
| 100 random | v3 | 5,159 | 100 | 5 | 7 | 83% | 98% | 87% | 95 of 100 (50 American or Hollywood) | 8 |

The country counts are `style_place_share` (0.96, 0.95) and `style_american_share` (0.54, 0.50) in `premise_measures`, which match a fixed list of country, region and industry words (`STYLE_PLACE`).

- **Target films:** right for Breathless ("French New Wave"), Bicycle Thieves ("Italian Neorealism"), Metropolis ("German Expressionist"), A Separation ("Iranian New Wave") and City of God ("Brazilian neorealism").
- **"none" is ignored:** nearly every film gets a style, and most of them are a nationality with a film-history name ("American neo-noir", "Hollywood Blockbuster").
- **Movement names applied by country:** "French New Wave" for Amélie, District 13 and The Three Musketeers; "Italian Neo-Realism" for Another Simple Favor; "Hong Kong action cinema" for The Matrix and Charlie's Angels.
- **Title words:** the 5 and 8 hits are descriptive words ("a taxi driver", "a deadly alien", "a bicycle is stolen"), not leaks.
- **Full run estimate:** 10,000 films at about 5,200 films/hour is about 1.9 hours. v3 changes the fingerprint, so every film is queued again.
- **Decision (proposed, the user decides):** use v3, but embed style as its own small block rather than inside the premise line, so its weight caps the country pull (llm-findings F14).

## 2026-12-21: premise full run (production queue)

**Question:** does premise v2, with the structure field left out of the line, complete over the whole catalog at the benchmark's rate?

| | |
| --- | --- |
| Command | `uv run moviegraph llm-job premise --hours 2.5`, from `pipeline/`, in the user's own terminal |
| Prompt | `premise` v2, fingerprint `8b011005502dc321`; queue fingerprint `f66a066dd094dccf` (prompt + Ollama tag) |
| Model | `llama3.1:latest`, 4 workers, settings as in the v2 benchmark |
| Log | `data/logs/llm-premise-20261221-142530.log` |
| Output | `data/llm/premise.parquet` |

**Results**
- **Completion:** 10,000 of 10,000 films done, 0 failed, from 14:25 to 16:13 (1.8 hours) at 5,563 films/hour. That is the random-sample rate (5,539).
- **Format:** no line contains "Told as", so the new `postprocess` is in effect. Examples: Heat, "Crime drama, heist thriller. A professional thief and a dedicated cop engage in a cat-and-mouse game. Tone: tense, nuanced, melancholy."; Arrival, "Sci-fi, philosophical drama. Humans communicate with aliens, altering their perception of time. Tone: thoughtful, introspective, existential."
- **Use:** variants B5 and B6 were scored on this output (eval-runs E10).

## 2026-12-21: premise v2, spot-check and random samples

**Question:** does premise v2 fix what the v1 run found (copied examples, "nonlinear" for films told in order, nationality words), and is it ready for the full run?

**Setup:** the same as v1 below, except for the prompt and the files.

| | |
| --- | --- |
| Commands | `uv run moviegraph benchmark --prompt premise --spotcheck`, then `uv run moviegraph benchmark --prompt premise --n 100` (seed 0), from `pipeline/`. Run by Claude Code with the user's approval. |
| Prompt | `premise` v2, fingerprint `8b011005502dc321` (llm-findings.md, Appendix A) |
| Files | `data/llm/benchmarks/premise-spotcheck-llama3.1_latest-20261221-131109.jsonl`, `premise-llama3.1_latest-20261221-131221.jsonl` |

**Results** (`moviegraph bench-report`; the v1 rows are repeated for comparison)

| Sample | Version | Films/hour | Valid | Hit token limit | Output tokens | "Nonlinear" | "Linear" | Forbidden words | Example echo | Distinct kinds | Premise words |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 50 spot-check | v1 | 4,235 | 50 | 0 | 61.2 | 74% | 22% | 6 | 5 | 98% | 12.5 |
| 50 spot-check | v2 | 4,258 | 50 | 0 | 57.3 | 38% | 60% | 7 | 6 | 96% | 12.8 |
| 100 random | v1 | 5,094 | 100 | 0 | 59.4 | 42% | 48% | 4 | 3 | 87% | 12.2 |
| 100 random | v2 | 5,539 | 100 | 0 | 56.2 | 22% | 74% | 6 | 5 | 83% | 13.3 |

- **Full run estimate:** about 10,000 films at about 5,500 films/hour comes to about 1.8 hours.
- **Example echo:** no v2 premise copies its example, and Groundhog Day now reads "A man is stuck in a time loop, reliving the same day repeatedly." All 11 v2 echoes come from the tone measure: two of "tense, wry, bleak" in one answer. That covers No Country, Fargo, Rear Window, Breathless and The Good, the Bad and the Ugly, plus Casino Royale, The Strangers, Pitch Black and V for Vendetta among the random films. These words are common for such films, so this count can't tell copying from a fair choice. Still, nine dark thrillers sharing "tense … bleak" makes their tone lines alike, which pulls them together in the embedding.
- **Structure:** half as many "nonlinear" answers as v1, but still mostly wrong.
  - About 8 of the 20 spot-check answers other than "linear" are right: Pulp Fiction, Eternal Sunshine, Arrival, Rashomon, Annie Hall, City of God, 3 Idiots (frame story) and Titanic (frame story).
  - The rest are wrong: Blade Runner, 2001, The Matrix, Parasite, Spirited Away, Akira, Pan's Labyrinth, Metropolis, Amélie and The Good, the Bad and the Ugly are all told in order.
  - On the random films, "nonlinear" lands on straight genre films (Fast Charlie, Baby Driver, Kennedy, Devara: Part 1), and some answers are free text ("Linear with mid-credits and post-credits scenes").
- **Forbidden words:** no better (7 and 6, against 6 and 4).
  - Some are the premise itself: "Nazi" (Schindler's List, Casablanca), "Soviet" (Dr. Strangelove), "Black" (Get Out), "World War" (The Tin Drum).
  - Others are leaks: "Brazilian slum" (City of God), "British officer" (Lawrence of Arabia), "American Southwest", "Indian family drama", "Scottish clan leader", "Spanish galleon", "Russian coup".
  - Places the measure does not list also get through: "Texas", "19th century Australia", "U.S. submarine".
- **Kind and premise** stay specific and mostly right: "multiverse sci-fi comedy-drama", "time travel comedy adventure", "Spaghetti Western", "Social Horror Thriller", "Cold War satire".
- **Decision (user, 2026-12-21):**
  - Use v2 for the full run, but leave the structure field out of the embedded line. The model is still asked for it, but `postprocess` now joins only "<Kind>. <Premise>. Tone: <tone>.". The queue stores the joined line, not the JSON, so the change went in before the run.
  - Nationality words stay as a known limitation (llm-findings T11).

## 2026-12-21: premise v1, spot-check and random samples

**Question:** does the new `premise` prompt (eval-runs E9) give usable kind, premise, tone and structure lines, and how long would the full run take?

**Setup**

| | |
| --- | --- |
| Commands | `uv run moviegraph benchmark --prompt premise --spotcheck` (the 50 spot-check films), then `uv run moviegraph benchmark --prompt premise --n 100` (seed 0), from `pipeline/`, run by Claude Code with the user's approval |
| Prompt | `premise` v1, fingerprint `7ee725b57d6fcee1` (text in llm-findings.md, Appendix A) |
| Model | `llama3.1:latest` (`premise_model`), Ollama 0.40.25, Q4_K_M, 4 workers, `num_ctx` 4096, temperature 0.1, `max_tokens` 120 |
| Files | `data/llm/benchmarks/premise-spotcheck-llama3.1_latest-20261221-093945.jsonl`, `premise-llama3.1_latest-20261221-094102.jsonl` |

**Results** (`moviegraph bench-report`; measures defined in `evals/metrics/llm_outputs.py`)

| Sample | Films/hour | Valid | Hit token limit | Output tokens | "Nonlinear" | "Linear" | Forbidden words | Example echo | Distinct kinds | Premise words |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 50 spot-check | 4,235 | 50 | 0 | 61.2 | 74% | 22% | 6 | 5 | 98% | 12.5 |
| 100 random | 5,094 | 100 | 0 | 59.4 | 42% | 48% | 4 | 3 | 87% | 12.2 |

- **Full run estimate:** 10,000 films at about 5,100 films/hour is about 2 hours. The spot-check rate is lower because only 50 items keep 4 workers busy for less time.
- **By eye (the 50 spot-check lines):**
  - `kind` is specific and mostly right: "Time-loop comedy" (Groundhog Day), "Multiverse sci-fi comedy" (Everything Everywhere), "Romantic drama, sci-fi, memory exploration" (Eternal Sunshine), "First-contact sci-fi" (Arrival), "Cold War satire, black comedy" (Dr. Strangelove), "Spaghetti Western" (The Good, the Bad and the Ugly), "Quirky romantic comedy" (Amélie), "Silent romantic comedy" (City Lights). Pulp Fiction's premise names its structure: "Interconnected crime stories with non-linear narrative".
  - `structure` is noise: "nonlinear" for linear films (The Godfather, The Dark Knight, The Matrix, Seven Samurai, Spirited Away, Metropolis).
  - Groundhog Day's premise is the prompt's example word for word; "melancholy … cerebral" tones (the example) appear for Blade Runner, 2001, Arrival and Metropolis.
  - Forbidden words: "German industrialist", "Jewish workers", "British officer", "WWI", "Comanche", "Nazi-occupied". Get Out's premise names race ("A Black man … white girlfriend's family"), which is the film's premise, not a leak.
- **Decision:** revise to v2 before the full run: examples that describe no spot-check film, "linear" as the default structure, and an example of how to drop a nationality.

## 2026-12-20: reception_summary full run (production queue)

**Question:** does prompt v5 behave over all 8,546 films as it did on the 100-film samples, and does the run complete?

**Setup**

| | |
| --- | --- |
| Command | `uv run moviegraph llm-job reception_summary --hours 2`, from the user's terminal |
| Prompt | `reception_summary` v5, prompt fingerprint `79970d740c9509c8`; queue fingerprint `92cb45fe33ff147f` (prompt + Ollama tag) |
| Model | `llama3.1:latest`, Ollama 0.40.25, 4 workers, `num_ctx` 4096, temperature 0.2, `max_tokens` 160 |
| Items | Every catalog film with `has_reception` (Reception of 100+ words): 8,546, most popular first |
| Log | `data/logs/llm-reception_summary-20261220-164508.log` |
| Output | `data/llm/reception_summary.parquet` (qid, summary) |

**Results** (measures from `evals/metrics/llm_outputs.py`, computed over the queue's outputs and inputs)

| | Full run | v5 samples (4 × 100, mean) |
| --- | --- | --- |
| Wall time | 16:45:08 → 18:11:41, 1 h 27 min, one session | |
| Throughput | 5,924 films/hour | 5,581 |
| Done / failed | 8,545 / 1 | 100 / 0 each |
| Words, mean (min–max) | 74.7 (15–129) | 75.7 |
| Source words | 71.0% | 73.5% |
| Unsupported pacing | 28.4% | 25.8% |
| Generic filler | 9.9% | 5.8% |
| With quotes | 55.2% (2.8 per summary) | 57.0% |
| "Not mentioned" sentences | 2.9% | 2.5% |
| Names a critic or publication | 6 (0.1%) | 0 |
| Money or percent | 5 (0.1%) | 0 |
| Preamble | 0 | 0 |

**What the numbers say**
- **Complete:** 8,545 of 8,546 films have a summary. The one failure is *Street Fighter II: The Animated Movie* (Q929998, 111-word Reception): both tries came back empty after postprocessing, so its movie document will have no "Critics:" line.
- **Matches the samples:** source words, unsupported pacing, quotes and "not mentioned" are within the run-to-run spread seen in llm-findings F9. Generic filler is higher (9.9% against 5–7 in 100); see F10.
- **Residue:** 6 summaries name a source (for example "Guardian" in *Thor: Ragnarok*, "Ebert" in *My Dinner with Andre*) despite the prompt; 42 summaries are under 30 words, mostly where the Reception text itself is short.
- **Throughput:** 6% above the sample mean, as with themes (production keeps 4 requests in flight throughout).

## 2026-12-20: reception_summary v5, repeat runs and qwen

**Question:** how much do the measures move when the same setting is rerun (llm-findings Q1)? And does qwen close the gap on the final prompt (Q2)?

**Setup:** as in the next section: the same 100 films, prompt v5 (fingerprint `79970d740c9509c8`), Ollama 0.40.25, model digests as in llm-findings. Three more llama runs, plus one qwen run. These are the first runs whose files record the server and model metadata.

```bash
cd pipeline
uv run moviegraph benchmark --prompt reception_summary --n 100 --model llama3.1:latest   # x3
uv run moviegraph benchmark --prompt reception_summary --n 100 --model qwen3:8b
uv run moviegraph bench-report
```

**Results** (run 1 is the v5 run from the next section):

| Run | Films/hour | Hit limit | Words | Source words | Unsupported pacing | Generic filler | With quotes | "Not mentioned" |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| llama3.1, run 1 (15:05) | 5,767 | 1 | 75.3 | 73.1% | 19 | 5 | 53 | 2 |
| llama3.1, run 2 (15:26) | 5,186 | 1 | 76.2 | 74.6% | 30 | 5 | 58 | 3 |
| llama3.1, run 3 (15:28) | 5,716 | 0 | 75.9 | 73.0% | 29 | 7 | 63 | 3 |
| llama3.1, run 4 (15:29) | 5,653 | 1 | 75.3 | 73.3% | 25 | 6 | 54 | 2 |
| qwen3, v5 (15:30) | 4,907 | 0 | 78.2 | 47.4% | 58 | 22 | 1 | 0 |

No run had a preamble, named a critic or publication, or quoted money or a percentage.

**What the numbers say**
- Rerunning the same setting moves the count measures by up to 11 in 100. Unsupported pacing has an SD of 5.0 over the four llama runs; source-word share is stable to about 1 point.
- The first v5 run was the best of the four, so the earlier claim that v5 "halved" unsupported pacing claims is withdrawn (llm-findings F7).
- qwen improves on v5 (filler 44 → 22, pacing 65 → 58), but llama's lead holds well outside the noise.

**Decision:** none changed. `summary_model` stays `llama3.1:latest` with prompt v5.

## 2026-12-20: reception_summary prompt, llama3.1 vs. qwen3

**Question:** which candidate should write the ~80-word reception summaries (tone, pacing, themes, style from the Wikipedia Reception section) that go into the movie documents of variants B and C and into search?

**Setup:** as for themes below (same server, hardware, options, sample seed 0, no queue or retries), except:

| | |
| --- | --- |
| Prompt | `reception_summary` v2 (both models), then v3–v5 (llama only); temperature 0.2, `max_tokens` 160, text output |
| Input | Reception section as ingested (cut to 600 words at ingest) |
| Sample | 100 random films among the 8,546 with a Reception section of at least 100 words |

```bash
cd pipeline
uv run moviegraph benchmark --prompt reception_summary --n 100 --model llama3.1:latest
uv run moviegraph benchmark --prompt reception_summary --n 100 --model qwen3:8b
```

**Results.** Faithfulness checks are rough automatic proxies (the judge model comes in milestone 5). "Source words" is the share of a summary's content words (more than 3 letters, minus stop words) that appear in the Reception text. "Unsupported pacing" counts summaries that make a pacing claim when the Reception text has no pacing word (pace, slow, fast, brisk, drag, tempo, ...).

| Model, prompt | Films/hour | Valid | Words, mean | Hit token limit | Source words | Unsupported pacing | Generic filler | Quotes per summary |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `qwen3:8b`, v2 | 5,127 | 100% | 71.7 | 0 | 44% | 65 | 44 | 0.0 |
| `llama3.1:latest`, v2 | 5,519 | 100% | 70.3 | 0 | 69% | 34 | 9 | 4.5 |
| `llama3.1:latest`, v3 | 5,281 | 100% | 70.5 | 0 | 72% | 32 | 6 | 4.5 |
| `llama3.1:latest`, v4 | 5,832 | 100% | 68.2 | 0 | 72% | 37 | 2 | 5.0 |
| `llama3.1:latest`, v5 | 5,767 | 100% | 75.3 | 1 | 73% | 19 | 5 | 2.9 |

None of the runs had a preamble, named a critic or publication, or quoted a rating or box-office figure.

**By eye**

- `qwen3` paraphrases into the four requested topics and fills gaps with plausible but unsupported claims ("The pacing is deliberate", "Themes revolve around identity and storytelling"), and with filler such as "themes were appreciated" or "overall cohesive feel".
- `llama3.1` stays close to the text and quotes critics' own words ("handsome, sombre and meditative", "thoughtfully acted but solemn slog"). That suits an embedding used for search, where users type the same kind of adjectives.
- Most of llama's flagged pacing claims rest on real source words that the proxy misses ("logy", "hyperactive", "lagging in the latter half").
- Prompt changes, on llama only:
  - v3 ("leave out any of these the text does not mention") made the model write "The pacing was not mentioned."
  - v4 ("skip it without remarking on it") made that worse: 6 of 100 summaries.
  - v5 drops the checklist framing ("describe the film as critics saw it: its tone, pacing, themes and style, as far as the text discusses them"). Its first run halved unsupported pacing claims and used fewer quotes. **Corrected later the same day:** repeat runs put v5 at 25.8 on average (19–30), so the pacing gain is about a quarter and not established. The drop in quoting held. See the next section and llm-findings F7 and F9.
- Code fixes: postprocess also drops sentences that only say a topic was not mentioned, and trims a last sentence cut off by the token limit (1 of 100 in v5).

**Decision (2026-12-20):** the user chose `llama3.1:latest`, set as `summary_model` in `pipeline/config/models.yaml`, with prompt v5 (fingerprint `79970d740c9509c8`). At ~5,700 films/hour the 8,546 summaries take about 1.5 hours. `summary_model` also drives cluster names until that prompt is benchmarked in milestone 4.

## 2026-12-20: themes full run (production queue)

**Question:** does the chosen setup hold over the whole catalog, and how does production throughput compare with the benchmark estimate?

**Setup**

| | |
| --- | --- |
| Command | `uv run moviegraph llm-job themes --hours 3`, from the user's terminal |
| Prompt | `themes` v2, fingerprint `4c22dc7fa6f91fe6`; queue fingerprint `02ff674b8710ad6e` (prompt + Ollama tag) |
| Model | `llama3.1:latest` (digest `46e0c10c039e…`), Ollama 0.40.25, 4 workers, `num_ctx` 4096 |
| Items | All 10,000 catalog films, most popular first; plot cut to 900 words |
| Handling | Each item gets one in-call retry on invalid JSON (`call_with_validation`); items still failing are marked failed and retried next session |
| Log | `data/logs/llm-themes-20261220-112919.log` |

**Results**

| | |
| --- | --- |
| Wall time | 11:29:20 → 12:59:01, about 1 h 30 min, one session |
| Throughput | 6,694 films/hour (first batch: 4,474/hour) |
| Done / failed | 10,000 / 0 |
| Themes per film | 6–12, mean 10.7 |
| Distinct themes | 12,531, of which 4,904 are on ≥ 2 films |
| Most common | redemption (3,415 films), self discovery, deception, betrayal, revenge |

**What the numbers say**
- **Faster than the estimate:** production ran 48% faster than the 100-film benchmark (6,694 against 4,509 films/hour). The benchmark's figure includes model loading, and its last items run with fewer than 4 requests in flight. Use benchmark throughput as a lower bound when sizing sessions.
- **No failures:** none of the 10,000 items failed for good. The queue records an `attempts` count of 0 for every item, which counts only failed calls; the in-call JSON retries are not recorded. How many answers needed a second try is therefore unknown, and logging those retries is a cheap improvement.
- **Vocabulary:** the long tail and the synonym split ("revenge" 1,802 films, "vengeance" 1,341) are discussed in llm-findings F4.

## 2026-12-20: themes prompt, llama3.1 vs. qwen3

**Question:** which of the two step 0 candidates should run the `themes` job (8–12 themes per film from its Wikipedia plot, feeding the themes feature block)?

**Setup**

| | |
| --- | --- |
| Prompt | `themes` v1, fingerprint `399e8ead552505eb`, temperature 0.1, `max_tokens` 120, JSON schema output |
| Input | Plot section cut to 900 words |
| Sample | 100 films drawn at random (seed 0) from the 10,000-film catalog (ingest v4); the same films for both models |
| Server | Ollama 0.40.25, `OLLAMA_NUM_PARALLEL=4`, `num_ctx` 4096; 4 requests in flight |
| Hardware | RTX 5060 Ti 16 GB; both models run fully on the GPU |
| Model options | `qwen3:8b` with `think: false` (otherwise hidden reasoning uses up the token budget) |
| Mode | No queue, no retries: every answer is scored as the model gave it |

```bash
cd pipeline
uv run moviegraph benchmark --prompt themes --n 100 --model llama3.1:latest
uv run moviegraph benchmark --prompt themes --n 100 --model qwen3:8b
```

**Results**

| Model | Films/hour | Wall time | Valid JSON | Output tokens, mean / max (limit 120) | Hit token limit | Themes per film | Distinct themes | Theme uses shared by ≥ 2 films |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `llama3.1:latest` (8B) | 4,509 | 79.8 s | 100% | 52.9 / 73 | 0 | 10.7 | 526 | 63% |
| `qwen3:8b` | 4,470 | 80.5 s | 100% | 60.0 / 75 | 0 | 9.7 | 485 | 62% |

"Theme uses shared by ≥ 2 films" matters because the themes block keeps only themes that at least 2 films share (TF-IDF `min_films: 2`); a theme no other film has adds nothing to similarity.

**What the numbers say**

- Speed and reliability are a tie. At ~4,500 films/hour either model covers the full catalog in about 2.2 hours, inside one resumable session.
- The 120-token limit is safe: no answer came within 45 tokens of it.

**By eye** (reading all 100 films side by side)

- `llama3.1` gives more concrete, film-specific themes, such as "water scarcity", "food as love" and "hunting obsession". It sometimes joins two themes into one ("loyalty and betrayal"), which then matches fewer films.
- `qwen3` leans on generic themes: "moral ambiguity" appears in 24 of the 100 films and "betrayal" in 47 (llama: 25). Once it produced an alliterative list ("reconnecting, recklessness, retribution, revelation, …") instead of themes.
- Both spell the same theme two ways ("self discovery" and "self-discovery"), so the themes job now treats hyphens as spaces.
- Most common themes per model: llama: redemption, deception, revenge, betrayal, loyalty; qwen: betrayal, revenge, moral ambiguity, redemption, survival.

**Decision (2026-12-20):** `llama3.1:latest` runs the themes job: specific themes are the ones that tell films apart, though the measured gap is small. It is set as a new model key, `themes_model`, in `pipeline/config/models.yaml`, so `summary_model` (reception summaries, cluster names) stays open until those prompts are benchmarked. The `themes` prompt moved to that key as v2 (fingerprint `4c22dc7fa6f91fe6`); the prompt text is unchanged from the v1 benchmarked here.

**Not covered:** the `reason` prompt the spec names for the 500-item benchmark needs per-pair evidence that exists only from milestone 5; it is benchmarked then, along with the judge model.


## 2026-12-19: Ollama speed check and qwen3 thinking

**Question:** do both candidate models run on the GPU, and how fast? This was a setup check before any prompt existed.

**Setup**

| | |
| --- | --- |
| Server | Ollama updated from 0.32.5 to 0.40.24 (to 0.40.25 by the next day); `OLLAMA_NUM_PARALLEL=4`, set as a user environment variable and confirmed in the server log after a restart |
| Hardware | RTX 5060 Ti 16 GB, driver 621.47 |
| Models | `llama3.1:latest` (8B, Q4_K_M) and `qwen3:8b` (8.2B, Q4_K_M), the same digests as in the later runs |
| Test | One warm request per model, generating 200 tokens. The exact command and prompt were not recorded; speed is Ollama's reported eval rate |

**Results**

| Model | On GPU | Memory | Warm speed |
| --- | --- | --- | --- |
| `llama3.1:latest` | 100% | ~7–7.5 GB | 81 tokens/s |
| `qwen3:8b` | 100% | ~7–7.5 GB | 74 tokens/s |

**What the numbers say**
- **Both fit:** either model fits on the 16 GB card with room for 4 parallel requests.
- **Qwen3 thinking:** with default settings, qwen3 spends its token budget on hidden reasoning before it answers. Requests to qwen3 now send `"think": false` (`llm.tag_options` in `config/models.yaml`); see llm-findings F1.
- **Weak record:** the test prompt and command were not kept, so this run cannot be repeated exactly. Treat its numbers as indicative.
