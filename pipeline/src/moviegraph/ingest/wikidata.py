"""Film metadata from Wikidata.

Two calls:
- ``candidates``: SPARQL lists every film with an English Wikipedia article and its sitelink count. One query
  per film class and last QID digit: the whole list in one query (~55 MB) outruns the query service's 60 s limit.
- ``details`` / ``labels``: the wbgetentities API, 50 entities per request. It is used instead of SPARQL for
  details because it keeps statement order, which picks the first cast members as listed on Wikidata.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from ..fetch import CachedClient, parallel_map

SPARQL_URL = "https://query.wikidata.org/sparql"
API_URL = "https://www.wikidata.org/w/api.php"
BATCH = 50  # wbgetentities limit
MINUTE = "http://www.wikidata.org/entity/Q7727"

CANDIDATES_QUERY = """
SELECT DISTINCT ?film ?title ?sitelinks WHERE {{
  ?film wdt:P31 wd:{cls} ;
        wikibase:sitelinks ?sitelinks .
  FILTER(STRENDS(STR(?film), "{digit}"))
  ?article schema:about ?film ;
           schema:isPartOf <https://en.wikipedia.org/> ;
           schema:name ?title .
}}
"""


def candidates(client: CachedClient, film_classes: Iterable[str]) -> list[dict[str, Any]]:
    """Films of any listed class (a film in several classes appears once), in class then QID-digit order."""
    queries = [CANDIDATES_QUERY.format(cls=c, digit=d) for c in film_classes for d in "0123456789"]
    fetch = lambda q: client.post_json(SPARQL_URL, data={"query": q, "format": "json"})[1]
    rows = {}
    for body in parallel_map(fetch, queries, 1, "wikidata candidates", every=10):
        for b in body["results"]["bindings"]:
            qid = b["film"]["value"].rsplit("/", 1)[1]
            rows.setdefault(qid, {"qid": qid, "wikipedia_title": b["title"]["value"],
                                  "sitelinks": int(b["sitelinks"]["value"])})
    return list(rows.values())


def _get_entities(client: CachedClient, ids: list[str], props: str) -> dict[str, Any]:
    params = {"action": "wbgetentities", "ids": "|".join(ids), "props": props, "languages": "en|mul",
              "sitefilter": "enwiki", "format": "json", "formatversion": "2"}
    # No maxlag: on Wikidata it includes query-service lag (often minutes), and it exists to slow edits, not reads.
    _, body = client.get_json(API_URL, params=params)
    if "error" in body:
        raise RuntimeError(f"wbgetentities: {body['error']}")
    return body["entities"]


def _batches(ids: list[str]) -> list[list[str]]:
    return [ids[i:i + BATCH] for i in range(0, len(ids), BATCH)]


def _values(claims: dict[str, Any], prop: str) -> list[Any]:
    """Statement values in Wikidata order, preferred and normal rank only."""
    out = []
    for c in claims.get(prop, []):
        if c.get("rank") == "deprecated":
            continue
        snak = c.get("mainsnak", {})
        if snak.get("snaktype") != "value":
            continue
        out.append(snak["datavalue"]["value"])
    return out


def _ids(claims: dict[str, Any], prop: str) -> list[str]:
    seen: dict[str, None] = {}
    for v in _values(claims, prop):
        if isinstance(v, dict) and "id" in v:
            seen.setdefault(v["id"])
    return list(seen)


def _label(entity: dict[str, Any]) -> str | None:
    """English label, else the "mul" (default for all languages) label that many items now carry instead."""
    labels = entity.get("labels", {})
    for lang in ("en", "mul"):
        if lang in labels:
            return labels[lang]["value"]
    return None


def parse_entity(entity: dict[str, Any], cast_top_n: int = 5) -> dict[str, Any]:
    claims = entity.get("claims", {})
    years = []
    for v in _values(claims, "P577"):  # publication date, e.g. "+1995-12-15T00:00:00Z"
        try:
            years.append(int(v["time"][1:5]) if v["time"][0] in "+-" else int(v["time"][:4]))
        except (KeyError, ValueError):
            pass
    runtime = None
    for v in _values(claims, "P2047"):
        if v.get("unit") == MINUTE:
            runtime = float(v["amount"])
            break
    imdb = [v for v in _values(claims, "P345") if isinstance(v, str) and v.startswith("tt")]
    tmdb = [v for v in _values(claims, "P4947") if isinstance(v, str)]
    label = _label(entity)
    sitelink = entity.get("sitelinks", {}).get("enwiki", {}).get("title")
    return {
        "qid": entity["id"],
        "title": label or sitelink,
        "year": min(years) if years else None,
        "class_qids": _ids(claims, "P31"),  # instance of: "animated film", "anime film" etc. (genre eval)
        "genre_qids": _ids(claims, "P136"),
        "director_qids": _ids(claims, "P57"),
        "writer_qids": _ids(claims, "P58"),
        "cast_qids": _ids(claims, "P161")[:cast_top_n],
        "country_qids": _ids(claims, "P495"),
        "runtime_min": runtime,
        "series_qids": _ids(claims, "P179"),  # every series; may include list articles ("list of Pixar films")
        "sequel_qids": _ids(claims, "P155") + _ids(claims, "P156"),  # follows / followed by
        "imdb_id": imdb[0] if imdb else None,
        "tmdb_id": tmdb[0] if tmdb else None,  # outbound links only (ADR 0001)
    }


def details(client: CachedClient, qids: list[str], workers: int, cast_top_n: int = 5) -> list[dict[str, Any]]:
    fetch = lambda batch: _get_entities(client, batch, "labels|claims|sitelinks")
    rows = []
    for entities in parallel_map(fetch, _batches(qids), workers, "wikidata details", every=20):
        for e in entities.values():
            if "missing" not in e:
                rows.append(parse_entity(e, cast_top_n))
    return rows


def labels(client: CachedClient, qids: list[str], workers: int) -> list[dict[str, str | None]]:
    fetch = lambda batch: _get_entities(client, batch, "labels")
    rows = []
    for entities in parallel_map(fetch, _batches(sorted(set(qids))), workers, "wikidata labels", every=50):
        for qid, e in entities.items():
            rows.append({"qid": qid, "label": _label(e)})
    return rows


def series_info(client: CachedClient, qids: list[str], workers: int) -> list[dict[str, Any]]:
    """For each series item: its classes (P31, to drop list articles) and parent series (P179)."""
    fetch = lambda batch: _get_entities(client, batch, "claims")
    rows = []
    for entities in parallel_map(fetch, _batches(sorted(set(qids))), workers, "wikidata series", every=20):
        for qid, e in entities.items():
            claims = e.get("claims", {})
            rows.append({"qid": qid, "class_qids": _ids(claims, "P31"), "parent_qids": _ids(claims, "P179")})
    return rows
