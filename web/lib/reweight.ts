import type { BlockName, Candidate } from "./types";

export type Weights = Record<BlockName, number>;

/**
 * Re-rank the 50 stored candidates with the user's slider weights. Runs in the browser.
 * With `directorCap`, at most that many same-director candidates stay in the list; the rest belong to the
 * "More from this director" row (spec, decision 2026-12-21), as in the pipeline's default ranking.
 */
export function reweight(candidates: Candidate[], weights: Weights, shown = 20, directorCap: number | null = null): Candidate[] {
  const total = Object.values(weights).reduce((a, b) => a + b, 0) || 1;
  const scored = candidates.map((c) => {
    let s = 0;
    for (const [block, w] of Object.entries(weights) as [BlockName, number][]) {
      s += (w / total) * (c.block_scores[block] ?? 0);
    }
    return { ...c, score: s };
  });
  scored.sort((a, b) => b.score - a.score);
  if (directorCap == null) return scored.slice(0, shown);
  let same = 0;
  return scored.filter((c) => !c.same_director || ++same <= directorCap).slice(0, shown);
}
