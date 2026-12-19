# 0002: Prompts are versioned files, not code

Date: 2026-12-19. Status: accepted.

Every prompt is one Markdown file in `pipeline/src/moviegraph/llm/prompts/` with a YAML header (id, version,
model key, temperature, max_tokens, inputs, output) and a Jinja2 body. JSON-output prompts ship a schema file.

- No prompt text in Python. Model names live in `config/models.yaml`.
- The loader fails on undeclared or missing variables and validates JSON output.
- A prompt's fingerprint (settings + body) is part of the cache key and recorded in `pipeline_runs`,
  so a change reruns only that job and every eval score traces to a prompt version.
