Hand-made eval sets (small, committed):
- spotcheck_50.csv: 50 well-known titles across genres and decades
- must_include_pairs.csv: about 50 (source, target) pairs the user expects in the source's list, scored as
  recall@5, recall@20 and found@50 by `moviegraph pairs` (eval-runs E14). Filled by Claude at the user's request
  (2026-12-21): 26 pairs the user named in the B6 and B7 reviews, 32 chosen by Claude from general film knowledge
  without looking at any variant's lists; the `origin` column says which. Columns:
  - split: dev (used while tuning) or test (held out until the step 3 pick). Split by source film, so a source's
    pairs are all dev or all test; aim for about 25 and 25.
  - source_title, source_year, target_title, target_year: as in the catalog; the year tells remakes apart.
  - kind: what the pair tests, one of premise, movement, comedy, tone, genre, people (for a per-kind breakdown).
  - why: one line on what the two films share.
  - origin: "user (B6 review)", "user (B7 review)" or "claude".
  - source_qid, target_qid: filled by `moviegraph pairs --resolve`, which checks that both films are in the catalog
    once and not in the same series (series members are kept out of the lists, so such a pair can never be found).
  Splits were assigned by source film, shuffled with seed 0 within each origin and alternated: 28 dev, 30 test.
  Score the test split only for the step 3 pick.
- search_queries_60.csv: query, relevant QIDs with grades 1-3
- human_labels_200.csv: reason, evidence, supported (your own labels, used to calibrate the judge)
MovieLens data is NOT committed; it stays in data/.
