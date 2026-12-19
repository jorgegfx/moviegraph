// Embeds search queries with the SAME model the pipeline used for movie_docs (config/models.yaml: bge_small).
import { pipeline } from "@huggingface/transformers";

const MODEL = "Xenova/bge-small-en-v1.5"; // ONNX build of BAAI/bge-small-en-v1.5

let extractor: Promise<any> | null = null;

export async function embedQuery(text: string): Promise<number[]> {
  extractor ??= pipeline("feature-extraction", MODEL);
  const out = await (await extractor)(text, { pooling: "cls", normalize: true });
  return Array.from(out.data as Float32Array);
}
