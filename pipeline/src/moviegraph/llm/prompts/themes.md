---
id: themes
version: 1
model: summary_model
temperature: 0.1
max_tokens: 120
inputs: [title, plot]
output: json
---
Read the plot of the film {{ title }}.

{{ plot }}

List 8 to 12 short themes or motifs (1-3 words each, lowercase), such as "heist", "unreliable narrator", "grief", "time loop".
Prefer themes a viewer would use to find similar films. Do not include character names, places or genres.

Answer with JSON only: {"themes": ["...", "..."]}
