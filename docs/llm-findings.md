# LLM findings

Research notes on the local LLMs used in the MovieGraph pipeline. The notes cover what was observed, how it was measured and how sure we are of it. A finding is added the day it is made, and later runs update its status rather than overwrite it.

The three documents divide the work:
- [benchmarks.md](benchmarks.md) is the record of each benchmark run: setup, command and raw results.
- This file draws conclusions across those runs and states what they rest on.
- [journal.md](journal.md) records when each step happened.

**Status of a finding:**
- **Established:** measured, and the effect is large compared with the known noise.
- **Provisional:** measured once, or the measure has not been checked against human judgment.
- **Observed:** seen while reading outputs, but not counted.
- **Open:** a question we have not measured yet.

## Setup common to all runs

| | |
| --- | --- |
| Hardware | NVIDIA RTX 5060 Ti, 16 GB; each model runs fully on the GPU (about 7–7.5 GB) |
| Server | Ollama 0.40.25 (0.40.24 for the 2026-12-19 speed checks), `OLLAMA_NUM_PARALLEL=4`, `num_ctx` 4096, 4 requests in flight |
| `llama3.1:latest` | Llama 3.1 8B Instruct, GGUF Q4_K_M, digest `46e0c10c039e019119339687c3c1757cc81b9da49709a3b3924863ba87ca666e` |
| `qwen3:8b` | Qwen3 8.2B, GGUF Q4_K_M, digest `500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41`, sent with `think: false` |
| Data | The 10,000-film catalog from Wikidata and English Wikipedia (ingest v4, 2026-12-20). Plot sections are cut to 900 words in the themes job; Reception sections were cut to 600 words at ingest |
| Sampling | `moviegraph benchmark` draws 100 items with `random.Random(0)` from the job's item list. Both models see the same 100 films for a given prompt |
| Decoding | Temperature from the prompt header (themes 0.1, reception summaries 0.2). No Ollama `seed` is set, so reruns are not bit-identical (see threat T2) |
| Mode | No queue and no retries: every answer is scored as the model gave it. Stored outputs have already been through the job's postprocess *as it stood at run time* |

Model digests were read from Ollama's `/api/tags` on 2026-12-20; both models were pulled on 2026-12-19 and not updated since. Runs from 2026-12-20 15:26 onward (F9 runs 2–4, qwen v5) also record the Ollama version, model digest, quantization, prompt fingerprint, decoding settings and seed in the first line of each benchmark file.

**Reproduce.** Commands from `pipeline/`:

```bash
uv run moviegraph benchmark --prompt <prompt id> --n 100 --model <ollama tag>   # one run -> data/llm/benchmarks/
uv run moviegraph bench-report                                                    # recompute every measure below
```

`bench-report` recomputes all automatic measures in this file and in benchmarks.md from the saved run files. Its definitions live in `pipeline/evals/metrics/llm_outputs.py`. The run files themselves stay out of git (spec, Data licensing), so the evidence index at the end names each one.

## Measures

The measures are automatic proxies, chosen because they are cheap and can be repeated. None has been checked against human labels yet; an LLM judge and 200 human-labelled items come in milestone 5. Read the proxies as ways to compare models and prompt versions on the same sample, not as absolute quality scores.

| Measure | Definition | Known blind spots |
| --- | --- | --- |
| Items/hour | Items ÷ wall time with 4 requests in flight | Includes model warm-up; one run per setting |
| Valid share | Share of answers that pass the prompt's validation (JSON schema for themes, non-empty text for summaries) | Says nothing about content |
| Source words | Share of a summary's content words (letters only, more than 3 letters, minus a stop list) that appear as substrings of the Reception text, averaged over summaries | Rewards copying and quoting, and penalizes fair paraphrase ("melancholy" for "sad"). Substring matching gives credit for words inside longer words |
| Unsupported pacing | Summaries that mention pace, pacing or paced when the Reception text contains none of: pace, pacing, paced, slow, fast, brisk, drag, plodding, languid, tempo, rhythm | The word list misses many pacing words ("logy", "overlong", "hyperactive", "uneven"), so it **overcounts** (see F7) |
| Generic filler | Summaries matching "themes were/are appreciated/explored/noted", "overall", "cohesive" or "engaging" | Hand-picked from qwen's outputs, so biased against qwen's style; "engaging" can be a critic's real word |
| Quotes | Double-quoted spans per summary, and summaries with at least one | Counts quotes, not whether they are accurate |
| "Not mentioned" sentences | Summaries with a sentence saying a topic was not mentioned or discussed | Regex only |
| Preamble, names source, digits, % or $ | Raw output starts with "Here…" or "Summary"; output names a publication or critic from a fixed list; output has a digit; output has % or $ | The publication list is short; digits also catch decades ("1970s") |
| Themes per film, distinct themes | Mean themes per answer; distinct themes across the 100 answers | — |
| Shared theme uses | Share of theme uses whose theme appears in ≥ 2 of the 100 films; the themes block keeps only themes shared by ≥ 2 films | On 100 films this is a lower bound for the 10k catalog |

## Findings

### F1. Qwen3 spends the token budget on hidden reasoning unless thinking is turned off

- **Status:** established (2026-12-19).
- **Observation:** with default settings, `qwen3:8b` first generates hidden reasoning tokens, which count toward `num_predict`. With the limits these prompts use (120–160 tokens), the budget runs out before the answer.
- **Action:** `config/models.yaml` sends `think: false` for `qwen3:8b` (`llm.tag_options`). The queue fingerprint includes the Ollama tag, so switching models re-queues the items.
- **Implication:** comparing a reasoning-capable model with a plain instruct model needs per-model request options; the same prompt alone is not a fair comparison.

### F2. Throughput is not a deciding factor between the two 8B models

- **Status:** established (2026-12-19 and 2026-12-20).
- **Single-request speed (warm, 200-token generation):** llama3.1 81 tokens/s, qwen3 74 tokens/s.
- **With 4 requests in flight:**

  | Prompt | llama3.1 | qwen3 |
  | --- | --- | --- |
  | themes v1 | 4,509 films/h | 4,470 films/h |
  | reception_summary v2 | 5,519 films/h | 5,127 films/h |

- **Run to run:** llama on reception_summary v2–v5 ranged from 5,186 to 5,832 films/hour (SD 270 over 4 identical runs, F9), so differences under ~10% are noise. qwen on v5: 4,907 films/hour.
- **Production is faster than the benchmark:** the full themes run (10,000 films, one session) ran at 6,694 films/hour, 48% above the benchmark's 4,509. The benchmark includes model loading, and its last items run with fewer than 4 requests in flight. Treat benchmark throughput as a lower bound.
- **Implication:** themes took 1 h 30 min for the full catalog; summaries should take about 1.5 hours or less, each inside one resumable session. Model choice can rest on output quality alone.

### F3. Themes: both models give valid JSON; llama's themes are more specific, qwen's more generic

- **Status:** provisional (one run per model, by-eye judgment).
- **Evidence (themes v1, 100 films):**

  | Model | Valid | Themes/film | Distinct themes | Shared theme uses | Most common (films of 100) |
  | --- | --- | --- | --- | --- | --- |
  | llama3.1 | 100% | 10.7 | 526 | 63.1% | redemption 33, deception 32, revenge 25, betrayal 25, loyalty 23 |
  | qwen3 | 100% | 9.7 | 485 | 61.7% | betrayal 47, revenge 36, moral ambiguity 24, redemption 22, survival 21 |

- **By eye:** llama gives concrete themes ("water scarcity", "food as love", "hunting obsession") but sometimes joins two into one ("loyalty and betrayal"). qwen leans on a few generic themes, and once returned an alliterative list instead of themes ("reconnecting, recklessness, retribution, revelation, …").
- **Interpretation:** the automatic measures are nearly tied. The decision for llama (`themes_model`) rests on the by-eye reading that specific themes separate films better, and no similarity metric has tested that yet (F5).

### F4. LLM theme vocabularies are large, long-tailed and split by synonyms

- **Status:** established for the counts (full run, 2026-12-20); the effect on similarity is open.
- **Full run, `llama3.1`, themes v2, all 10,000 films:**
  - 6–12 themes per film, mean 10.7.
  - 12,531 distinct themes, of which 4,904 appear on ≥ 2 films and can enter the themes block.
  - Most common: redemption (3,415 films), then self discovery, deception, betrayal, revenge.
- **Spelling variants:** in the benchmark, both models wrote the same theme two ways ("self discovery" and "self-discovery"). The themes job now treats hyphens as spaces, a change made before the full run.
- **Synonyms are not merged:** "revenge" is on 1,802 films and "vengeance" on 1,341. The TF-IDF block treats them as unrelated, which lowers the overlap between films that share the idea.
- **Compression:** SVD to 128 dimensions keeps 34% of the variance of the themes TF-IDF matrix.
- **Implication:** a synonym-merge list, or embedding themes rather than counting them, may strengthen the block. This is untested.

### F5. The themes block's own contribution to similarity is unmeasured

- **Status:** open.
- **What we know:** variant A (seven blocks, themes at weight 0.15) raised co-rating agreement from 2.58× to 3.70× random over the plot-only baseline.
- **What we don't know:** themes changed together with five other blocks, so this does not show what the LLM themes add.
- **Planned:** score variant A with the themes weight set to 0 and redistributed (a leave-one-out ablation).

### F6. Reception summaries: llama stays much closer to the source; qwen fills the requested topics with unsupported claims

- **Status:** established for the size of the gap, which holds on both prompt versions and is far outside llama's run-to-run range (F9); provisional for absolute faithfulness (proxies only).
- **Evidence:** same 100 films. llama v5 is the mean of 4 runs, with the range in brackets; the other rows are single runs.

  | Model, prompt | Valid | Words | Source words | Unsupported pacing | Generic filler | Summaries with quotes |
  | --- | --- | --- | --- | --- | --- | --- |
  | llama3.1, v2 | 100% | 70.3 | 69.5% | 34 | 9 | 76 |
  | qwen3, v2 | 100% | 71.7 | 43.6% | 65 | 44 | 0 |
  | llama3.1, v5 | 100% | 75.7 | 73.5% [73.0–74.6] | 25.8 [19–30] | 5.8 [5–7] | 57 [53–63] |
  | qwen3, v5 | 100% | 78.2 | 47.4% | 58 | 22 | 1 |

- **v5 helps qwen too:** it halved qwen's generic filler (44 → 22) and slightly lowered its unsupported pacing claims (65 → 58). qwen still makes more than twice as many unsupported pacing claims as llama, and its source-word share is 26 points lower.

- **No defects either way:** neither model wrote a preamble, named a critic or publication, or quoted a box-office figure or percentage.
- **qwen paraphrases** into the four topics the prompt names (tone, pacing, themes, style), even when critics never discussed one. Examples: "The pacing is deliberate" for *The Return* (2024); "Themes revolve around identity and storytelling".
- **llama quotes critics' own words** ("handsome, sombre and meditative", "thoughtfully acted but solemn slog").
- **Caveats:**
  - The source-word measure favours quoting by design, so part of llama's lead is a matter of style.
  - The unsupported-pacing gap (34 vs 65) does not depend on quoting.
  - The prompt was tuned on llama only (F7). Running qwen on the final v5 prompt (above) shows the gap is not an artefact of that tuning.
- **Decision:** `summary_model = llama3.1:latest` (user, 2026-12-20).

### F7. Prompt wording: telling the model to skip missing topics backfires; reframing mainly reduces quoting

- **Status:** provisional. v2–v4 were run once each and v5 four times, all on llama. The first version of this finding overstated the v5 gain; see the correction below.
- **Evidence:** `llama3.1`, the same 100 films, prompt versions v2 to v5 (texts in the appendix). For v5 the first run is shown, with the mean and range of 4 runs in brackets.

  | Version | Change from previous version | Unsupported pacing | "Not mentioned" sentences | Source words | Summaries with quotes |
  | --- | --- | --- | --- | --- | --- |
  | v2 | "Summarize … what critics said about the film's tone, pacing, themes and style" | 34 | 0 | 69.5% | 76 |
  | v3 | + "leave out any of these the text does not mention" | 32 | 2 | 71.6% | 72 |
  | v4 | v3's line replaced by "If it says nothing about one of these, skip it without remarking on it" | 37 | 6 | 71.5% | 78 |
  | v5 | Reframed: "describe the film as critics saw it: its tone, pacing, themes and style, as far as the text discusses them"; v4's line removed | 19 [mean 25.8; 19–30] | 2 [2–3] | 73.1% [73.0–74.6%] | 53 [53–63] |

- **v3 and v4:** telling the model to leave missing topics out did not reduce unsupported claims. Instead it produced sentences about the omission itself ("The pacing was not mentioned."), and the more explicit wording in v4 produced more of them (6 against 2).
- **v5:** describing the target instead of a checklist made the model quote less. 53–63 summaries had quotes across 4 runs, against 72–78 for v2–v4; that gap is larger than the run-to-run range.
- **Correction (same day):** the first v5 run (19 unsupported pacing claims) was reported as a ~45% cut from v2's 34. Three repeat runs gave 30, 29 and 25, so 19 was the low end of the noise. v5 averages 25.8 against a single v2 run of 34. That is a plausible improvement of about a quarter, but not established without repeat runs of v2.
- **Hand check:** I read 10 of the summaries the v3 run flagged for unsupported pacing.
  - **2 were omission sentences.**
  - **7 put the "pacing" label on words critics did use** ("hyperactive", "logy", "lagging in the latter half", "uneven", "too busy", "wearisome", "ratcheting up tension"). These are fair readings that the pacing word list misses.
  - **1 used "pacing" for a quality that is not about pacing:** "improbable and elaborate", for *Merry Christmas, Mr. Lawrence*.
  - The source texts were checked only for the quoted words, not read in full.
- **Takeaway:** the proxy overcounts real fabrication.
- **What holds up against the noise (F9):**
  - v5 quotes less than v2–v4.
  - v4 wrote more "not mentioned" sentences: 6, against 2–3 in every v5 run and 0–2 for v2–v3.
  - The pacing-claim differences between v2, v3 and v4 (34, 32, 37) are all within one run's noise.

### F8. Defensive postprocessing is cheap and catches the residue

- **Status:** established.
- **Steps:** the `reception_summary` job's postprocess does three things.
  - **Drops preambles** ("Here is a summary…:"). None appeared in 900 summaries, but such preambles are common with other models.
  - **Drops sentences that only say a topic was not mentioned.** Sentences that go on with "but", "while" or "though" are kept, since they carry content.
  - **Trims a last sentence cut off by `max_tokens`.** In the four v5 runs, 3 of 400 answers reached 160 tokens; the first was the *Crimson Peak* summary, cut mid-quote.
- **Where it helps:** v5's remaining "not mentioned" sentences (2–3 per run) are the ones that go on with "but …", so they are kept by design.
- **Implication:** with under 1% of answers hitting the limit, raising `max_tokens` is not worth a prompt version bump. Trimming loses at most one sentence.

### F9. Rerunning the same setting moves the counts by up to about 11 in 100

- **Status:** provisional. One setting was repeated (llama3.1, reception_summary v5), 4 runs in all.
- **Setup:** the same 100 films, the same prompt, temperature 0.2, no fixed seed. The spread is decoding noise only; a new sample of films would add sampling noise on top (T1).

  | Measure | Run 1 | Run 2 | Run 3 | Run 4 | Mean | SD |
  | --- | --- | --- | --- | --- | --- | --- |
  | Unsupported pacing | 19 | 30 | 29 | 25 | 25.8 | 5.0 |
  | Summaries with quotes | 53 | 58 | 63 | 54 | 57.0 | 4.5 |
  | Source words | 73.1% | 74.6% | 73.0% | 73.3% | 73.5% | 0.7 pt |
  | Generic filler | 5 | 5 | 7 | 6 | 5.8 | 1.0 |
  | "Not mentioned" sentences | 2 | 3 | 3 | 2 | 2.5 | 0.6 |
  | Hit token limit | 1 | 1 | 0 | 1 | 0.75 | 0.5 |
  | Films/hour | 5,767 | 5,186 | 5,716 | 5,653 | 5,581 | 270 |

- **Rule of thumb:** for the count measures, treat single-run differences under about 10 in 100 as noise. Source-word share is stable to about 1 point.
- **Consequence:** the v5 improvement over v2 was revised (F7). The llama-vs-qwen gaps (F6) are many times this noise.

### F10. The full reception_summary run reproduces the sample measures, except generic filler

- **Status:** provisional. One full run, 8,545 summaries (benchmarks.md, "reception_summary full run").
- **Evidence:** against the four v5 samples (F9), the full run gives source words 71.0% (samples 73.5% ± 0.7 pt), unsupported pacing 28.4% (25.8 ± 5.0 in 100), quotes 55.2% (57.0 ± 4.5), "not mentioned" 2.9% (2.5 ± 0.6). Generic filler is 9.9% against 5.8 ± 1.0.
- **Reading:** the samples were 100 random films, so a gap this size in one measure can be sampling noise (T1) as much as a real difference; the other measures say the 100-film sample was representative. Filler is a phrase list, not a judgment of quality.
- **Rare failures at scale:** 1 empty answer after postprocessing (Q929998), 6 summaries naming a source (0.1%), 5 with money or percent figures. None appeared in 400 sample answers, which is consistent with rates near 0.1%.
- **Implication:** v5 is fit for the movie documents. Dropping source names in postprocessing is a possible cheap fix, but at 6 of 8,545 it is not worth a re-run now.

