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

const nextConfig: NextConfig = {};

export default nextConfig;
