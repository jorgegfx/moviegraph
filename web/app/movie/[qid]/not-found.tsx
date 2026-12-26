import Link from "next/link";

export default function NotFound() {
  return (
    <main>
      <h1>Movie not found</h1>
      <p>The catalog holds the 10,000 most popular films on Wikipedia. <Link href="/">Back to search</Link></p>
    </main>
  );
}
