import type { Metadata } from "next";
import Link from "next/link";
import Script from "next/script";
import "./globals.css";

// metadataBase makes the preview image URLs absolute, as Open Graph needs; the generated images come from the
// opengraph-image files (app/ and app/movie/[qid]/). Previews and local dev also point at the production host, which
// only matters if someone shares a preview URL.
const SITE = "https://moviegraph-explorer.vercel.app";
const DESCRIPTION = "Similar movies for 10,000 films, each with a one-sentence reason, grouped into clusters and drawn as a map. Built from Wikidata and Wikipedia with local open models.";
export const metadata: Metadata = {
  metadataBase: new URL(SITE),
  title: "MovieGraph",
  description: DESCRIPTION,
  openGraph: { siteName: "MovieGraph", type: "website", title: "MovieGraph: find similar movies, explained", description: DESCRIPTION },
  twitter: { card: "summary_large_image" },
};

// Cloudflare Web Analytics: no cookies or local storage; the token is public (it is sent to every browser). Loaded only
// on the production deploy (VERCEL_ENV is set by Vercel at build and run time), so local dev and previews are not counted.
// The beacon follows client-side navigations itself, so one tag in the root layout covers every page.
const CF_BEACON_TOKEN = "9324ea08380e4c668e7fe645e1d78d21";
const ANALYTICS = process.env.VERCEL_ENV === "production";

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <nav className="top">
          <Link href="/" className="brand">MovieGraph</Link>
          <Link href="/graph">Map</Link>
          <Link href="/about">About</Link>
        </nav>
        {children}
        {ANALYTICS && (
          <Script src="https://static.cloudflareinsights.com/beacon.min.js" strategy="afterInteractive"
            data-cf-beacon={JSON.stringify({ token: CF_BEACON_TOKEN })} />
        )}
      </body>
    </html>
  );
}
