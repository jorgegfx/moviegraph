---
id: reception_summary
version: 1
model: summary_model
temperature: 0.2
max_tokens: 160
inputs: [title, year, reception_text]
output: text
---
Below is the Reception section of the Wikipedia article for the film {{ title }} ({{ year }}).

{{ reception_text }}

Summarize in about 80 words what critics said about the film's tone, pacing, themes and style.
Ignore box-office numbers, awards lists and release dates.
Use only what the text says. Do not name critics or publications.
