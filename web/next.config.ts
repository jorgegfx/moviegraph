import type { NextConfig } from "next";
import { existsSync, readFileSync } from "node:fs";
import path from "node:path";

// The repo-root .env holds the pipeline's settings, NEON_DATABASE_URL among them; read it too, so there is one secret
// file (the pipeline's own reader, settings.load_env, works the same way: plain KEY=VALUE lines, variables already set
// win). web/.env.local (NEXT_PUBLIC_CDN_BASE) is loaded by Next as usual, and only NEXT_PUBLIC_* values reach the
// browser. On Vercel there is no root .env: the variables come from the project settings.
const rootEnv = path.resolve(process.cwd(), "..", ".env");
if (existsSync(rootEnv)) {
  for (const line of readFileSync(rootEnv, "utf8").split(/\r?\n/)) {
    const m = /^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)\s*$/.exec(line);
    if (m && !line.trimStart().startsWith("#") && process.env[m[1]] === undefined) process.env[m[1]] = m[2].replace(/^(['"])(.*)\1$/, "$2");
  }
}

// The search route's embedder (lib/embed.ts). transformers.js loads onnxruntime-node with createRequire, which the
// file tracer cannot follow, so the runtime is listed by hand, Linux x64 only (Vercel's platform); the model comes from
// web/models/ (scripts/fetch-model.mjs). Everything else onnxruntime ships (other platforms, the web build) and the
// local transformers.js download cache are left out, to stay under Vercel's 250 MB function limit.
// onnxruntime-node's own dependency onnxruntime-common is loaded the same way and must be listed too (without it the
// deployed route failed with "Cannot find module .../onnxruntime-common/dist/cjs/index.js", 2026-12-27).
const ORT = "./node_modules/onnxruntime-node";
const ORT_COMMON = "./node_modules/onnxruntime-common";
const nextConfig: NextConfig = {
  outputFileTracingIncludes: {
    "/api/search": ["./models/**/*", `${ORT}/package.json`, `${ORT}/dist/**/*`, `${ORT}/bin/napi-v*/linux/x64/**/*`,
      `${ORT_COMMON}/package.json`, `${ORT_COMMON}/dist/cjs/**/*`],
  },
  outputFileTracingExcludes: {
    "/api/search": [
      `${ORT}/bin/napi-v*/darwin/**/*`, `${ORT}/bin/napi-v*/win32/**/*`, `${ORT}/bin/napi-v*/linux/arm64/**/*`,
      "./node_modules/onnxruntime-web/**/*", "./node_modules/@huggingface/transformers/.cache/**/*",
      "./node_modules/@img/sharp-wasm32/**/*",
    ],
  },
};

export default nextConfig;
