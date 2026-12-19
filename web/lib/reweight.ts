import type { BlockName, Candidate } from "./types";

export type Weights = Record<BlockName, number>;

/** Re-rank the 50 stored candidates with the user's slider weights. Runs in the browser. */
export function reweight(candidates: Candidate[], weights: Weights, shown = 20): Candidate[] {
  const total = Object.values(weights).reduce((a, b) => a + b, 0) || 1;
  const scored = candidates.map((c) => {
    let s = 0;
    for (const [block, w] of Object.entries(weights) as [BlockName, number][]) {
      s += (w / total) * (c.block_scores[block] ?? 0);
    }
    return { ...c, score: s };
  });
  return scored.sort((a, b) => b.score - a.score).slice(0, shown);
}
