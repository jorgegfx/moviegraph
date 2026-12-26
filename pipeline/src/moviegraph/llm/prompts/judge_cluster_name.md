---
id: judge_cluster_name
version: 1
model: judge_model
temperature: 0.0
max_tokens: 100
inputs: [name, description, titles]
output: json
---
A group of films was named "{{ name }}" ({{ description }}).

The group's most popular films: {{ titles }}

Does the name fit most of these films? Answer with JSON only:
{"fits": true or false, "reason": "one short sentence"}
