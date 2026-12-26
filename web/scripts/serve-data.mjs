// Development stand-in for the CDN: serves data/site/<variant>/ (written by `moviegraph graph` and `site-json`) on
// http://localhost:3001 with CORS, so the site reads the same files R2 will serve. Set NEXT_PUBLIC_CDN_BASE to it
// (web/.env.local). Usage: npm run data [-- variant]
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { join, normalize, sep } from "node:path";

const variant = process.argv[2] ?? "llm_embedding_style_blend";
const root = fileURLToPath(new URL(`../../data/site/${variant}/`, import.meta.url));
const port = Number(process.env.DATA_PORT ?? 3001);

createServer(async (req, res) => {
  const path = normalize(join(root, decodeURIComponent(new URL(req.url, "http://x").pathname)));
  const headers = { "Access-Control-Allow-Origin": "*", "Content-Type": "application/json; charset=utf-8" };
  if (!path.startsWith(root.endsWith(sep) ? root : root + sep) || !path.endsWith(".json")) {
    res.writeHead(404, headers).end('{"error":"not found"}');
    return;
  }
  let body;
  try {
    body = await readFile(path); // read before writing headers, so a missing file can still get its 404
  } catch {
    res.writeHead(404, headers).end('{"error":"not found"}');
    return;
  }
  res.writeHead(200, headers).end(body);
}).listen(port, () => console.log(`serving ${root} on http://localhost:${port}`));
