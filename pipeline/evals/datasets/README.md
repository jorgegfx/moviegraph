Hand-made eval sets (small, committed):
- spotcheck_50.csv: 50 well-known titles across genres and decades
- must_include_pairs.csv: 222 (source, target) pairs the user expects in the source's list, scored as
  recall@5, recall@20 and found@50 by `moviegraph pairs` (eval-runs E14). Filled by Claude at the user's request
  (2026-12-21): 26 pairs the user named in the B6 and B7 reviews, 32 chosen by Claude from general film knowledge
  without looking at any variant's lists; the `origin` column says which. Columns:
  - split: dev (used while tuning) or test (held out until the step 3 pick). Split by source film, so a source's
    pairs are all dev or all test; aim for about 25 and 25.
  - source_title, source_year, target_title, target_year: as in the catalog; the year tells remakes apart.
  - kind: what the pair tests, one of premise, movement, comedy, tone, genre, people (for a per-kind breakdown).
  - why: one line on what the two films share.
  - origin: "user (B6 review)", "user (B7 review)", "user (B8 review)" or "claude". User pairs were named while
    reviewing a variant's lists, so they lean towards (or against) that variant; only "claude" pairs were chosen without
    seeing any list (eval-runs E17).
  - source_qid, target_qid: filled by `moviegraph pairs --resolve`, which checks that both films are in the catalog
    once and not in the same series (series members are kept out of the lists, so such a pair can never be found).
  Splits were assigned by source film, shuffled with seed 0 within each origin and alternated: 28 dev, 30 test.
  2026-12-22: 16 pairs from the user's B8 review added; sources already in the set keep their split, the 6 new ones
  were shuffled with seed 0 and alternated. Now 74 pairs: 35 dev, 39 test.
  2026-12-22, later: 151 "claude" pairs added, written before any check and checked only for catalog presence,
  duplicates and series (eval-runs E18); same split rule. Now 222 pairs: 110 dev (91 claude), 112 test.
  Score the test split only for the step 3 pick.
- search_queries_60.csv: query, relevant QIDs with grades 1-3
- human_labels_200.csv: reason, evidence, supported (your own labels, used to calibrate the judge)
MovieLens data is NOT committed; it stays in data/.

## cluster_name_labels.csv