### F11. Movie documents with LLM themes and summaries work as similarity input, but the LLM parts' share of the gain is unmeasured

- **Status:** provisional. One run per variant on 2026-12-21 (eval-runs.md E5).
- **Evidence:** one bge-small embedding of the movie document (title, genres, people, LLM themes, reception summary, plot) gives co-rating 3.42× random against the plot embedding's 2.58×; bge-base gives 3.69×. Variant C (the movie document plus four hand-built blocks) gives 3.87×, the best so far.
- **What it does not show:** whether the LLM text helps. The document also adds title, genres and people, which the plot-only baseline lacks. Q5 (B without the "Critics:" line) and the same with no themes line would separate them.
- **Truncation:** documents average 967 tokens and 97% are cut at 512. The plot goes last, so the themes and the summary are always inside the window; what is lost is the end of the plot.
- **Side effect:** the title sits at the start of the document, and B matches on title words (Mad Max: Fury Road → *Fury*, *Max*, *Max Payne*). This comes from the document layout, not from the LLM outputs.
- **Update 2026-12-21 (eval-runs E8):** with the title line removed, the same document scores 4.26× (paired 95% interval against C: +0.29 to +0.51), the best so far, and by eye its lists follow theme and subject (Schindler's List → Son of Saul, Downfall, The Pianist). Whether the LLM themes and summary drive that is still untested (Q5); the title was masking what the rest of the document carries.

### F12. Premise v1: the kind field is specific, the structure field is noise, and the examples leak into answers

- **Status:** provisional. One run each on the 50 spot-check films and 100 random films (benchmarks.md, "premise v1").
- **Evidence:** 150 of 150 valid JSON answers, none at the token limit, about 5,100 films/hour.
  - `kind` is specific: 98% distinct on the spot-check, 87% on the random sample. It names exactly what the spot-check found missing: time loop, multiverse, memory erasure, first contact.
  - `structure` says "nonlinear" for 74% of spot-check films and 42% of random ones, most of them told in order.
  - 5 of 50 spot-check answers echo the prompt's examples (3 of 100 random), including Groundhog Day word for word (T9).
  - 6 of 50 use a forbidden nationality, war or year word (4 of 100).
- **Reading:** the model fills each field it is asked for, whether the text supports it or not (as with pacing in F6 and F7). A field with no default ("structure") draws the most marked answer.
- **Implication:** v2 sets "linear" as the default, swaps the examples for ones that describe no spot-check film, and shows how to drop a nationality. Whether v2 fixes these needs its own run.
- **Update 2026-12-21:** v2 was run; see F13.

### F13. Premise v2: example copying ends, structure is still mostly wrong, and the nationality rule is ignored

- **Status:** provisional. One run each on the 50 spot-check films and 100 random films (benchmarks.md, "premise v2").
- **Evidence:** 150 of 150 answers are valid, none hit the token limit, and the rate is about 5,500 films/hour.
  - No premise copies its example; Groundhog Day's is now its own sentence. The 11 echoes the measure counts are all tone pairs from "tense, wry, bleak", common words for dark thrillers. The measure can't tell copying from a fair choice here, so the count is no evidence either way.
  - "Nonlinear" falls from 74% to 38% of spot-check films, and from 42% to 22% of random ones. About 8 of the 20 spot-check answers other than "linear" are right.
  - Forbidden words: 7 of 50 and 6 of 100, about the same as v1. Some are the premise itself ("Nazi" in Schindler's List, "Black" in Get Out); most are leaks ("Brazilian slum", "Scottish clan leader", "Russian coup").
  - `kind` stays specific (96% and 83% distinct).
- **Reading:**
  - A default ("linear") halves the marked answers, but an 8B model can't judge narrative structure from a plot summary.
  - A negative rule with an example ("a soldier", not "a German soldier") does not stop nationality words, as in F7, where rules about what to leave out also failed.
  - The defects left are in fields or words that code can drop. Fixing them in the prompt would take more versions.
- **Implication (decided by the user, 2026-12-21):**
  - `structure` is left out of the joined line (`jobs/premise.py` `postprocess`). The prompt stays at v2, and the field is still asked for, but its answers aren't stored.
  - The nationality words are accepted as a known limitation (T11), to be checked in B5 and B6 through `same_country_share`.
  - Shared tone words ("tense, bleak") may pull dark thrillers together. Watch for that in the spot-check.
- **Update 2026-12-21:** the full run finished: 10,000 of 10,000 films, 0 failed, 5,563 films/hour (benchmarks.md, "premise full run"). Scored in B5 and B6 (eval-runs E10): same-country share fell slightly (87.6% → 85.1–85.2%), so T11's nationality words show no measurable pull.

### F14. Premise v3: style names the right movement for the films that lost it, but nearly every film gets a style, most of them a nationality

- **Status:** provisional. One run each on the 50 spot-check films and 100 random films (benchmarks.md, "premise v3").
- **Evidence:** 150 of 150 answers are valid, none hit the token limit, at 4,146 and 5,159 films/hour.
  - **Right for the target films:**
    - Breathless: "French New Wave".
    - Bicycle Thieves: "Italian Neorealism".
    - Metropolis: "German Expressionist".
    - A Separation: "Iranian New Wave".
    - City of God: "Brazilian neorealism".
    - Also The Good, the Bad and the Ugly ("Italian Neo-Western"), Double Indemnity ("American film noir"), Spirited Away and Akira (anime), Parasite ("Korean New Wave").
  - **"none" is ignored:**
    - The style is named for 50 of 50 spot-check films and 98 of 100 random ones.
    - 48 of 50 and 95 of 100 styles name a country or region. 27 and 50 say "American" or "Hollywood": "American neo-noir", "American independent cinema", "Hollywood Blockbuster".
  - **Movement names applied by country alone:**
    - "French New Wave" for Amélie, District 13, The Voyeurs and The Three Musketeers: D'Artagnan.
    - "Italian Neo-Realism" for Another Simple Favor and Solo Mio.
    - "Hong Kong action cinema" for The Matrix and Charlie's Angels.
    - "American New Wave" for Baby Driver and Trumbo.
    - City Lights gets "French silent cinema".
  - **Measures unchanged from v2:** forbidden words outside style 6 of 50 and 5 of 100; `kind` 96% and 83% distinct.
  - **The title rule:** `title_in_answer` flags 5 and 8 answers, but they are words that describe the premise, not leaks ("a taxi driver", "a deadly alien", "samurai", "a bicycle is stolen", "a money train").
  - **Example echo:** style copies its example once ("British kitchen-sink realism" for Queen and Country, plausibly right). The 15 echoes on the spot-check are the v2 tone pairs again ("tense … bleak").
- **Reading:**
  - As with "linear" in v2 (F13) and the skip rule in F7, this 8B model fills every field. The instruction to say "none" for most films has no effect.
  - The style field works where a movement exists, and otherwise turns into a country label with a film-history name.
  - Embedded in the premise line for every film, it would put back the country identity the user asked to remove (E9). Same-country share is already 85% in B6, against 54% for random pairs.
- **Implication (proposed, the user decides):**
  - Keep v3, but give style its own small block instead of putting it in the premise line, so its weight caps its pull. Then measure the same-country share and check the target films in the spot-check.
  - A prompt-only fix (v4 pushing "none" harder) is unlikely to work, given F7, F13 and this run.
- **Update 2026-12-21, full run** (benchmarks.md, "premise v3 full run"; eval-runs E12):
  - 10,000 of 10,000 films, 0 failed. Style is named for 99.4%; 91% name a country or region, 54% American or Hollywood. "French New Wave" goes to 152 films, "American New Wave" to 242.
  - As its own block at weight 0.10 (B7), style raises co-rating +0.208 over B3 and +0.227 over the same premise without style (B7a), year-matched +0.065 and +0.098, all outside noise. Same-country share rises from 85.3% to 88.9%.
  - The target films get movement neighbours back (Breathless: Le Samouraï, The 400 Blows; A Separation: Iranian films; Bicycle Thieves: Italian films).
  - Status stays provisional: one run, and the gain may partly be a country shortcut (T12).

### F15. Premise v4: comedies get a kind of comedy twice as often, but the kind loses its subject and copies the body-swap example

- **Status:** provisional. One run each on the 50 spot-check films and 100 random films (benchmarks.md, "premise v4").
- **Question:** the user's B7 review (eval-runs E13) found comedy lists losing their kind of humour. v4 asks `kind` to name the kind of comedy for comedies, so it sits in the premise block, not the style block.
- **Evidence** (`premise_measures` with the catalog's comedies, Wikidata top-level genre; 15 spot-check and 36 random comedies):
  - Comedies whose kind names a kind of comedy: spot-check 5 of 15 (v3) to 10 of 15 (v4); random 10 of 36 to 16 of 36. v1 and v2 had 7 of 15 and 10 of 36.
  - Non-comedies with a comedy kind: 0 of 35 on the spot-check; 2 to 7 of 64 random. Some are defensible (The Tin Drum "absurdist black comedy", The Voyeurs "black comedy thriller"), others are not (Chainsaw Man – The Movie: Reze Arc "romantic comedy").
  - Right by eye: Groundhog Day "absurdist comedy" (v3 "Comedy, Romantic Drama"), Parasite "social satire, dark comedy", Fargo "black comedy, crime thriller", Silent Movie "slapstick comedy", Pulp Fiction "crime anthology, black comedy". Dr. Strangelove is unchanged ("black comedy satire").
  - Wrong or doubtful: Amélie "deadpan romantic comedy", Singin' in the Rain "screwball comedy", Annie Hall "absurdist romantic comedy"; City Lights stays "silent romantic comedy", not slapstick.
  - **The kind loses its subject:** Everything Everywhere goes from "Multiverse sci-fi comedy" to "Absurdist body-swap comedy", Back to the Future from "Time-travel comedy" to "body-swap comedy". Both copy the prompt's own kind example; v3 had no body-swap answer on the spot-check. The premise sentence still carries the subject, but the kind no longer adds it.
  - Forbidden words: 6 to 8 (spot-check), 5 to 9 (random), against 4 to 7 in v1–v3. The measure first counted "Black comedy" as an ethnicity word; it no longer does (`FORBIDDEN`, recounted for every run; only v4 changed). The rest are the usual nationalities ("Soviet" for Spies Like Us, "Indian" for A Nice Indian Boy).
  - Distinct kinds 96% and 79% (v3: 96%, 83%). Valid 150 of 150, none at the token limit, 4,193 and 5,272 films/hour.
- **Reading:** the rule works on comedies, but naming a comedy kind crowds out the subject words, and putting the comedy list next to "body-swap comedy" makes that example the default subject. For the premise pairs (eval-runs E14: Everything Everywhere → Doctor Strange in the Multiverse of Madness is a dev pair) that is a step back.
- **Implication (proposed, the user decides):** a v5 that drops the "body-swap comedy" example and asks for both, the subject and the kind of comedy ("say what the film is about and what kind of comedy it is"), then benchmark again. Not worth a 1.8-hour full run in this form.

### F16. Premise v5: comedy kinds with the subject kept; more non-comedies called "black comedy"

- **Status:** provisional. One run each on the 50 spot-check films and 100 random films (benchmarks.md, "premise v5"), 2026-12-22.
- **Question:** does dropping the "body-swap comedy" example and asking for subject and comedy kind together fix v4's subject loss (F15)?
- **New measures** (`premise_measures`, recomputed for v3 and v4): `comedy_kind_bare`, comedies whose kind is comedy-kind words alone ("absurdist comedy"); `kind_example_echo`, kinds containing a prompt kind example.
- **Evidence** (v3 → v4 → v5; spot-check 15 comedies of 50, random 36 of 100):
  - Comedies with a comedy kind: spot-check 5 → 10 → 11 of 15; random 10 → 16 → 18 of 36.
  - Bare comedy kinds: spot-check 1 → 5 → 3; random 7 → 14 → 10.
  - Kind example echo: spot-check 1 → 3 → 1; random 3 → 2 → 1. The two v5 hits are fair (Heat "heist thriller", The Way Back "survival drama").
  - Non-comedies with a comedy kind: spot-check 0 → 0 → 0 of 35; random 2 → 7 → 11 of 64. Nine of the 11 are "black comedy" added to crime thrillers and dramas (Blood Simple and No Sudden Move defensible; Udta Punjab, Kennedy and Fast Charlie not).
  - Forbidden words: spot-check 6 → 8 → 6; random 5 → 9 → 9. Distinct kinds: spot-check 96% → 96% → 100%; random 83% → 79% → 88%. Valid 150 of 150, 4,109 and 5,226 films/hour.
  - **Subject back:** Everything Everywhere "Absurdist multiverse comedy" (v4 "Absurdist body-swap comedy"), Back to the Future "time travel comedy" (v4 "body-swap comedy"), Spies Like Us "absurdist spy comedy". Dr. Strangelove "Cold War black comedy satire" (a forbidden period word in kind).
  - **Still bare or doubtful:** Groundhog Day "absurdist comedy", Annie Hall "absurdist romantic comedy", Singin' in the Rain "screwball comedy satire", City Lights "poor man romantic comedy".
- **Reading:** v5 keeps v4's comedy gain and recovers most of the subject it lost; the cost is a "black comedy" tag on about one in six random non-comedies, mostly crime films. These measures are proxies: whether the comedy lists improve has to show in a B8 variant's dev pairs, co-rating and the user's spot-check.
- **Implication (proposed, the user decides):** v5 is good enough for a full run (about 1.8 h); score B8 (B7's weights on premise v5) against B7.
- **Full-run update (2026-12-22):** the user ran v5 over all 10,000 films (benchmarks.md, "premise v5 full run"). At full scale, comedies with a comedy kind go from 27% (v3) to 61% of 3,311, distinct kinds from 34% to 47%, and the kind example echo from 326 to 218. Non-comedies with a comedy kind go from 193 to 685 of 6,689 (10.2%; the sample's 11 of 64 was 17%), 298 of them "black comedy"; bare comedy kinds from 433 to 783. Measured with the new `premise_rows`, which splits the stored joined line back into fields.
- **Similarity result (eval-runs E15):** B8 (B7 on v5) equals B7 on plain co-rating (+0.009, 95% −0.087 to +0.108), gains a little year-matched (+0.052, 95% +0.018 to +0.091, one seed; seed means +0.021), and is within noise on the dev pairs (recall@20 0.643 against 0.714). The comedy lists change in both directions. Status stays provisional until the user's spot-check of B8.
- **Blend (eval-runs E16–E18):** the user's spot-check found B8 flat against B7 (37 against 36 of 47). Blending v3 and v5 at half weight each (B9) beats both on co-rating (+0.091 over B7) and leads on 110 dev pairs (recall@20 0.545). Comedy pairs stay at 0.41 for B7, B8 and B9, so v5's comedy kinds did not help comedy recall; the blend's gain is elsewhere (tone, premise).

### F17. Cluster names v1: about 16 of 20 fit by eye; errors are a wrong genre word ("anthology") and over-specific industry or topic

- **Status:** provisional. One run on 20 random clusters of B9 (benchmarks.md, "cluster_name v1"), 2026-12-23; judged by eye by Claude, no automatic measure yet.
- **Question:** is the scaffold prompt good enough to name all clusters?
- **Evidence:** 20 of 20 valid; about 16 fit their 10 titles well. "Anthology" is misused twice for non-anthology horror groups; one name claims Telugu cinema for a mixed Tamil, Telugu and Hindi group; two names are narrower than their titles (a "Holocaust" group with Doctor Zhivago, a "RomCom" group with All About Eve). An unsplit broad cluster and its identical sub-cluster got two different names (fixed in the job, not the prompt).
- **Reading:** the model names a group from its most popular titles well; its mistakes come from generalising from the first few titles. The TF-IDF themes are generic for large clusters (Appendix A note), so most of the signal is the titles.
- **Threats:** 20 items and one seed; by-eye judgement by the same assistant that built the inputs; siblings not compared; the name-fit judge (`judge_cluster_name`) has no `judge_model` yet.
- **Next:** full run (217 items), then the name-fit judge and the user's review.
- **Full-run update (2026-12-23, eval-runs E24):** all 217 items named; the judge (`qwen3:8b`) passes 194 (0.894, threshold 0.90). Failures confirm the sample's pattern at scale: 8 franchise or studio names the titles don't all share (MCU, DCEU, Studio Ghibli with Detective Pikachu), 2 more "anthology" misuses, 13 themes narrower than the titles. New: 15 names repeat across different clusters, mostly a sub-cluster named like its parent or its siblings, since the prompt never sees them.

### F18. Cluster names v2: sibling context ends repeats and "anthology", but pushes the model to invent distinguishing details; worse overall (0.788 against 0.894)

- **Status:** provisional. One run on 21 sub-clusters of 4 broad clusters (benchmarks.md, "cluster_name v2"), 2026-12-23; v1 names for the same clusters from the full run. By eye by Claude plus the new automatic measures (`cluster_name_measures`).
- **Question:** do the parent name and the siblings' titles let the model name sub-clusters apart?
- **Evidence:** names equal to the parent 2 → 0; clusters sharing a name with a sibling 7 → 2; distinct within parent 81% → 95%; "anthology" 4 → 0. By eye about 17 → 16 of 21 fit: new errors are made-up specifics ("Vietnam War Classics" for Black Hawk Down and Fury; "Child Soldier Dramas" for The Act of Killing).
- **Reading:** asking what sets a group apart gives the model a reason to pick a detail from one or two titles, the same over-generalisation that produced v1's franchise names. The judge sees only one name and its titles, so it should catch these.
- **Threats:** 21 items, one sampling; the parents' names are v1's (in a full v2 run they come from v2); clusters picked because v1 failed on them, so the gain on repeats is largest here by construction; Claude built and judged both.
- **Next:** full run and judge (E24 baseline 0.894).
- **Full-run update (2026-12-23, eval-runs E25):** v2 in full scores 0.788 on the judge against v1's 0.894. The repeats are gone (sibling repeats 8 of 151, same as parent 0), but era words in names nearly triple (14 → 40) and only half of those fit; franchise and industry names rise (45 → 54) despite the new rule. **The made-up-details pattern seen in the sample is the dominant effect at scale.** The broad level, which gets the rule lines but no sibling context, barely moves (60 → 58 of 66), so the rule lines alone neither help nor hurt much.

### F19. Cluster names v3: a rule that lists decades and countries makes the model use more of them

- **Status:** provisional. One run on 41 clusters (benchmarks.md, "cluster_name v3"), 2026-12-23; v1 and v2 names on the same items from the queue.
- **Question:** does one rule ("name a decade, franchise, studio, country or film industry only if most of the titles share it") without v2's sibling push stop the made-up eras and franchises?
- **Evidence:** era words 9 (v1) → 14 (v2) → 17 (v3); "American" in 7 v3 names, 0 before; wrong decades by the years shown ("90s Romantic Comedies" for 2024–2026 films). The fixes kept: same-as-parent 0, "anthology" 0.
- **Reading:** naming the kinds of word to avoid seems to prime them, as v2's franchise rule did (brand words rose 45 → 54 in E25). With this 8B model, a constraint phrased as a list of categories works against itself; v1's plain text had the fewest such words.
- **Threats:** 41 items, one sampling each; by-eye and regex measures only (no judge on the sample); v3's parent names came from v2; the prompt example "90s neo-noir crime" has a decade in every version, a constant possible prime.
- **Next (proposed):** v1's text with only the parent name and "do not repeat it", to isolate the one change that helped (same-as-parent 4 → 0).

### F20. Cluster names v4: the parent name alone ends parent repeats without raising era or brand words

- **Status:** provisional. One run on the same 41 clusters as v3 (benchmarks.md, "cluster_name v4"), 2026-12-24.
- **Question:** is "the parent name plus do not repeat it", with no rule lines, the useful part of v2 and v3?
- **Evidence:** same as parent 4 (v1) → 0; sibling repeats 7 → 2; era words 9 → 8 (v2 14, v3 17); brand words 2 → 0; "American" 0 (v3 9). "Anthology" 5 → 3: v1's habit, untouched because v4 has no rule against it.
- **Reading:** supports F19: the extra rules, not the parent context, caused v2's and v3's made-up details. The parent name is enough to stop repeats.
- **Threats:** 41 items, one sampling; parent names from v2; regex and by-eye measures only, no judge yet.
- **Next:** full run and judge (v1 0.894).
- **Full-run update (2026-12-24, eval-runs E26):** v4 in full: name fit 0.871 (v1 0.894), equal within the sampling noise measured on the identical broad-cluster prompts (6 of 66 verdicts flip between v1's and v4's samplings). Names on 2+ different clusters 15 → 5. The judge is the limiting measure now: it reacts to descriptions and makes some visible errors, and is uncalibrated.

- **Calibration update (2026-12-24, eval-runs E27):** the user accepted all 60 sampled v4 names, including all 28 the judge rejected: judge precision 1.0, agreement 0.53, calibrated fit 1.0 (95% low 0.907). By the user's standard the judge, not the namer, is what falls short; the labels are one blanket verdict, not per-row judgements.

### F21. Reason v2: grounded and fast, but 86 of 100 sentences restate the evidence's signal labels

- **Status:** provisional. One run, 100 random pairs, llama3.1 (benchmarks.md, "reason v2"), 2026-12-24.
- **Question:** given rendered evidence (titles, the two strongest block kinds as labels, their premise or style lines, shared genres, themes and people), does the model write a short sentence that cites only the evidence?
- **Evidence:** 100 valid; 13,334 per hour; mean 20 words, 2 over 25; 0 sentences with a capitalised name absent from the evidence; 86 restate a signal label ("share similar style and premise").
- **Reading:** a label line in the input is copied into the output, as in cluster_name v2–v3 (F18, F19), where listed categories were echoed. The content beyond the labels is mostly concrete and from the evidence; wrong evidence (premise v3 calling Tamil and Hindi action films "Hollywood-style") is reproduced faithfully.
- **Threats:** one sampling; the name check is a proxy, no faithfulness judge yet; the prompt's example describes Heat, a spot-check title (T9); llama3.1 only.
- **Next:** reason v3 without the label line.

### F22. Reason v3: without the label line, restating drops from 86 to 4; one invented fact, and lists of shared genres and themes

- **Status:** provisional. One run, the same 100 pairs as F21 (benchmarks.md, "reason v3"), 2026-12-24.
- **Question:** is the "Strongest signals" line in the evidence the cause of F21's label restating?
- **Evidence:** `signal_parrot` 86 → 4; over 25 words 2 → 7; `unlisted_names` 0 → 1, a real invention ("during the American Civil War era" for The Klansman, set in the 1970s), on a pair whose only evidence is two premises; 28 sentences list the shared genres and themes.
- **Reading:** supports F21: the label line was copied. With it gone, the model fills the sentence from the shared-field lists instead, and with thin evidence it can blend the two premises into one claim. Thin-evidence pairs (no shared genre, theme or person: 4.6% of the top-5 pairs) are the place to look for unsupported claims.
- **Threats:** as F21; the list count is a script, not repo code; no judge yet.
- **Next:** the faithfulness judge on these 100 sentences.

### F23. Reason faithfulness, first judge reading: 91 of 100 v3 sentences supported; the main failure gives one film's kind to both

- **Status:** provisional. One judge run on one reason run (benchmarks.md, "judge_reason v1"), 2026-12-24; judge not yet calibrated.
- **Question:** how far is reason v3 from the spec's 95% fully supported, and what fails?
- **Evidence:** 91 supported. Of the 9 rejections, 5 read as right to Claude, all "Both are <kind>" where only one premise has that kind (plus The Klansman, F22); 4 are borderline. The judge usually names the whole sentence as the claim, and once listed two supported claims.
- **Reading:** the writer merges the two premises' kinds into a shared one. That is the failure to target, not invented people or places (`unlisted_names` found one in 100). Whether 91% is the true rate depends on the judge's false accepts and false rejects, which only human labels can show.
- **Threats:** one sampling of writer and judge; Claude's reading of the rejections is not a calibration; 100 items (a 95% interval for 91/100 is about 84–95%).
- **Next:** the 200 human labels; reason v4 against the "Both are <kind>" pattern.

### F24. Reason v4: shorter and none over 25 words; the judged gain (91 → 93) is smaller than the judge's own errors

- **Status:** provisional. One run of writer and judge on the same 100 pairs (benchmarks.md, "reason v4"), 2026-12-24.
- **Question:** does a "both only for what both lines state" rule reduce the one-film-kind-given-to-both failure (F23)?
- **Evidence:** judged supported 91 → 93; pair by pair, 6 fixed, 4 newly rejected, 3 rejected in both. Mean words 19.9 → 17.3, over 25 words 7 → 0. Three clear judge errors in the one run: two fully supported sentences rejected (The Fog / The Ward, Daddy Day Care / Are We Done Yet?) and one with the F23 failure accepted (Humint, rejected in the v3 run for the same claim).
- **Reading:** as with cluster names (E26), the judge is now the limiting measure. A writer change of a few points cannot be told apart from judge noise on 100 items. The rule did not over-prime (unlike cluster_name v3, F19): no rise in kinds or tones claimed for both.
- **Threats:** one sampling each; Claude's reading of judge errors is not a calibration.
- **Next:** human labels, which also allow a better judge prompt to be tested against them.
- **Update (2026-12-24, second sample):** 100 new pairs (seed 1): 92 supported, so 185 of 200 v4 sentences (0.925). The 200 are the human-label file `pipeline/evals/datasets/reason_labels.csv`.

### F25. Reason labels (AI-assisted, unreviewed): 69% of v4 sentences fully supported; the judge agrees on 73% and catches 12 of 63 failures

- **Status:** provisional. Labels on the 200 v4 sentences of `reason_labels.csv`, made by an AI assistant at the user's request and not yet reviewed by the user (`pipeline/evals/datasets/movie_similarity_validated.csv`, 2026-12-24). Scored with `uv run moviegraph reason-labels --labels evals/datasets/movie_similarity_validated.csv` (`evals/metrics/reason_labels.py`).
- **Question:** how faithful are reason v4's sentences under a strict reading of "may cite only that evidence", and how well does `judge_reason` v1 agree?
- **Evidence:**

    | Measure | Value |
    | --- | --- |
    | Labelled supported | **137 / 200 (0.685)**, 95% interval 0.618–0.745 |
    | Judge supported | 185 / 200 (0.925) |
    | Agreement | **0.73** (spec: judge agrees with human labels >= 90%) |
    | False accepts (judge yes, label no) | 51 |
    | False rejects (judge no, label yes) | 3 (The Fog / The Ward, Daddy Day Care / Are We Done Yet?, Humint / Project Y; the first two Claude also read as judge errors, F24) |
    | Judge recall for "unsupported" | 12 / 63 (0.19) |

  - The labeller's rule: "yes" only if the evidence backs every claim for both films. Their notes name one film's tone word given to both as the most common failure ("'intense' is only in A; B is tense, ruthless, grim"), then one film's genre or kind given to both (The Burial / Arbitrage: "legal thrillers"), then one film's plot detail (Hereafter / What Dreams May Come: "interconnected lives").
  - 19 rows are marked "Borderline" (10 no, 9 yes), mostly near-synonyms ("spooky" and "ominous"); all 10 borderline "no" rows are among the judge's false accepts.
  - 14 rows are marked "Evidence issue": errors in the evidence, from the labeller's own film knowledge, not checked against Wikidata. Wrong v3 styles (8½, Nine, Only You and A Bigger Splash as Italian neorealism; Paths of Glory as French New Wave); years (Dangerous Animals given as 2005, Sky Force as 2024); format (The Flintstones, 1994, as animated; Flushed Away as stop-motion). 7 "yes" sentences repeat one of these.
- **Reading:**
  - Under this strict reading the writer is far from 95%: about 0.69.
  - The judge is far too lenient. It accepts tone words that only one film has, so its 0.925 overstates faithfulness by about 24 points. Judge v1 fails the spec's agreement check (0.73 < 0.90).
  - The main writer failure is mechanical: each premise line carries its own tone words. The evidence could give only the tone words both films share.
- **Threats:**
  - The labeller is an AI assistant, not a person. The spec asks for human labels, so these count as human labels only once the user reviews them, starting with the 19 borderline rows.
  - The strict rule decides the result: the 19 borderline rows alone move the labelled share by up to 5 points.
  - The evidence-issue list is from memory and may be incomplete or wrong (the years are catalog data to check).
- **Next:** the user reviews the labels. Then:
  - judge v2, scored against the reviewed labels;
  - reason v5 with tone limited to shared words (an evidence change);
  - checking the flagged years in the catalog.

### F26. Judge v2 (claim by claim) is no better than v1 (agreement 0.705); a word-level tone check without an LLM agrees with the labels on 0.855

- **Status:** provisional. Judge v2 run once on the 200 labelled v4 sentences (benchmarks.md, "judge_reason v2"), 2026-12-24; labels AI-assisted and unreviewed (F25).
- **Question:** can the judge prompt be fixed to catch one film's word given to both?
- **Evidence:**
  - Agreement: v1 0.730, v2 0.705.
  - v2 returns an empty claims list on clear failures.
  - The tone check (`llm_outputs.one_film_tone_words`, `reason-labels --check tone`) agrees on 0.855, with 15 false accepts and 14 false rejects. About 6 of the false rejects look like label errors, and 8 are the labeller's borderline near-synonym calls.
- **Reading:**
  - qwen3:8b without thinking cannot attribute words to films. Rules in the prompt do not change that, as with cluster names (F18, F19), where rule lines did not do what they said.
  - The dominant failure is structural: per-film tone lists. A deterministic check finds it better than the LLM.
  - Fixing it at the source means the evidence gives only the tone words both films share. That should remove most failures, and leave the judge the harder kind and plot claims.
- **Threats:** unreviewed AI labels; one judge sampling; the tone check only knows single-word tones in the "Tone:" slot.
- **Next:** reason v5 (shared tone only); then judge choices (`qwen3:8b` with thinking, or a rule check as part of the gate, which is a spec change).
- **Correction (2026-12-24, later):** the tone check (`one_film_tone_words`) compared raw strings. So "light-hearted" against "lighthearted" counted as a one-film word, and multi-word tones ("slightly bittersweet", "lighthearted humorous" with a missing comma) were skipped. Fixed to compare normalized single words. Recomputed with `moviegraph bench-report` and `reason-labels --check tone`: one_film_tone on the v4 runs 61 (25 + 36), on v5 5 (0 + 5); tone-check agreement with the labels 0.855 → **0.865** (false accepts 15, false rejects 12). Earlier numbers in this finding and in F27 are superseded.

### F27. Reason v5: showing only shared tone words cuts one-film tone claims from 63 to 5 in 200, without invented tones

- **Status:** provisional. One run on the same 200 pairs as v4 (benchmarks.md, "reason v5"), 2026-12-24.
- **Question:** is F26's main failure removed by changing the evidence instead of the prompt or the judge?
- **Evidence:**
  - `one_film_tone` 63 → 5, of which 3 are false hits of the check.
  - Tone words in neither film's list: 2 → 1.
  - Judge v1 supported 0.925 → 0.955.
- **Reading:** the evidence was the cause. Taking a per-film list out of the writer's view does what prompt rules did not (F24, F26). The remaining failures are the ones F25's labels named second and third: one film's genre or kind, or plot detail, given to both. These are not structured fields, so a rule check cannot catch them.
- **Threats:**
  - One sampling.
  - v5 is unlabelled, and the judge's share inherits its leniency.
  - The tone check is a single-word heuristic.
- **Next:** a better judge for the kind and plot claims, measured against the v4 labels; then the full run.

### F28. With qwen3's reasoning on, the judge agrees with the labels on 0.890 and catches 56 of 58 failures; it is 15 times slower

- **Status:** provisional. One run on the 200 labelled v4 sentences (benchmarks.md, "judge with reasoning"), 2026-12-24; labels AI-assisted and unreviewed (F25).
- **Question:** is F26's failure (the judge cannot tell which film a word belongs to) a matter of the prompt or of reasoning?
- **Evidence:**
  - Agreement 0.730 → 0.890 (on 191; 9 ran out of tokens); false accepts 51 → 2; false rejects 3 → 19.
  - The same v1 prompt text, so the gain is the reasoning (F1: qwen3 reasons unless told not to).
  - 1,070 items per hour against about 16,000, with about 700 output tokens per item.
  - After Claude's review changed 8 labels (journal 2026-12-24), agreement is 0.906 (false accepts 4, false rejects 14). The labels are still AI-made.
- **Reading:**
  - Reasoning, not wording, is what the judge needed.
  - It is now stricter than the labels: some of its false rejects are the labeller's borderline calls, and some look like real unsupported claims the labels missed. 0.890 sits just under the spec's 0.90, with label noise of the same size.
  - The cost rules out judging every reason (about 38 h for 40,303). A random sample with an interval would fit in an hour.
- **Threats:**
  - The labels are unreviewed.
  - One run; 9 unanswered items, excluded.
  - The judge and the writer are different models, but the labels come from a third AI.
- **Next (user decisions):**
  - the user reviews the labels, the borderline rows first;
  - whether the gate judges a random sample of the production reasons (a spec change: the spec says each reason);
  - a token budget large enough that no item goes unanswered.

### F29. The full reason v5 run: 40,303 sentences in about 2 h; automatic checks find about 0.8% one-film tone claims

- **Status:** measured, 2026-12-24. The faithfulness judge on its 1,000-reason sample is still to run.
- **Run:** `make reasons HOURS=3`, in the user's terminal. Prompt reason v5 (`e4dad275b93e006c`), llama3.1, queue fingerprint `9ecd85395220ef57`. 40,303 done, 0 failed. Updates ran from 1798140561 to 1798147898, so 2 h 2 min, about 19,800 an hour. Output `data/llm/reasons.parquet`.
- **Evidence** (`reason_measures` from `evals/metrics/llm_outputs.py` on all 40,303):
  - Valid 40,303. Mean 16.8 words; 768 over 25 words (1.9%). 40,248 start with "Both".
  - Signal parrot 2,192 (5.4%).
  - 37,065 distinct sentences. The most repeated are generic: "Both films are dramas." (216), "Both films are comedies." (103).
  - One-film tone words: `one_film_tone` 561 (1.4%). The new `one_film_tone_unlisted` gives 304 (0.75%). It drops words the evidence lists for both films another way. Among the 561, "dark" is a shared genre in "dark fantasy", and "Dark comedy thriller" appears in both premises. Most of the 304 are one film's premise kind given to both: "satirical" (All About Eve / The Women), "melancholic" (Biutiful / Pain and Glory), "gritty" (The Big Red One / Platoon). Some are still false, such as "satirical" against B's "satire".
  - `unlisted_names` 1,250 (3.1%). Nearly all are capitalised genre words ("Westerns" 196, "Romantic Comedies" 155, "Romantic Dramas" 120), not invented names. The measure is a weak signal at this scale.
- **Reading:**
  - The writer is cheap and stable at scale.
  - The remaining failure is the one F25 named: one film's premise kind given to both. The tone fix (F27) does not reach it, because it is in the premise line, not the tone list.
  - At about 0.75% this alone would not fail a 95% gate. The judge also catches claims these word checks cannot see.
- **Threats:**
  - The word checks are proxies, with false hits both ways.
  - The gate number is the judge's.
- **Next:** the judge on its 1,000 sample (`llm-job judge_reason`, about 1 h).

### F30. Showing only the shared premise kind raises judged support from 0.78 to 0.87 on the same 200 pairs; style lines are the next source of failure

- **Status:** provisional. One run per version (benchmarks.md, "reason v6"), 2026-12-24.
- **Question:** is one film's premise kind given to both (E28) fixed the way the tone was (F27): by showing only what both films share?
- **Evidence:**
  - Judge v3, reasoning on: v5 0.78 (0.718–0.832), v6 0.87 (0.816–0.910).
  - Paired: 31 sentences pass only under v6, 13 only under v5; exact McNemar p = 0.0096.
  - The word measures do not see the change, because they check tone words, not kinds.
- **Reading:**
  - The same lesson as F27: the writer cannot keep per-film labels apart. Showing only the overlap works, and instruction text alone did not (v4–v5 already said "a kind … that only one film's premise has is not shared").
  - The remaining failures repeat the pattern on style lines. Per-film styles are given to both films, or near-identical style names ("Korean" against "South Korean neo-noir") are rejected by a strict judge.
  - Some failures add framing ("with a focus on …").
  - 0.87 with an upper bound of 0.91 cannot pass a 0.95 lower bound. The next step is the style line in the same form, a shared style.
- **Threats:**
  - One sample of 200, and an AI judge that is stricter than the labels (F28): about 5 of 20 rejections read are judge errors.
  - The v5 figure here (0.78) and the full-run figure (0.72, E28) come from different samples. Their intervals overlap.
- **Next:** reason v7 with a "Shared style" line (the words both films' styles have), the same 200-pair benchmark, then the full runs.

### F31. Showing only the shared style raises judged support to 0.935 (v6 0.87, v5 0.78) on the same 200 pairs; still short of what a 0.95 lower bound needs

- **Status:** provisional. One run (benchmarks.md, "reason v7"), 2026-12-25.
- **Evidence:**
  - Judge v3 with reasoning on: 187 / 200 (0.892–0.962). Paired against v6: 20 pass only under v7, 7 only under v6 (p = 0.019).
  - The 13 rejections: 3 copy the evidence's line names ("Shared style"), 3 add "dramas", 3 add framing or plot, 2 mix up labels, 2 are strict or doubtful judge calls.
- **Reading:**
  - The third application of one rule. Show the writer only what both films share, and it stops giving one film's attribute to both: tone (F27), kind (F30), style (here).
  - The failures that remain are of a different kind: wording slips such as copying line names, adding a default genre word ("dramas") or adding framing.
  - A 1,000 sample passes the gate's 0.95 lower bound only at about 96.4% supported. v7 would land near 0.918, a fail.
- **Threats:**
  - 200 pairs. The judge is stricter than the reviewed labels (F28), with about 2 of 13 doubtful here.
  - The gate counts the judge's share as the truth.
- **Next (user decision):**
  - (a) reason v8 for the wording slips: name the lines without the word "Shared", say "films" rather than a genre word that is not listed, and reject sentences that contain "Shared" in `postprocess` so they are retried;
  - (b) a spec decision to gate on a judge-calibrated estimate, as for cluster names;
  - or both.

### F32. Renaming the shared lines "Both films' …" and adding rules makes reasons worse (0.854 against v7's 0.935): a negative result

- **Status:** provisional (one run), 2026-12-25 (benchmarks.md, "reason v8").
- **Evidence:**
  - Judged support 0.854 against 0.935 on the same pairs; paired 9 against 25 (p = 0.009).
  - Sentences got longer (18.3 against 16.9 words).
  - Copied line names went to zero. But merged per-film premises rose (about 9 against 3), and so did lines mixed up ("a thriller tone").
- **Reading:**
  - Fixing one slip with more instruction text and label wording cost more than it saved. The longer rule list and the "Both films'" names seem to invite the writer to say "both" about more things, including the per-film premise lines.
  - This matches F21–F27: changes to what the evidence shows have worked, while extra rules have not, or have backfired.
  - The judge's input changed too ("Both films' style: american"). Some rejections are judge slips on the new names, so the result mixes a writer change with a judge change.
- **Threats:**
  - One run.
  - Writer and judge both changed.
- **Next:** go back to v7's lines and text. Copied line names can be caught after the fact: `reasons.postprocess` now rejects a sentence that copies "Shared <line>", and the queue retries it once.
- **Done (2026-12-25):** restored v7 with that retry. On v7's 200 sentences it catches 10, and the judge had accepted 8 of them. So the retry is mainly for readability, not faithfulness.

### F33. The full reason v7 run: 39,850 sentences in about 2 h; one-film tone claims fall from 0.75% to 0.08%, and 328 pairs keep their labels after the copied-name retry

- **Status:** measured, 2026-12-25. Judged on its 1,000 sample the same day: 941 supported, 95% low 0.925, FAIL (eval-runs E29).
- **Run:** `make reasons HOURS=3`, in the user's terminal. Prompt reason v7 (`4f85084ef3ae178a`), llama3.1, queue fingerprint `3a34bfaf2d19c5f1`. 40,178 items (125 pairs that share nothing get none): 39,850 done, 328 failed. Updates ran from 1798212211 to 1798219551, so 2 h 2 min, the same rate as v5 (F29). 22,539 prompts had a "Shared style" line and 25,363 a "Shared kind" line. Output `data/llm/reasons.parquet` (39,850 rows; it replaces the v5 file); log `data/logs/llm-reason-20261225-092316.log`.
- **Failures:** all 328 are `reason copies an evidence line name` on both attempts (0.82% of items). Those pairs keep their reason labels. On the 200 benchmark pairs the check caught 10 first attempts (5%), so the retry fixes most of them.
- **Evidence** (`reason_measures` from `evals/metrics/llm_outputs.py` on all 39,850; v5's full run, F29, in brackets):
  - Mean 16.3 words [16.8]; 316 over 25 words, 0.8% [1.9%]. 39,808 start with "Both".
  - One-film tone: `one_film_tone` 32 (0.08%) [561, 1.4%]; `one_film_tone_unlisted` 31 (0.08%) [304, 0.75%].
  - Signal parrot 1,927 (4.8%) [5.4%].
  - `unlisted_names` 429 (1.1%) [1,250, 3.1%]. Still mostly capitalised genre words.
  - 37,156 distinct sentences. The most repeated are generic: "Both are dramas." (164), "Both are romantic comedies." (96).
- **Reading:**
  - Showing only shared tone, kind and style removes almost all of the word-level slips the checks can see, at full scale and at the same cost.
  - These checks cannot see added framing or plot, the largest group of v7's benchmark failures (F31). The gate number is the judge's.
- **Threats:**
  - The word checks are proxies.
  - The judge samples only pairs with a sentence. The 453 pairs on labels (125 share nothing, 328 failed) are left out; labels repeat the evidence, so the published share is at least the measured one.
- **Done (2026-12-25):** the judge on its 1,000 sample: 0.941, close to the 200-pair benchmark's 0.935 (F31). Of the 59 rejections, 24 mix up lines, 14 spread premise text to both, 9 add framing, 6 add a kind word and 6 are doubtful judge calls (E29).

### F34. A code check for mixed-up evidence lines catches 18 of the 59 judge rejections, and flags 21 of the 941 accepted sentences, most of them real mix-ups

- **Status:** measured offline, 2026-12-25. No LLM call. The retry's effect is not measured yet.
- **Question:** the largest group of v7's production failures (24 of 59, eval-runs E29) puts a listed value under another line's word: "comedy style" when comedy is a genre, "the Hong Kong wuxia genre" when that is the style. Can code catch it, as `LINE_NAME` catches copied line names?
- **Check:** `reasons.mixed_lines(sentence, evidence_text)`. It finds a list of listed values right before "style", "genre(s)", "tone(s)" or "theme(s)", or right after "<category> of". It flags each value whose own line is not the one that word names. Words the evidence does not list are not checked, so it finds mixed-up lines, not invented ones. `reasons.check` raises on a hit, so the queue retries the sentence once (the runner calls a job's optional `check(output, inputs)`). `llm-job --recheck` puts done items that fail the check back in the queue.
- **Evidence** (scratch scripts over repo code):
  - Production sample, the 1,000 judged in E29: 18 of 59 rejected flagged (31%); 21 of 941 accepted flagged (2.2%).
  - v7 benchmark, 200 pairs, two seeds (F31): 3 of 13 rejected flagged; 3 of 187 accepted.
  - The whole production file: 1,182 of 39,850 flagged (3.0%), the retry load.
  - Of the 24 mix-ups in E29 it misses 6. Their words are not listed values: "through a dramatic tone", "a melodramatic tone" against style "melodrama", "classified as dark thrillers".
  - The 21 flagged accepted ones are mostly real mix-ups the judge let through: "comedies of the lighthearted style" (lighthearted is the tone), "an action style" (action is a genre). Some are a kind called a genre ("the cringe comedy genre"). A variant that allows a kind under "genre" or "theme" flags 14 rejected and 17 accepted. It loses 4 real catches to avoid 4 retries, so the strict rule stays.
- **Expected effect:** if a retried sentence passes as often as an average one (0.94), the 1,000 sample goes from 941 to about 957 supported. Its lower bound would be about 0.94, still short of 0.95. Retried pairs are likely harder than average, so this is an upper estimate.
- **Threats:**
  - The 59 rejections were sorted by hand (E29).
  - The retry's pass rate is assumed, not measured.
  - The judge sample is drawn from `reasons.parquet`. A pair whose retry also fails leaves the file, and that reshuffles the seeded sample (see Next).
- **Next:** measure the retry on the production file; the premise-line change (E29, option 2) for the rest.
- **Retry run (2026-12-25, Claude, user-approved):** `uv run moviegraph llm-job reason --recheck --hours 0.5`, 5 min, log `data/logs/llm-reason-20261225-122840.log`. Of the 1,182 put back, 891 were rewritten and pass the check, and 291 (25%) failed twice: 270 mixed up lines again, and 21 copied a line name instead. Those pairs keep their labels. `reasons.parquet` now has 39,559 sentences, none flagged. Failed items: 619 of 40,178 (1.5%).
- **Sample change:** the judge sample is now the 1,000 pairs with the smallest hash of "<seed>:<pair>" (`judge_reasons.sample`). It stays put when pairs leave the file or a sentence is rewritten. It is a different random 1,000 from E29's: 21 of its sentences already had a verdict. So the next judge run is a fresh sample, not paired with E29. Runs after it are paired.
- **Judged (2026-12-25):** 963 of 1,000 supported on the new sample, 95% low 0.9494, FAIL by one sentence (eval-runs E30). It is not paired with E29, but it is in line with the expected 957. About 16 of the 37 rejections now give premise text to both.

### F35. Without the per-film premise lines, judged support is 0.973 against v7's 0.957 on the same 200 pairs (paired 7 against 4, not significant); no rejection uses premise text

- **Status:** provisional, one run per seed, 2026-12-25 (benchmarks.md, "reason v7 without the per-film premise lines").
- **Change:** evidence only. `evidence.render` no longer writes "Premise of A/B". The premises stay in the evidence JSON, and their kind and tone reach the prompt as the shared kind and tone. Prompt reason v7 is unchanged, so its version stays.
- **Evidence:**
  - Among sentences that pass the line checks: 180 / 185 = 0.973 (0.938–0.988) against v7's 176 / 184 = 0.957 (0.917–0.978).
  - Paired: 7 against 4, exact McNemar p = 0.55.
  - None of the 5 rejections uses premise text. In E30 that was about 16 of 37.
  - Length unchanged (17.0 words). On the 131 pairs that lost premise lines, the sentences are mostly alike.
- **Reading:**
  - This is the same lesson as F27, F30 and F31: what the writer cannot keep apart, it should not see.
  - Too few failures on 200 pairs to show a gain of this size. E30's fixed 1,000 sample can, paired.
  - What is left is mostly kind or nationality words from a style line. Several are doubtful judge calls (E29, E30).
- **Threats:**
  - One run per seed.
  - The checks drop flagged sentences in the benchmark, while production retries them.
- **Next:** the full run (every pair queued again, since the evidence hash changes), then the judge on the same 1,000 sample.
- **Done (2026-12-25):** the full run (25,381 pairs queued again, 403 to labels) and the judge on the same 1,000: 967 supported, 95% low 0.954, PASS (eval-runs E31). Paired with E30: 24 against 20, p = 0.65. No rejection uses premise text.

### F36. Cluster names v5: showing countries and series makes names broader on about half the over-specific clusters, but broad names repeat more; judge fit 0.894 against v4's 0.871, not significant

- **Status:** provisional. One full run, 2026-12-25 (benchmarks.md, "cluster_name v5 full run").
- **Question:** a second review of the v4 labels (eval-runs E27, "Challenged") found names too specific: a franchise, studio, country or movement on only part of the cluster. Do facts that contradict such names (countries with shares, series among the titles) and one plain bar ("fits at least 8 of the 10 titles") fix them without F19's priming?
- **Evidence:**
  - Judge fit 0.894 against 0.871; paired 11 against 6, p = 0.33.
  - Era words 28 → 22, brand words 20 → 18, "anthology" 5 → 1.
  - Of the 13 over-specific names, about 6 are fixed by eye. Where the facts show the problem it works: Italy 7% for "Spaghetti Western", Fast & Furious 5 of 10. Where they cannot, it does not: "Tamil Romantic Comedies" for a mixed Hindi and South Indian cluster (no language field), "Italian Neo-Realist Dramas" for a mixed Italian cluster.
  - Repeats rise: names on 2+ clusters 5 → 10, sibling repeats 2 → 10. Broader names collide, mostly in the Indian and sci-fi parents.
- **Reading:**
  - Facts help where they bear on the wrong word, as for the reasons (F27, F30, F31). The bar sentence does not visibly prime, but it is confounded with the facts and the new example.
  - Broad and distinct pull against each other. v4 avoided repeats partly by being specific.
- **Threats:**
  - One sampling; judged by an uncalibrated judge (its v4 labels are challenged and now stale).
  - Claude's by-eye calls on the 13 are AI calls, not labels.
- **Next (user decision):** keep v5 or go back to v4; for repeats, a sibling-name check after generation (like the reason line checks) rather than more prompt text (v2's sibling titles made names worse, F18); human labels on a fresh v5 sample under a written rule.

### F37. Cluster names v6: one regeneration with the taken names cuts repeats from 10 names to 2; judge fit 0.903, which passes the raw gate by one name, inside the run-to-run noise

- **Status:** provisional. One full run, 2026-12-25 (benchmarks.md, "cluster_name v6 full run").
- **Evidence:**
  - First-round duplicates 8; after one regeneration 2. Twice the model returned the taken name. Sibling repeats 10 → 4, same as parent 2 → 0.
  - All 6 changed regenerations are accepted by the judge.
  - Judge fit 0.903 against v5's 0.894; paired 9 against 7, p = 0.80.
  - Resampling the same v5-equivalent prompts changes names a lot: "French New Wave Cinema" came back for the cluster v5 had renamed, and so did "Pixar".
- **Reading:**
  - The regeneration does what it is for: a post-hoc check with a retry, as for the reasons (F34), not more prompt text (F18).
  - Judge fit across v1, v4, v5 and v6 is 0.871–0.903. On 217 names that spread is sampling noise, so the v6 pass (1 name above 0.90) is not evidence that v6 names are better than v1's. The gate needs the calibrated value back: human labels on a sample of v6 names, under a written rule (E27, "Challenged").
  - Temperature 0.3 makes single names unstable. A cluster can flip between a right and a wrong name across runs, which the labels must be drawn after, not before.
- **Threats:** one run; an uncalibrated judge; the by-eye calls on the 13 are Claude's, not labels.
- **Next:** the user's labels on a fresh sample of v6 names (`moviegraph name-labels --write`), then the calibrated gate.
- **Labels (2026-12-25, eval-runs E34):** the 53-name blind sample came back AI-drafted (every note "AI draft"): 23 `y`, 30 `n`. On them the judge's precision is 0.625 and the calibrated fit 0.578 (low 0.423). The user accepted them as they are, without a per-row check: the judge's 0.90 is far too lenient for the written rule, and the names are not fixed.

### F38. A stricter name judge does not work with qwen3:8b: with reasoning it runs out of tokens, and without it, a verdict per title does not tell good names from bad (agreement 0.49 against v1's 0.717): a negative result

- **Status:** measured, 2026-12-25. Judge v2 benchmark on 8 names; judge v3 on all 217 v6 names, scored on the 53 AI-drafted labels the user accepted (eval-runs E34, E35).
- **Question:** can the judge apply the written label rule (at least 8 of 10 titles fit, nothing false) instead of v1's "fits most of these films"?
- **Evidence:**
  - v2, reasoning on, `max_tokens` 4096 (`judge_cluster_name-qwen3_8b-20261225-210057.jsonl`): 4 of 8 used the whole budget and returned no JSON. Those were Psychological Horror Dramas, Tough Cop Buddy Comedies, Marvel Cinematic Universe Films and French New Wave Cinema. Each item took 28–120 s. Ollama's context is 4,096, so the budget cannot grow without a larger context. A full run was started and stopped before any item finished.
  - v3, reasoning off, a verdict per title in the JSON and code counting them (`judge_cluster_name-qwen3_8b-20261225-210151.jsonl` on 8, then all 217 in 3 min 54 s): judge fit 0.779 (v1 0.903). On the 53 labels: agreement 0.49 (v1 0.717). It accepts 20 of the 30 labelled `n` and rejects 7 of the 23 labelled `y`.
  - The count does not separate the labels: mean titles fitting 8.07 for `n`, 8.43 for `y`. "All 10 fit" on 28 of 53, including "Modern Horror Anthologies", "Music Industry Dramas" and "Bollywood Revenge Dramas".
  - The per-title verdicts mostly repeat the description back ("All films fit the description of …"). Some rejections cite a rule word in place of a fact ("Fixed is not a franchise, studio, country …").
- **Reading:**
  - Spelling out the rule changes what the judge checks, but not what it knows. Without reasoning, this model does not test each title against its knowledge of the film. With reasoning, it cannot finish within the context.
  - The same pattern as the reason judge before reasoning (F28: agreement 0.73). There, reasoning fit the budget because the evidence was short.
  - v1 stays the better judge, though its precision on these labels is only 0.625 (E34).
- **Threats:**
  - The labels are AI drafts the user accepted, not per-row human labels.
  - A single run per version; v2 on 8 names only.
- **Next (user decision):** go back to judge v1 (same text, so its queued verdicts are reused and no LLM run is needed); for a stricter judge, give it facts (countries, series, as v5 gave the namer) rather than a rule, or a larger context for reasoning.
- **Done (2026-12-25):** judge v1 restored, its verdicts reused (eval-runs E35). v2 and v3 are not used.

### F39. A word-coverage measure for cluster names, built from the catalog's own data, does not track the labels (AUC about 0.60, best agreement 0.667 against the judge's 0.717): a negative result

- **Status:** measured, 2026-12-25. Repo code `pipeline/evals/metrics/name_coverage.py` (marked unused), on the 53 AI-drafted labels the user accepted (eval-runs E34).
- **Question:** can a check of each name word against the 10 titles' data stand in for the judge or for new labels when comparing name versions?
- **Measure:** per film, word stems and two-word phrases from the Wikipedia overview's first sentence, Wikidata genres, countries with demonyms and series, plus (in the full variant) the LLM themes and premise line. Each name word the catalog uses at least 20 times is scored by the share of the 10 titles that hold it; era words by year; "Bollywood" and the like by language. The name's score is its weakest word's.
- **Evidence:**
  - Words only: AUC 0.572; best agreement 0.623 (threshold 0.9).
  - With two-word phrases: AUC 0.606; best agreement 0.623.
  - Structured sources only (no LLM themes or premise prose): AUC 0.601 on 51 checkable names; best agreement 0.667 (threshold 0.5).
  - Judge v1 on the same 53: 0.717.
- **Why it fails:**
  - Descriptive words the data seldom states ("urban", "city", "origin", "legends", "emotional") score near 0, so good names fail.
  - Words of a phrase are found separately: "French New Wave Cinema" scored 1.0 before phrases were matched. Phrase pairing is greedy from the left and can take "french new" before "new wave".
  - Labelled faults are often about what a film is about ("Guru and Rustom are not revenge stories"), which broad themes cover anyway ("revenge" on 9 of 10).
- **Threats:**
  - Three variants were tried on the same 53 labels, so even these numbers are optimistic.
  - The labels are AI drafts.
- **Reading:** metadata can disprove a franchise, country or language word (v5's facts did this for the namer, F36), but not a subject or a movement. Checking a name still needs film knowledge, which is what the 8B judge lacks without reasoning (F38).
- **Next (user decision):** for a name judge with film knowledge, judge v2 (reasoning on) with a larger Ollama context (`num_ctx` 8192 rather than 4096), tried on the same 8 names and then the 53 labels; otherwise labels for each name version.

### F40. Name judge v4 (the written rule, reasoning on, an 8,192 context) answers 7 of 8 and catches the franchise and movement names v1 and v3 let through; agreement with the labels not yet measured

- **Status:** superseded by F41 (2026-12-26): on the 53 labels v4 agrees less than v1. Benchmark on 8 random v6 names, 2026-12-25 (benchmarks.md, "judge_cluster_name v4").
- **Question:** was judge v2's failure (F38) only the 4,096-token context?
- **Evidence** (`judge_cluster_name-qwen3_8b-20261225-212117.jsonl`; v2 on the same 8 in brackets):
  - Valid 7 of 8 [4 of 8]. Mass Action Entertainers used the whole 7,000 tokens. 51–153 s per name [28–120 s].
  - Rejects "Marvel Cinematic Universe Films" ("false for 5 films"; the 10 titles hold DC films), "French New Wave Cinema" ("none … part of the French New Wave movement"), "Tough Cop Buddy Comedies" (6 of 10), "Zombie Apocalypse Comedies" (6 of 10), and "Psychological Horror Dramas" (judge's own no, false part "Psychological"). Accepts Urban Crime Dramas (8) and Epic Fantasy Adventures (10).
  - Judge v3 (no reasoning) had accepted Psychological Horror Dramas and Urban Crime Dramas, and judge v1 had accepted "Marvel Cinematic Universe Films"; the AI-drafted label for that name is `n`.
  - Ollama holds 9.9 GB for qwen3:8b at this context, against 7.5 GB at 4,096.
- **Reading:** the reasons read like film knowledge applied per title, unlike v3's echo of the description. Only 2 of the 8 are labelled (both `n`, both rejected), so this shows only that it now finishes.
- **Threats:** 8 names; one run; 1 in 8 still runs out of tokens (the queue retries once); about 4 times slower than the reason judge.
- **Next:** v4 on the 53 labelled names (`benchmark --prompt judge_cluster_name --n 53 --source evals/datasets/cluster_name_labels.csv`, about 20 min); keep it only if agreement is clearly above v1's 0.717.

### F41. Name judge v4 agrees with the labels less than v1 (0.620 against 0.720 on the same 50): too strict, it rejects 16 of 22 good names, mostly over description words; a negative result

- **Status:** measured, 2026-12-26. Benchmark of v4 on the 53 labelled v6 names (benchmarks.md, "judge_cluster_name v4 on the 53 labelled names"); scored by Claude against `evals/datasets/cluster_name_labels.csv` (53 AI-drafted labels the user accepted) and v1's production verdicts in `name_fit.parquet`. Supersedes F40's provisional reading.
- **Evidence** (`judge_cluster_name-qwen3_8b-20261226-080411.jsonl`; 4 workers, 17 min wall, 67 min of request time):
  - Valid 50 of 53; 3 used all 7,000 tokens (Prisoners' Plight Dramas, Japanese Anime Classics, Japanese Emotional Dramas). Mean output 3,580 tokens.
  - Agreement with the labels: v4 31/50 = **0.620**; v1 on the same 50: 36/50 = 0.720 (on all 53: 0.717).
  - v4: 9 accepted (6 right, precision 0.667); of the 22 `y` names it accepts 6 (0.273); of the 28 `n` names it rejects 25 (0.893). v1 rejects far fewer `n` names but keeps the good ones.
  - Paired against v1: v4 alone right 10, v1 alone right 15; exact two-sided p 0.42.
  - Of v4's 41 rejections, 27 have `titles_fitting` below 8; the other 14 are the judge's own no.
- **Why:** it rejects good names over a word of the description rather than the name ("dark" in Fangtastic Vampire Saga, "campy" in Slasher Horror Franchise Films, "family trauma", "Fables", "Paranoia"), and it counts strictly ("Bollywood is false for 2 films … less than 3" yet no). One rejection invents a missing input ("No descriptions provided for films"). It does catch what v1 misses: the DC/Marvel names, Superhero Origin Stories, Epic Fantasy Sagas of India, Bollywood Revenge Dramas, British Literary Adaptations.
- **Threats:** one run; 53 AI-drafted labels; the description is part of the label rule too, so "too strict" is relative to these labels' reading of it.
- **Decision:** v1 restored (prompt and schema from `6bb1be6`, `models.yaml` line removed; fingerprint `9c89c548c299c33f`, queue `7d2173e757dc3eda`, the production verdicts). Kept: the per-prompt `num_ctx`, the 600 s timeout, `benchmark_items --source`, and v4's branch in `postprocess`. Gate unchanged: 0.423, FAIL.
- **Reading:** v1 and v4 err in opposite directions (v1 lenient, v4 strict), and neither reaches 0.8. An 8B judge is not enough to check names against film knowledge at this bar.

### F42. cluster_name v7's rule primes countries and periods: "American" in 20 of 53 names (v6: 3), era words 11 (v6: 5), several of them false; a negative result

- **Status:** measured, 2026-12-26, without labels. Benchmark of v7 on the 53 labelled clusters (benchmarks.md, "cluster_name v7 on the 53 labelled clusters"), against the labelled v6 names; measures from `cluster_name_measures` (`country_words` added for this), years and countries from the catalog.
- **Evidence** (`cluster_name-llama3.1_latest-20261226-084004.jsonl`; 53 of 53 valid, 20 s):
  - v6 → v7 on the same 53 clusters: `country_words` 12 → 32 ("American" 3 → 20), `era_words` 5 → 11, `brand_words` 7 → 9, sibling repeats 2 → 0. "American Horror Cinema" names two clusters.
  - The country words are mostly true (the US holds 8+ of the 10 titles in 17 of the 20 "American" names; "American Sci-Fi Comedies" has 7). But they replace the subject: "Faithful Animal Companions" → "Classic Family Comedies", "Love in the City" → "American Contemporary Rom-Coms", "Crime Thrillers of Obsession" → "American Crime Thrillers".
  - Era words, against the titles' years: "Classic Family Comedies" (1992–2025), "Recent American Music Dramas" (1965–2026), "Contemporary Folk Horror" (1973–2026), "Classic Fantasy Adventures" (1984–2025), "Modern Vampire Cinema" (1998–2014): false or meaningless for at least 2 of the 10.
  - The movement and industry names labelled `n` mostly stay: French New Wave Cinema (unchanged), Italian Neo-Realist Cinema, British Literary Adaptations (unchanged), Bollywood Action Films, Bollywood Blockbusters; "Recent Marvel Superhero Blockbusters" for the cluster v6 called "Superhero Origin Stories".
  - Some subjects did broaden as intended: Time Travel → still "Time Travel Sci-Fi Adventures"; Toxic Relationship Thrillers → American Psychological Thrillers; Natural Disaster Dramas → Disaster Adventure Films; MCU (DC titles) → Modern Superhero Blockbusters.
- **Reading:** as with v3 (F19), a sentence listing categories ("a franchise, film industry, film movement or period") primes them, and "a … country held by less than 80% is not shared" reads as "a country above 80% is safe to name". The model takes the cheapest true fact, the country, instead of the subject. The rule does not stop the movement names it targets.
- **Threats:** one run; no labels on v7's names (the claim that they are worse rests on the measures and on Claude's reading, not the user's); the benchmark gives no `taken` line, so repeats are not comparable with production.
- **Decision:** v7 not run in full. Next candidate (user decision): v8 = v6 + the theme shares only, no category sentence, to isolate that change.

### F43. Showing each theme's member share (cluster_name v8 = v6 + shares) changes little: 11 of 53 names identical, the labelled faults mostly stay, "Classics" appears more; prompt changes to the 8B namer have stopped paying off

- **Status:** measured, 2026-12-26, without labels. Benchmark of v8 on the 53 labelled clusters (benchmarks.md, "cluster_name v8 on the 53 labelled clusters"), against v6's labelled names and v7 (F42); `cluster_name_measures`.
- **Evidence** (`cluster_name-llama3.1_latest-20261226-084914.jsonl`; 53 of 53 valid):
  - v6 → v8 (v7): country words 12 → 15 (32), era words 5 → 9 (11), brand words 7 → 7 (9), sibling repeats 2 → 2 (0). 11 of the 53 names are identical to v6's.
  - Of the 30 clusters labelled `n`, these keep the labelled fault: Marvel Cinematic Universe Films (unchanged, DC titles), French New Wave Classics, Italian Neo-Realist Revival, Time Travel Sci-Fi Adventures, Bollywood Revenge Dramas, Natural Disaster Dramas, Vampire Horror Comedies, Japanese Anime Classics, Bollywood Action Blockbusters, American Family Dramas. New narrow subjects: "Holocaust Dramas" (was Historical War Dramas), "Toxic Teen Thrillers".
  - Some faults are gone: Superhero Origin Stories → Superhero Cinematic Universe Films (still a franchise-like claim), Dystopian → Science Fiction Blockbusters, Corporate Scandals Exposed → Corporate Satire Dramas.
  - "Classics" is added four times (French New Wave, British Literary Adaptations, Slasher Horror, Cyberpunk Anime), which the labels count against "classics" or era (eval-runs E34).
- **Reading:** across v5–v8 the namer keeps the same names on the hardest clusters, even when the facts it is shown contradict them (the series line for the DC titles, the countries for French New Wave). One reading is that some clusters have no 2–5-word name that fits 8 of 10 titles: their 10 most popular titles are mixed (the "Cyberpunk" cluster holds Independence Day and Edge of Tomorrow). If so, the name-fit bar measures cluster coherence as much as naming.
- **Threats:** one run at temperature 0.3, with no v6 rerun to show run-to-run noise; no labels on v8's names; Claude's reading of which faults remain.
- **Decision:** v8 not run in full; the prompt file is back to v6 (production). `cluster_names.SHARE_VERSIONS` shows shares only for v7 and v8, so both benchmarks can be rerun from their Appendix A text.

### F44. Loose clusters get bad names: the coherence of a cluster's 10 shown titles separates the name labels (AUC 0.79, 95% CI 0.66–0.90), and only 47 of 217 clusters are as tight as the ones whose names all fit

- **Status:** measured, 2026-12-26. Repo code `pipeline/evals/metrics/cluster_coherence.py`, on the 53 AI-drafted labels the user accepted (eval-runs E34); no LLM. The primary measure was fixed before looking at the labels; the others are secondary.
- **Question:** F43 read the namer's failures as mixed clusters. Do `n` labels go with clusters whose 10 representative titles are less coherent?
- **Measure:** in the active variant's combined vectors (the ones the clusters come from), normalized: `rep_centroid` = mean cosine of the 10 representatives to the centroid of all members (primary); `rep_pairwise`, `member_centroid`, `rep_centroid − member_centroid`, the representatives' soft share and HDBSCAN probability, and cluster size (secondary).
- **Evidence:**
  - Primary: AUC 0.791 (bootstrap 95% CI 0.658–0.903, 2,000 resamples, seed 0); mean 0.885 for `y`, 0.870 for `n`. Best agreement as a classifier 0.698 (threshold 0.875), against judge v1's 0.717.
  - Secondary: `member_centroid` 0.794, `rep_pairwise` 0.771, size 0.386 (larger clusters fare worse); `rep_centroid − member_centroid` 0.558, probability 0.539, soft share 0.500 (no representative is soft).
  - By band of `rep_centroid`: below 0.87, 2 of 15 labelled names fit (0.13); 0.87–0.88, 0.38 of 13; 0.88–0.89, 0.50 of 18; 0.89 and above, 7 of 7. Judge v1 accepts 0.89, 0.84, 0.91, 0.98 of all clusters in the same bands: it barely sees the difference.
  - Over all 217 named clusters: quartiles 0.871, 0.881, 0.889; 47 (22%) are at 0.89 or above, 54 below 0.87.
- **Reading:** the representatives are no worse than their clusters (the difference is near chance), so choosing other titles would not help. Whole clusters are loose. A name that fits 8 of 10 titles exists mostly for tight clusters, so at the current clustering the 0.90 name-fit bar is close to unreachable by prompt work, which matches F36–F43. The lever is cluster tightness (step 4's sub-level settings), or a name rule for loose clusters.
- **Threats:**
  - 53 labels, AI-drafted, sampled with all judge-rejected names in, so the bands are not shares of all clusters.
  - Six secondary measures (one primary).
  - The vectors include LLM blocks (themes, premise, style), so coherence partly restates the metadata the labels check.
  - Tightness has a cost: smaller clusters can lower DBCV and coverage, which the gate also checks.
- **Next (user decision):** an offline sweep of sub-level HDBSCAN settings that reports the coherence distribution beside DBCV and the largest-cluster share, with no LLM; then name a candidate clustering.

### F45. Smaller sub-clusters are not tighter, and the clusters are already near the ceiling: a film and its 9 nearest neighbours are as coherent as the shown titles of a typical cluster; a negative result for the clustering lever

- **Status:** measured, 2026-12-26. Repo code `cluster_coherence.sweep_sub` (sub level reclustered on the cached UMAP, broad level unchanged); no LLM; nothing written to `data/clusters/`.
- **Question:** F44 found loose clusters get bad names. Do tighter sub-level settings give more clusters whose 10 shown titles are coherent?
- **Measure:** `rep_pairwise` (mean cosine among the 10 representatives; size-independent, unlike `rep_centroid`; AUC 0.771 on the labels, F44). "Tight" = at or above the current clustering's 78th percentile, 0.795: the share F44 found as tight as the clusters whose names all fit.
- **Evidence** (named clusters = broad + sub-clusters of split broad ones; tight share all / sub only; median pairwise):

| Sub setting (leaf) | Named | Split broad | Sub size median (min) | Soft at sub level | Tight share | Median |
| --- | --- | --- | --- | --- | --- | --- |
| min size 15, min_samples 1 (production) | 217 | 40 | 45 (17) | 0.377 | 0.221 / 0.272 | 0.780 |
| 10, 1 | 322 | 54 | 29 (10) | 0.402 | 0.248 / 0.285 | 0.782 |
| 8, 1 | 398 | 57 | 23 (9) | 0.419 | 0.259 / 0.289 | 0.782 |
| 10, 3 | 257 | 47 | 34 (11) | 0.447 | 0.261 / 0.314 | 0.782 |
| 5, 1 | 697 | 64 | 12 (5) | 0.404 | 0.277 / 0.295 | 0.782 |

  - The production run reproduces production's 217 named clusters.
  - Ceiling, on 300 random films among the 3,000 most popular (seed 0): pairwise cosine of 10 random films, median 0.659; of a film and its 9 nearest neighbours (any film), 0.797 (quartiles 0.782–0.814); among the 3,000 most popular, 0.785.
- **Reading:**
  - Tripling the clusters moves the tight share from 0.22 to 0.28. The shown titles of a typical cluster (0.780) are about as coherent as a film's own nearest neighbours among popular films (0.785).
  - The clustering is not the bottleneck: in these vectors, even the 10 most similar popular films are no more alike than an average cluster's titles. Most such sets do not share one 2–5-word property on 8 of 10 titles, the label rule.
  - With F36–F44: at the current rule and bar, name fit is limited by how alike similar films are in this vector space, not by the namer, the judge or the cluster settings.
- **Threats:**
  - Cosine coherence is a proxy, validated only on 53 AI-drafted labels.
  - The 78th-percentile cut is borrowed from F44's bands.
  - The ceiling uses the same vectors that define the clusters.
  - Sub settings were swept on one UMAP seed.
- **Decision (user):** step 4's name fit needs a spec-level decision: the rule for `y` (8 of 10), the 0.90 bar, or what a name must promise (a tendency of the group rather than a property of 8 titles).

### F46. A code check of membership claims in names flags none of the 23 good names and 6 of the 30 bad ones, each for the fault in its label note; it finds 12 of 217 production names with a false claim

- **Status:** measured, 2026-12-26. Repo code `pipeline/evals/metrics/name_claims.py`, gated since spec Decisions 2026-12-26 (`cluster_name_false_claims_max` = 0); on the 53 labels (AI drafts the user accepts, eval-runs E36) and all production names (v6).
- **Measure:** each lexicon word in a name (a country or region, a language or film industry, a franchise, studio or series, a film movement; the longest match wins, so "Latin American" is not also "American") is tested on each of the 10 representative titles, against Wikidata production countries and series labels and the Wikipedia lead ("a 2013 Indian Hindi-language heist film", "Based on the DC Comics character"). A claim is false if it holds for fewer than 8.
- **Evidence:**
  - 53 labels: flagged 0 of 23 `y`; 6 of 30 `n`: Latin American Social Realism (5/10), Italian Neo-Realist Masterpieces (neo-realist 0, Italian 7), Bollywood Blockbuster Action (1), Marvel Cinematic Universe Films (7), Japanese Anime Classics (anime 6), French New Wave Cinema (new wave 1, French 7). Each matches the label note. The other 24 `n` fail on subjects, which the check does not cover.
  - Production: 60 of 217 names make a claim and 12 make a false one. Besides the six above: Tamil Romantic Comedies (2/10; the rest are Hindi, Telugu and Malayalam), Korean Melancholic Dramas (5), Pixar's Whimsical Animated Classics (5: Zootopia is Disney, Fantastic Mr. Fox is Wes Anderson), Bollywood Heist Thrillers (6: 4 are Tamil or Malayalam), Bollywood Melancholic Romances (7), Hong Kong Action Thrillers (7). Claude checked four of these against the titles; all four are real errors.
- **Fixes while building:** overlapping matches first kept the longer pattern, not the longer match ("Latin American" read as "American"); the anime test missed "Japanese animated film"; Wikidata labels China "People's Republic of China" and Hong Kong before 1997 "British Hong Kong".
- **Threats:**
  - The lexicon is hand-written: a claim word it lacks goes unchecked, such as a studio not listed.
  - The lead can name a franchise or studio without membership ("distributed by Walt Disney").
  - 8 of 10 is a bar set by the rule, not validated.
  - The lexicon was tuned on these labels and names; there is no held-out set.

### F47. Told which claim is false, the namer drops it in 12 of 14 renames (cluster_name v9); the 2 that keep it are caught by a check and retried

- **Status:** measured, 2026-12-26. Benchmark of v9 on the 14 clusters whose cached name (first output) has a false membership claim (benchmarks.md, "cluster_name v9 on the 14 false-claim clusters"); checked with `evals/metrics/name_claims.py`.
- **Evidence** (`cluster_name-llama3.1_latest-20261226-110717.jsonl`; 14 of 14 valid):
  - Fixed, 12: Marvel Cinematic Universe Films → Superhero Blockbusters; Bollywood Blockbuster Action → South Indian Action Dramas (Indian 10/10); Tamil Romantic Comedies → Indian Romantic Comedies (10/10); Korean Melancholic Dramas → East Asian Melancholic Dramas (Asian 9/10); Japanese Anime Classics → Japanese Sci-Fi Animation (Japanese 8/10); Pixar's Whimsical Animated Classics → Whimsical Animated Comedies; French New Wave Cinema → Transgressive Romance Dramas; Latin American Social Realism → Poignant Family Dramas; Hong Kong Action Thrillers → Gritty Crime Action Films; Bollywood Melancholic Romances → Emotional Indian Romances; and two first names replaced by the duplicate round already.
  - Kept the claim, 2: Bollywood Heist Thrillers → "Bollywood Style Heist Thrillers" (6/10); Italian Neo-Realist Masterpieces → "Italian Art House Cinema" (Italian 7/10, though told so).
  - The renames move to a broader true fact, the country or region, or drop the claim. Some are bland ("Poignant Family Dramas").
  - Descriptions still carry claims ("Bollywood-style romantic comedies" for Indian Romantic Comedies); the check reads names only.
- **Fix:** `cluster_names.check` rejects a renamed name that keeps a word it was told is false. The queue retries it once; if that fails too, the base name stays and the gate counts it.
- **Threats:** one run; 14 items; the benchmark has no retry, so the retry's effect is untested until the full run; the claim check reads only names.

### F48. In the full v9 run the rename round leaves 2 false claims of 217 names: one rename keeps the claim twice, one swaps it for a new one; a full-claim retry check and a code repair close both, so the claim gate passes

- **Status:** measured, 2026-12-26. Full cluster_name v9 run (`make names`, queue fingerprint `aef2994730c11401`), then `llm-job cluster_name --recheck` and `cluster-table`, all run by the user; eval-runs E38, E39.
- **Evidence:**
  - First pass: 26 renames (duplicates and false claims), 25 done, 1 failed. After it, 2 names have a false claim (E38):
    - "Italian Neo-Realist Revival": both tries kept "Italian" (7 of 10), e.g. "Italian Drama Masterpieces". The retry check rejected both, so the first name stayed.
    - "Tamil Romantic Comedies", renamed from "Bollywood Romance Comedies" ("bollywood" 4 of 10). The new claim (Tamil, 2 of 10) passed the check, which then looked only for the rejected words.
  - Fixes: `cluster_names.check` runs the gate's full claim check on the shown titles (titles mapped back to films). When a rename fails twice, `export` repairs the first name: the false words are dropped, or, if fewer than 2 words are left, it becomes "<Top genre> Films" (`repaired_name`).
  - After `--recheck` (1 item re-queued): "Tamil Romantic Comedies" failed its retry and was repaired to "Romance Comedies"; "Italian Neo-Realist Revival" was repaired to "Drama Films". Claim gate: 0 of 217, PASS (E39). 53 names make a claim.
  - Production v9 names (`cluster_name_measures`): 23 differ from their first output; sibling repeats 4; distinct share 0.991 (4 names repeat: two of them broad and sub, two between siblings); brand words 8, era words 24, country words 40.
- **Reading:** feeding the false claim back fixes most cases. A code repair is the last resort and gives bland names ("Drama Films", "Romance Comedies"), which are true but say little. Descriptions are not checked and still say "in Italy and beyond" or "in Indian cinema".
- **Threats:** the claim check's lexicon (F46); no labels on v9's names, so the reported fit (raw judge 0.912) is uncalibrated; one run.

### F49. On the 200 label sentences judge v3 rejects 80 that the user accepts; in a random 5 of them the judge is right: each sentence states for "both" a genre or tone the evidence gives for one film

- **Status:** open (2026-12-27).
- **Evidence:** E41 (`judge_human_agreement` 0.585; human labels 200 `y`; judge 117 supported, 80 unsupported, 3 no verdict; runs `judge_reason-qwen3_8b-20261226-160751.jsonl` and `…-161402.jsonl`). The judge's `unsupported_claims` are almost all "Both films are <genre> with <tone>" claims. Random 5 rejects (seed 3) read against their evidence: Pink Panther 2 / Diabolik (A's genre and tone stated for both), When Marnie Was There / A Silent Voice (A's tone for both), Wimbledon / The Dink ("both romantic comedies"; B is a sports comedy), The Suicide Squad / Venom: The Last Dance (A's style line for both; B's is "American Comic Book"), The Banshees of Inisherin / Father Mother Sister Brother (A's tones for both). 5 of 5 are unsupported under the both-films rule.
- **Reading:** reason v4 (the label set's source) often copies film A's premise genre and tone and says "both". The judge catches this; the user's all-`y` pass did not. The production reasons are v7, which has the line checks (E31), so the share there may differ.
- **Threats:** 5 is a small sample; one reader (Claude) checked them; the judge's verdicts were seen before any relabel, so a relabel by the user is no longer blind to these 5 pairs.

### F50. Judge v3 against Claude's labels of the 200: agreement 0.870, with 18 false rejects (mostly near-synonyms: "historical romance" for "period drama, romance") and 5 false accepts (one film's tone said of both)

- **Status:** open (2026-12-27).
- **Evidence:** E42. Labels: Claude, 131 `y`, 69 `n` (`data/labels/reason_labels_ai_claude_export.csv`). Judge: the two v3 runs of benchmarks 2026-12-26. Every disagreement is listed with the judge's `unsupported_claims` and Claude's note in E42's reading.
- **Reading:** judge v3 reads wording more strictly than the label rule ("form, not meaning"): it rejects close paraphrases and, in a few cases, claims that the evidence states for both films. It misses a one-film tone in a long list of tones about 1 time in 14 (5 of 69). The gate's 0.90 is out of reach by 6 rows (174 of 200 → 180 needed).
- **Options (not yet chosen):** a judge_reason v4 that accepts same-meaning wording and states the both-films rule. It would have to be scored on a fresh label set, since tuning on these 200 would turn them into training data. Or a spec decision on the check.
- **Threats:** one AI rater; the borderline calls in E42 move the score by several points; "human" labels in the spec's sense do not exist yet.

### F51. Judge v4 (same-meaning wording allowed, both-films rule stated, reasoning on) agrees 0.975 on fresh production sentences; on the old set it cuts false rejects from 18 to 13 at the cost of 1 more false accept

- **Status:** provisional (2026-12-27).
- **Evidence:** E43; benchmarks 2026-12-27. Fresh set: 200 valid, 0 false accepts (of 4), 5 false rejects (of 196). Old set: false rejects 18 → 13, false accepts 5 → 6, valid 197 → 198.
- **Reading:** rules in the prompt work here, unlike v2 (F26), probably because reasoning is on. The remaining false rejects treat a genre or theme as a setting. On production sentences (shared-only evidence, reason v7) the judge's job is easy, and most of the value of the check is not rejecting good sentences.
- **Threats:** one sampling each; Claude labels; 4 negatives in the fresh set; the old set was seen while writing v4.
- Update (2026-12-27, E44): on the fixed 1,000 production reasons v4 gives `reason_faithfulness` 0.958 (v3: 0.954); the two agree on 971 verdicts (v4 newly accepts 16, newly rejects 13). The flips were not read.

## Threats to validity

- **T1. Small samples:** 100 items per run. A count of 19 in 100 has a 95% interval of about 12–28.
- **T2. Few repeat runs, no fixed seed:** Ollama's `seed` option is not set, and batching 4 parallel requests may itself be nondeterministic. Only llama v5 has repeats (F9); every other setting was run once.
- **T3. Unvalidated proxies:** every quality measure is a regex or word-overlap heuristic written by the person comparing the models. The generic-filler list was drawn from qwen's own outputs, so it favours llama. Human labels and an LLM judge (milestone 5) are needed before these numbers support quality claims.
- **T4. Asymmetric prompt tuning:** prompt versions v3–v5 were tuned on llama only. qwen was rerun on the final v5 (F6), but not on v3 or v4, and with one run only.
- **T5. Not blinded:** by-eye judgments (F3, F6) were made knowing which model wrote each output.
- **T6. Quantization:** both models run as Q4_K_M. Results may differ at higher precision or with other builds of the same model.
- **T7. Input truncation:** plots are cut to 900 words and Reception sections to 600 words, so the model never sees the end of long sections.
- **T8. Language and source:** English Wikipedia only. Films with short or missing Reception sections (1,454 of 10,000) get no summary at all.

- **T9. Prompt examples overlap the test set:** the `premise` prompt's examples ("a man relives the same day", "first-contact sci-fi", "slow-burn") describe spot-check titles (Groundhog Day, Arrival). Gains on those titles must be read with that in mind; titles the examples don't describe are the fairer test.
- **T11. Premise lines still carry nationality and war words:** premise v2 forbids them, yet 7 of 50 spot-check and 6 of 100 random answers use one (F13). Some are the premise itself ("Nazi" in Schindler's List, "Black" in Get Out); most are leaks ("Brazilian slum", "Scottish clan leader", "Russian coup"). Places not on the measure's list ("Texas", "U.S. submarine") get through too, so the count understates it. Accepted for now by the user's decision (2026-12-21). A gain for B5 or B6 could partly come from country matching, so check `same_country_share` against B3 before crediting the premise.
- **T12. Style is mostly a country label, and co-rating may reward country:** 91% of v3 styles name a country or region (F14). B7's co-rating gain comes with a 3.6-point rise in same-country share, and MovieLens users may co-rate films of one country, as they co-rate films of one period (eval-runs E9). No country-matched baseline exists yet to separate the two.
- **T13. The name judge is calibrated against one blanket human verdict:** the 60 cluster-name labels (eval-runs E27) are one "all fit" decision by the user, not 60 separate judgements; the calibrated fit (1.0, low 0.907) inherits the user's bar for a fitting name.
- **T10. The LLM knows famous films:** prompts pass the title, so llama can draw on what it learned about the film, not only the given text. That helps product quality but means premise and theme quality on famous films overstates quality on obscure ones.

## Open questions and planned experiments

| # | Question | Experiment | Milestone |
| --- | --- | --- | --- |
| Q1 | How large is run-to-run noise? | Done 2026-12-20: 4 runs of llama v5 (F9). Next: repeats of v2, to settle F7 | 3 |
| Q2 | Does qwen catch up on the v5 prompt? | Done 2026-12-20: no (F6) | 3 |
| Q3 | What do the LLM themes add to similarity? (F5) | Variant A with themes weight 0, leave-one-out | 3 |
| Q4 | Would merging synonyms help the themes block? (F4) | Merge list or theme embeddings; compare co-rating | after 3 |
| Q5 | Does the reception summary help the movie-document embedding? | Variant B with and without the "Critics:" line | 3 |
| Q6 | Do the proxies agree with people? (T3) | Human labels on the 100 v5 summaries; correlation with each proxy | 5 |
| Q7 | How faithful are the summaries, as an LLM judge sees them? | `judge_reason`-style judge for summaries, calibrated on Q6's labels | 5 |
| Q8 | Does an LLM premise line (kind, premise, tone, structure) fix the lists that miss premise and tone? (eval-runs E9) | `premise` job; B5 (premise first in the document) and B6 (premise as its own block) against B3; spot-check | 3; partly answered 2026-12-21 (eval-runs E10): by eye yes for Arrival, Pulp Fiction, Mad Max, Groundhog Day; co-rating falls against B3; the user's spot-check decides. Answered for B6 2026-12-21 (E11): yes, about 34 of 47 lists right, the best so far, at the cost of film movement and origin |
| Q9 | How stable is the faithfulness pass (E31: 967, 3 above the line)? | Rejudge the same 1,000 sentences (judge noise), and rewrite the sentences of 200 sample pairs with the writer again (writer noise) | 5 |
| Q10 | Should a kind count as a genre or theme in the mixed-line check? (F34, E31) | Allow it: about 100 more pairs keep a sentence; measure judged support on the fixed sample | 5 |

## Appendix A: prompt versions

Only the instruction lines changed between versions; the header (except `version`, and `model` for themes) and the input block stayed the same. Fingerprints are from `moviegraph prompts`.

**themes**

| Version | Fingerprint | Change |
| --- | --- | --- |
| v1 | `399e8ead552505eb` | Scaffold; `model: summary_model` |
| v2 | `4c22dc7fa6f91fe6` | `model: themes_model`; text unchanged. Used for the full run |

**reception_summary.** Header: temperature 0.2, `max_tokens` 160, inputs `title`, `year`, `reception_text`; text output. Every version begins:

```
Below is the Reception section of the Wikipedia article for the film {{ title }} ({{ year }}).

{{ reception_text }}

```

| Version | Fingerprint | Instruction lines |
| --- | --- | --- |
| v1 | (not benchmarked) | Summarize in about 80 words what critics said about the film's tone, pacing, themes and style. / Ignore box-office numbers, awards lists and release dates. / Use only what the text says. Do not name critics or publications. |
| v2 | `97a9cfedce09da6e` | Summarize in about 80 words what critics said about the film's tone, pacing, themes and style. / Ignore box-office numbers, ratings, awards lists and release dates. / Use only what the text says. Do not name critics or publications. / Answer with the summary only, as one paragraph, with no heading or introduction. |
| v3 | `a55fe80417bda281` | As v2, with the third line: Use only what the text says: leave out any of these the text does not mention. Do not name critics or publications. |
| v4 | `4396ff90ea3882ff` | As v2, with the third line: Use only what the text says. If it says nothing about one of these, skip it without remarking on it. Do not name critics or publications. |
| v5 | `79970d740c9509c8` | In about 80 words, describe the film as critics saw it: its tone, pacing, themes and style, as far as the text discusses them. / Ignore box-office numbers, ratings, awards lists and release dates. / Use only what the text says. Do not name critics or publications. / Answer with the summary only, as one paragraph, with no heading or introduction. |

v2–v4 were never committed to git; this table is their only record. v5 is in `pipeline/src/moviegraph/llm/prompts/reception_summary.md`.

**premise** (added 2026-12-21; v1 benchmarked, F12; v2 benchmarked and run in full, F13; v3 benchmarked and run in full, F14; v4 benchmarked, F15; v5 benchmarked, F16). Header: `model: premise_model` (llama3.1:latest), temperature 0.1, `max_tokens` 120, inputs `title`, `plot` (cut to 800 words), `critics` (the reception summary, or "(no critics' summary)"); JSON output with `premise`, `kind`, `tone`, `structure`. Postprocess joined them as "<Kind>. <Premise>. Tone: <tone>. Told as: <structure>." in both benchmarks. From the v2 full run on, it joins only "<Kind>. <Premise>. Tone: <tone>." (F13), with no prompt change.

| Version | Fingerprint | Text |
| --- | --- | --- |
| v1 | `7ee725b57d6fcee1` | Read the plot of the film {{ title }}, and what critics said about it. / Plot: {{ plot }} / Critics: {{ critics }} / Describe the film so it can be matched with films that share its premise, kind, tone and structure. / - premise: the core situation or hook in one sentence of at most 20 words, such as "a man relives the same day until he changes". / - kind: 2 to 5 words naming the specific kind of film, such as "time-loop comedy", "first-contact sci-fi", "heist thriller". / - tone: 2 to 4 adjectives, such as "melancholy, slow-burn, cerebral". / - structure: 1 to 4 words on how the story is told, such as "linear", "nonlinear ensemble", "frame story". / Do not name characters, actors, directors, places, countries, nationalities, ethnicities or years. / Answer with JSON only: {"premise": "...", "kind": "...", "tone": "...", "structure": "..."} |
| v2 | `8b011005502dc321` | As v1, with new examples and rules: premise "a retired thief agrees to one last job"; kind "heist thriller", "survival drama", "body-swap comedy"; tone "tense, wry, bleak"; structure: "linear" if the story is told in order; use another term only when it clearly applies: "nonlinear" (scenes shown out of chronological order), "frame story", "parallel storylines", "anthology", "real time". / Do not name characters, actors, directors, places, countries, nationalities, ethnicities, wars or years: write "a soldier", not "a German soldier". |
| v3 | `262333ea00e1c6fc` | As v2, but `structure` is replaced by `style`, and the intro reads "…share its premise, kind, tone and style". / - style: the film movement, school or national film tradition the film clearly belongs to, in 2 to 5 words, such as "Dogme 95", "British kitchen-sink realism", "Hong Kong wuxia". Write "none" if it belongs to no distinct movement or tradition; most mainstream films belong to none. / In premise, kind and tone, do not name characters, actors, directors, places, countries, nationalities, ethnicities, wars or years: write "a soldier", not "a German soldier". Only style may name a country or a period, and only as part of a film tradition. / Never use the film's title or words from it. / Answer with JSON only: {"premise": "...", "kind": "...", "tone": "...", "style": "..."}. Postprocess: "<Kind>. <Premise>. Tone: <tone>. Style: <style>.", with no Style part when the answer is "none". Style examples chosen to describe no spot-check film (T9). |
| v4 | `17a6537c3d10e9e3` | As v3, with one sentence added to the kind line: "If the film is a comedy or mainly comic, kind must say what kind of comedy it is, using one of: satire, parody, slapstick, deadpan, absurdist, black comedy, screwball, romantic comedy, farce, cringe comedy." |
| v5 | `bc0b951adfc97826` | As v4, but the kind line reads: "- kind: 2 to 6 words naming the specific kind of film by what it is about, such as "heist thriller", "survival drama". If the film is a comedy or mainly comic, kind must name both what it is about and what kind of comedy it is, using one of: satire, parody, slapstick, deadpan, absurdist, black comedy, screwball, romantic comedy, farce, cringe comedy." The "body-swap comedy" example is gone |

The examples in v1 name Groundhog Day's premise and Arrival's kind, two of the spot-check titles it is meant to fix. If those two improve most, part of it may be the examples rather than the method (threat T9). The v1 benchmark confirmed it (F12), so v1 was never used for a full run.

**cluster_name** (added 2026-12-23, step 4; v1 is the scaffold prompt, unchanged, first benchmarked in step 4). Header: `model: summary_model` (llama3.1:latest), temperature 0.3, `max_tokens` 80, inputs `top_themes`, `top_genres`, `titles`; JSON output (`name` 3–60 characters, `description` 10–200). Inputs are built by `llm/jobs/cluster_names.py`: 10 themes by TF-IDF (document frequency over films), the 3 most common genres with their share, the 10 most popular core members.

| Version | Fingerprint | Text |
| --- | --- | --- |
| v1 | `0e91b1de5fe99910` | These films were grouped together by similarity. / Most common themes: {{ top_themes }} / Most common genres: {{ top_genres }} / Most popular titles: {{ titles }} / Give the group a name of 2 to 5 words a film fan would recognize, like "90s neo-noir crime", and a one-line description of at most 20 words. / Answer with JSON only: {"name": "...", "description": "..."} |

| v2 | `9eefb7f930efc730` | Inputs add `parent_name`, `siblings` (empty for broad clusters). After the titles, only when `parent_name` is set: This group is part of a larger group named "{{ parent_name }}". The other groups inside it, by their most popular titles: / {{ siblings }} (one line per sibling: "- " and its 3 most popular titles). After the name line, always: Name a franchise, studio or film industry only if every title above belongs to it. Do not call the group an anthology unless the films are anthologies. Then, only when `parent_name` is set: The name must say what sets this group apart from the other groups inside "{{ parent_name }}" and must not repeat the name "{{ parent_name }}". |

| v3 | `8f45f462fc4a58cc` | Inputs `top_themes`, `top_genres`, `titles`, `parent_name` (no siblings). v1's text, plus: after the titles, only when `parent_name` is set: This group is part of a larger group named "{{ parent_name }}". After the name line: The name must fit most of the titles above, not just the first few: name a decade, franchise, studio, country or film industry only if most of the titles share it (their years are given). Then, only when `parent_name` is set: Do not repeat the name "{{ parent_name }}". Benchmarked only (F19). |

| v4 | `f34ed8ce99dafd23` | Inputs as v3. v1's text unchanged (a broad cluster's prompt is identical to v1's), plus, only when `parent_name` is set: after the titles, This group is part of a larger group named "{{ parent_name }}". and after the name line, Do not repeat the name "{{ parent_name }}". No rule lines. Written 2026-12-24 to isolate the one change that helped in v2 and v3 (same-as-parent 4 → 0, F19). |
| v5 | `1473c92196181dab` | Written 2026-12-25 after the challenge to the v4 name labels (eval-runs E27, "Challenged"): names too specific (franchise, studio, country, movement on part of the cluster). Inputs add `top_countries` (the 3 most common production countries, P495, with their share of members) and `series` (each series, P179, held by 2+ of the 10 titles, as "<series> (k of 10)", or "none"). Text: These films were grouped together by similarity. / Most common themes: {{ top_themes }} / Most common genres: {{ top_genres }} / Most common countries: {{ top_countries }} / Series among the titles: {{ series }} / Most popular titles: {{ titles }} / [parent lines as v4] / Give the group a name of 2 to 5 words that fits at least 8 of the 10 titles, like "Gritty crime thrillers", and a one-line description of at most 20 words that is true of most of them. / [Do not repeat … as v4] / Answer with JSON only: {"name": "...", "description": "..."}. The decade example ("90s neo-noir crime", a possible prime, F19) is replaced, and no category list is added (F19). Known gap: no language field, so the Bollywood/Tamil/Telugu/Malayalam case (all India) is not visible |
| v6 | `d61470097baa9ac3` | Written 2026-12-25 for the repeats v5 doubled (F36). v5's text plus one line after the parent line, only when `taken` is set: These names are already used by other groups, so choose a different one: {{ taken }}. Inputs add `taken` (empty on first naming, so a first prompt renders as v5's). `llm/jobs/cluster_names.py` sets it after every cluster has a name: clusters with equal names (case and punctuation ignored) keep one (a broad cluster first, then the most popular), and each other one gets a second item "<item id>:dedupe:<hash>" with `taken` = the duplicated name, its siblings' names and its parent's name. Its output is the published name; the first output stays as `base_name`. One regeneration only. Dry run on v5's names: 10 items |
| v7 | `d84d2a526bc38923` | Written 2026-12-26 for the causes of the 30 `n` labels on v6 (story subjects too narrow, movements, "Classics", industry and franchise claims; eval-runs E34), after three stricter judges failed (F38, F41). Inputs as v6, but each theme carries its share of members, "survival (30%)" (`cluster_names.theme_shares`). Text: These films were grouped together by similarity. / Most common themes, with the share of the group's films that have each: {{ top_themes }} / [genres, countries, series, titles, parent lines as v6] / Give the group a name of 2 to 5 words, like "Gritty crime thrillers", and a one-line description of at most 20 words. / Every word of the name and the description must be true of at least 8 of the 10 titles. A theme, genre or country held by less than 80% of the films is not shared by the group, so name a broader kind that the titles do share. Name a franchise, film industry, film movement or period only if at least 8 of the 10 titles belong to it. / [Do not repeat …, taken line as v6] / Answer with JSON only: {"name": "...", "description": "..."}. Risk: the last sentence lists categories, as v2 and v3 did, and v3's list primed decades and countries (F19); the benchmark checks era and brand words. Benchmarked on the 53 labelled clusters: "American" 3 → 20, era words 5 → 11; not run in full (F42) |
| v8 | `1fd9b72971bcf5c2` | Written 2026-12-26 to isolate v7's one input change. v6's text with one line changed: "Most common themes, with the share of the group's films that have each: {{ top_themes }}", and the themes rendered as "theme (NN%)" (`cluster_names.theme_shares`, used for versions in `SHARE_VERSIONS`). No rule sentence. Benchmarked on the 53 labelled clusters: little change from v6 (F43); not run in full; prompt file restored to v6 the same day |
| v9 | `181b027a5cbfa466` | Written 2026-12-26 for the gate's membership-claim check (spec Decisions 2026-12-26, F46). v6's text, with inputs `rejected` and `rejected_name` and one line after the `taken` line, only when `rejected` is set: An earlier name for this group was "{{ rejected_name }}", but it says something untrue of the titles: {{ rejected }}. Choose a name without it. `rejected` lists each false claim of the base name as '"bollywood" fits 1 of the 10 titles'. It is set in the same regeneration round as `taken` (one item "<id>:dedupe:<hash>" per cluster; ids unchanged for duplicates without a false claim). With `cluster_names.check` (retry once if the new name keeps a rejected word). Themes shown bare, as v6 |

 v1 is the scaffold prompt, unchanged). Header: `model: judge_model` (`qwen3:8b`, `think: false`), temperature 0.0, `max_tokens` 100, inputs `name`, `description`, `titles`; JSON output (`fits` boolean, `reason` up to 200 characters).

| Version | Fingerprint | Text |
| --- | --- | --- |
| v1 | `9c89c548c299c33f` | A group of films was named "{{ name }}" ({{ description }}). / The group's most popular films: {{ titles }} / Does the name fit most of these films? Answer with JSON only: / {"fits": true or false, "reason": "one short sentence"} |
| v2 | `74ad34d664e17780` | Benchmark only, not used (F38). Written 2026-12-25 for the written label rule (eval-runs E34). `max_tokens` 4096, reasoning on (`think: true` via `prompt_options`, removed again). A group of films was named "{{ name }}" ({{ description }}). / The group's 10 most popular films: {{ titles }} / Check the name and the description against each film in turn. A film fits only if they are true of it: a franchise, studio, country, language, film industry, era, movement or kind of story they name must hold for that film. / Count the films that fit, and give the word or phrase in the name or description that is false for 3 or more of the films, or "" if there is none. The name fits the group only if at least 8 of the 10 films fit and nothing in it is false. / Answer with JSON only: {"titles_fitting": 0 to 10, "false_part": "...", "fits": true or false, "reason": "one short sentence"} |
| v3 | `09118ed529cf0406` | 2026-12-25. Reasoning off, `max_tokens` 600. v2's first three lines, then: Answer with JSON only, one entry per film in the order given: {"films": [{"title": "...", "fits": true or false}], "false_part": "the word or phrase in the name or description that is false for 3 or more of the films, or \"\"", "reason": "one short sentence"}. `postprocess` counts the films: fits only if at least 8 of 10 do; a list that is not 10 long is rejected and retried |
| v4 | `bea20dd548b08a5e` | 2026-12-25. v2's text unchanged, `max_tokens` 7000, run with `think: true` and `num_ctx` 8192 for this prompt only (`models.yaml` `llm.prompt_options`; the client puts `num_ctx` into the model options). `postprocess` also requires `titles_fitting` >= 8. Benchmark on 8 names: 7 valid (F40); on the 53 labels agreement 0.620 against v1's 0.720, not kept; v1 restored 2026-12-26 (F41) |

**reason** (added 2026-12-24, step 5). Header: `model: reasons_model` (not chosen yet), temperature 0.2, `max_tokens` 60; text output. The evidence is built by `similarity/evidence.py` and rendered as plain lines: both titles and years, "Strongest signals" (the two strongest block kinds, as labels), the two premise lines or styles behind a premise or style block, then shared genres, shared themes and shared people with their role ("none" when empty).

| Version | Fingerprint | Text |
| --- | --- | --- |
| v1 | (never run) | Scaffold. Inputs `title_a`, `title_b`, `top_blocks`, `shared_themes`, `shared_people`. You explain why two films are similar, using ONLY the facts below. / Film A: {{ title_a }} / Film B: {{ title_b }} / Strongest shared signals: {{ top_blocks }} / Shared themes: {{ shared_themes }} / Shared people: {{ shared_people }} / Write one sentence of at most 25 words. Do not mention anything not listed above. |
| v2 | `b2458fc5d89d8aa5` | Inputs `evidence` (the rendered lines). You explain why two films are similar, using ONLY the facts below. / {{ evidence }} / Write one sentence of at most 25 words about what the two films share, for example "Both are patient heist dramas built on a cat-and-mouse game between a cop and a thief." / Use only facts listed above. Do not add plot details, people, places, awards or praise that are not listed. Do not repeat the words "strongest signals". / Answer with the sentence only. The example is the spec's and describes Heat, a spot-check title (threat T9). The evidence had a line "Strongest signals: <label>; <label>". Benchmarked (F21). |
| v8 | `84e601908ca49765` | Benchmark only, not used (F32). Evidence lines renamed: "Shared kind/style/tone/genres/themes" became "Both films' kind/…", and "Shared people" became "People in both films". The last instruction line was replaced by two: 'Say "both" only about what both films' lines state or a "Both films'" line lists. Describe what kind of films they are only with the words in "Both films' kind", "Both films' style" and "Both films' genres"; otherwise call them films. Keep genres, themes and tone apart: do not call a theme a genre.' and 'Do not repeat the line names; say what is shared in plain words.' |
| v7 | `4f85084ef3ae178a` | Instruction lines now read: 'Use only facts listed above. Do not add plot details, people, places, awards, praise, or a focus, purpose or effect that is not listed.' and 'Say "both" only about what both films' lines state or a "Shared" line lists; describe what kind of films they are only with the words in "Shared kind", "Shared style" and "Shared genres".' The evidence changed: the per-film "Style of A/B" lines are replaced by one line "Shared style: <A's style words that B's style has>" (or "none") (`evidence.shared_kind` reused; each film's style kept in `styles`). With a shared style counted, 125 of 40,303 pairs share nothing (v6: 599) (F30). Benchmarked: judged support 0.935 (F31). |
| v6 | `0d1a9a931836acc5` | Last instruction line now reads: 'Say "both" only about what both films' lines state or a "Shared" line lists; describe what kind of films they are only with the words in "Shared kind" and "Shared genres".' (v4–v5: 'Say "both" only about what both films' lines state; a kind or tone that only one film's premise has is not shared.') The evidence changed: premise lines lose their kind ("Sci-fi survival drama."), and a line "Shared kind: <A's kind words that B's kind has>" (or "none") comes before the shared tone (`evidence.split_kind`, `shared_kind`). Pairs that share no kind, tone, genre, theme or person get no item (`has_shared`; 599 of 40,303). Other lines as v5 (eval-runs E28). |
| v5 | `e4dad275b93e006c` | Text as v4. The evidence changed: premise lines lose their "Tone:" part, and a line "Shared tone: <words both premise lines have>" (or "none") comes before the shared genres (`evidence.split_tone`). Benchmarked (F27). |
| v4 | `42096af50268e874` | As v3, plus a line after "Use only facts…": Say "both" only about what both films' lines state; a kind or tone that only one film's premise has is not shared. Benchmarked (F24). |
| v3 | `d9223860ea76f6ee` | As v2 without "Do not repeat the words \"strongest signals\"." The evidence no longer has the "Strongest signals" line (`evidence.render`); the top blocks still choose which premise and style lines appear. |

**judge_reason** (added 2026-12-24, step 5; v1 is the scaffold prompt, unchanged). `model: judge_model` (qwen3:8b, `think: false`), temperature 0.0; inputs `evidence` (the text the writer saw, `evidence.render`), `sentence`; JSON output (`supported`, `unsupported_claims`).

| Version | Fingerprint | Text |
| --- | --- | --- |
| v1 | `b115cd46f4f7b79c` | `max_tokens` 120. You check whether a sentence is fully supported by the evidence. / Evidence: / {{ evidence }} / Sentence: / {{ sentence }} / A claim is supported only if the evidence states it. General words like "both" or "similar" are fine. / List every claim that is not supported. / Answer with JSON only: {"supported": true or false, "unsupported_claims": ["..."]} |
| v3 | `ed877fab034006da` | v1's text, `max_tokens` 4096 (reasoning used the whole 2048 on 9 of 200 items, F28). Runs with `think: true` from `models.yaml` `llm.prompt_options` (spec Decisions 2026-12-24). The working judge. |
| v2 | `a0f3e93f53f9ae42` | `max_tokens` 200. You check whether a sentence about two films is fully supported by the evidence. / Evidence / Sentence as v1. / Split the sentence into its separate claims and check each one against the evidence: / - A claim that both films share something holds only if the evidence gives it for both films. A genre, kind, tone word, style or plot detail that the evidence gives for only one film is not shared. / - Shared genres, shared themes and shared people hold for both films. / - The same word or a plain rewording of it is fine; a different description is not. / - General words like "both" or "similar" are fine. / List every claim that is not supported. / Answer with JSON only (as v1). Not adopted (F26). |
| v4 | `3051ea8e6b0dedcc` | `max_tokens` 4096, `think: true` (as v3). You check whether a sentence about two films (Film A and Film B) is fully supported by the evidence. / Evidence / Sentence as v1. / Rules: / - A claim is supported if the evidence states it, in the same or other words with the same meaning. Different word forms, singular or plural, word order, and close synonyms are fine (for example "thrillers" for "thriller", "Korean" for "South Korean", "light-hearted" for "lighthearted"). / - A claim the sentence makes about both films needs evidence for both films. A "Shared ..." line holds for both films. A line about one film (for example "Premise of A", "Style of B") holds only for that film. / - A claim that adds a detail no line states (a genre, tone, setting, person or event) is not supported, even if it is likely true. / - Linking words like "both", "share", "similar", "explore" or "feature" are not claims on their own. / List every claim that is not supported. If every claim is supported, the list is empty. / Answer with JSON only (as v1). Written 2026-12-27 after E42/F50 (v3 rejects near-synonyms); like v2's rules, but with reasoning on. Scored on a fresh label set (E43). |

## Appendix B: evidence index

Benchmark run files in `data/llm/benchmarks/` (local only):

| File | Prompt | Model | Used in |
| --- | --- | --- | --- |
| `themes-llama3.1_latest-20261220-105724.jsonl` | themes v1 | llama3.1 | F3 |
| `themes-qwen3_8b-20261220-105848.jsonl` | themes v1 | qwen3 | F3 |
| `reception_summary-llama3.1_latest-20261220-145959.jsonl` | reception_summary v2 | llama3.1 | F6, F7 |
| `reception_summary-qwen3_8b-20261220-150114.jsonl` | reception_summary v2 | qwen3 | F6 |
| `reception_summary-llama3.1_latest-20261220-150258.jsonl` | reception_summary v3 | llama3.1 | F7 (hand check) |
| `reception_summary-llama3.1_latest-20261220-150425.jsonl` | reception_summary v4 | llama3.1 | F7 |
| `reception_summary-llama3.1_latest-20261220-150559.jsonl` | reception_summary v5 | llama3.1 | F7, F8, F9 (run 1) |
| `reception_summary-llama3.1_latest-20261220-152658.jsonl` | reception_summary v5 | llama3.1 | F9 (run 2) |
| `reception_summary-llama3.1_latest-20261220-152803.jsonl` | reception_summary v5 | llama3.1 | F9 (run 3) |
| `reception_summary-llama3.1_latest-20261220-152907.jsonl` | reception_summary v5 | llama3.1 | F9 (run 4) |
| `reception_summary-qwen3_8b-20261220-153022.jsonl` | reception_summary v5 | qwen3 | F6 |
| `premise-spotcheck-llama3.1_latest-20261221-093945.jsonl` | premise v1 (50 spot-check films) | llama3.1 | F12 |
| `premise-llama3.1_latest-20261221-094102.jsonl` | premise v1 (100 random, seed 0) | llama3.1 | F12 |
| `premise-spotcheck-llama3.1_latest-20261221-131109.jsonl` | premise v2 (50 spot-check films) | llama3.1 | F13 |
| `premise-llama3.1_latest-20261221-131221.jsonl` | premise v2 (100 random, seed 0) | llama3.1 | F13 |
| `premise-spotcheck-llama3.1_latest-20261221-165456.jsonl` | premise v3 (50 spot-check films) | llama3.1 | F14 |
| `premise-llama3.1_latest-20261221-165609.jsonl` | premise v3 (100 random, seed 0) | llama3.1 | F14 |
| `premise-spotcheck-llama3.1_latest-20261221-205524.jsonl` | premise v4 (50 spot-check films) | llama3.1 | F15 |
| `premise-llama3.1_latest-20261221-205634.jsonl` | premise v4 (100 random, seed 0) | llama3.1 | F15 |
| `premise-spotcheck-llama3.1_latest-20261222-080827.jsonl` | premise v5 (50 spot-check films) | llama3.1 | F16 |
| `premise-llama3.1_latest-20261222-080938.jsonl` | premise v5 (100 random, seed 0) | llama3.1 | F16 |
| `cluster_name-llama3.1_latest-20261223-091244.jsonl` | cluster_name v1 | llama3.1 | F17 |
| `cluster_name-llama3.1_latest-20261223-093715.jsonl` | cluster_name v2 | llama3.1 | F18 |
| `cluster_name-llama3.1_latest-20261223-104805.jsonl` | cluster_name v3 | llama3.1 | F19 |
| `cluster_name-llama3.1_latest-20261224-074111.jsonl` | cluster_name v4 | llama3.1 | F20 |
| `data/clusters/llm_embedding_style_blend/names.parquet` (production, queue fingerprint `91f87a489c8a3d55`), `name_fit.parquet` | cluster_name v5, all 217 items; judge v1 | llama3.1; qwen3 | F36 |
| `data/clusters/llm_embedding_style_blend/names.parquet` (production, queue fingerprint `4f242e97b429f66a`), `name_fit.parquet` | cluster_name v6, 217 items + 8 regenerations; judge v1 | llama3.1; qwen3 | F37 |
| `judge_cluster_name-qwen3_8b-20261225-210057.jsonl` | judge_cluster_name v2 (reasoning on), 8 random v6 names | qwen3 (`think: true`) | F38 |
| `judge_cluster_name-qwen3_8b-20261225-210151.jsonl` | judge_cluster_name v3, the same 8 names | qwen3 | F38 |
| `judge_cluster_name-qwen3_8b-20261225-212117.jsonl` | judge_cluster_name v4 (reasoning on, `num_ctx` 8192), the same 8 names | qwen3 (`think: true`) | F40 |
| `judge_cluster_name-qwen3_8b-20261226-080411.jsonl` | judge_cluster_name v4, the 53 labelled v6 names (`--source evals/datasets/cluster_name_labels.csv`) | qwen3 (`think: true`, `num_ctx` 8192) | F41 |
| `cluster_name-llama3.1_latest-20261226-084004.jsonl` | cluster_name v7, the 53 labelled clusters (`--source evals/datasets/cluster_name_labels.csv`) | llama3.1 | F42 |
| `cluster_name-llama3.1_latest-20261226-084914.jsonl` | cluster_name v8, the 53 labelled clusters | llama3.1 | F43 |
| `cluster_name-llama3.1_latest-20261226-110717.jsonl` | cluster_name v9, the 14 clusters whose cached first name has a false claim (`--source claims`) | llama3.1 | F47 |
| `data/clusters/llm_embedding_style_blend/names.parquet` (production, queue fingerprint `aef2994730c11401`), `name_fit.parquet` | cluster_name v9, 217 items + 26 renames + 1 recheck; 2 repaired by code; judge v1 | llama3.1; qwen3 | F48 |
| `data/clusters/llm_embedding_style_blend/name_fit.parquet` (queue fingerprint `6bab78571b57d260`; log `data/logs/llm-judge_cluster_name-20261225-210159.log`) | judge_cluster_name v3 on all 217 v6 names | qwen3 | F38, E35 |
| `reason-llama3.1_latest-20261224-111953.jsonl` | reason v2 | llama3.1 | F21 |
| `reason-llama3.1_latest-20261224-112302.jsonl` | reason v3 | llama3.1 | F22 |
| `judge_reason-qwen3_8b-20261224-115012.jsonl` | judge_reason v1 on reason v3 | qwen3 | F23 |
| `reason-llama3.1_latest-20261224-115604.jsonl` | reason v4 | llama3.1 | F24 |
| `judge_reason-qwen3_8b-20261224-115627.jsonl` | judge_reason v1 on reason v4 | qwen3 | F24 |
| `reason-llama3.1_latest-20261224-115848.jsonl` | reason v4, seed 1 | llama3.1 | F24; `reason_labels.csv` |
| `judge_reason-qwen3_8b-20261224-115912.jsonl` | judge_reason v1 on reason v4, seed 1 | qwen3 | F24 |
| `judge_reason-qwen3_8b-20261224-120906.jsonl` | judge_reason v2 on reason v4, seed 0 | qwen3 | F26 |
| `judge_reason-qwen3_8b-20261224-120929.jsonl` | judge_reason v2 on reason v4, seed 1 | qwen3 | F26 |
| `reason-llama3.1_latest-20261224-121507.jsonl` | reason v5, seed 0 | llama3.1 | F27 |
| `reason-llama3.1_latest-20261224-121559.jsonl` | reason v5, seed 1 | llama3.1 | F27 |
| `judge_reason-qwen3_8b-20261224-121531.jsonl` | judge_reason v1 on reason v5, seed 0 | qwen3 | F27 |
| `judge_reason-qwen3_8b-20261224-121624.jsonl` | judge_reason v1 on reason v5, seed 1 | qwen3 | F27 |
| `judge_reason-qwen3_8b-think-20261224-123650.jsonl` | judge_reason v1, reasoning on, on reason v4 seed 0 | qwen3 (`think: true`) | F28 |
| `judge_reason-qwen3_8b-think-20261224-130343.jsonl` | judge_reason v1, reasoning on, on reason v4 seed 1 | qwen3 (`think: true`) | F28 |
| `data/llm/reasons.parquet` (production, queue fingerprint `9ecd85395220ef57`; replaced by the v7 run, F33; the v5 sentences stay in `data/llm/queue.db`) | reason v5, all 40,303 pairs | llama3.1 | F29 |
| `reason-llama3.1_latest-20261224-185841.jsonl` | reason v6, seed 0 | llama3.1 | F30 |
| `reason-llama3.1_latest-20261224-185901.jsonl` | reason v6, seed 1 | llama3.1 | F30 |
| `judge_reason-qwen3_8b-20261224-190313.jsonl` | judge_reason v3 (reasoning on) on reason v6, seed 0 | qwen3 (`think: true`) | F30 |
| `judge_reason-qwen3_8b-20261224-190704.jsonl` | judge_reason v3 (reasoning on) on reason v6, seed 1 | qwen3 (`think: true`) | F30 |
| `judge_reason-qwen3_8b-20261224-191154.jsonl` | judge_reason v3 (reasoning on) on reason v5, seed 0 | qwen3 (`think: true`) | F30 |
| `judge_reason-qwen3_8b-20261224-191630.jsonl` | judge_reason v3 (reasoning on) on reason v5, seed 1 | qwen3 (`think: true`) | F30 |
| `reason-llama3.1_latest-20261224-194237.jsonl` | reason v7, seed 0 | llama3.1 | F31 |
| `reason-llama3.1_latest-20261224-194259.jsonl` | reason v7, seed 1 | llama3.1 | F31 |
| `judge_reason-qwen3_8b-20261225-082650.jsonl` | judge_reason v3 (reasoning on) on reason v7, seed 0 | qwen3 (`think: true`) | F31 |
| `judge_reason-qwen3_8b-20261225-083036.jsonl` | judge_reason v3 (reasoning on) on reason v7, seed 1 | qwen3 (`think: true`) | F31 |
| `reason-llama3.1_latest-20261225-090331.jsonl` | reason v8, seed 0 | llama3.1 | F32 |
| `reason-llama3.1_latest-20261225-090355.jsonl` | reason v8, seed 1 | llama3.1 | F32 |
| `judge_reason-qwen3_8b-20261225-090840.jsonl` | judge_reason v3 (reasoning on) on reason v8, seed 0 | qwen3 (`think: true`) | F32 |
| `judge_reason-qwen3_8b-20261225-091306.jsonl` | judge_reason v3 (reasoning on) on reason v8, seed 1 | qwen3 (`think: true`) | F32 |
| `data/llm/reasons.parquet` (production, queue fingerprint `3a34bfaf2d19c5f1`) | reason v7, 39,850 of 40,178 pairs (328 failed the copied-name check twice) | llama3.1 | F33 |
| `data/llm/reasons.parquet` after `--recheck` (same fingerprint; log `data/logs/llm-reason-20261225-122840.log`) | reason v7 with the mixed-line check: 39,559 pairs (1,182 rechecked, 891 rewritten, 291 to labels) | llama3.1 | F34 |
| `reason-llama3.1_latest-20261225-132116.jsonl` | reason v7, evidence without premise lines, seed 0 | llama3.1 | F35 |
| `reason-llama3.1_latest-20261225-132137.jsonl` | reason v7, evidence without premise lines, seed 1 | llama3.1 | F35 |
| `judge_reason-qwen3_8b-20261225-132435.jsonl` | judge_reason v3 (reasoning on) on the no-premise run, seed 0 | qwen3 (`think: true`) | F35 |
| `judge_reason-qwen3_8b-20261225-132725.jsonl` | judge_reason v3 (reasoning on) on the no-premise run, seed 1 | qwen3 (`think: true`) | F35 |
| `judge_reason-qwen3_8b-20261226-160751.jsonl` | judge_reason v3 (reasoning on) on the 200 label sentences, reason v4 seed 0 (98 valid) | qwen3 (`think: true`) | judge_human_agreement (benchmarks 2026-12-26) |
| `judge_reason-qwen3_8b-20261226-161402.jsonl` | judge_reason v3 (reasoning on) on the 200 label sentences, reason v4 seed 1 (99 valid) | qwen3 (`think: true`) | judge_human_agreement (benchmarks 2026-12-26) |
| `judge_reason-qwen3_8b-20261227-085144.jsonl` | judge_reason v4 (reasoning on) on the fresh 200 production reason v7 sentences | qwen3 (`think: true`) | F51, E43 |
| queue `judge_reason` fingerprint `a60c1fc8f73006b3` (2026-12-27 09:55) | judge_reason v4 (reasoning on) on the fixed 1,000 production sample, `llm-job` run by the user | qwen3 (`think: true`) | F51, E44 |
| `judge_reason-qwen3_8b-20261227-085915.jsonl` | judge_reason v4 on the old 200, reason v4 seed 0 | qwen3 (`think: true`) | F51 |
| `judge_reason-qwen3_8b-20261227-090645.jsonl` | judge_reason v4 on the old 200, reason v4 seed 1 | qwen3 (`think: true`) | F51 |
| `data/llm/reasons.parquet` (production, queue fingerprint `3a34bfaf2d19c5f1`; log `data/logs/llm-reason-20261225-170238.log`) | reason v7, evidence without premise lines, line checks: 39,483 sentences | llama3.1 | F35, E31 |

Full-run outputs: `data/llm/themes.parquet` (F2, F4), from queue fingerprint `02ff674b8710ad6e`, log `data/logs/llm-themes-20261220-112919.log`; `data/llm/reception_summary.parquet` (F10), from queue fingerprint `92cb45fe33ff147f`, log `data/logs/llm-reception_summary-20261220-164508.log`; `data/llm/premise.parquet` (F13, Q8), from queue fingerprint `f66a066dd094dccf`, log `data/logs/llm-premise-20261221-142530.log`, kept as `data/llm/premise-v2.parquet`; premise v3 (F14, E12) from queue fingerprint `d0c713d20f86c1df`, log `data/logs/llm-premise-20261221-173446.log`, kept as `data/llm/premise-v3.parquet`; premise v5 (F16, E15) in `data/llm/premise.parquet`, from queue fingerprint `1e96d81130e2e027`, log `data/logs/llm-premise-20261222-081844.log`, kept as `data/llm/premise-v5.parquet`; the work queue is in `data/llm/queue.db`. Similarity scores that use these outputs are in [eval-runs.md](eval-runs.md); F11 rests on eval-runs E5, E8 and E9.
