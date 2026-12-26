// Downloads the query embedder's files into web/models/ (git-ignored) at a pinned revision, checking each SHA-256.
// Runs before `npm run build` and `npm run dev` (package.json pre-scripts); skips files already present and correct.
// Why: on Vercel the search route cannot download the model at request time (read-only file system, a 133 MB fetch
// per cold start), so the build bundles it (next.config.ts outputFileTracingIncludes). The files are the ones the
// embedding parity check used (cosine 1.000000 against the pipeline's bge_small; journal 2026-12-26).
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const REPO = "Xenova/bge-small-en-v1.5"; // ONNX build of BAAI/bge-small-en-v1.5 (MIT)
const REVISION = "ea104dacec62c0de699686887e3f920caeb4f3e3"; // 2025-07-22
const FILES = {
  "config.json": "fa73f90bf92c8cace1fbcb709626306f2bdbc9ea3e5b5f94b440df9b6aa56350",
  "tokenizer.json": "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
  "tokenizer_config.json": "9261e7d79b44c8195c1cada2b453e55b00aeb81e907a6664974b4d7776172ab3",
  "onnx/model.onnx": "828e1496d7fabb79cfa4dcd84fa38625c0d3d21da474a00f08db0f559940cf35",
};

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), "..", "models", REPO);
const sha = (buf) => createHash("sha256").update(buf).digest("hex");

for (const [file, want] of Object.entries(FILES)) {
  const dest = path.join(root, file);
  if (existsSync(dest) && sha(readFileSync(dest)) === want) continue;
  const url = `https://huggingface.co/${REPO}/resolve/${REVISION}/${file}`;
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${url}: ${res.status}`);
  const buf = Buffer.from(await res.arrayBuffer());
  const got = sha(buf);
  if (got !== want) throw new Error(`${file}: sha256 ${got}, expected ${want}`);
  mkdirSync(path.dirname(dest), { recursive: true });
  writeFileSync(dest + ".part", buf);
  renameSync(dest + ".part", dest);
  console.log(`fetch-model: ${file} (${(buf.length / 1e6).toFixed(1)} MB)`);
}
console.log(`fetch-model: ${REPO}@${REVISION.slice(0, 8)} ready in web/models/`);
