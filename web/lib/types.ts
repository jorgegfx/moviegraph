// Mirrors contracts/json/movie.schema.json. Keep in sync; CI checks the schema against sample files.
// The active variant's blocks (B9, llm_embedding_style_blend; config/weights.yaml); change with active_variant.
export type BlockName = "movie_doc" | "premise_v3" | "premise_v5" | "style_v3" | "style_v5" | "era";

export interface Candidate {
  qid: string;
  title: string;
  year: number;
  score: number;
  block_scores: Record<BlockName, number>;
  same_director: boolean; // shares a director with the movie; see MovieFile.director_cap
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
  more_from_director: { qid: string; title: string; year: number }[]; // from the catalog, like same_series
  director_cap?: number | null; // at most this many same-director candidates in the main list; null = no cap
  candidates: Candidate[]; // 50, ranked under default weights
}

// Mirror contracts/json/map.schema.json and graph.schema.json (pipeline: graph/export.py). Keep in sync.
export interface GraphNode {
  qid: string;
  title: string;
  year: number;
  x: number; // 2D UMAP position
  y: number;
  popularity: number; // pageviews, last 12 months; node size
  cluster_id: number; // broad cluster; node colour
  bridge: boolean; // edges into 3+ broad clusters and betweenness in the top 5%
}

export interface GraphEdge {
  source: string;
  target: string;
  score: number;
  reason_text: string | null; // shown on hover; null until the reason job runs
  cross_cluster: boolean;
}

export interface MapFile {
  nodes: GraphNode[]; // the 2,000 most popular films
  edges: GraphEdge[]; // top-5 edges among them
  clusters: { cluster_id: number; name: string; size: number }[]; // broad clusters, for colours and the legend
}

export interface NeighbourhoodFile {
  qid: string;
  nodes: (GraphNode & { hop: 0 | 1 | 2 })[]; // at most 31: the film, its top 5, their top 5
  edges: GraphEdge[];
}

// Mirrors contracts/json/cluster.schema.json (pipeline: site/__init__.py). Keep in sync.
export interface ClusterRef {
  cluster_id: number;
  name: string;
}

export interface ClusterFile {
  cluster_id: number;
  name: string;
  description: string | null;
  size: number;
  top_keywords: string[];
  parent: ClusterRef | null; // the broad cluster of a sub-cluster
  subclusters: (ClusterRef & { size: number })[];
  representatives: { qid: string; title: string; year: number }[];
  films: { qid: string; title: string; year: number; popularity: number }[]; // every member, most popular first
}
