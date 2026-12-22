---
id: premise
version: 4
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

Describe the film so it can be matched with films that share its premise, kind, tone and style.
- premise: the core situation or hook in one sentence of at most 20 words, such as "a retired thief agrees to one last job".
- kind: 2 to 5 words naming the specific kind of film, such as "heist thriller", "survival drama", "body-swap comedy". If the film is a comedy or mainly comic, kind must say what kind of comedy it is, using one of: satire, parody, slapstick, deadpan, absurdist, black comedy, screwball, romantic comedy, farce, cringe comedy.
- tone: 2 to 4 adjectives, such as "tense, wry, bleak".
- style: the film movement, school or national film tradition the film clearly belongs to, in 2 to 5 words, such as "Dogme 95", "British kitchen-sink realism", "Hong Kong wuxia". Write "none" if it belongs to no distinct movement or tradition; most mainstream films belong to none.
In premise, kind and tone, do not name characters, actors, directors, places, countries, nationalities, ethnicities, wars or years: write "a soldier", not "a German soldier". Only style may name a country or a period, and only as part of a film tradition.
Never use the film's title or words from it.

Answer with JSON only: {"premise": "...", "kind": "...", "tone": "...", "style": "..."}
