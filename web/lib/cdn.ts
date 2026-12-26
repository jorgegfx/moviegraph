import type { ClusterFile, MapFile, MovieFile, NeighbourhoodFile } from "./types";

// The CDN (Cloudflare R2) in production; `npm run data` (http://localhost:3001) in development.
const BASE = process.env.NEXT_PUBLIC_CDN_BASE ?? "";

async function get<T>(path: string): Promise<T | null> {
  const res = await fetch(`${BASE}/${path}`, { next: { revalidate: 86400 } });
  if (res.status === 404) return null;
  if (!res.ok) throw new Error(`${path}: ${res.status}`);
  return res.json();
}

async function must<T>(path: string): Promise<T> {
  const v = await get<T>(path);
  if (v == null) throw new Error(`${path}: 404`);
  return v;
}

/** null when the film is not in the catalog (the page shows not-found). */
export const getMovie = (qid: string) => get<MovieFile>(`movie/${qid}.json`);
export const getCluster = (id: number | string) => get<ClusterFile>(`cluster/${id}.json`);
export const getMap = () => must<MapFile>("map.json");
export const getNeighbourhood = (qid: string) => must<NeighbourhoodFile>(`graph/${qid}.json`);
