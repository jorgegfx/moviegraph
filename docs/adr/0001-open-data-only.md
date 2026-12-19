# 0001: Use Wikidata and Wikipedia, not TMDB

Date: 2026-12-19. Status: accepted.

TMDB's API terms (§1.C) prohibit using TMDB data "in connection with, including for training, a machine
learning (ML) or artificial intelligence (AI) based Application". This project embeds, clusters and has an
LLM write about films, so TMDB data is out, even for a free site. IMDb's datasets are personal-use only.

Decision: Wikidata (CC0) for structured data, Wikipedia (CC BY-SA 4.0) for plot, lead and Reception text,
Wikipedia pageviews for popularity. MovieLens stays local for evaluation only. No posters; movie pages link
out to TMDB and IMDb using IDs stored in Wikidata.

Consequences: Wikipedia-derived text on the site is shared under CC BY-SA 4.0 and credited on the About page.
