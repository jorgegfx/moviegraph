---
id: cluster_name
version: 1
model: summary_model
temperature: 0.3
max_tokens: 80
inputs: [top_themes, top_genres, titles]
output: json
---
These films were grouped together by similarity.

Most common themes: {{ top_themes }}
Most common genres: {{ top_genres }}
Most popular titles: {{ titles }}

Give the group a name of 2 to 5 words a film fan would recognize, like "90s neo-noir crime", and a one-line description of at most 20 words.

Answer with JSON only: {"name": "...", "description": "..."}
