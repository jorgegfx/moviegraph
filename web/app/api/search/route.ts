// The only server code in web/. v1: rule-based parse -> embed -> pgvector top 50. No LLM at request time.
import { NextResponse } from "next/server";
import { embedQuery } from "@/lib/embed";
import { sql } from "@/lib/db";

export const runtime = "nodejs";

export async function GET(req: Request) {
  const q = new URL(req.url).searchParams.get("q")?.trim() ?? "";
  if (q.length < 2 || q.length > 200) return NextResponse.json({ error: "bad query" }, { status: 400 });

  // TODO(milestone 6): parse "like <title>", genre words and year patterns into filters.
  const vec = await embedQuery(q);
  const rows = await sql`
    SELECT m.qid, m.title, m.year, 1 - (d.embedding <=> ${JSON.stringify(vec)}::vector) AS score
    FROM movie_docs d JOIN movies m USING (qid)
    ORDER BY d.embedding <=> ${JSON.stringify(vec)}::vector
    LIMIT 50`;
  return NextResponse.json({ query: q, results: rows }, { headers: { "Cache-Control": "s-maxage=86400" } });
}
