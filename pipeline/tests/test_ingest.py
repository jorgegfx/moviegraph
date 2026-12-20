import datetime as dt

import polars as pl

from moviegraph.ingest import pageviews, wikidata, wikipedia
from moviegraph.ingest.catalog import match_title

ARTICLE = """Heat is a 1995 American crime film.

It stars Al Pacino and Robert De Niro.

== Plot ==
A crew of thieves led by Neil McCauley robs an armored car.
Detective Vincent Hanna investigates.

== Cast ==
Al Pacino as Vincent Hanna

== Release ==
Released in December 1995.

== Reception ==
Intro to reception.

=== Box office ===
It grossed $187 million.

=== Critical response ===
Critics praised the shootout.

==== Retrospective ====
Now seen as a classic.

== Legacy ==
Influential.
"""


def test_split_and_sections():
    lead, sections = wikipedia.split_sections(ARTICLE)
    assert lead.startswith("Heat is a 1995")
    assert [s.heading for s in sections][:2] == ["Plot", "Cast"]
    assert wikipedia.find_plot(sections).startswith("A crew of thieves")
    assert "Cast" not in wikipedia.find_plot(sections)


def test_reception_prefers_critical_subsection_with_its_children():
    _, sections = wikipedia.split_sections(ARTICLE)
    rec = wikipedia.find_reception(sections)
    assert "Critics praised" in rec and "classic" in rec
    assert "$187 million" not in rec and "Influential" not in rec


def test_reception_without_critical_subsection_drops_box_office():
    text = "Lead.\n\n== Reception ==\nGood reviews.\n\n=== Box office ===\nMoney.\n\n=== Accolades ===\nOscars.\n"
    _, sections = wikipedia.split_sections(text)
    assert wikipedia.find_reception(sections) == "Good reviews."


def test_parse_article_counts_and_truncates():
    row = wikipedia.parse_article(ARTICLE, reception_max_words=3)
    assert row["overview"] == "Heat is a 1995 American crime film."
    assert row["plot_words"] == 16
    assert row["reception"] == "Critics praised the"
    assert row["reception_words"] > 3


def test_pageviews_window():
    assert pageviews.window(12, "auto", today=dt.date(2026, 12, 19)) == ("2025120100", "2026113000")
    assert pageviews.window(12, "2026-02") == ("2025030100", "2026022800")
    assert pageviews.window(1, "2024-12") == ("2024120100", "2024123100")


def test_article_path_encodes_slashes():
    assert pageviews.article_path("Face/Off") == "Face%2FOff"
    assert pageviews.article_path("Amélie") == "Am%C3%A9lie"


def _claim(value, rank="normal"):
    return {"rank": rank, "mainsnak": {"snaktype": "value", "datavalue": {"value": value}}}


def test_parse_entity_keeps_cast_order_and_skips_deprecated():
    entity = {
        "id": "Q1",
        "labels": {"mul": {"value": "Heat"}},
        "claims": {
            "P577": [_claim({"time": "+1995-12-15T00:00:00Z"}), _claim({"time": "+1996-02-01T00:00:00Z"})],
            "P161": [_claim({"id": f"Q{i}"}) for i in range(10, 17)],
            "P57": [_claim({"id": "Q99"}), _claim({"id": "Q98"}, rank="deprecated")],
            "P2047": [_claim({"amount": "+170", "unit": "http://www.wikidata.org/entity/Q7727"})],
            "P345": [_claim("tt0113277")],
            "P179": [],
            "P156": [_claim({"id": "Q5"})],
            "P31": [_claim({"id": "Q11424"}), _claim({"id": "Q24869"})],
        },
    }
    row = wikidata.parse_entity(entity, cast_top_n=5)
    assert row["class_qids"] == ["Q11424", "Q24869"]
    assert row["title"] == "Heat" and row["year"] == 1995
    assert row["cast_qids"] == ["Q10", "Q11", "Q12", "Q13", "Q14"]
    assert row["director_qids"] == ["Q99"]
    assert row["runtime_min"] == 170.0 and row["imdb_id"] == "tt0113277"
    assert row["series_qids"] == [] and row["sequel_qids"] == ["Q5"]


