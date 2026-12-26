// The web search parser must match the Python one (pipeline/src/moviegraph/search) exactly.
// 1. Always (CI): the shared cases in contracts/search_parse_cases.json, with a two-film title list.
// 2. Locally, when data/search/parity.json exists (`moviegraph search-parity`): Python's parses of the 60 eval
//    queries and more, over the full title index.
// Run: node scripts/check-search-parse.ts
import { existsSync, readFileSync } from "node:fs";
import { Parser, type Parsed, type Rules } from "../lib/search/parse.ts";

const read = (rel: string) => JSON.parse(readFileSync(new URL(rel, import.meta.url), "utf8"));
const rules: Rules = read("../lib/search-rules.json");
let bad = 0;
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

const shared = read("../../contracts/search_parse_cases.json").cases;
const small = new Parser(rules, [["Arrival", "Q1"], ["The Godfather", "Q2"]]);
const names: Record<string, string> = { Arrival: "Q1", "The Godfather": "Q2" };
for (const c of shared) {
  const p = small.parse(c.query);
  const want = { text: c.text, genres: [...c.genres].sort(), years: c.years, like: c.like ? names[c.like] : null };
  const got = { text: p.text, genres: [...p.genres].sort(), years: p.years, like: p.like };
  if (!same(got, want)) { bad++; console.error("shared case", c.query, { got, want }); }
}
console.log(`shared cases: ${shared.length - bad} of ${shared.length} match`);

const parityPath = new URL("../../data/search/parity.json", import.meta.url);
if (existsSync(parityPath)) {
  const parity = JSON.parse(readFileSync(parityPath, "utf8"));
  const full = new Parser(rules, parity.titles.map(([n, q]: [string, string]) => [n, q]));
  let k = 0;
  for (const c of parity.cases) {
    const p: Parsed = full.parse(c.query);
    if (!same(p, c.parsed)) { bad++; k++; console.error("parity", c.query, { ts: p, py: c.parsed }); }
  }
  console.log(`parity with Python: ${parity.cases.length - k} of ${parity.cases.length} match`);
} else console.log("parity: skipped (no data/search/parity.json; run `moviegraph search-parity`)");
process.exit(bad ? 1 : 0);
