// Mirrors contracts/json/movie.schema.json. Keep in sync; CI checks the schema against sample files.
export type BlockName = "plot" | "genre" | "themes" | "director" | "writer_style" | "cast" | "era";

export interface Candidate {
  qid: string;
  title: string;
  year: number;
  score: number;
  block_scores: Record<BlockName, number>;
  reason_text: string | null;
  reason_labels: string[];
}

export interface MovieFile {
  qid: string;
  title: string;
  year: number;
  genres: string[];
  overview: string;
  wikipedia_url: string;
  tmdb_id: string | null;
  imdb_id: string | null;
  cluster_id: number;
  same_series: { qid: string; title: string; year: number }[];
  candidates: Candidate[]; // 50, ranked under default weights
}
