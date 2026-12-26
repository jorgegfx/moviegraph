"use client";
// The movie map (/graph): Sigma.js over map.json (the 2,000 most popular films at their UMAP positions), or, with
// ?focus=<qid>, one film's 2-hop neighbourhood from graph/<qid>.json. Clicking a film focuses it; hovering a line
// shows the reason the two films match. The side panel repeats what the canvas shows as text.
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import type Sigma from "sigma";
import type { EdgeDisplayData, NodeDisplayData } from "sigma/types";
import { getMap, getNeighbourhood } from "@/lib/cdn";
import { buildGraph, clusterColor, edgeKey, radialLayout, type EdgeAttrs, type NodeAttrs } from "@/lib/graph";
import type { GraphEdge, MapFile, NeighbourhoodFile } from "@/lib/types";
import type { SearchResponse } from "@/lib/search/run";

type MapSigma = Sigma<NodeAttrs, EdgeAttrs>;
type Hover = { kind: "node"; qid: string } | { kind: "edge"; edge: GraphEdge } | null;

/** Move the camera to a cluster's films (display coordinates are 0–1 across the whole graph). */
function frameCluster(s: MapSigma, cluster: number) {
  const g = s.getGraph();
  const pts = g.filterNodes((_, a) => a.cluster_id === cluster).map((n) => s.getNodeDisplayData(n)).filter((d) => d != null);
  if (pts.length === 0) return;
  const xs = pts.map((d) => d.x), ys = pts.map((d) => d.y);
  const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const ratio = Math.min(1, Math.max(0.12, 1.3 * Math.max(x1 - x0, y1 - y0)));
  s.getCamera().animate({ x: (x0 + x1) / 2, y: (y0 + y1) / 2, ratio }, { duration: 400 });
}

function MapSearch({ onPick }: { onPick: (qid: string) => void }) {
  const [q, setQ] = useState("");
  const [res, setRes] = useState<SearchResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const run = async () => {
    setBusy(true); setError(null);
    try {
      const r = await fetch(`/api/search?q=${encodeURIComponent(q.trim())}`);
      const body = await r.json();
      if (!r.ok) throw new Error(body.error ?? `search failed (${r.status})`);
      setRes(body);
    } catch (e) { setRes(null); setError(String((e as Error).message ?? e)); }
    finally { setBusy(false); }
  };
  return (
    <div className="map-search">
      <form role="search" onSubmit={(e) => { e.preventDefault(); if (q.trim().length >= 2) run(); }}>
        <input type="search" value={q} onChange={(e) => setQ(e.target.value)} maxLength={200}
               placeholder="Find a film on the map" aria-label="Find a film on the map" />
        <button type="submit" disabled={busy || q.trim().length < 2}>{busy ? "…" : "Go"}</button>
      </form>
      {error && <p className="error">{error}</p>}
      {res && (res.results.length === 0 ? <p className="muted">No films match.</p> : (
        <ol className="map-results">
          {res.results.map((r) => (
            <li key={r.qid}><button className="link-button" onClick={() => onPick(r.qid)}>{r.title}</button>{" "}
              <span className="muted">({r.year})</span></li>
          ))}
        </ol>
      ))}
    </div>
  );
}

