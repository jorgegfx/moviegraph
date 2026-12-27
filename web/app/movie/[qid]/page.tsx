import Link from "next/link";
import { notFound } from "next/navigation";
import FilmRow from "@/components/FilmRow";
import Similars from "@/components/Similars";
import { getCluster, getMovie } from "@/lib/cdn";

export async function generateMetadata({ params }: PageProps<"/movie/[qid]">) {
  const movie = await getMovie((await params).qid);
  if (!movie) return { title: "Not found · MovieGraph" };
  const title = `${movie.title} (${movie.year}) · MovieGraph`;
  const similar = movie.candidates.slice(0, 3).map((c) => c.title).join(", ");
  const description = `Movies similar to ${movie.title}${similar ? `, such as ${similar}` : ""}, each with a reason.`;
  // openGraph without images keeps the opengraph-image file next to this page as the preview image.
  return { title, description, openGraph: { title, description, url: `/movie/${movie.qid}` } };
}

export default async function MoviePage({ params }: PageProps<"/movie/[qid]">) {
  const { qid } = await params;
  const movie = await getMovie(qid);
  if (!movie) notFound();
  const cluster = await getCluster(movie.cluster_id);

  return (
    <main className="movie">
      <header>
        <h1>{movie.title} <span className="muted">({movie.year})</span></h1>
        <p className="meta">
          {movie.genres.join(" · ")}
          {cluster && <> · in <Link href={`/cluster/${cluster.cluster_id}`}>{cluster.name}</Link></>}
        </p>
      </header>
      <p className="overview">{movie.overview}</p>
      <p className="links">
        <a href={movie.wikipedia_url}>Wikipedia</a>
        {movie.tmdb_id && <a href={`https://www.themoviedb.org/movie/${movie.tmdb_id}`}>TMDB</a>}
        {movie.imdb_id && <a href={`https://www.imdb.com/title/${movie.imdb_id}/`}>IMDb</a>}
        <Link href={`/graph?focus=${movie.qid}`}>Show on the map</Link>
      </p>
      <Similars candidates={movie.candidates} directorCap={movie.director_cap ?? null} />
      <FilmRow title="Same series" films={movie.same_series} />
      <FilmRow title="More from this director" films={movie.more_from_director} />
      <footer className="credit">
        Overview from <a href={movie.wikipedia_url}>Wikipedia</a> (CC BY-SA 4.0); data from Wikidata (CC0).
      </footer>
    </main>
  );
}
