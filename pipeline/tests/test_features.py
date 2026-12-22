import numpy as np
import polars as pl
import pytest

from moviegraph.features import blocks
from moviegraph.features.combine import combine


def _vec(df: pl.DataFrame, qid: str) -> np.ndarray:
    return np.asarray(df.filter(pl.col("qid") == qid)["vector"][0])


def _cos(a: np.ndarray, b: np.ndarray) -> float:
    return float(a @ b / np.linalg.norm(a) / np.linalg.norm(b))


def test_era_same_year_is_one_and_ends_are_orthogonal():
    films = pl.DataFrame({"qid": ["a", "b", "c", "d"], "year": [1910, 1910, 2030, 1970]})
    df = blocks.era_block(films)
    assert _cos(_vec(df, "a"), _vec(df, "b")) == pytest.approx(1.0)
    assert _cos(_vec(df, "a"), _vec(df, "c")) == pytest.approx(0.0, abs=1e-6)
    assert 0 < _cos(_vec(df, "a"), _vec(df, "d")) < 1


def test_genre_block_multi_hot_and_films_without_genre_left_out(monkeypatch):
    monkeypatch.setattr(blocks, "load_config", lambda name: {
        "top_level": ["comedy", "drama", "romance"], "mapping": {"G1": ["romance", "comedy"], "G2": "drama"}})
    films = pl.DataFrame({"qid": ["a", "b", "c"], "genre_qids": [["G1"], ["G2", "G1"], ["G9"]]})
    df = blocks.genre_block(films)
    assert df["qid"].to_list() == ["a", "b"]
    assert _vec(df, "a").tolist() == [1, 0, 1] and _vec(df, "b").tolist() == [1, 1, 1]


def test_id_tfidf_min_films_and_no_svd_when_vocab_is_small():
    docs = [["d1"], ["d1"], ["d2"], ["d3", "d1"]]
    df = blocks.id_tfidf_block(docs, ["a", "b", "c", "d"], min_films=2, svd_dims=64, label="director")
    assert df["qid"].to_list() == ["a", "b", "d"]  # d2 has one film, so c has no director left
    assert _cos(_vec(df, "a"), _vec(df, "b")) == pytest.approx(1.0)


def test_id_tfidf_svd_reduces_dims():
    rng = np.random.default_rng(0)
    docs = [[f"p{j}" for j in rng.choice(40, 3, replace=False)] for _ in range(200)]
    df = blocks.id_tfidf_block(docs, [f"q{i}" for i in range(200)], min_films=2, svd_dims=8, label="cast")
    assert len(df["vector"][0]) == 8


def test_writer_style_excludes_self(monkeypatch):
    plots = {"pa": [1.0, 0.0], "pb": [0.0, 1.0], "pc": [1.0, 1.0]}
    monkeypatch.setattr(blocks, "embed", lambda texts, model: np.array([plots[t] for t in texts], dtype=np.float32))
    films = pl.DataFrame({"qid": ["a", "b", "c"], "plot": ["pa", "pb", "pc"], "writer_qids": [["w1"], ["w1"], ["w2"]]})
    df = blocks.writer_style_block(films, "bge_base")
    assert df["qid"].to_list() == ["a", "b"]  # w2 has only c, so c gets no block
    assert _vec(df, "a").tolist() == [0.0, 1.0]  # a's writer style is b's plot, not its own


def test_combine_handles_a_block_nobody_has():
    qids = ["a", "b"]
    plot = pl.DataFrame({"qid": qids, "vector": [[1.0, 0.0], [0.6, 0.8]]})
    empty = pl.DataFrame({"qid": [], "vector": []}, schema={"qid": pl.Utf8, "vector": pl.List(pl.Float32)})
    c = combine(qids, {"plot": plot, "themes": empty}, {"plot": 0.8, "themes": 0.2})
    assert c.weights[:, 0].tolist() == pytest.approx([1.0, 1.0])
    assert c.vectors[0] @ c.vectors[1] == pytest.approx(0.6, abs=1e-6)


