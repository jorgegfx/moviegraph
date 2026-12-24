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

Human labels that calibrate the cluster-name judge (`judge_cluster_name`; eval-runs E26). Written blind by `uv run moviegraph name-labels --write` (2026-12-24, cluster_name v4 on B9): every name the judge rejected (28) plus 32 random accepted ones (seed 0), shuffled, without the judge's verdict. Columns: `item_id` (the judge's item: cluster item id + hash of name and description), `level`, `name`, `description`, `titles` (the 10 representative titles the judge saw), `fits` (the labeller: `y` if the name fits most of the titles, else `n`), `note` (optional). `uv run moviegraph name-labels` scores it (`evals/metrics/name_labels.py`): agreement with the judge, and the labeller-corrected fit share with a 95% interval. `--write` refuses to overwrite a file that has labels.

## reason_labels.csv

Human labels that calibrate the reason faithfulness judge (`judge_reason`; spec eval table: the judge must agree with 200 human labels at least 90% of the time). Written by `uv run moviegraph reason-labels --write` (2026-12-24) from two reason v4 benchmark runs on B9 (100 random pairs each, seeds 0 and 1, no pair in both): all 200 sentences, shuffled (seed 0), without any judge verdict. The sample is not stratified by the judge, so the labels can score any judge version. Columns: `item_id` (the judge's item: reason item id + sentence hash), `film_a`, `film_b`, `evidence` (what the writer saw, after the two title lines), `sentence`, `supported` (the labeller: `y` if the evidence states every claim in the sentence, else `n`), `note` (optional: which claim is unsupported). `uv run moviegraph reason-labels` scores it (`evals/metrics/reason_labels.py`): the labeller's faithfulness share with a 95% interval, and the judge's agreement, false accepts and false rejects. `--write` refuses to overwrite a file that has labels. Not yet decided whether to commit it: its `evidence` and `sentence` columns are model output, which the spec keeps out of git (Data licensing).

## movie_similarity_validated.csv

A labelled copy of `reason_labels.csv` (2026-12-24): `supported` (`yes`/`no`) and `note` filled by an AI assistant at the user's request, not yet reviewed by the user. Notes name the failed claim, and mark 19 rows "Borderline" and 14 "Evidence issue" (errors in the evidence itself, from the labeller's film knowledge). Score it with `uv run moviegraph reason-labels --labels evals/datasets/movie_similarity_validated.csv` (llm-findings F25). Claude reviewed the 47 disputed or borderline rows on 2026-12-24 and changed 8 labels, with the user's approval: rows 27, 34, 49, 75, 115, 123 and 172 to `no`, row 112 to `yes`. Each changed row's note starts "Changed … in Claude's review" and keeps the old note. Now 131 yes, 69 no. It becomes the spec's human labels once the user has reviewed it.

