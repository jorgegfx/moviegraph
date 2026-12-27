import { ImageResponse } from "next/og";
import { Card, OG_SIZE } from "@/lib/og";

// The site-wide link preview, rendered once at build. Movie pages have their own (app/movie/[qid]/opengraph-image.tsx).
export const alt = "MovieGraph: similar movies for 10,000 films, the top matches explained in a sentence";
export const size = OG_SIZE;
export const contentType = "image/png";

export default function Image() {
  return new ImageResponse(
    <Card kicker="open data, local models" title="Find similar movies, explained."
      sub="10,000 films · the top matches explained · a map"
      listLabel="How it is made"
      list={["Wikidata + Wikipedia", "local open models", "gated by evals"]} />,
    size,
  );
}
