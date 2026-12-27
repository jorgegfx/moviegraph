import { ImageResponse } from "next/og";
import { getMovie } from "@/lib/cdn";
import { Card, OG_SIZE } from "@/lib/og";

// A movie page's link preview: title, year, genres and its top similar films (default weights, as the page lists them).
// Rendered on the first request for each film and then cached like the page's own CDN data.
export const alt = "A film and its most similar movies on MovieGraph";
export const size = OG_SIZE;
export const contentType = "image/png";

export default async function Image({ params }: { params: Promise<{ qid: string }> }) {
  const movie = await getMovie((await params).qid);
  if (!movie) return new ImageResponse(<Card kicker="similar movies" title="Film not found" />, size);
  const similar = movie.candidates.slice(0, 4).map((c) => c.title);
  return new ImageResponse(
    <Card kicker="similar movies" title={`${movie.title} (${movie.year})`} sub={movie.genres.slice(0, 5).join(" · ")}
      list={similar} />,
    size,
  );
}
