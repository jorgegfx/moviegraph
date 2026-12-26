import Link from "next/link";
import { notFound } from "next/navigation";
import FilmRow from "@/components/FilmRow";
import { getCluster } from "@/lib/cdn";

const FIRST = 60; // films listed before "Show all"

async function load(id: string) {
  return /^[0-9]+$/.test(id) ? getCluster(id) : null;
}

export async function generateMetadata({ params }: PageProps<"/cluster/[id]">) {
  const c = await load((await params).id);
  return { title: c ? `${c.name} · MovieGraph` : "Not found · MovieGraph" };
}

export default async function ClusterPage({ params }: PageProps<"/cluster/[id]">) {
  const c = await load((await params).id);
  if (!c) notFound();
  const broad = c.parent?.cluster_id ?? c.cluster_id; // the map colours broad clusters only
  const list = (films: typeof c.films) => (
    <ul>
      {films.map((f) => (
        <li key={f.qid}><Link href={`/movie/${f.qid}`}>{f.title}</Link> <span className="muted">({f.year})</span></li>
      ))}
    </ul>
  );

  return (
    <main className="cluster">
      {c.parent && <p className="muted crumb">Part of <Link href={`/cluster/${c.parent.cluster_id}`}>{c.parent.name}</Link></p>}
      <h1>{c.name}</h1>
      <p className="meta">{c.size.toLocaleString("en")} films · {c.parent ? "sub-cluster" : "broad cluster"}</p>
      {c.description && <p className="overview">{c.description}</p>}
      {c.top_keywords.length > 0 && (
        <section>
          <h2 className="small-head">Shared themes</h2>
          <ul className="chips">{c.top_keywords.map((k) => <li key={k}>{k}</li>)}</ul>
        </section>
      )}
      <p className="links">
        <Link href={`/graph?cluster=${broad}`}>Show on the map</Link>
      </p>

      {c.subclusters.length > 0 && (
        <section className="film-row">
          <h2>Sub-clusters</h2>
          <ul className="subclusters">
            {c.subclusters.map((s) => (
              <li key={s.cluster_id}><Link href={`/cluster/${s.cluster_id}`}>{s.name}</Link> <span className="muted">{s.size}</span></li>
            ))}
          </ul>
        </section>
      )}

      <FilmRow title="Typical films" films={c.representatives} />

      <section className="film-row members">
        <h2>All films <span className="muted">(most viewed first)</span></h2>
        {list(c.films.slice(0, FIRST))}
        {c.films.length > FIRST && (
          <details>
            <summary>Show all {c.films.length.toLocaleString("en")}</summary>
            {list(c.films.slice(FIRST))}
          </details>
        )}
      </section>

      <footer className="credit">
        The name and description were written by a local open model from the cluster&apos;s films; the themes are the
        ones its films share most, from each film&apos;s Wikipedia article. Films are grouped by the same similarity as the
        movie pages (see <Link href="/about">About</Link>).
      </footer>
    </main>
  );
}
