// The only server code in web/. v1 (spec "Natural-language search"): rule-based parse -> embed -> exact cosine over
// movie_docs with filters -> top 10 (lib/search/run.ts). No LLM at request time. Identical queries are cached for 24
// hours at the CDN (Cache-Control); requests are rate-limited per IP.
import { NextResponse } from "next/server";
import { search } from "@/lib/search/run";

export const runtime = "nodejs";

// Per-IP limit, per server instance (in memory): enough for a demo; a shared store would be needed for a hard cap.
const LIMIT = 30, WINDOW_MS = 60_000;
const hits = new Map<string, number[]>();

function limited(ip: string): boolean {
  if (process.env.NODE_ENV !== "production") return false; // dev: the parity checks send many queries from one IP
  const now = Date.now();
  const recent = (hits.get(ip) ?? []).filter((t) => now - t < WINDOW_MS);
  recent.push(now);
  hits.set(ip, recent);
  if (hits.size > 10_000) hits.clear();
  return recent.length > LIMIT;
}

export async function GET(req: Request) {
  const q = new URL(req.url).searchParams.get("q")?.trim() ?? "";
  if (q.length < 2 || q.length > 200) return NextResponse.json({ error: "bad query" }, { status: 400 });
  const ip = req.headers.get("x-forwarded-for")?.split(",")[0].trim() ?? "local";
  if (limited(ip)) return NextResponse.json({ error: "too many requests" }, { status: 429, headers: { "Retry-After": "60" } });
  try {
    const out = await search(q);
    return NextResponse.json(out, { headers: { "Cache-Control": "public, s-maxage=86400" } });
  } catch (e) {
    console.error("search failed", e);
    return NextResponse.json({ error: "search failed" }, { status: 500 });
  }
}
