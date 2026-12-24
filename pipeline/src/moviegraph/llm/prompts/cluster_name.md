---
id: cluster_name
version: 4
model: summary_model
temperature: 0.3
max_tokens: 80
inputs: [top_themes, top_genres, titles, parent_name]
output: json
---
These films were grouped together by similarity.

Most common themes: {{ top_themes }}
Most common genres: {{ top_genres }}
Most popular titles: {{ titles }}
{% if parent_name %}
This group is part of a larger group named "{{ parent_name }}".
{% endif %}
Give the group a name of 2 to 5 words a film fan would recognize, like "90s neo-noir crime", and a one-line description of at most 20 words.
{% if parent_name %}Do not repeat the name "{{ parent_name }}".
{% endif %}
Answer with JSON only: {"name": "...", "description": "..."}
