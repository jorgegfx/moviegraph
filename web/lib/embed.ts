// Embeds search queries with the SAME model the pipeline used for movie_docs (config/models.yaml: bge_small).
// The model files come from web/models/ (scripts/fetch-model.mjs, pinned revision and checksums), never from the
// network at request time: on Vercel the file system is read-only and the files are bundled with the search route
// (next.config.ts outputFileTracingIncludes).
import path from "node:path";
import { env, pipeline } from "@huggingface/transformers";

const MODEL = "Xenova/bge-small-en-v1.5"; // ONNX build of BAAI/bge-small-en-v1.5

env.localModelPath = path.join(process.cwd(), "models");
env.allowLocalModels = true;
env.allowRemoteModels = false;
env.useFSCache = false;

let extractor: Promise<any> | null = null;

export async function embedQuery(text: string): Promise<number[]> {
  // fp32 (onnx/model.onnx): the file the parity check used; a quantized model would change the vectors.
  extractor ??= pipeline("feature-extraction", MODEL, { dtype: "fp32" });
  const out = await (await extractor)(text, { pooling: "cls", normalize: true });
  return Array.from(out.data as Float32Array);
}
