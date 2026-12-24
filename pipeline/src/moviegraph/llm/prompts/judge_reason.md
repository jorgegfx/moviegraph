---
id: judge_reason
version: 3
model: judge_model
temperature: 0.0
max_tokens: 4096
inputs: [evidence, sentence]
output: json
---
You check whether a sentence is fully supported by the evidence.

Evidence:
{{ evidence }}

Sentence:
{{ sentence }}

A claim is supported only if the evidence states it. General words like "both" or "similar" are fine.
List every claim that is not supported.

Answer with JSON only: {"supported": true or false, "unsupported_claims": ["..."]}
