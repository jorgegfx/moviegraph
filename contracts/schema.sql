-- Published tables. The pipeline writes them (publish/to_postgres.py); web/ only reads.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE movies (
  qid            text PRIMARY KEY,          -- Wikidata ID
  title          text NOT NULL,
  year           int,
  genres         text[],
  director       text[],
  writers        text[],
  overview       text,                      -- Wikipedia lead paragraph (CC BY-SA)
  wikipedia_url  text NOT NULL,
  tmdb_id        text,                      -- outbound links only
  imdb_id        text,                      -- outbound links only
  series_qid     text,
  director_qids  text[],                    -- for the "More from this director" row
  popularity     real,                      -- 12-month pageviews
  cluster_id     int,
  subcluster_id  int,
  map_x          real,
  map_y          real,
  run_id         text NOT NULL
);

CREATE TABLE similar_movies (
  qid             text NOT NULL REFERENCES movies(qid),
  similar_qid     text NOT NULL REFERENCES movies(qid),
  rank            int  NOT NULL,            -- 1-50 under default weights
  score           real NOT NULL,
  block_scores    real[] NOT NULL,          -- order: movie_doc, premise_v3, premise_v5, style_v3, style_v5, era (active variant B9, llm_embedding_style_blend)
  same_director   boolean NOT NULL DEFAULT false,  -- shares a director with qid; drives director_cap
  reason_labels   text[],
  reason_text     text,                     -- LLM sentence, top 5 only
  reason_evidence jsonb,
  PRIMARY KEY (qid, similar_qid)
);

CREATE TABLE clusters (
  cluster_id          int PRIMARY KEY,
  parent_id           int REFERENCES clusters(cluster_id),
  name                text,
  description         text,
  size                int,
  top_keywords        text[],
  representative_qids text[]
);

CREATE TABLE movie_docs (
  qid               text PRIMARY KEY REFERENCES movies(qid),
  doc_text          text NOT NULL,
  reception_summary text,
  embedding         vector(384) NOT NULL,   -- bge-small-en-v1.5
  embedding_model   text NOT NULL
);
CREATE INDEX movie_docs_embedding ON movie_docs USING hnsw (embedding vector_cosine_ops);

CREATE TABLE pipeline_runs (
  run_id              text PRIMARY KEY,
  started_at          timestamptz NOT NULL,
  weights_version     int,
  model_versions      jsonb,                -- embedding + LLM tags
  prompt_fingerprints jsonb,                -- prompt id -> fingerprint
  movie_count         int,
  eval_scores         jsonb,
  published           boolean NOT NULL DEFAULT false
);
