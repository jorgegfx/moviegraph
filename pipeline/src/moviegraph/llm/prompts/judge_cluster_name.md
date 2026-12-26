---
id: judge_cluster_name
version: 4
model: judge_model
temperature: 0.0
max_tokens: 7000
inputs: [name, description, titles]
output: json
---
A group of films was named "{{ name }}" ({{ description }}).

The group's 10 most popular films: {{ titles }}

Check the name and the description against each film in turn. A film fits only if they are true of it: a franchise, studio, country, language, film industry, era, movement or kind of story they name must hold for that film.

Count the films that fit, and give the word or phrase in the name or description that is false for 3 or more of the films, or "" if there is none. The name fits the group only if at least 8 of the 10 films fit and nothing in it is false.

Answer with JSON only:
{"titles_fitting": 0 to 10, "false_part": "...", "fits": true or false, "reason": "one short sentence"}
