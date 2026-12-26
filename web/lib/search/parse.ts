// Search v1 query parser: a port of pipeline/src/moviegraph/search (Parser, parse_years), which the offline search
// eval measured. The two must agree exactly: `npm run check:search-parse` compares this file with the shared cases
// (contracts/search_parse_cases.json) and, locally, with Python's parses (data/search/parity.json). The rules come
// from lib/search-rules.json, generated from pipeline/config/search.yaml. No imports, so Node can run it directly.

export interface Rules {
  genre_words: Record<string, string | string[]>;
  title_cutoff: number;
}

export interface Parsed {
  text: string;
  genres: string[];
  years: [number | null, number | null] | null;
  like: string | null; // the reference film's qid
  like_text: string | null; // the reference as written
}

const YEAR = String.raw`(?:19|20)\d\d`;

export function norm(text: string): string {
  return text.toLowerCase().replace(/[^a-z0-9 ]/g, " ").replace(/\s+/g, " ").trim();
}

// Python's str.strip(" ,"): only spaces and commas.
function stripSpaceComma(s: string): string {
  return s.replace(/^[ ,]+|[ ,]+$/g, "");
}

function decade(d: number): [number, number] {
  const lo = (d <= 2 ? 2000 : 1900) + d * 10;
  return [lo, lo + 9];
}

const YEAR_PATTERNS: [RegExp, (m: RegExpExecArray) => [number | null, number | null]][] = [
  [new RegExp(String.raw`\b(${YEAR})\s*(?:-|–|to)\s*(${YEAR})\b`, "i"), (m) => [Number(m[1]), Number(m[2])]],
  [/\b(?:from the |in the |the )?((?:19|20)\d)0s\b/i, (m) => [Number(m[1]) * 10, Number(m[1]) * 10 + 9]],
  [/\b(?:from the |in the |the )?'?(\d)0s\b/i, (m) => decade(Number(m[1]))],
  [new RegExp(String.raw`\b(?:after|since|from)\s+(${YEAR})\b`, "i"), (m) => [Number(m[1]), null]],
  [new RegExp(String.raw`\b(?:before|until)\s+(${YEAR})\b`, "i"), (m) => [null, Number(m[1]) - 1]],
  [new RegExp(String.raw`\b(?:from|in)?\s*(${YEAR})\b`, "i"), (m) => [Number(m[1]), Number(m[1])]],
];

export function parseYears(q: string): [string, [number | null, number | null] | null] {
  for (const [re, span] of YEAR_PATTERNS) {
    const m = re.exec(q);
    if (m) return [stripSpaceComma(q.slice(0, m.index) + q.slice(m.index + m[0].length)), span(m)];
  }
  return [q, null];
}

// difflib.SequenceMatcher(None, a, b).ratio() for short strings (no junk; autojunk applies only from 200 items).
function ratio(a: string, b: string): number {
  const b2j = new Map<string, number[]>();
  for (let j = 0; j < b.length; j++) {
    const list = b2j.get(b[j]);
    if (list) list.push(j);
    else b2j.set(b[j], [j]);
  }
  const longest = (alo: number, ahi: number, blo: number, bhi: number): [number, number, number] => {
    let besti = alo, bestj = blo, bestsize = 0;
    let j2len = new Map<number, number>();
    for (let i = alo; i < ahi; i++) {
      const next = new Map<number, number>();
      for (const j of b2j.get(a[i]) ?? []) {
        if (j < blo) continue;
        if (j >= bhi) break;
        const k = (j2len.get(j - 1) ?? 0) + 1;
        next.set(j, k);
        if (k > bestsize) { besti = i - k + 1; bestj = j - k + 1; bestsize = k; }
      }
      j2len = next;
    }
    while (besti > alo && bestj > blo && a[besti - 1] === b[bestj - 1]) { besti--; bestj--; bestsize++; }
    while (besti + bestsize < ahi && bestj + bestsize < bhi && a[besti + bestsize] === b[bestj + bestsize]) bestsize++;
    return [besti, bestj, bestsize];
  };
  let matches = 0;
  const queue: [number, number, number, number][] = [[0, a.length, 0, b.length]];
  while (queue.length) {
    const [alo, ahi, blo, bhi] = queue.pop()!;
    const [i, j, k] = longest(alo, ahi, blo, bhi);
    if (k) {
      matches += k;
      if (alo < i && blo < j) queue.push([alo, i, blo, j]);
      if (i + k < ahi && j + k < bhi) queue.push([i + k, ahi, j + k, bhi]);
    }
  }
  const total = a.length + b.length;
  return total ? (2 * matches) / total : 1;
}

/** difflib.get_close_matches(word, possibilities, n=1, cutoff): the best ratio, ties to the larger string. */
export function closeMatch(word: string, possibilities: string[], cutoff: number): string | null {
  let best: string | null = null, bestScore = -1;
  for (const x of possibilities) {
    const total = x.length + word.length;
    if (total && (2 * Math.min(x.length, word.length)) / total < cutoff) continue; // real_quick_ratio bound
    const r = ratio(x, word);
    if (r >= cutoff && (r > bestScore || (r === bestScore && best !== null && x > best))) { best = x; bestScore = r; }
  }
  return best;
}

export class Parser {
  private words = new Map<string, string[]>();
  private titles = new Map<string, string>(); // normalized title -> qid, most popular first
  private titleList: string[] = [];
  private rules: Rules;

  /** titles: [title, qid] pairs, most popular first (the first of equal normalized titles wins). */
  constructor(rules: Rules, titles: [string, string][]) {
    this.rules = rules;
    for (const [w, g] of Object.entries(rules.genre_words)) this.words.set(norm(w), typeof g === "string" ? [g] : [...g]);
    for (const [t, q] of titles) {
      const n = norm(t);
      if (t && !this.titles.has(n)) this.titles.set(n, q);
    }
    this.titleList = [...this.titles.keys()];
  }

  matchTitle(text: string): string | null {
    const n = norm(text);
    const exact = this.titles.get(n);
    if (exact) return exact;
    const close = closeMatch(n, this.titleList, this.rules.title_cutoff);
    return close ? this.titles.get(close)! : null;
  }

  parse(query: string): Parsed {
    let q = query.trim();
    let like: string | null = null, likeText: string | null = null;
    const m = /\b(?:like|similar to)\s+([^,]+)$|\b(?:like|similar to)\s+([^,]+),/i.exec(q);
    if (m) {
      const cand = (m[1] ?? m[2]).trim();
      const qid = this.matchTitle(cand);
      if (qid) {
        like = qid;
        likeText = cand;
        q = stripSpaceComma(q.slice(0, m.index) + q.slice(m.index + m[0].length));
      }
    }
    const [rest, years] = parseYears(q);
    q = rest;
    const genres: string[] = [];
    let n = ` ${norm(q.replace(/-/g, " "))} `;
    for (const w of [...this.words.keys()].sort((a, b) => b.length - a.length)) {
      const key = ` ${w.replace(/-/g, " ")} `;
      if (n.includes(key)) {
        for (const g of this.words.get(w)!.filter((g) => !genres.includes(g))) genres.push(g);
        n = n.split(key).join(" ");
      }
    }
    q = stripSpaceComma(q.replace(/\s+/g, " "));
    return { text: q || query.trim(), genres, years, like, like_text: likeText };
  }
}
