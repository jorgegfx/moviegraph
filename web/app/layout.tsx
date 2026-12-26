import Link from "next/link";
import "./globals.css";

export const metadata = { title: "MovieGraph", description: "Find similar movies, explained." };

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
      </body>
    </html>
  );
}
