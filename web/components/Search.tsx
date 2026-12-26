"use client";
// The home page search box: calls /api/search and keeps the query in the URL (?q=), so a search can be shared.
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import type { SearchResponse } from "@/lib/search/run";

const EXAMPLES = ["slow-burn sci-fi like Arrival", "90s crime thrillers", "quiet films about grief", "heist movies"];

function Filters({ p }: { p: SearchResponse["parsed"] }) {
  const chips = [...p.genres];
  if (p.years) {
    const [lo, hi] = p.years;
    chips.push(lo != null && hi != null ? (lo === hi ? `${lo}` : `${lo}–${hi}`) : lo != null ? `from ${lo}` : `before ${(hi ?? 0) + 1}`);
  }
  if (p.like_text) chips.push(`like ${p.like_text}`);
  if (!chips.length) return null;
  return <p className="muted filters">Understood as: <span className="chips inline">{chips.map((c) => <span key={c}>{c}</span>)}</span></p>;
}

export default function Search({ initial }: { initial: string }) {
  const router = useRouter();
  const [query, setQuery] = useState(initial);
  const [data, setData] = useState<SearchResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setQuery(initial);
    if (initial.trim().length < 2) { setData(null); return; }
    let live = true;
    setBusy(true);
    setError(null);
    fetch(`/api/search?q=${encodeURIComponent(initial)}`)
      .then(async (r) => {
        const body = await r.json();
        if (!r.ok) throw new Error(body.error ?? `search failed (${r.status})`);
        return body as SearchResponse;
      })
      .then((d) => { if (live) setData(d); })
      .catch((e) => { if (live) { setData(null); setError(String(e.message ?? e)); } })
      .finally(() => { if (live) setBusy(false); });
    return () => { live = false; };
  }, [initial]);

  const go = (q: string) => router.push(q.trim() ? `/?q=${encodeURIComponent(q.trim())}` : "/");

  return (
    <section className="search">
      <form onSubmit={(e) => { e.preventDefault(); go(query); }} role="search">
        <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} maxLength={200}
               placeholder='Describe a movie, e.g. "slow-burn sci-fi like Arrival"' aria-label="Search movies" autoFocus />
        <button type="submit" disabled={busy || query.trim().length < 2}>{busy ? "Searching…" : "Search"}</button>
      </form>
      {!initial && (
        <p className="muted examples">Try: {EXAMPLES.map((e, i) => (
          <span key={e}>{i > 0 && " · "}<Link href={`/?q=${encodeURIComponent(e)}`}>{e}</Link></span>
        ))}</p>
      )}
      {error && <p className="error">{error}</p>}
      {data && (
        <>
          <Filters p={data.parsed} />
          {data.results.length === 0 ? <p className="muted">No films match those filters.</p> : (
            <ol className="candidates">
              {data.results.map((r) => (
                <li key={r.qid}>
                  <div className="cand-title">
                    <Link href={`/movie/${r.qid}`}>{r.title}</Link> {r.year && <span className="muted">({r.year})</span>}
                    <span className="score" title="cosine similarity to the query">{r.score.toFixed(2)}</span>
                  </div>
                </li>
              ))}
            </ol>
          )}
        </>
      )}
    </section>
  );
}
