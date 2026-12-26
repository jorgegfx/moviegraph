"""Status: fails validation, not used by the gate (llm-findings F39). On the 53 cluster-name labels its AUC is about
0.60 and its best agreement 0.667, below the judge's 0.717. Kept so the result can be rerun.

Name coverage: how many of a cluster's 10 representative titles the catalog's own data supports each word of its
name for. An automatic proxy for the cluster-name label rule (at least 8 of 10 titles fit, nothing in the name
false; evals/datasets/README.md), built because the LLM judge agrees with the labels only 0.717 (eval-runs E34, E35;
llm-findings F38).

Per film, a bag of word stems from Wikidata and Wikipedia data and the pipeline's own LLM outputs:
- the first sentence of the Wikipedia overview ("… is a 2024 Indian Malayalam-language romantic comedy film"): the
  country, language and kind as Wikipedia states them;
- the Wikidata genre labels ("vampire film", "cyberpunk") and series labels, and the production countries with their
  demonym ("United States" -> "american");
- the LLM themes and the premise line (kind, premise, tone, style; data/llm/premise.parquet).

A name word is checked only if it is in the bags of at least `MIN_VOCAB` films of the catalog; others ("Fangtastic")
are left unscored. Its coverage is the share of the 10 titles whose bag holds it. Era words are checked on the year:
"classic(s)" before `CLASSIC_BEFORE`, "modern" from 2000, a decade ("80s", "1980s") in that decade. Film-industry
names map to their language ("bollywood" -> "hindi"). The name's coverage is its weakest word's.
"""

from __future__ import annotations

import re
from collections import Counter
from itertools import pairwise
from typing import Any

import polars as pl

STOP = {"a", "an", "and", "the", "of", "in", "on", "with", "for", "to", "from", "by", "at", "or", "s", "film", "films",
        "movie", "movies", "cinema", "flicks", "picture", "pictures", "story", "stories", "tales", "tale", "group"}
DEMONYM = {"United States": "american", "United Kingdom": "british", "India": "indian", "France": "french",
           "Japan": "japanese", "South Korea": "korean", "Italy": "italian", "Spain": "spanish", "Germany": "german",
           "China": "chinese", "Hong Kong": "hong kong", "Mexico": "mexican", "Canada": "canadian",
           "Australia": "australian", "Soviet Union": "soviet", "Russia": "russian", "Brazil": "brazilian",
           "Argentina": "argentine", "Ireland": "irish", "Sweden": "swedish", "Denmark": "danish",
           "Thailand": "thai", "Nigeria": "nigerian", "Pakistan": "pakistani", "Turkey": "turkish", "Iran": "iranian"}
INDUSTRY = {"bollywood": "hindi", "tollywood": "telugu", "kollywood": "tamil", "mollywood": "malayalam",
            "sandalwood": "kannada", "nollywood": "nigerian"}
CLASSIC_BEFORE = 2000
MIN_VOCAB = 20


def stem(word: str) -> str:
    """A crude stem, enough for a proxy: the first 5 letters ("romantic"/"romance", "comedies"/"comedy")."""
    return word[:5]


