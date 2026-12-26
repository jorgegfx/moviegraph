"""Membership claims in cluster names, checked by code (spec Decisions 2026-12-26: a claim of membership must hold
for at least 8 of the 10 representative titles; llm-findings F46).

A claim is a word or phrase of the name that says the films belong to something checkable: a country or region, a
language or film industry, a franchise, studio or series, or a film movement. Each claim has a test on one film,
from Wikidata and Wikipedia only:
- country or region: a production country (P495) in its set, or its demonym in the first sentence of the Wikipedia
  lead ("… is a 2015 Indian epic action film");
- language or industry: "<Language>-language" or the language name in the lead's first sentence ("Bollywood" ->
  Hindi);
- franchise, studio or series: its name in the lead or in a series label (P179) ("Based on the DC Comics
  character");
- movement: its name in the lead ("a 1948 Italian neorealist drama"), and for anime the genre labels too.

A claim holds when at least `MIN_TITLES` of the 10 titles pass. Words the lexicon does not know are not checked:
this is a check for false membership, not a measure of fit. Subjects, tones and eras are left to the name-fit
measure.
"""

from __future__ import annotations

import re
from typing import Any

import polars as pl

MIN_TITLES = 8

LATIN = {"Mexico", "Argentina", "Brazil", "Chile", "Colombia", "Peru", "Cuba", "Venezuela", "Uruguay", "Bolivia",
         "Ecuador", "Paraguay", "Guatemala", "Dominican Republic", "Puerto Rico", "Costa Rica", "Panama"}
NORDIC = {"Sweden", "Denmark", "Norway", "Finland", "Iceland"}
EUROPE = {"United Kingdom", "France", "Germany", "Italy", "Spain", "Ireland", "Belgium", "Netherlands", "Austria",
          "Switzerland", "Portugal", "Poland", "Czech Republic", "Czechoslovakia", "Hungary", "Greece", "Romania",
          "West Germany", "East Germany", "Soviet Union", "Russia", "Luxembourg", *NORDIC}
ASIA = {"India", "Japan", "South Korea", "China", "People's Republic of China", "Hong Kong", "British Hong Kong", "Taiwan", "Thailand", "Indonesia", "Philippines",
        "Vietnam", "Malaysia", "Singapore", "Pakistan", "Bangladesh", "Sri Lanka", "Iran"}

# name pattern -> (kind, test spec). Country specs: (countries, lead words). Text specs: lead patterns.
COUNTRY = {
    r"american|hollywood|u\.?s\.?": ({"United States"}, r"american"),
    r"british|english|uk": ({"United Kingdom"}, r"british|english"),
    r"indian|india": ({"India"}, r"indian"),
    r"japanese|japan": ({"Japan"}, r"japanese"),
    r"french|france": ({"France"}, r"french"),
    r"italian|italy": ({"Italy"}, r"italian"),
    r"korean|korea": ({"South Korea"}, r"south korean|korean"),
    r"spanish|spain": ({"Spain"}, r"spanish"),
    r"mexican|mexico": ({"Mexico"}, r"mexican"),
    r"chinese|china": ({"China", "People's Republic of China", "Hong Kong", "British Hong Kong", "Taiwan"}, r"chinese|hong kong|taiwanese"),
    r"hong kong": ({"Hong Kong", "British Hong Kong"}, r"hong kong"),
    r"german|germany": ({"Germany", "West Germany", "East Germany"}, r"german"),
    r"irish|ireland": ({"Ireland"}, r"irish"),
    r"australian|australia": ({"Australia"}, r"australian"),
    r"canadian|canada": ({"Canada"}, r"canadian"),
    r"russian|soviet": ({"Russia", "Soviet Union"}, r"russian|soviet"),
    r"latin american": (LATIN, r"mexican|argentine|argentinian|brazilian|chilean|colombian|peruvian|cuban"),
    r"nordic|scandinavian": (NORDIC, r"swedish|danish|norwegian|finnish|icelandic"),
    r"european|europe": (EUROPE, (r"british|english|french|german|italian|spanish|irish|swedish|danish|norwegian|"
                                  r"dutch|belgian|polish|soviet|russian")),
    r"asian|asia": (ASIA, r"indian|japanese|korean|chinese|hong kong|thai|indonesian|filipino|taiwanese"),
}
LANGUAGE = {r"bollywood|hindi": r"hindi", r"tollywood|telugu": r"telugu", r"kollywood|tamil": r"tamil",
            r"mollywood|malayalam": r"malayalam", r"sandalwood|kannada": r"kannada", r"bengali": r"bengali",
            r"marathi": r"marathi", r"punjabi": r"punjabi", r"cantonese": r"cantonese", r"mandarin": r"mandarin"}