export default function MovieMap({ focus, initialCluster = null }: { focus: string | null; initialCluster?: number | null }) {
  const router = useRouter();
  const box = useRef<HTMLDivElement>(null);
  const sigmaRef = useRef<MapSigma | null>(null);
  const [map, setMap] = useState<MapFile | null>(null);
  const [nb, setNb] = useState<NeighbourhoodFile | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [missing, setMissing] = useState<string | null>(null); // a ?focus= film with no graph file: show the full map
  const [hover, setHover] = useState<Hover>(null);
  const [cluster, setCluster] = useState<number | null>(initialCluster);
  const [bridges, setBridges] = useState(false);
  // The reducers read the latest view state from here, so a hover only refreshes Sigma instead of rebuilding it.
  const view = useRef({ hover: null as Hover, cluster: initialCluster, bridges: false });

  useEffect(() => {
    getMap().then(setMap).catch((e) => setError(`Could not load the map: ${e.message ?? e}`));
  }, []);

  useEffect(() => {
    setNb(null); setHover(null); setMissing(null);
    if (!focus) return;
    let live = true;
    getNeighbourhood(focus).then((d) => { if (live) setNb(d); })
      .catch(() => { if (live) setMissing(focus); });
    return () => { live = false; };
  }, [focus]);

  const names = useMemo(() => new Map(map?.clusters.map((c) => [c.cluster_id, c.name]) ?? []), [map]);
  const clusterName = (id: number) => names.get(id) ?? `Cluster ${id}`;
  const film = useMemo(() => {
    const all = nb ? nb.nodes : map?.nodes ?? [];
    return new Map(all.map((n) => [n.qid, n]));
  }, [map, nb]);

  useEffect(() => {
    if (!map || !box.current || (focus && !nb && missing !== focus)) return;
    view.current.hover = null; // a hover from the previous graph (the film just clicked) must not carry over
    const dark = window.matchMedia("(prefers-color-scheme: dark)").matches;
    const fg = dark ? "#ececf1" : "#1d1d1f";
    const bg = dark ? "#151518" : "#ffffff";
    const dim = dark ? "#2c2c33" : "#e6e6ec";
    const accent = dark ? "#7aa2ff" : "#2b5fd9";
    const graph = nb ? buildGraph(nb.nodes, nb.edges, dark, radialLayout(nb)) : buildGraph(map.nodes, map.edges, dark);

    const keep = (key: string): boolean => {
      const s = view.current;
      if (s.hover?.kind === "node") return key === s.hover.qid || graph.areNeighbors(key, s.hover.qid);
      if (s.hover?.kind === "edge") return key === s.hover.edge.source || key === s.hover.edge.target;
      if (s.cluster != null) return graph.getNodeAttribute(key, "cluster_id") === s.cluster;
      if (s.bridges) return graph.getNodeAttribute(key, "bridge");
      return true;
    };
    const filtering = () => {
      const s = view.current;
      return s.hover != null || s.cluster != null || s.bridges;
    };
    const nodeReducer = (key: string, data: NodeDisplayData): Partial<NodeDisplayData> => {
      const out: Partial<NodeDisplayData> = { labelColor: fg, backdropColor: bg };
      const hop = graph.getNodeAttribute(key, "hop");
      if (!keep(key)) return { ...out, color: dim, label: null };
      // Force titles only where few films are lit (a hover, the bridges); a lit cluster keeps Sigma's label density.
      if (hop === 0 || hop === 1 || view.current.hover != null || view.current.bridges) out.labelVisibility = "visible";
      if (view.current.hover?.kind === "node" && key === view.current.hover.qid) out.size = data.size * 1.3;
      return out;
    };
    const edgeReducer = (key: string, data: EdgeDisplayData): Partial<EdgeDisplayData> => {
      const s = view.current;
      const [a, b] = graph.extremities(key);
      if (s.hover?.kind === "edge") return edgeKey(s.hover.edge) === key ? { color: accent, size: data.size * 3 } : { visibility: "hidden" };
      if (s.hover?.kind === "node") return a === s.hover.qid || b === s.hover.qid ? { color: accent, size: data.size * 2 } : { visibility: "hidden" };
      if (filtering() && !(keep(a) && keep(b))) return { visibility: "hidden" };
      return {};
    };

    let sigma: MapSigma | null = null;
    let dead = false;
    import("sigma").then(({ default: SigmaClass }) => {
      if (dead || !box.current) return;
      const s: MapSigma = new SigmaClass(graph, box.current, {
        nodeReducer, edgeReducer,
        // Sigma 4 sizes nodes in graph units by default; ours are pixels.
        settings: { itemSizesReference: "screen", enableEdgeEvents: true, edgePickingPadding: 4, labelDensity: 0.6, labelRenderedSizeThreshold: nb ? 0 : 7,
                    minCameraRatio: 0.05, maxCameraRatio: 3 },
      });
      const set = (h: Hover) => { view.current.hover = h; setHover(h); s.refresh(); };
      s.on("enterNode", ({ node }) => set({ kind: "node", qid: node }));
      s.on("leaveNode", () => set(null));
      s.on("enterEdge", ({ edge }) => set({ kind: "edge", edge: graph.getEdgeAttribute(edge, "edge") }));
      s.on("leaveEdge", () => set(null));
      s.on("clickNode", ({ node }) => { if (node !== focus) router.push(`/graph?focus=${node}`); });
      sigma = s;
      sigmaRef.current = s;
      if (view.current.cluster != null) frameCluster(s, view.current.cluster);
    });
    return () => { dead = true; sigma?.kill(); sigmaRef.current = null; };
  }, [map, nb, focus, missing, router]);

  useEffect(() => {
    view.current.bridges = bridges;
    sigmaRef.current?.refresh();
  }, [bridges]);

  const firstCluster = useRef(true);
  useEffect(() => {
    view.current.cluster = cluster;
    const s = sigmaRef.current;
    if (firstCluster.current) { firstCluster.current = false; return; } // the initial cluster is framed on build
    if (!s) return;
    s.refresh();
    if (cluster != null) frameCluster(s, cluster);
    else s.getCamera().animate({ x: 0.5, y: 0.5, ratio: 1, angle: 0 }, { duration: 400 });
  }, [cluster]);

  const pick = (qid: string) => router.push(`/graph?focus=${qid}`);
  const centre = nb?.nodes.find((n) => n.hop === 0);
  const edgeTo = (q: string) => nb?.edges.find((e) => (e.source === nb.qid && e.target === q) || (e.target === nb.qid && e.source === q));
  const hovered = hover?.kind === "node" ? film.get(hover.qid) : null;
  const bridgeCount = map?.nodes.filter((n) => n.bridge).length ?? 0;

  return (
    <div className="map-layout">
      <div className="map-canvas">
        {/* Sigma owns this div's children; React must not render into it. */}
        <div className="map-stage" ref={box} aria-label={centre ? `Neighbourhood of ${centre.title}` : "Map of 2,000 films"} role="img" />
        {!error && (!map || (focus && !nb && missing !== focus)) && <p className="muted map-loading">Loading the map…</p>}
      </div>
      <aside className="map-panel">
        {error && <p className="error">{error}</p>}
        {missing && <p className="error">{missing} is not in the catalog, so here is the full map.</p>}
        {centre ? (
          <>
            <p className="muted"><Link href="/graph">← The full map</Link></p>
            <h1>{centre.title} <span className="muted">({centre.year})</span></h1>
            <p className="muted">{clusterName(centre.cluster_id)}{centre.bridge && <> · <span className="badge">bridge film</span></>}</p>
            <p><Link href={`/movie/${centre.qid}`}>Open the movie page</Link></p>
            <h2>Its closest matches</h2>
            <ol className="map-list">
              {nb!.nodes.filter((n) => n.hop === 1).sort((a, b) => (edgeTo(b.qid)?.score ?? 0) - (edgeTo(a.qid)?.score ?? 0)).map((n) => (
                <li key={n.qid}>
                  <button className="link-button" onClick={() => pick(n.qid)}>{n.title}</button> <span className="muted">({n.year})</span>
                  {n.bridge && <span className="badge">bridge</span>}
                  {edgeTo(n.qid)?.reason_text && <p className="reason muted">{edgeTo(n.qid)!.reason_text}</p>}
                </li>
              ))}
            </ol>
            <p className="muted small">The outer ring holds their own closest matches. Click any film to centre it.</p>
          </>
        ) : (
          <>
            <h1>Movie map</h1>
            <p className="muted small">The 2,000 most-viewed films, placed so similar films sit close together, coloured by
              cluster and sized by Wikipedia pageviews. Lines join each film to its closest matches. Click a film to see its
              neighbourhood.</p>
            {map && (
              <>
                <label className="toggle"><input type="checkbox" checked={bridges} onChange={(e) => { setBridges(e.target.checked); setCluster(null); }} />
                  {" "}Show bridge films ({bridgeCount}): films linked into three or more clusters</label>
                <details className="legend" open={initialCluster != null}>
                  <summary>Clusters ({map.clusters.length}){cluster != null && <>: {clusterName(cluster)}</>}</summary>
                  <ul>
                    {[...map.clusters].sort((a, b) => b.size - a.size).map((c) => (
                      <li key={c.cluster_id}>
                        <button className={`link-button legend-item${cluster === c.cluster_id ? " on" : ""}`}
                                onClick={() => { setCluster(cluster === c.cluster_id ? null : c.cluster_id); setBridges(false); }}>
                          <span className="swatch" style={{ background: clusterColor(c.cluster_id) }} />{c.name}
                        </button> <span className="muted">{c.size}</span>
                      </li>
                    ))}
                  </ul>
                </details>
              </>
            )}
          </>
        )}
        <div className="map-hover" aria-live="polite">
          {hovered && (
            <p><strong>{hovered.title}</strong> <span className="muted">({hovered.year}) · {clusterName(hovered.cluster_id)}</span>
              {hovered.bridge && <span className="badge">bridge</span>}</p>
          )}
          {hover?.kind === "edge" && (
            <p><strong>{film.get(hover.edge.source)?.title}</strong> and <strong>{film.get(hover.edge.target)?.title}</strong>
              <span className="muted"> · {hover.edge.score.toFixed(2)}</span><br />
              {hover.edge.reason_text ?? <span className="muted">No reason written for this pair yet.</span>}</p>
          )}
        </div>
        <MapSearch onPick={pick} />
      </aside>
    </div>
  );
}
