---
id: cluster_name
version: 9
model: summary_model
temperature: 0.3
max_tokens: 80
inputs: [top_themes, top_genres, top_countries, series, titles, parent_name, taken, rejected, rejected_name]
output: json
---
These films were grouped together by similarity.

Most common themes: {{ top_themes }}
Most common genres: {{ top_genres }}
Most common countries: {{ top_countries }}
Series among the titles: {{ series }}
Most popular titles: {{ titles }}
{% if parent_name %}
This group is part of a larger group named "{{ parent_name }}".
{% endif %}
Give the group a name of 2 to 5 words that fits at least 8 of the 10 titles, like "Gritty crime thrillers", and a one-line description of at most 20 words that is true of most of them.
{% if parent_name %}Do not repeat the name "{{ parent_name }}".
{% endif %}{% if taken %}These names are already used by other groups, so choose a different one: {{ taken }}.
{% endif %}{% if rejected %}An earlier name for this group was "{{ rejected_name }}", but it says something untrue of the titles: {{ rejected }}. Choose a name without it.
{% endif %}
Answer with JSON only: {"name": "...", "description": "..."}
