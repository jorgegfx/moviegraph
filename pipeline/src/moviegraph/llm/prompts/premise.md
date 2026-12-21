---
id: premise
version: 2
model: premise_model
temperature: 0.1
max_tokens: 120
inputs: [title, plot, critics]
output: json
---
Read the plot of the film {{ title }}, and what critics said about it.

Plot:
{{ plot }}

Critics:
{{ critics }}

Describe the film so it can be matched with films that share its premise, kind, tone and structure.
- premise: the core situation or hook in one sentence of at most 20 words, such as "a retired thief agrees to one last job".
- kind: 2 to 5 words naming the specific kind of film, such as "heist thriller", "survival drama", "body-swap comedy".
- tone: 2 to 4 adjectives, such as "tense, wry, bleak".
- structure: "linear" if the story is told in order. Use another term only when it clearly applies: "nonlinear" (scenes shown out of chronological order), "frame story", "parallel storylines", "anthology", "real time".
Do not name characters, actors, directors, places, countries, nationalities, ethnicities, wars or years: write "a soldier", not "a German soldier".

Answer with JSON only: {"premise": "...", "kind": "...", "tone": "...", "structure": "..."}
