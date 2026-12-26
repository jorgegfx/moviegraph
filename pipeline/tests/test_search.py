import json
from pathlib import Path

import numpy as np
import polars as pl

from moviegraph.search import Parser, grounding, parse_years

CASES = Path(__file__).resolve().parents[2] / "contracts" / "search_parse_cases.json"
CFG = {"genre_words": {"sci-fi": "science fiction", "crime": "crime", "thrillers": "thriller",
                       "romantic": "romance", "comedies": "comedy", "horror": "horror", "westerns": "western",
                       "animated": "animation"}, "title_cutoff": 0.85}


def _parser():
    films = pl.DataFrame({"qid": ["Q1", "Q2", "Q3"], "title": ["Arrival", "The Godfather", "Arrival"],
                          "popularity": [9.0, 8.0, 1.0]})
    return Parser(films, CFG)


def test_shared_parse_cases():
    p = _parser()
    names = {"Arrival": "Q1", "The Godfather": "Q2"}
    for c in json.loads(CASES.read_text(encoding="utf-8"))["cases"]:
        got = p.parse(c["query"])
        assert got.text == c["text"], c["query"]
        assert sorted(got.genres) == sorted(c["genres"]), c["query"]
        assert (list(got.years) if got.years else None) == c["years"], c["query"]
        assert got.like == (names[c["like"]] if c["like"] else None), c["query"]


def test_fuzzy_title_and_years():
    p = _parser()
    assert p.parse("something like Arival").like == "Q1"  # one letter off; the most popular "Arrival"
    assert p.parse("like Zzzz Unknown").like is None
    assert parse_years("films of the 80s")[1] == (1980, 1989)
    assert parse_years("films of the 20s")[1] == (2020, 2029)
    assert parse_years("a 1994 drama")[1] == (1994, 1994)


def test_grounding():
    assert grounding(["a", "b"], ["a", "b", "c"]) == 1.0
    assert grounding(["a", "x"], ["a", "b"]) == 0.5
    assert grounding([], []) == 1.0
    assert np.isclose(grounding(["a"], ["a"]), 1.0)


def test_ndcg_and_grades():
    from evals.metrics.search import grades, ndcg

    rel = grades("Q1:3; Q2:1 ;Q3:2")
    assert rel == {"Q1": 3, "Q2": 1, "Q3": 2}
    assert ndcg(["Q1", "Q3", "Q2"], rel) == 1.0
    assert ndcg(["Qx", "Qy"], rel) == 0.0
    assert 0 < ndcg(["Q2", "Q3", "Q1"], rel) < 1
    assert np.isnan(ndcg(["Q1"], {}))


def test_search_scores_over_a_query_file(tmp_path):
    from evals.metrics.search import scores

    class Fake:
        def search(self, q):
            return {"results": ["Q1", "Q2"], "grounding": 1.0}

    path = tmp_path / "q.csv"
    pl.DataFrame({"query_id": ["s1", "s2"], "query": ["a", "b"], "relevant": ["Q1:3", ""]}).write_csv(path)
    s = scores(Fake(), path)
    assert s["search_ndcg10"] == 1.0 and s["search_grounding"] == 1.0 and s["search_queries_graded"] == 1


def test_search_scores_with_pooled_grades(tmp_path):
    from evals.metrics.search import scores

    class Fake:
        def search(self, q):
            return {"results": ["Q9", "Q1"], "grounding": 1.0}

    path, pool = tmp_path / "q.csv", tmp_path / "pool.csv"
    pl.DataFrame({"query_id": ["s1"], "query": ["a"], "relevant": ["Q1:3"]}).write_csv(path)
    pl.DataFrame({"query_id": ["s1", "s1"], "qid": ["Q9", "Q8"], "grade": ["3", ""]}).write_csv(pool)
    s = scores(Fake(), path, pool)
    assert s["search_ndcg10"] == 1.0 and s["search_ndcg10_listed"] < 1.0 and s["search_ndcg10_source"] == "listed+pooled"


def test_web_search_rules_match_config():
    """web/lib/search-rules.json is generated from config/search.yaml (`moviegraph search-parity`); rerun it after
    changing the config, or the web route parses differently from the evaluated search."""
    from moviegraph.search import RULES_JSON, rules
    from moviegraph.settings import REPO

    assert json.loads((REPO / RULES_JSON).read_text(encoding="utf-8")) == rules()
