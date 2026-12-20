# LLM benchmarks

Measurements used to pick the local model for each LLM job and to size the work-queue sessions. Newest first. Each run is reproducible with the command shown; per-film outputs stay in `data/llm/benchmarks/` and are not committed (spec, Data licensing: model outputs stay out of git).

## 2026-12-20: themes prompt, llama3.1 vs. qwen3

**Question:** which of the two step 0 candidates should run the `themes` job (8–12 themes per film from its Wikipedia plot, feeding the themes feature block)?

**Setup**

| | |
| --- | --- |
| Prompt | `themes` v1, fingerprint `399e8ead552505eb`, temperature 0.1, `max_tokens` 120, JSON schema output |
| Input | Plot section cut to 900 words |
| Sample | 100 films drawn at random (seed 0) from the 10,000-film catalog (ingest v4); the same films for both models |
| Server | Ollama 0.40.25, `OLLAMA_NUM_PARALLEL=4`, `num_ctx` 4096; 4 requests in flight |
| Hardware | RTX 5060 Ti 16 GB; both models run fully on the GPU |
| Model options | `qwen3:8b` with `think: false` (otherwise hidden reasoning uses up the token budget) |
| Mode | No queue, no retries: every answer is scored as the model gave it |

```bash
cd pipeline
uv run moviegraph benchmark --prompt themes --n 100 --model llama3.1:latest
uv run moviegraph benchmark --prompt themes --n 100 --model qwen3:8b
```

**Results**

| Model | Films/hour | Wall time | Valid JSON | Output tokens, mean / max (limit 120) | Hit token limit | Themes per film | Distinct themes | Theme uses shared by ≥ 2 films |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `llama3.1:latest` (8B) | 4,509 | 79.8 s | 100% | 52.9 / 73 | 0 | 10.7 | 526 | 63% |
| `qwen3:8b` | 4,470 | 80.5 s | 100% | 60.0 / 75 | 0 | 9.7 | 485 | 62% |

"Theme uses shared by ≥ 2 films" matters because the themes block keeps only themes that at least 2 films share (TF-IDF `min_films: 2`); a theme no other film has adds nothing to similarity.

**What the numbers say**

- Speed and reliability are a tie. At ~4,500 films/hour either model covers the full catalog in about 2.2 hours, inside one resumable session.
- The 120-token limit is safe: no answer came within 45 tokens of it.

**By eye** (reading all 100 films side by side)

- `llama3.1` gives more concrete, film-specific themes, such as "water scarcity", "food as love" and "hunting obsession". It sometimes joins two themes into one ("loyalty and betrayal"), which then matches fewer films.
- `qwen3` leans on generic themes: "moral ambiguity" appears in 24 of the 100 films and "betrayal" in 47 (llama: 25). Once it produced an alliterative list ("reconnecting, recklessness, retribution, revelation, …") instead of themes.
- Both spell the same theme two ways ("self discovery" and "self-discovery"), so the themes job now treats hyphens as spaces.
- Most common themes per model: llama: redemption, deception, revenge, betrayal, loyalty; qwen: betrayal, revenge, moral ambiguity, redemption, survival.

**Decision (2026-12-20):** `llama3.1:latest` runs the themes job: specific themes are the ones that tell films apart, though the measured gap is small. It is set as a new model key, `themes_model`, in `pipeline/config/models.yaml`, so `summary_model` (reception summaries, cluster names) stays open until those prompts are benchmarked. The `themes` prompt moved to that key as v2 (fingerprint `4c22dc7fa6f91fe6`); the prompt text is unchanged from the v1 benchmarked here.

**Not covered:** the `reason` prompt the spec names for the 500-item benchmark needs per-pair evidence that exists only from milestone 5; it is benchmarked then, along with the judge model.
