import Link from "next/link";

export default function FilmRow({ title, films }: { title: string; films: { qid: string; title: string; year: number }[] }) {
  if (films.length === 0) return null;
  return (
    <section className="film-row">
      <h2>{title}</h2>
      <ul>
        {films.map((f) => (
          <li key={f.qid}><Link href={`/movie/${f.qid}`}>{f.title}</Link> <span className="muted">({f.year})</span></li>
        ))}
      </ul>
    </section>
  );
}
