---
id: reason
version: 1
model: reasons_model
temperature: 0.2
max_tokens: 60
inputs: [title_a, title_b, top_blocks, shared_themes, shared_people]
output: text
---
You explain why two films are similar, using ONLY the facts below.

Film A: {{ title_a }}
Film B: {{ title_b }}
Strongest shared signals: {{ top_blocks }}
Shared themes: {{ shared_themes }}
Shared people: {{ shared_people }}

Write one sentence of at most 25 words. Do not mention anything not listed above.