def words(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


def first_sentence(text: str | None) -> str:
    if not text:
        return ""
    return re.split(r"(?<=[a-z0-9)])\. ", text, maxsplit=1)[0]


def grams(text: str) -> set[str]:
    """Stems of the words and two-word phrases of `text` ("new wave" -> "new", "wave", "new wave")."""
    ws = [stem(w) for w in words(text)]
    return set(ws) | {f"{x} {y}" for x, y in pairwise(ws)}


def bags(films: pl.DataFrame, labels: dict[str, str], themes: dict[str, list[str]],
         premises: dict[str, str], structured: bool = False) -> dict[str, set[str]]:
    """Per film, the stems and two-word phrases of its sources. `structured`: Wikidata and the Wikipedia first
    sentence only, without the LLM themes and premise prose."""
    out = {}
    for r in films.select("qid", "overview", "genre_qids", "country_qids", "series_qids").iter_rows(named=True):
        parts = [first_sentence(r["overview"])]
        if not structured:
            parts += [*themes.get(r["qid"], []), premises.get(r["qid"]) or ""]
        parts += [labels.get(q) or "" for q in (r["genre_qids"] or []) + (r["series_qids"] or [])]
        for c in r["country_qids"] or []:
            name = labels.get(c) or ""
            parts += [name, DEMONYM.get(name, "")]
        out[r["qid"]] = {g for p in parts for g in grams(p)}
    return out


def _era(word: str) -> Any:
    """A test on the year for an era word, or None."""
    if word in ("classic", "classics", "vintage", "retro"):
        return lambda y: y is not None and y < CLASSIC_BEFORE
    if word == "modern":
        return lambda y: y is not None and y >= 2000
    m = re.fullmatch(r"(19|20)?(\d)0s", word)  # "1980s", "80s" (a two-digit 00s-20s is this century)
    if m:
        century = int(m[1]) * 100 if m[1] else (2000 if m[2] in "012" else 1900)
        lo = century + int(m[2]) * 10
        return lambda y: y is not None and lo <= y < lo + 10
    return None


def name_coverage(name: str, qids: list[str], bag: dict[str, set[str]], years: dict[str, int | None],
                  vocab: Counter) -> dict[str, Any]:
    """Each checked word of `name` with the share of `qids` that supports it, and the weakest share (None if no
    word could be checked)."""
    scored = {}
    ws = words(name)
    used: set[int] = set()
    for i in range(len(ws) - 1):  # a two-word phrase the catalog uses is checked as one ("new wave", "civil rights")
        g = f"{stem(ws[i])} {stem(ws[i + 1])}"
        if vocab[g] >= MIN_VOCAB and not used & {i, i + 1}:
            scored[f"{ws[i]} {ws[i + 1]}"] = sum(g in bag.get(q, set()) for q in qids) / len(qids)
            used |= {i, i + 1}
    for i, w in enumerate(ws):
        if i in used:
            continue
        era = _era(w)
        if era is not None:
            scored[w] = sum(era(years.get(q)) for q in qids) / len(qids)
            continue
        s = stem(INDUSTRY.get(w, w))
        if vocab[s] < MIN_VOCAB:
            continue
        scored[w] = sum(s in bag.get(q, set()) for q in qids) / len(qids)
    return {"words": scored, "coverage": min(scored.values()) if scored else None}


def load(films: pl.DataFrame, structured: bool = False) -> tuple[dict[str, set[str]], dict[str, int | None], Counter]:
    """Bags, years and the catalog vocabulary (stem -> number of films), from the files the pipeline already has."""
    from moviegraph.settings import DATA, RAW

    labels = dict(pl.read_parquet(RAW / "labels.parquet").select("qid", "label").iter_rows())
    themes = dict(pl.read_parquet(DATA / "llm" / "themes.parquet").iter_rows())
    premises = dict(pl.read_parquet(DATA / "llm" / "premise.parquet").iter_rows())
    bag = bags(films, labels, themes, premises, structured)
    vocab = Counter(s for b in bag.values() for s in b)
    return bag, dict(films.select("qid", "year").iter_rows()), vocab


def measures(names: pl.DataFrame, films: pl.DataFrame, threshold: float = 0.8) -> dict[str, Any]:
    """Over the distinct name items of names.parquet: how many names have every checked word on at least
    `threshold` of their 10 titles, and the mean of the weakest word's share."""
    bag, years, vocab = load(films)
    rows = names.unique("item_id", keep="first")
    cov = [name_coverage(r["name"], r["representative_qids"], bag, years, vocab)["coverage"]
           for r in rows.iter_rows(named=True)]
    checked = [c for c in cov if c is not None]
    return {"names": len(cov), "checked": len(checked),
            "covered": sum(c >= threshold for c in checked),
            "covered_share": round(sum(c >= threshold for c in checked) / len(checked), 3) if checked else None,
            "mean_weakest": round(sum(checked) / len(checked), 3) if checked else None}
