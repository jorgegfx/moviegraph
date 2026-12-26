import Link from "next/link";

export default function NotFound() {
  return (
    <main>
      <h1>Cluster not found</h1>
      <p>There is no cluster with that number. <Link href="/graph">See the clusters on the map</Link></p>
    </main>
  );
}