def test_movie_document_orders_short_fields_before_plot():
    from moviegraph.features.movie_docs import document

    labels = {"G1": "heist film", "G2": "film noir", "D1": "Michael Mann", "C1": "Al Pacino", "C2": "Robert De Niro"}
    film = {"title": "Heat", "year": 1995, "genre_qids": ["G1", "G2", "G9"], "director_qids": ["D1"],
            "writer_qids": ["D1"], "cast_qids": ["C1", "C2", "C1"], "plot": " A thief and a cop. "}
    doc = document(film, labels, ["cat and mouse", "obsession"], "Tense and patient.")
    assert doc.split("\n") == [
        "Heat (1995).",
        "Genres: heist, film noir.",
        "Directed by Michael Mann. Written by Michael Mann. Starring Al Pacino, Robert De Niro.",
        "Themes: cat and mouse, obsession.",
        "Critics: Tense and patient.",
        "Plot: A thief and a cop.",
    ]
    bare = document({"title": "X", "year": None, "plot": "Y"}, {}, None, None)
    assert bare == "X.\nPlot: Y"


def test_movie_document_without_title_or_people():
    from moviegraph.features.movie_docs import document

    labels = {"D1": "Michael Mann", "C1": "Al Pacino"}
    film = {"title": "Heat", "year": 1995, "director_qids": ["D1"], "cast_qids": ["C1"], "plot": "A thief."}
    assert document(film, labels, None, None, title=False).split("\n") == [
        "Released 1995.", "Directed by Michael Mann. Starring Al Pacino.", "Plot: A thief."]
    assert document(film, labels, None, None, title=False, people=False) == "Released 1995.\nPlot: A thief."
    assert document({**film, "year": None}, labels, None, None, title=False, people=False) == "Plot: A thief."


def test_movie_document_without_year_or_cast():
    from moviegraph.features.movie_docs import document

    labels = {"D1": "Michael Mann", "C1": "Al Pacino"}
    film = {"title": "Heat", "year": 1995, "director_qids": ["D1"], "cast_qids": ["C1"], "plot": "A thief."}
    assert document(film, labels, None, None, title=False, year=False) == (
        "Directed by Michael Mann. Starring Al Pacino.\nPlot: A thief.")
    assert document(film, labels, None, None, year=False, cast=False) == "Heat.\nDirected by Michael Mann.\nPlot: A thief."


def test_movie_document_puts_premise_first():
    from moviegraph.features.movie_docs import document

    doc = document({"title": "X", "year": 1993, "plot": "Y"}, {}, None, None, title=False, year=False,
                   premise="Time-loop comedy. A man relives a day.")
    assert doc == "Time-loop comedy. A man relives a day.\nPlot: Y"


def test_premise_v3_style_is_split_into_its_own_block(tmp_path, monkeypatch):
    import polars as pl

    from moviegraph.features import blocks

    assert blocks.split_style("Crime drama. A thief runs. Tone: cool. Style: French New Wave.") == \
        ("Crime drama. A thief runs. Tone: cool.", "French New Wave")
    assert blocks.split_style("Drama. A man waits. Tone: flat.") == ("Drama. A man waits. Tone: flat.", None)
    pl.DataFrame({"qid": ["Q1", "Q2"], "premise": ["Drama. A. Tone: b. Style: Dogme 95.", "Drama. B. Tone: c."]}) \
        .write_parquet(tmp_path / "premise-x.parquet")
    monkeypatch.setattr(blocks, "LLM", tmp_path)
    seen = []
    monkeypatch.setattr(blocks, "embed", lambda texts, key: seen.append(texts) or np.ones((len(texts), 2)))
    films = pl.DataFrame({"qid": ["Q1", "Q2", "Q3"]})
    assert blocks.style_block(films, "bge_small", "premise-x.parquet")["qid"].to_list() == ["Q1"]
    assert blocks.premise_block(films, "bge_small", "premise-x.parquet")["qid"].to_list() == ["Q1", "Q2"]
    assert seen == [["Dogme 95"], ["Drama. A. Tone: b.", "Drama. B. Tone: c."]]
