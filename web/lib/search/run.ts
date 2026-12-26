// Search v1 retrieval (spec "Natural-language search", step 2), the same as pipeline/src/moviegraph/search
// Searcher.search, which the offline eval measured (eval-runs E40): parse, embed the text, take the top `candidates`
// films by cosine among the searchable films (movie_docs), with the genre and year filters in SQL; a "like <title>"
// reference adds its first `like_similars` precomputed similars that pass the filters, is itself left out, and mixes
// its document into the score. The top `results` are returned, every one from the candidates (grounding).
// The scan is exact (ORDER BY an expression the HNSW index cannot serve): on 8,546 rows it costs about 50 ms and
// returns exactly the Python top 50, where the index at its default ef_search returned 80% of them (journal
// 2026-12-26).
import rulesJson from "../search-rules.json";
import { db } from "../db";
import { embedQuery } from "../embed";
import { Parser, type Parsed, type Rules } from "./parse";

interface SearchRules extends Rules {
  candidates: number;
  results: number;
  like_similars: number;
  like_weight: number;
}

const rules = rulesJson as SearchRules;

export interface SearchResult {
  qid: string;
  title: string;
  year: number | null;
  score: number;
}

export interface SearchResponse {
  query: string;
  parsed: Parsed;
  results: SearchResult[];
  candidates: number;
}

let parser: Promise<Parser> | null = null;

/** The parser over the catalog's titles, most popular first (as the Python parser orders them). Built once. */
function getParser(): Promise<Parser> {
  parser ??= (async () => {
    const rows = (await db().query(
      "SELECT title, qid FROM movies ORDER BY coalesce(popularity, 0) DESC, qid",
    )) as { title: string; qid: string }[];
    return new Parser(rules, rows.map((r) => [r.title, r.qid]));
  })().catch((e) => {
    parser = null;
    throw e;
  });
  return parser;
}

const vec = (v: number[]) => `[${v.map((x) => x.toFixed(6)).join(",")}]`;

export async function search(query: string): Promise<SearchResponse> {
  const parsed = (await getParser()).parse(query);
  const v = vec(await embedQuery(parsed.text));
  const params: unknown[] = [v, parsed.like, parsed.genres.length ? parsed.genres : null,
    parsed.years?.[0] ?? null, parsed.years?.[1] ?? null, rules.candidates, rules.like_similars];
  // $3 genres (all required), $4/$5 year bounds (inclusive, either open); a film without a year fails a year filter.
  const allowed = `
      ($3::text[] IS NULL OR m.genres @> $3::text[])
      AND ($4::int IS NULL OR m.year >= $4) AND ($5::int IS NULL OR m.year <= $5)
      AND ($4::int IS NULL AND $5::int IS NULL OR m.year IS NOT NULL)
      AND ($2::text IS NULL OR m.qid <> $2)`;
  const rows = (await db().query(
    `WITH q AS (SELECT $1::vector AS v),
     top AS (
       SELECT d.qid, row_number() OVER (ORDER BY (d.embedding <=> (SELECT v FROM q)) + 0, d.qid) AS ord
       FROM movie_docs d JOIN movies m USING (qid)
       WHERE ${allowed}
       ORDER BY ord LIMIT $6),
     extra AS (
       SELECT s.similar_qid AS qid, $6 + s.rank AS ord
       FROM (SELECT similar_qid, rank FROM similar_movies WHERE $2::text IS NOT NULL AND qid = $2
             ORDER BY rank LIMIT $7) s
       JOIN movies m ON m.qid = s.similar_qid JOIN movie_docs d ON d.qid = s.similar_qid
       WHERE ${allowed} AND s.similar_qid NOT IN (SELECT qid FROM top)),
     cand AS (SELECT * FROM top UNION ALL SELECT * FROM extra)
     SELECT c.qid, m.title, m.year, c.ord,
            1 - (d.embedding <=> (SELECT v FROM q)) AS cq,
            1 - (d.embedding <=> (SELECT embedding FROM movie_docs WHERE qid = $2)) AS cr
     FROM cand c JOIN movie_docs d USING (qid) JOIN movies m USING (qid)
     ORDER BY c.ord`,
    params,
  )) as { qid: string; title: string; year: number | null; ord: number; cq: number; cr: number | null }[];
  const w = rules.like_weight;
  const scored = rows.map((r) => ({
    qid: r.qid, title: r.title, year: r.year,
    score: r.cr == null ? Number(r.cq) : (1 - w) * Number(r.cq) + w * Number(r.cr),
  }));
  // Stable sort over candidate order, as Python's sorted() is.
  const results = [...scored].sort((a, b) => b.score - a.score).slice(0, rules.results)
    .map((r) => ({ ...r, score: Math.round(r.score * 1e4) / 1e4 }));
  return { query, parsed, results, candidates: rows.length };
}
