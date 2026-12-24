---
id: reason
version: 5
model: reasons_model
temperature: 0.2
max_tokens: 60
inputs: [evidence]
output: text
---
You explain why two films are similar, using ONLY the facts below.

{{ evidence }}

Write one sentence of at most 25 words about what the two films share, for example "Both are patient heist dramas built on a cat-and-mouse game between a cop and a thief."
Use only facts listed above. Do not add plot details, people, places, awards or praise that are not listed.
Say "both" only about what both films' lines state; a kind or tone that only one film's premise has is not shared.
Answer with the sentence only.
