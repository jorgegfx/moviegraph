import type { MapFile, MovieFile, NeighbourhoodFile } from "./types";

const BASE = process.env.NEXT_PUBLIC_CDN_BASE ?? "";

export async function getMovie(qid: string): Promise<MovieFile> {
  const res = await fetch(`${BASE}/movie/${qid}.json`, { next: { revalidate: 86400 } });
  if (!res.ok) throw new Error(`movie ${qid}: ${res.status}`);
  return res.json();
}

export async function getMap(): Promise<MapFile> {
  const res = await fetch(`${BASE}/map.json`, { next: { revalidate: 86400 } });
  if (!res.ok) throw new Error(`map: ${res.status}`);
  return res.json();
}

export async function getNeighbourhood(qid: string): Promise<NeighbourhoodFile> {
  const res = await fetch(`${BASE}/graph/${qid}.json`, { next: { revalidate: 86400 } });
  if (!res.ok) throw new Error(`graph ${qid}: ${res.status}`);
  return res.json();
}
