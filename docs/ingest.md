# Ingest data flow

How `uv run moviegraph ingest` (`pipeline/src/moviegraph/ingest/`) turns Wikidata and Wikipedia into the film catalog. Counts and thresholds below are the defaults in [`pipeline/config/ingest.yaml`](../pipeline/config/ingest.yaml), which is the source of truth; the catalog rules come from the [spec](spec.md) ("Data sources and ingestion").

Every stage writes Parquet to `data/raw/`, and every HTTP response is cached in `data/cache/http.db`. Each run logs to `data/logs/ingest-<timestamp>.log`.

```
  Wikidata SPARQL ──► 1. candidates ──► raw/candidates.parquet
  (1 query)              every film with an English Wikipedia article
                         qid, wikipedia_title, sitelinks          (164,605 rows in Dec 2026)
                                │ all titles
                                ▼
  Wikipedia API ────► 2a. 60-day views ──► raw/recent_views.parquet
  (50 titles/request)    pre-filter only: wikipedia_title, recent_views
                                │ top 15,000 by recent views
                                ▼
  Wikimedia REST ───► 2b. 12-month views ──► raw/pageviews.parquet
  (1 request/film)       the popularity used for ranking: wikipedia_title, pageviews
                                │ top 12,000 by 12-month views ("ranked")
                ┌───────────────┴────────────────┐
                ▼                                ▼
  Wikidata API ──► 3. details             Wikipedia API ──► 4. text
  (50 films/request)   raw/wikidata.parquet  (1 article/request)  raw/wikipedia.parquet
                       title, year, genres,                       overview, plot, reception,
                       directors, writers,                        word counts
                       first 5 cast, countries,
                       runtime, series, sequels, IMDb/TMDB IDs
                       │
                       ├► labels (all referenced QIDs)
                       │  raw/labels.parquet: qid → English name
                       └► series items (class, parent series)
                          raw/series.parquet
                ┌───────────────┴────────────────┘
                ▼
          5. catalog  (no network)
             join ranked + details + text
             drop missing articles and Plot < 100 words
             keep top 10,000 by 12-month views
                ├──► catalog/films.parquet   (step 1 output)
                ├──► ingest report in the log
                └──► fills qid in pipeline/evals/datasets/spotcheck_50.csv
```

## The funnel

| After | Films | Kept by |
| --- | --- | --- |
| Candidates | ~165k | Has an English Wikipedia article (`film_classes`) |
| Pre-filter | 15,000 | Most views in the last 60 days (`pageviews_top_by_recent`) |
| Ranking | 12,000 | Most views in the last 12 months (`fetch_text_top_by_pageviews`) |
| Catalog | 10,000 | Plot ≥ 100 words, then by 12-month views (`catalog_size`) |

The margins at each step leave room for the next filter. The 15k cushions the 60-day window's seasonal bias (for example, Christmas films in December), and the 12k leaves room for films dropped for a thin Plot.

## Why it is shaped this way

- **Rate limits:** Wikimedia rate-limits anonymous clients to about 2–3 requests per second, so requests are paced to `http.max_requests_per_second`. One 12-month request per film for all ~165k candidates would take most of a day. The 60-day pre-filter ranks everyone at 50 titles per request (about 3.7 requests per batch with continuation), and only the top 15k get the 12-month request.
- **Details via `wbgetentities`:** film details come from `wbgetentities`, not SPARQL, because only it keeps the order statements are listed in, which is what picks the first 5 cast members.
- **Text via TextExtracts:** Wikipedia text is fetched as plain text and split on `== Heading ==` lines. Plot accepts headings such as Plot, Plot summary and Synopsis. Reception prefers a "Critical response"-style subsection, otherwise it takes Reception without its box office, awards and home media parts, cut to 600 words.

## `catalog/films.parquet`

| From | Columns |
| --- | --- |
| Wikidata | `qid`, `title`, `year`, `class_qids` (P31, instance of), `genre_qids`, `director_qids`, `writer_qids`, `cast_qids`, `country_qids`, `runtime_min`, `series_qids` (every P179), `sequel_qids` (P155 follows + P156 followed by), `imdb_id`, `tmdb_id` (outbound links only, [ADR 0001](adr/0001-open-data-only.md)) |
| Wikipedia | `overview`, `plot`, `plot_words`, `reception`, `reception_words`, `wikipedia_title`, `resolved_title`, `wikipedia_url`, `has_reception` (≥ 100 words; decides search eligibility) |
| Pageviews | `pageviews`, `popularity`, `recent_views`, `sitelinks` |

People, genres, countries and series are stored as QIDs. `raw/labels.parquet` maps them to English names. Titles and labels use the `en` label, else `mul`: many Wikidata items now carry only the multilingual default label, and without it the title fell back to the Wikipedia article name ("Hamnet (film)").

## Downstream

- **MovieLens join:** `films.imdb_id` (`tt0113277`) matches MovieLens `links.csv` (`0113277`) once the `tt` prefix is added. This feeds the co-rating eval.
- **Genre mapping:** genre QIDs, named through `labels.parquet`, map to top-level genres in `pipeline/config/genres.yaml`; instance-of classes (`class_qids`) add "animation", which most animated films carry only as a class. This feeds the genre-coherence eval and the genre feature block.
- **Series groups:** `similarity/series.py` joins films into one group per franchise through every P179 series, each series' parent series (`raw/series.parquet`) and P155/P156 sequel links. It skips Wikimedia list articles ("list of Pixar films") and the studio catalogues in `weights.yaml` `similars.series_ignore`. Films in one group are excluded from each other's similars.

## Rerunning

| Command | Effect |
| --- | --- |
| `uv run moviegraph ingest` | Runs missing stages; skips any stage whose Parquet exists |
| `--force --stage <name>` | Rebuilds that stage from the HTTP cache, with no network calls |
| `--force --refresh` | Fetches everything again (manual refresh) |

`--stage` can be repeated. Stages: `candidates`, `pageviews` (2a and 2b), `wikidata` (details, labels and series items), `wikipedia`, `catalog`.
