// Validates sample JSON files against contracts/json schemas (run in CI).
import Ajv from "ajv/dist/2020.js"; // the schemas declare draft 2020-12
import { readFileSync, readdirSync } from "node:fs";

const dir = new URL("../../contracts/json/", import.meta.url);
const ajv = new Ajv({ allErrors: true, strict: false });
let failed = false;
for (const f of readdirSync(dir).filter((f) => f.endsWith(".schema.json"))) {
  const schema = JSON.parse(readFileSync(new URL(f, dir)));
  const sample = new URL(`samples/${f.replace(".schema.json", ".json")}`, dir);
  let data;
  try { data = JSON.parse(readFileSync(sample)); } catch { console.log(`skip ${f} (no sample)`); continue; }
  if (!ajv.validate(schema, data)) { failed = true; console.error(f, ajv.errors); } else console.log(`ok ${f}`);
}
process.exit(failed ? 1 : 0);
