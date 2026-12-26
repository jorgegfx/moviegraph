// Validates real site files (data/site/<variant>/) against contracts/json: map.json and a sample of the per-film and
// per-cluster files. Local only: data/ is not in git. Usage: node scripts/check-site-files.mjs [variant] [n]
import Ajv from "ajv/dist/2020.js";
import { readFileSync, readdirSync } from "node:fs";

const variant = process.argv[2] ?? "llm_embedding_style_blend";
const n = Number(process.argv[3] ?? 200);
const contracts = new URL("../../contracts/json/", import.meta.url);
const site = new URL(`../../data/site/${variant}/`, import.meta.url);
const ajv = new Ajv({ allErrors: true, strict: false });
const schema = (name) => ajv.compile(JSON.parse(readFileSync(new URL(`${name}.schema.json`, contracts))));
let bad = 0;
const check = (validate, path) => {
  if (!validate(JSON.parse(readFileSync(new URL(path, site))))) { bad++; console.error(path, validate.errors.slice(0, 3)); }
};
check(schema("map"), "map.json");
for (const [dir, name] of [["movie", "movie"], ["cluster", "cluster"], ["graph", "graph"]]) {
  const v = schema(name);
  const files = readdirSync(new URL(`${dir}/`, site));
  const step = Math.max(1, Math.floor(files.length / n));
  let k = 0;
  for (let i = 0; i < files.length; i += step, k++) check(v, `${dir}/${files[i]}`);
  console.log(`${dir}: ${k} of ${files.length} checked`);
}
console.log(bad ? `${bad} invalid` : "all valid");
process.exit(bad ? 1 : 0);
