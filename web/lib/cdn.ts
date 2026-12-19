import type { MovieFile } from "./types";

const BASE = process.env.NEXT_PUBLIC_CDN_BASE ?? "";

export async function getMovie(qid: string): Promise<MovieFile> {
  const res = await fetch(`${BASE}/movie/${qid}.json`, { next: { revalidate: 86400 } });
  if (!res.ok) throw new Error(`movie ${qid}: ${res.status}`);
  return res.json();
}
