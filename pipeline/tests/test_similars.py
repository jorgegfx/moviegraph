import numpy as np
import polars as pl
import pytest

from moviegraph.features.combine import combine
from moviegraph.similarity.knn import top_k


def _blocks(rng, n, dims):
    qids = [f"Q{i}" for i in range(n)]
    return qids, {name: pl.DataFrame({"qid": qids, "vector": rng.normal(size=(n, d)).astype(np.float32)})
                  for name, d in dims.items()}


def test_combined_dot_is_weighted_sum_of_block_cosines():
    rng = np.random.default_rng(0)
    qids, blocks = _blocks(rng, 6, {"plot": 8, "genre": 3})
    c = combine(qids, blocks, {"plot": 0.75, "genre": 0.25})
    assert np.allclose(np.linalg.norm(c.vectors, axis=1), 1, atol=1e-5)
    cos = {n: c.blocks[n][0] @ c.blocks[n][1] for n in c.blocks}
    assert c.vectors[0] @ c.vectors[1] == pytest.approx(0.75 * cos["plot"] + 0.25 * cos["genre"], abs=1e-5)


def test_missing_block_redistributes_weight():
    rng = np.random.default_rng(1)
    qids, blocks = _blocks(rng, 4, {"plot": 8, "genre": 3})
    blocks["genre"] = blocks["genre"].filter(pl.col("qid") != "Q0")
    c = combine(qids, blocks, {"plot": 0.75, "genre": 0.25})
    assert c.weights[0].tolist() == pytest.approx([1.0, 0.0])
    assert np.linalg.norm(c.vectors[0]) == pytest.approx(1.0, abs=1e-5)


def test_score_with_a_missing_block_uses_both_films_weights():
    """With a block missing on one side, the score is sum_b sqrt(w_ib * w_jb) * cos_b, not sum_b w_b * cos_b
    (docs/pipeline.md, "How weights and vectors become similarities")."""
    rng = np.random.default_rng(2)
    qids, blocks = _blocks(rng, 3, {"plot": 8, "genre": 3, "era": 2})
    blocks["genre"] = blocks["genre"].filter(pl.col("qid") != "Q0")
    c = combine(qids, blocks, {"plot": 0.6, "genre": 0.3, "era": 0.1})
    cos = np.array([c.blocks[n][0] @ c.blocks[n][1] for n in c.blocks])
    assert c.weights[0].tolist() == pytest.approx([0.6 / 0.7, 0.0, 0.1 / 0.7])
    assert c.vectors[0] @ c.vectors[1] == pytest.approx(np.sum(np.sqrt(c.weights[0] * c.weights[1]) * cos), abs=1e-5)
    assert c.vectors[0] @ c.vectors[1] != pytest.approx(np.dot([0.6, 0.3, 0.1], cos), abs=1e-3)


def test_top_k_excludes_self_and_same_series_and_ranks_by_score():
    qids = ["Q0", "Q1", "Q2", "Q3"]
    vecs = np.array([[1, 0], [0.99, 0.14], [0.9, 0.44], [0, 1]], dtype=np.float32)
    c = combine(qids, {"plot": pl.DataFrame({"qid": qids, "vector": vecs})}, {"plot": 1.0})
    df = top_k(c, series=["S", "S", None, None], k=3)
    q0 = df.filter(pl.col("qid") == "Q0").sort("rank")
    assert q0["similar_qid"].to_list() == ["Q2", "Q3"]  # Q1 is the same series, Q0 itself is out
    assert q0["rank"].to_list() == [1, 2]
    assert q0["score"].to_list() == pytest.approx(q0["bs_plot"].to_list(), abs=1e-6)
    assert df.filter(pl.col("qid") == "Q2").height == 3


