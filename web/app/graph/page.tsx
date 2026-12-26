import MovieMap from "@/components/MovieMap";

export const metadata = { title: "Movie map · MovieGraph" };

export default async function GraphPage({ searchParams }: PageProps<"/graph">) {
  const f = (await searchParams).focus;
  const focus = typeof f === "string" && /^Q[0-9]+$/.test(f) ? f : null;
  return (
    <main className="graph-page">
      <MovieMap focus={focus} />
    </main>
  );
}
