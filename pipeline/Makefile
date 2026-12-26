# Each step reads and writes Parquet under ../data, so any step can be rerun alone.
HOURS ?= 1.5
MG = uv run moviegraph

.PHONY: ingest features similars clusters graph site summaries themes reasons names evals publish test benchmark

ingest:     ; $(MG) ingest
summaries:  ; $(MG) llm-job reception_summary --hours $(HOURS)
themes:     ; $(MG) llm-job themes --hours $(HOURS)
features:   ; $(MG) features
similars:   ; $(MG) similars && $(MG) evidence
clusters:   ; $(MG) clusters
names:      ; $(MG) llm-job cluster_name --hours $(HOURS) && $(MG) cluster-table
reasons:    ; $(MG) llm-job reason --hours $(HOURS)
graph:      ; $(MG) graph
site:       ; $(MG) site-json
evals:      ; $(MG) evals
publish: evals ; $(MG) publish
benchmark:  ; $(MG) benchmark --prompt themes --n 100   # reason prompt: rerun in step 5 (needs evidence)
test:       ; uv run pytest -q