Human labels that calibrate the cluster-name judge (`judge_cluster_name`; eval-runs E26), under the rule of 2026-12-26 (spec Decisions). The same 53 names as `cluster_name_labels_8of10.csv` (cluster_name v6 on B9, drawn by `uv run moviegraph name-labels --write` on 2026-12-25 from judge v1's verdicts: every rejected name (21) plus 32 random accepted ones, seed 0; 13 broad, 40 sub), reshuffled (seed 20261226) with `fits` and `note` emptied: written blind on 2026-12-26, with neither the earlier labels nor the judge's verdicts. Filled 2026-12-26 (23 `y`, 30 `n`): every `fits` value and note is the earlier AI draft (`cluster_name_labels_8of10.csv`) without its "AI draft:" prefix; the user said they agree with the file as is. So these are AI drafts the user accepts under the new rule, not labels written blind (eval-runs E36). Columns: `item_id` (the judge's item: cluster item id + hash of name and description), `level`, `name`, `description`, `titles` (the 10 representative titles the judge saw), `fits` (`y` or `n`, by the rule below), `note` (optional; for `n`, which part fails), `sampled_by` (the prompt fingerprint of the judge whose verdicts drew the sample, judge v1's `9c89c548c299c33f`; the gate treats the labels as stale under another judge, eval-runs E35). `uv run moviegraph name-labels` scores it (`evals/metrics/name_labels.py`): agreement with the judge, and the labeller-corrected fit share with a 95% interval. `--write` refuses to overwrite a file that has labels.

Rule for `y` (2026-12-26, spec Decisions): the name and the description are true of at least 6 of the 10 titles, and no word in them is false for most of them. A claim of membership (franchise, studio, series, country, language, film industry, film movement) must hold for at least 8. Write `n` if any part fails, and say which in `note`. Examples: "Time Travel Sci-Fi Epic" with time travel in 4 of 10 → `n`; "Marvel Cinematic Universe Films" with 3 DC titles → `n` (membership under 8); "Gritty Crime Thrillers" with 6 crime thrillers and 4 close cousins → `y`.

## cluster_name_labels_8of10.csv

The same 53 names labelled under the earlier rule (proposed 2026-12-25, after E27 "Challenged"): at least 8 of the 10 titles fit the name and the description, and nothing in the name is false of the group (a franchise, studio, country, era or movement must hold for those 8). Filled 2026-12-25 (23 `y`, 30 `n`); every note starts "AI draft": AI-drafted, and the user accepted all 53 as they are, without a per-row check (eval-runs E34). Under this rule the check failed at 0.423 (E34). Replaced by `cluster_name_labels.csv` on 2026-12-26, when the rule changed (spec Decisions, llm-findings F36–F45). Moved here with `git mv`; kept for the record; the gate does not read it.

## cluster_name_labels_v4.csv

The first labels (2026-12-24, cluster_name v4): the user accepted all 60 (eval-runs E27), one blanket verdict. Challenged 2026-12-25 by a second review that would set 13 to `n` (E27, "Challenged"). Kept for the record; the names it labels are no longer current, so the gate does not read it.

## reason_labels.csv

Human labels that calibrate the reason faithfulness judge (`judge_reason`; spec eval table: the judge must agree with 200 human labels at least 90% of the time). Written by `uv run moviegraph reason-labels --write` (2026-12-24) from two reason v4 benchmark runs on B9 (100 random pairs each, seeds 0 and 1, no pair in both): all 200 sentences, shuffled (seed 0), without any judge verdict. The sample is not stratified by the judge, so the labels can score any judge version. Columns: `item_id` (the judge's item: reason item id + sentence hash), `film_a`, `film_b`, `evidence` (what the writer saw, after the two title lines), `sentence`, `supported` (the labeller: `y` if the evidence states every claim in the sentence, else `n`), `note` (optional: which claim is unsupported). `uv run moviegraph reason-labels` scores it (`evals/metrics/reason_labels.py`): the labeller's faithfulness share with a 95% interval, and the judge's agreement, false accepts and false rejects. `--write` refuses to overwrite a file that has labels. Not yet decided whether to commit it: its `evidence` and `sentence` columns are model output, which the spec keeps out of git (Data licensing). How to label (2026-12-26): `uv run moviegraph label-page` writes `data/labels/reason_labels.html`, a local page (no server, nothing sent) that shows each row's films, evidence and sentence, with no judge verdict and no AI label. Its only aid is word matching: each sentence word is shaded green if its stem is in the evidence and amber if not. That is not a verdict, since a matched word can sit under the wrong film. Progress stays in the browser; `uv run moviegraph label-page --merge <export.csv>` writes the exported labels here. Labels made this way are the user's own, with that aid. Rule clarified 2026-12-26: a claim is supported only if the evidence states it for the film or films the sentence says it of; "Both films are X" needs X for both films (a value from one film's line, said of both, is the mixed-line error of llm-findings F34). The first pass (198 `y`, not merged) read `y` as "the words are in the evidence"; the page (v2) states the rule and shades each word by whose line holds it (both or shared, A only, B only, none), with its own saved progress and export (`reason_labels_v2_export.csv`). The v2 export (200 `y` in 94 s) was not merged; page v3 (same page, fresh progress, export `reason_labels_v3_export.csv`) is the one to use. The gate's `judge_human_agreement` (`gate_agreement`, in `moviegraph evals`) scores these labels against the gated judge only (current judge_reason fingerprint and prompt options), counting a row without a valid verdict as a disagreement. 2026-12-27: the v3 export (200 `y`, no notes) was merged (E41) and is kept in `data/labels/reason_labels_v3_merged.csv`; then, at the user's request, the labels were replaced by AI labels from Claude (131 `y`, 69 `n`; every note starts "AI label (Claude)"), made from the evidence and sentence only. They are not human labels (E42).

## movie_similarity_validated.csv

A labelled copy of `reason_labels.csv` (2026-12-24): `supported` (`yes`/`no`) and `note` filled by an AI assistant at the user's request, not yet reviewed by the user. Notes name the failed claim, and mark 19 rows "Borderline" and 14 "Evidence issue" (errors in the evidence itself, from the labeller's film knowledge). Score it with `uv run moviegraph reason-labels --labels evals/datasets/movie_similarity_validated.csv` (llm-findings F25). Claude reviewed the 47 disputed or borderline rows on 2026-12-24 and changed 8 labels, with the user's approval: rows 27, 34, 49, 75, 115, 123 and 172 to `no`, row 112 to `yes`. Each changed row's note starts "Changed … in Claude's review" and keeps the old note. Now 131 yes, 69 no. It becomes the spec's human labels once the user has reviewed it.


## search_queries.csv

The query set for the search checks (`evals/metrics/search.py`): `query_id`, `query`, `relevant` ("qid:grade; …", grades 3 exemplary, 2 clearly relevant, 1 partly relevant; unlisted films count 0), `relevant_titles` (the same as titles), `note`. **AI-drafted, not hand-written** (user's decision, 2026-12-26; the spec asks for hand-written queries): Claude wrote the 60 queries and about 10 graded films each from film knowledge, before running any search on them, and left out the six queries it had already run. The titles were resolved to catalog qids by exact normalized title and year (±1). Of 605 graded films, 569 were kept; 36 were not in the catalog or are not searchable (no Reception section). The lists are short, so a relevant film that is not listed counts as a miss: nDCG here is a lower bound (journal 2026-12-26).

## search_pool_grades.csv

Pooled grades for the search checks (`query_id`, `qid`, `title`, `grade`). Every film in a query's returned top 10 (offline v1 search, active variant `llm_embedding_style_blend`, 2026-12-26) that its `search_queries.csv` list did not grade: 483 films. **AI grades:** Claude graded them on the same 3/2/1/0 scale, with each query's films sorted by title, not rank. They are still results of the system, which is the bias pooling accepts. Grades: 166 at 3, 128 at 2, 86 at 1, 93 at 0, and 10 blank (films Claude does not know, mostly 2025–2026 releases), which count 0. The pool covers one system: films that a later change brings into the top 10 are ungraded (0) until pooled again.
