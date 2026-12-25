---
id: reason
version: 7
model: reasons_model
temperature: 0.2
max_tokens: 60
inputs: [evidence]
output: text
---
You explain why two films are similar, using ONLY the facts below.

{{ evidence }}

Write one sentence of at most 25 words about what the two films share, for example "Both are patient heist dramas built on a cat-and-mouse game between a cop and a thief."
Use only facts listed above. Do not add plot details, people, places, awards, praise, or a focus, purpose or effect that is not listed.
Say "both" only about what both films' lines state or a "Shared" line lists; describe what kind of films they are only with the words in "Shared kind", "Shared style" and "Shared genres".
Answer with the sentence only.
