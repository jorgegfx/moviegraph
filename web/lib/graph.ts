// Pure helpers for the movie map (components/MovieMap.tsx): colours, sizes, the neighbourhood layout, the graphology graph.
import Graph from "graphology";
import type { GraphEdge, GraphNode, NeighbourhoodFile } from "./types";

function hslToHex(h: number, s: number, l: number): string {
  const a = s * Math.min(l, 1 - l);
  const f = (n: number) => {
    const k = (n + h / 30) % 12;
    const c = l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1));
    return Math.round(255 * c).toString(16).padStart(2, "0");
  };
  return `#${f(0)}${f(8)}${f(4)}`;
}

/** A stable colour per broad cluster: hues a golden angle apart, so neighbouring ids differ. */
export function clusterColor(id: number, dark = false): string {
  const hue = (((id * 137.508) % 360) + 360) % 360;
  return hslToHex(hue, 0.62, dark ? 0.62 : 0.5);
}

/** Node size from pageviews (log scale): about 2 for 30k views, 10 for 30M. */
export function nodeSize(popularity: number): number {
  const s = 2 + 2.7 * (Math.log10(Math.max(popularity, 1)) - 4.5);
  return Math.max(2, Math.min(10, s));
}

export const edgeKey = (e: Pick<GraphEdge, "source" | "target">) =>
  e.source < e.target ? `${e.source}|${e.target}` : `${e.target}|${e.source}`;

type Pos = { x: number; y: number };

/**
 * A radial layout for a 2-hop neighbourhood: the film in the centre, its top 5 on a ring, and each second-hop film
 * further out, beside the first-hop film it is most similar to. UMAP positions are not used here: neighbours can sit
 * far apart on the full map.
 */
export function radialLayout(nb: NeighbourhoodFile): Map<string, Pos> {
  const pos = new Map<string, Pos>([[nb.qid, { x: 0, y: 0 }]]);
  const scoreTo = (a: string, b: string) =>
    nb.edges.find((e) => (e.source === a && e.target === b) || (e.source === b && e.target === a))?.score ?? -Infinity;
  const hop1 = nb.nodes.filter((n) => n.hop === 1).sort((a, b) => scoreTo(nb.qid, b.qid) - scoreTo(nb.qid, a.qid));
  const hop2 = nb.nodes.filter((n) => n.hop === 2);
  const span = (2 * Math.PI) / Math.max(hop1.length, 1);
  const angle = new Map<string, number>();
  hop1.forEach((n, i) => {
    const a = i * span - Math.PI / 2;
    angle.set(n.qid, a);
    pos.set(n.qid, { x: Math.cos(a), y: Math.sin(a) });
  });
  const kids = new Map<string, string[]>();
  const orphans: string[] = [];
  for (const n of hop2) {
    let parent: string | null = null;
    let best = -Infinity;
    for (const p of hop1) {
      const s = scoreTo(n.qid, p.qid);
      if (s > best) { best = s; parent = p.qid; }
    }
    if (parent && best > -Infinity) kids.set(parent, [...(kids.get(parent) ?? []), n.qid]);
    else orphans.push(n.qid);
  }
  for (const [p, ks] of kids) {
    const a0 = angle.get(p)!;
    ks.forEach((k, i) => {
      const a = a0 + span * 0.85 * ((i + 1) / (ks.length + 1) - 0.5);
      pos.set(k, { x: 2.2 * Math.cos(a), y: 2.2 * Math.sin(a) });
    });
  }
  orphans.forEach((k, i) => {
    const a = (2 * Math.PI * i) / orphans.length;
    pos.set(k, { x: 3 * Math.cos(a), y: 3 * Math.sin(a) });
  });
  return pos;
}

export interface NodeAttrs {
  x: number;
  y: number;
  size: number;
  color: string;
  label: string;
  cluster_id: number;
  bridge: boolean;
  hop: number | null;
}

export interface EdgeAttrs {
  size: number;
  color: string;
  edge: GraphEdge;
}

/** The graphology graph Sigma draws. Edges are undirected; a pair listed both ways is drawn once. */
export function buildGraph(nodes: (GraphNode & { hop?: number })[], edges: GraphEdge[], dark: boolean,
                           positions?: Map<string, Pos>): Graph<NodeAttrs, EdgeAttrs> {
  const g = new Graph<NodeAttrs, EdgeAttrs>({ type: "undirected", multi: false });
  for (const n of nodes) {
    const p = positions?.get(n.qid) ?? { x: n.x, y: n.y };
    g.addNode(n.qid, {
      x: p.x, y: p.y, size: positions ? (n.hop === 0 ? 14 : n.hop === 1 ? 9 : 6) : nodeSize(n.popularity),
      color: clusterColor(n.cluster_id, dark), label: `${n.title} (${n.year})`,
      cluster_id: n.cluster_id, bridge: n.bridge, hop: n.hop ?? null,
    });
  }
  const line = dark ? "#4a4a55" : "#c9c9d3";
  const cross = dark ? "#6b6b7a" : "#a4a4b3";
  for (const e of edges) {
    if (!g.hasNode(e.source) || !g.hasNode(e.target) || g.hasEdge(e.source, e.target)) continue;
    g.addEdgeWithKey(edgeKey(e), e.source, e.target, {
      size: positions ? 1.5 : 0.6, color: e.cross_cluster ? cross : line, edge: e,
    });
  }
  return g;
}