FRANCHISE = {r"marvel cinematic universe|mcu": r"marvel cinematic universe|marvel studios",
             r"marvel": r"marvel", r"dc extended universe|dceu": r"dc extended universe",
             r"dc": r"\bdc\b|dc comics", r"pixar": r"pixar", r"disney": r"disney", r"ghibli": r"ghibli",
             r"dreamworks": r"dreamworks", r"star wars": r"star wars", r"harry potter": r"harry potter|wizarding world",
             r"james bond|007": r"james bond", r"godzilla": r"godzilla", r"pokemon|pokémon": r"pok[eé]mon",
             r"franchise": None}  # "franchise": the film is in a Wikidata series
MOVEMENT = {r"new wave|nouvelle vague": r"new wave", r"neo realis[a-z]*|neorealis[a-z]*": r"neo-?realis",
            r"giallo": r"giallo", r"spaghetti western": r"spaghetti western", r"wuxia": r"wuxia",
            r"kitchen sink": r"kitchen sink", r"dogme": r"dogme", r"mumblecore": r"mumblecore",
            r"film noir|noir": r"noir", r"anime": r"anime|japanese (?:adult )?animated", r"german expressionis[a-z]*": r"expressionis"}


def _norm(text: str) -> str:
    return re.sub(r"[-–]", " ", text.lower())


def first_sentence(text: str | None) -> str:
    if not text:
        return ""
    return re.split(r"(?<=[a-z0-9)])\. ", text, maxsplit=1)[0]


def film_facts(films: pl.DataFrame, labels: dict[str, str]) -> dict[str, dict[str, Any]]:
    """Per film: production country names, series labels, genre labels, the lead and its first sentence."""
    out = {}
    for r in films.select("qid", "overview", "country_qids", "series_qids", "genre_qids").iter_rows(named=True):
        lead = (r["overview"] or "").lower()
        out[r["qid"]] = {"countries": {labels.get(c) for c in r["country_qids"] or []} - {None},
                         "series": " ".join(labels.get(s) or "" for s in r["series_qids"] or []).lower(),
                         "has_series": bool(r["series_qids"]),
                         "genres": " ".join(labels.get(g) or "" for g in r["genre_qids"] or []).lower(),
                         "lead": lead, "first": first_sentence(lead)}
    return out


def claims(name: str) -> list[tuple[str, str, Any]]:
    """(claim as written, kind, test spec) for each lexicon entry the name contains; a longer phrase hides the
    shorter ones inside it ("Marvel Cinematic Universe" is not also "Marvel"; "Latin American" not "American")."""
    text = _norm(name)
    tables = [("country", COUNTRY), ("language", LANGUAGE), ("franchise", FRANCHISE), ("movement", MOVEMENT)]
    hits = [(m.start(), m.end(), m.group(0), kind, spec) for kind, table in tables for pat, spec in table.items()
            for m in re.finditer(rf"\b(?:{pat})\b", text)]
    found, taken = [], []
    for a, b, word, kind, spec in sorted(hits, key=lambda h: (h[0] - h[1], h[0])):  # longest match first
        if any(a < y and x < b for x, y in taken):
            continue
        taken.append((a, b))
        found.append((a, word, kind, spec))
    return [(w, k, s) for _, w, k, s in sorted(found, key=lambda f: f[0])]


def holds(kind: str, spec: Any, f: dict[str, Any]) -> bool:
    if kind == "country":
        countries, words = spec
        return bool(f["countries"] & countries) or bool(re.search(rf"\b(?:{words})\b", f["first"]))
    if kind == "language":
        return bool(re.search(rf"\b(?:{spec})\b", f["first"]))
    if kind == "franchise":
        return f["has_series"] if spec is None else bool(re.search(spec, f["lead"] + " " + f["series"]))
    if kind == "movement":
        return bool(re.search(spec, f["lead"] + " " + f["genres"]))
    raise ValueError(kind)


def check(name: str, reps: list[str], facts: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Each claim of `name` with how many of `reps` it holds for and whether that reaches MIN_TITLES."""
    out = []
    for word, kind, spec in claims(name):
        k = sum(holds(kind, spec, facts[q]) for q in reps if q in facts)
        out.append({"claim": word, "kind": kind, "titles": k, "of": len(reps), "holds": k >= MIN_TITLES})
    return out


def measures(names: pl.DataFrame, films: pl.DataFrame, labels: dict[str, str]) -> dict[str, Any]:
    """Over the distinct name items of names.parquet: names with a claim, names with a false claim, and the
    false ones listed (name, claim, titles)."""
    facts = film_facts(films, labels)
    rows = names.unique("item_id", keep="first", maintain_order=True)
    with_claim, false = 0, []
    for r in rows.iter_rows(named=True):
        c = check(r["name"], r["representative_qids"], facts)
        with_claim += bool(c)
        false += [{"name": r["name"], "claim": x["claim"], "titles": x["titles"]} for x in c if not x["holds"]]
    names_false = len({x["name"] for x in false})
    return {"names": rows.height, "names_with_claim": with_claim, "name_false_claims": names_false,
            "false_claims": false}
