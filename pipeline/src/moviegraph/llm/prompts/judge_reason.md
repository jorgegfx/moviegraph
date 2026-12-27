---
id: judge_reason
version: 4
model: judge_model
temperature: 0.0
max_tokens: 4096
inputs: [evidence, sentence]
output: json
---
You check whether a sentence about two films (Film A and Film B) is fully supported by the evidence.

Evidence:
{{ evidence }}

Sentence:
{{ sentence }}

Rules:
- A claim is supported if the evidence states it, in the same or other words with the same meaning. Different word forms, singular or plural, word order, and close synonyms are fine (for example "thrillers" for "thriller", "Korean" for "South Korean", "light-hearted" for "lighthearted").
- A claim the sentence makes about both films needs evidence for both films. A "Shared ..." line holds for both films. A line about one film (for example "Premise of A", "Style of B") holds only for that film.
- A claim that adds a detail no line states (a genre, tone, setting, person or event) is not supported, even if it is likely true.
- Linking words like "both", "share", "similar", "explore" or "feature" are not claims on their own.

List every claim that is not supported. If every claim is supported, the list is empty.

Answer with JSON only: {"supported": true or false, "unsupported_claims": ["..."]}
