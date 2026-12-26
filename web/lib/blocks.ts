// The slider groups over the active variant's blocks (B9, llm_embedding_style_blend; pipeline/config/weights.yaml).
// Each group splits its slider value evenly over its blocks, so the defaults below give back the variant's own weights
// (movie_doc 0.60, premise_v3 and _v5 0.125 each, style_v3 and _v5 0.05 each, era 0.05). Keep in step with
// BlockName in types.ts when active_variant changes.
import type { BlockName } from "./types";
import type { Weights } from "./reweight";

export interface Group {
  id: string;
  label: string;
  hint: string;
  blocks: BlockName[];
  default: number; // the group's share of the variant's weight, in percent
}

export const GROUPS: Group[] = [
  { id: "doc", label: "Overall description", hint: "genres, people, plot and reception, as one text", blocks: ["movie_doc"], default: 60 },
  { id: "premise", label: "Premise", hint: "what the story is about", blocks: ["premise_v3", "premise_v5"], default: 25 },
  { id: "style", label: "Style", hint: "kind of film and filmmaking tradition", blocks: ["style_v3", "style_v5"], default: 10 },
  { id: "era", label: "Era", hint: "how close the release years are", blocks: ["era"], default: 5 },
];

export type GroupValues = Record<string, number>;

export const DEFAULTS: GroupValues = Object.fromEntries(GROUPS.map((g) => [g.id, g.default]));

export function isDefault(v: GroupValues): boolean {
  return GROUPS.every((g) => v[g.id] === g.default);
}

export function toWeights(v: GroupValues): Weights {
  const w = {} as Weights;
  for (const g of GROUPS) for (const b of g.blocks) w[b] = (v[g.id] ?? 0) / g.blocks.length;
  return w;
}
