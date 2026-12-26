import MovieMap from "@/components/MovieMap";

export const metadata = { title: "Movie map · MovieGraph" };

export default async function GraphPage({ searchParams }: PageProps<"/graph">) {
  const { focus: f, cluster: c } = await searchParams;
  const focus = typeof f === "string" && /^Q[0-9]+$/.test(f) ? f : null;
  const cluster = typeof c === "string" && /^[0-9]+$/.test(c) ? Number(c) : null; // a broad cluster to light (cluster page)
  return (
    <main className="graph-page">
      <MovieMap focus={focus} initialCluster={cluster} />
    </main>
  );
}
