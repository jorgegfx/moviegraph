# Project journal

Where the project stands against the plan. Scope, thresholds and exit checks live in [spec.md](spec.md) ("Milestones and decisions"); this file only tracks progress. Newest log entry first.

## Status

**Current:** Step 0 (setup), in progress.
**Next:** check the GPU stack, download MovieLens, write the 50-title spot-check list.

| Step | Covers (spec milestone) | Status | Notes |
| --- | --- | --- | --- |
| 0. Setup | Before milestone 1 | In progress | Spec decisions done; GPU, MovieLens and spot-check list open |
| 1. Data and baseline | 1 | Not started | Includes the eval harness (co-rating, genre coherence, coverage) and a local run registry |
| 2. Feature engineering | 2 | Not started | Connects the LLM queue to Ollama and runs the 500-item benchmark; measures writer-style coverage |
| 3. LLM embeddings | 3 | Not started | Variants A, B and C scored |
| 4. Groups | 4 | Not started | |
| 5. Reasons and eval gate | 5 | Not started | 200 human labels needed; build the labeling tool early |
| 6. Search, graph, publish (Python) | 6, back half of 7 | Not started | Offline search eval; first gated run in Neon and R2 |
| 7. Web, write-up | 7 | Not started | Includes the Python vs transformers.js embedding parity test |

### Step 0 checklist

- [x] Resolve spec inconsistencies (see 2026-12-19 log entry)
- [ ] Confirm Ollama runs on the RTX 5060 Ti (CUDA 12.8+) and pull two candidate 7–9B instruct models
- [ ] Download MovieLens into `data/` and pin the version
- [ ] Write the fixed 50-title spot-check list

## Log

### 2026-12-19

- Repo scaffolded; `CLAUDE.md` added.
- Plan agreed: pipeline first, web last. Pieces moved earlier than the spec's milestones: the eval harness to step 1, the LLM queue and benchmark to step 2.
- Spec decisions recorded in spec.md: catalog ~10k films; 7–9B model for every LLM job; no popularity re-rank in v1; manual refresh for now; cluster representatives stored as text QIDs; no "rerank beats retrieval-only" search check in v1; writer-style coverage measured in step 2.
- Config updated to match: `models.yaml` (7–9B placeholders), `weights.yaml` (`similars.rerank.enabled: false`).
