import Link from "next/link";
import Script from "next/script";
import "./globals.css";

export const metadata = { title: "MovieGraph", description: "Find similar movies, explained." };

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