def test_match_title_exact_prefix_and_accents():
    films = pl.DataFrame({
        "qid": ["Q1", "Q2", "Q3", "Q4"],
        "title": ["Amélie", "Dr. Strangelove or: How I Learned to Stop Worrying and Love the Bomb", "Heat", "Heat"],
        "year": [2001, 1964, 1995, 1986],
        "popularity": [10.0, 5.0, 9.0, 1.0],
    })
    assert match_title("Amélie", 2001, films) == "Q1"
    assert match_title("Dr. Strangelove", 1964, films) == "Q2"
    assert match_title("Heat", 1995, films) == "Q3"
    assert match_title("Heat", 1970, films) is None


class FakeClient:
    """Answers prop=pageviews like the action API: normalizes one title and splits the reply in two."""

    def __init__(self):
        self.calls = []

    def get_json(self, url, params=None, ok_status=(200,)):
        self.calls.append(params)
        if "pvicontinue" not in params:
            return 200, {"continue": {"pvicontinue": "x", "continue": "||"},
                         "query": {"normalized": [{"from": "heat (1995 film)", "to": "Heat (1995 film)"}],
                                   "pages": [{"title": "Heat (1995 film)", "pageviews": {"2026-12-01": 10, "2026-12-02": None}},
                                             {"title": "Arrival (film)"}]}}
        return 200, {"query": {"pages": [{"title": "Arrival (film)", "pageviews": {"2026-12-01": 7}}]}}


def test_recent_pageviews_handles_normalization_continuation_and_nulls():
    client = FakeClient()
    rows = pageviews.recent(client, ["heat (1995 film)", "Arrival (film)", "Missing"], days=60, workers=1)
    assert rows == [{"wikipedia_title": "heat (1995 film)", "recent_views": 10},
                    {"wikipedia_title": "Arrival (film)", "recent_views": 7},
                    {"wikipedia_title": "Missing", "recent_views": 0}]
    assert len(client.calls) == 2 and client.calls[0]["pvipdays"] == "60"


def test_stable_order_keeps_old_rows_and_appends_new():
    import polars as pl

    from moviegraph.ingest.catalog import stable_order

    old = pl.DataFrame({"qid": ["Q3", "Q1", "Q2"]})
    new = pl.DataFrame({"qid": ["Q9", "Q1", "Q3", "Q5"], "x": [1, 2, 3, 4]})  # Q2 gone, Q5 and Q9 new
    assert stable_order(new, old)["qid"].to_list() == ["Q3", "Q1", "Q5", "Q9"]
    assert stable_order(new, None)["qid"].to_list() == ["Q1", "Q3", "Q5", "Q9"]


def test_released_filter():
    from datetime import date

    import polars as pl

    from moviegraph.ingest.catalog import released

    df = pl.DataFrame({"year": [1999, None, date.today().year, date.today().year + 1]})
    assert df.filter(released({"require_release_year": True}))["year"].to_list() == [1999, date.today().year]
    assert df.filter(released({})).height == 4


def test_truncated_json_is_retried_and_not_cached(tmp_path, monkeypatch):
    import httpx

    from moviegraph import fetch

    replies = [b'{"results": {"bindings": [{"a": 1}, {', b'{"ok": true}']
    transport = httpx.MockTransport(lambda request: httpx.Response(200, content=replies.pop(0)))
    client = fetch.CachedClient("test", tmp_path / "http.db", max_retries=2)
    client._http = httpx.Client(transport=transport)
    monkeypatch.setattr(fetch.time, "sleep", lambda s: None)
    assert client.post_json("https://example.org/sparql", data={"q": "x"}) == (200, {"ok": True})
    assert client.retries == 1


def test_candidates_merges_partitions_once_per_film():
    class SparqlClient:
        def __init__(self):
            self.queries = []

        def post_json(self, url, data):
            self.queries.append(data["query"])
            digit = data["query"].split('STRENDS(STR(?film), "')[1][0]
            bindings = [{"film": {"value": "http://www.wikidata.org/entity/Q1" + digit},
                         "title": {"value": "Film " + digit}, "sitelinks": {"value": "3"}}]
            return 200, {"results": {"bindings": bindings}}

    client = SparqlClient()
    rows = wikidata.candidates(client, ["Q11424", "Q20650540"])
    assert len(client.queries) == 20
    assert sorted(r["qid"] for r in rows) == [f"Q1{d}" for d in range(10)]
