import { getMovie } from "@/lib/cdn";

export default async function MoviePage({ params }: { params: Promise<{ qid: string }> }) {
  const { qid } = await params;
  const movie = await getMovie(qid);
  return (
    <main>
      <h1>{movie.title} ({movie.year})</h1>
      <p>{movie.overview} <a href={movie.wikipedia_url}>Wikipedia</a></p>
      {/* TODO: weight sliders (client component using lib/reweight), similars list, "Same series" row, TMDB/IMDb links */}
    </main>
  );
}
