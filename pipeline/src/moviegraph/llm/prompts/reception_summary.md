---
id: reception_summary
version: 5
model: summary_model
temperature: 0.2
max_tokens: 160
inputs: [title, year, reception_text]
output: text
---
Below is the Reception section of the Wikipedia article for the film {{ title }} ({{ year }}).

{{ reception_text }}

In about 80 words, describe the film as critics saw it: its tone, pacing, themes and style, as far as the text discusses them.
Ignore box-office numbers, ratings, awards lists and release dates.
Use only what the text says. Do not name critics or publications.
Answer with the summary only, as one paragraph, with no heading or introduction.