def test_series_groups_skip_lists_and_follow_parents_and_sequels():
    from moviegraph.similarity.series import LIST_ARTICLE, groups

    films = pl.DataFrame({
        "qid": ["toy1", "toy4", "up", "br", "br2049", "sw", "rogue", "solo"],
        "series_qids": [["pixarlist", "toyS"], ["toyS"], ["pixarlist"], [], [], ["swS"], ["swAnth"], []],
        "sequel_qids": [[], [], [], ["br2049"], ["br"], [], [], ["missing"]],
    })
    info = pl.DataFrame({
        "qid": ["pixarlist", "toyS", "swS", "swAnth"],
        "class_qids": [[LIST_ARTICLE], ["film series"], ["film series"], ["film series"]],
        "parent_qids": [[], [], [], ["swS"]],
    })
    g = dict(zip(films["qid"], groups(films, info)))
    assert g["toy1"] == g["toy4"] is not None
    assert g["up"] is None and g["solo"] is None
    assert g["br"] == g["br2049"] is not None and g["br"] != g["toy1"]
    assert g["sw"] == g["rogue"] is not None


def test_series_groups_ignore_studio_catalogues():
    from moviegraph.similarity.series import groups

    films = pl.DataFrame({"qid": ["zoo", "moana"], "series_qids": [["wdas"], ["wdas"]], "sequel_qids": [[], []]})
    g = groups(films, None)
    assert g[0] == g[1] is not None
    assert groups(films, None, ignore={"wdas"}) == [None, None]


def test_director_cap_moves_extra_same_director_films_to_the_end():
    import polars as pl

    from moviegraph.similarity.knn import cap_same_director, mark_same_director

    films = pl.DataFrame({"qid": ["S", "A", "B", "C", "D", "E"],
                          "director_qids": [["X"], ["X"], ["X", "Y"], [], ["X"], None]})
    df = pl.DataFrame({"qid": ["S"] * 5, "similar_qid": ["A", "B", "C", "D", "E"],
                       "rank": pl.Series([1, 2, 3, 4, 5], dtype=pl.Int16), "score": [0.9, 0.8, 0.7, 0.6, 0.5]})
    marked = mark_same_director(df, films)
    assert marked["same_director"].to_list() == [True, True, False, True, False]
    capped = cap_same_director(marked, cap=1)
    assert capped["similar_qid"].to_list() == ["A", "C", "E", "B", "D"]
    assert capped["rank"].to_list() == [1, 2, 3, 4, 5]
    assert cap_same_director(marked, cap=5)["similar_qid"].to_list() == ["A", "B", "C", "D", "E"]


def test_director_row_comes_from_the_catalog_not_the_candidates():
    from moviegraph.similarity.knn import director_row

    qids = ["S", "A", "B", "C", "D"]
    vecs = np.array([[1, 0], [0, 1], [0.6, 0.8], [0.8, 0.6], [1, 0.01]], dtype=np.float32)
    c = combine(qids, {"plot": pl.DataFrame({"qid": qids, "vector": vecs})}, {"plot": 1.0})
    films = pl.DataFrame({"qid": qids, "director_qids": [["X"], ["X"], ["X"], ["X"], ["Y"]]})
    # C shares the series with S, so it belongs to "Same series"; D is closest but by another director
    row = director_row(c, films, ["s", None, None, "s", None], "S")
    assert [q for q, _ in row] == ["B", "A"]
    assert row[0][1] == pytest.approx(0.6, abs=1e-5)


def test_director_row_leaves_out_the_main_list():
    from moviegraph.similarity.knn import director_row

    qids = ["S", "A", "B"]
    vecs = np.array([[1, 0], [0.6, 0.8], [0.8, 0.6]], dtype=np.float32)
    c = combine(qids, {"plot": pl.DataFrame({"qid": qids, "vector": vecs})}, {"plot": 1.0})
    films = pl.DataFrame({"qid": qids, "director_qids": [["X"], ["X"], ["X"]]})
    assert [q for q, _ in director_row(c, films, [None] * 3, "S", exclude={"B"})] == ["A"]



def test_director_ignore_removes_only_the_listed_credit():
    from moviegraph.similarity.knn import drop_ignored_directors

    films = pl.DataFrame({"qid": ["sin", "pulp"], "director_qids": [["rodriguez", "miller", "tarantino"], ["tarantino"]]})
    out = drop_ignored_directors(films, {"director_ignore": {"sin": ["tarantino"]}})
    assert out["director_qids"].to_list() == [["rodriguez", "miller"], ["tarantino"]]
    assert drop_ignored_directors(films, {}) is films
