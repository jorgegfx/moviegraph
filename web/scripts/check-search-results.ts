// Local check: the web route's top 10 must equal the Python search's (data/search/parity.json, from
// `moviegraph search-parity`) for every query. Needs `npm run dev` (and the dev database). Reports latency too.
// Run: node scripts/check-search-results.ts [base-url]
import { readFileSync } from "node:fs";

const base = process.argv[2] ?? "http://localhost:3000";
const parity = JSON.parse(readFileSync(new URL("../../data/search/parity.json", import.meta.url), "utf8"));
let same = 0, sameSet = 0;
const times: number[] = [], diffs: string[] = [];
for (const c of parity.cases) {
  const t = performance.now();
  const res = await fetch(`${base}/api/search?q=${encodeURIComponent(c.query)}`, { cache: "no-store" });
  times.push(performance.now() - t);
  const got: string[] = (await res.json()).results?.map((r: { qid: string }) => r.qid) ?? [];
  if (JSON.stringify(got) === JSON.stringify(c.results)) same++;
  else diffs.push(`${c.query}: ${got.filter((q) => !c.results.includes(q)).length} films differ, order ${JSON.stringify(got.slice(0, 3))} vs ${JSON.stringify(c.results.slice(0, 3))}`);
  if (got.length === c.results.length && got.every((q) => c.results.includes(q))) sameSet++;
}
times.sort((a, b) => a - b);
const pct = (p: number) => Math.round(times[Math.min(times.length - 1, Math.floor(p * times.length))]);
console.log(`${same} of ${parity.cases.length} identical top 10 (${sameSet} the same films); latency median ${pct(0.5)} ms, p95 ${pct(0.95)} ms`);
for (const d of diffs) console.log("  " + d);
process.exit(same === parity.cases.length ? 0 : 1);
