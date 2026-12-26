import { neon, type NeonQueryFunction } from "@neondatabase/serverless";

let client: NeonQueryFunction<false, false> | null = null;

/** The Neon query function, created on first use so a build without NEON_DATABASE_URL does not fail. */
export function db(): NeonQueryFunction<false, false> {
  if (!client) {
    const url = process.env.NEON_DATABASE_URL;
    if (!url) throw new Error("NEON_DATABASE_URL is not set");
    client = neon(url);
  }
  return client;
}
