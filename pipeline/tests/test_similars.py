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


def test_genre_rerank_moves_genre_matches_up_and_keeps_the_cosine():
    import polars as pl

    from moviegraph.similarity.knn import genre_rerank

    df = pl.DataFrame({"qid": ["S"] * 4, "similar_qid": ["A", "B", "C", "D"], "score": [0.80, 0.79, 0.78, 0.70],
                       "rank": [1, 2, 3, 4]}).with_columns(pl.col("rank").cast(pl.Int16))
    genres = {"S": {"comedy", "romance"}, "A": {"war"}, "B": {"comedy"}, "C": {"comedy", "romance"}, "D": set()}
    out = genre_rerank(df, genres, 0.05).sort("rank")
    assert out["similar_qid"].to_list() == ["C", "B", "A", "D"]   # 0.83, 0.815, 0.80, 0.70 + 0.05 * mean 0.5
    assert out.filter(pl.col("similar_qid") == "C")["score"][0] == 0.78
    assert out.filter(pl.col("similar_qid") == "D")["genre_overlap"][0] == 0.5    # mean of A, B, C: (0 + 0.5 + 1) / 3
    assert genre_rerank(df, genres, 0.0).sort("rank")["similar_qid"].to_list() == ["A", "B", "C", "D"]


def test_soft_assign_takes_the_nearest_majority():
    import numpy as np

    from moviegraph.clustering.umap_hdbscan import _relabel_by_size, soft_assign

    x = np.array([[0.0], [0.1], [0.2], [5.0], [5.1], [0.15], [5.05]])
    labels = np.array([0, 0, 0, 1, 1, -1, -1])
    assert soft_assign(x, labels, k=3).tolist() == [0, 0, 0, 1, 1, 0, 1]
    assert _relabel_by_size(np.array([3, 3, 7, 7, 7, -1])).tolist() == [1, 1, 0, 0, 0, -1]


def test_two_level_gives_every_film_a_broad_and_a_sub_cluster():
    import numpy as np

    from moviegraph.clustering.umap_hdbscan import measures, two_level

    rng = np.random.default_rng(0)
    centres = [(0, 0), (10, 0), (0, 10)]
    x = np.vstack([rng.normal(c, 0.5, size=(60, 2)) for c in centres] + [rng.uniform(-5, 15, size=(10, 2))])
    cfg = {"broad": {"min_cluster_size": 15, "min_samples": 5}, "sub": {"min_cluster_size": 15, "min_samples": 5},
           "soft_k": 5}
    lv = two_level(x, cfg)
    assert (lv["broad"] >= 0).all() and (lv["sub"] >= lv["broad"].max() + 1).all()
    m = measures(x, lv)
    assert m["clusters_broad"] == 3 and m["largest_cluster_share_max"] < 0.4 and m["dbcv"] > 0


def test_cluster_name_inputs_tfidf_and_reuse():
    from moviegraph.llm.jobs.cluster_names import jaccard, tfidf_themes, top_genres

    members = {0: ["a", "b"], 1: ["c", "d"]}
    themes = {"a": ["heist", "family"], "b": ["heist", "family"], "c": ["family", "space"], "d": ["space"]}
    top = tfidf_themes(members, themes, n=1)
    assert top == {0: ["heist"], 1: ["space"]}  # "family" is held by 3 of 4 films, so it ranks lower
    assert top_genres(["a", "b"], {"a": {"crime"}, "b": {"crime", "drama"}}, n=1) == ["crime (100%)"]
    assert jaccard(set("abcde"), set("abcdf")) < 0.8 <= jaccard(set("abcdefghij"), set("abcdefghik"))


def test_cluster_table_joins_and_checks_names():
    import polars as pl
    import pytest

    from moviegraph.clustering.naming import COLUMNS, build

    clusters = pl.DataFrame({"cluster_id": [0, 1, 2], "parent_id": [None, 0, 0], "level": ["broad", "sub", "sub"],
                             "size": [3, 2, 1]}, schema_overrides={"parent_id": pl.Int32})
    assignments = pl.DataFrame({"qid": ["a", "b", "c"], "cluster_id": [0, 0, 0], "subcluster_id": [1, 1, 2]})
    names = pl.DataFrame({"cluster_id": [0, 1, 2], "name": ["All", "Two", "One"], "description": ["d"] * 3,
                          "top_themes": [["x"], ["y"], ["z"]], "members": [["a", "b", "c"], ["a", "b"], ["c"]],
                          "representative_qids": [[f"q{k}" for k in range(12)], ["a", "b"], ["c"]]})
    df = build(clusters, names, assignments)
    assert df.columns == COLUMNS and df["representative_qids"].list.len().to_list() == [10, 2, 1]
    assert df["top_keywords"].to_list() == [["x"], ["y"], ["z"]] and df["parent_id"].to_list() == [None, 0, 0]
    with pytest.raises(ValueError, match="other members"):  # names made before the clusters changed
        build(clusters, names.with_columns(pl.Series("members", [["a", "b", "c"], ["a"], ["b", "c"]])), assignments)
    with pytest.raises(ValueError, match="no name"):
        build(clusters, names.filter(pl.col("cluster_id") != 2), assignments)


def _toy_graph():
    import polars as pl

    # a-b-c-d chain plus e hanging off c; each film's top list: a->[b], b->[a, c], c->[d, e], d->[c], e->[c]
    sims = pl.DataFrame({"qid": ["a", "b", "b", "c", "c", "d", "e"], "similar_qid": ["b", "a", "c", "d", "e", "c", "c"],
                         "rank": [1, 1, 2, 1, 2, 1, 1], "score": [0.9, 0.9, 0.8, 0.7, 0.6, 0.7, 0.6]})
    assign = pl.DataFrame({"qid": list("abcde"), "cluster_id": [0, 0, 1, 2, 3]})
    return sims, assign


def test_graph_edges_are_undirected_and_deduplicated():
    from moviegraph.graph.edges import build

    sims, assign = _toy_graph()
    e = build(sims, assign, per_movie=2)
    assert e.select("source", "target").rows() == [("a", "b"), ("b", "c"), ("c", "d"), ("c", "e")]
    assert e["mutual"].to_list() == [True, False, True, True]
    assert e["cross_cluster"].to_list() == [False, True, True, True]
    assert build(sims, assign, per_movie=1).height == 3  # b->c is rank 2: dropped


def test_bridges_and_two_hop_neighbourhoods():
    from moviegraph.graph.bridges import measure
    from moviegraph.graph.edges import build
    from moviegraph.graph.export import neighbourhoods

    sims, assign = _toy_graph()
    b = measure(build(sims, assign, per_movie=2), assign, min_clusters=3, top_share=0.2, k=None)
    assert b.filter("bridge")["qid"].to_list() == ["c"]  # reaches clusters 0, 2, 3 and has the top betweenness
    assert dict(b.select("qid", "clusters_reached").rows())["b"] == 2
    h = neighbourhoods(sims, per_movie=2)
    assert h["a"] == {"a": 0, "b": 1, "c": 2}  # follows each film's own top list, not incoming edges
    assert h["b"] == {"b": 0, "a": 1, "c": 1, "d": 2, "e": 2}


def test_reason_top_blocks_weighted_and_standardized():
    from moviegraph.similarity.evidence import top_blocks

    w = {"movie_doc": 0.6, "premise_v3": 0.125, "premise_v5": 0.125, "style_v3": 0.05, "era": 0.05}
    row = {"bs_movie_doc": 0.80, "bs_premise_v3": 0.90, "bs_premise_v5": 0.92, "bs_style_v3": 0.99, "bs_era": 1.0}
    assert top_blocks(row, w) == ["movie_doc", "premise_v5"]  # weight dominates; versions count as one kind
    stats = {"movie_doc": (0.79, 0.03), "premise_v3": (0.76, 0.06), "premise_v5": (0.76, 0.06),
             "style_v3": (0.75, 0.16), "era": (0.97, 0.06)}
    assert top_blocks(row, w, 2, stats) == ["premise_v5", "style_v3"]  # z 2.67 and 1.5; doc 0.33, era 0.5
    assert top_blocks(row | {"bs_style_v3": 0.0}, w, 2, stats) == ["premise_v5", "era"]  # a missing block ranks last


def test_reason_evidence_labels_and_render():
    from moviegraph.similarity.evidence import pair, render

    labels = {"g1": "heist film", "g2": "drama", "p1": "Michael Mann", "p2": "Al Pacino", "p3": "Someone"}
    fa = {"qid": "Q1", "title": "Heat", "year": 1995, "genre_qids": ["g1", "g2"], "director_qids": ["p1"],
          "writer_qids": [], "cast_qids": ["p2"]}
    fb = {"qid": "Q2", "title": "Thief", "year": 1981, "genre_qids": ["g1"], "director_qids": ["p1"],
          "writer_qids": [], "cast_qids": ["p3"]}
    ctx = {"labels": labels, "themes": {"Q1": ["loyalty", "obsession"], "Q2": ["obsession"]},
           "premises": {"v3.parquet": {"Q1": "Crime drama. A thief and a cop. Tone: tense. Style: neo-noir.",
                                       "Q2": "Crime drama. A safecracker's last job. Tone: cool, tense."}},
           "block_files": {"premise_v3": "v3.parquet"}}
    lab, ev = pair(fa, fb, ["movie_doc", "premise_v3"], ctx)
    assert lab == ["same director", "similar story and themes", "similar premise"]
    assert ev["shared_genres"] == ["heist"] and ev["shared_themes"] == ["obsession"]
    assert ev["shared_people"] == [{"name": "Michael Mann", "role": "director"}]
    assert ev["premises"]["film_a"] == "A thief and a cop."  # kind, style and tone cut off (reason v6)
    assert ev["kinds"] == {"film_a": "Crime drama", "film_b": "Crime drama"} and ev["shared_kind"] == "crime drama"
    assert ev["shared_tone"] == ["tense"] and ev["tones"]["film_b"] == ["cool", "tense"]
    text = render(ev)
    assert "Shared people: Michael Mann (director)" in text and "Al Pacino" not in text
    assert "Shared tone: tense" in text and "cool" not in text
    assert "Shared kind: crime drama" in text and "Premise of" not in text  # E30: premises stay in the JSON only


def test_shared_kind_and_has_shared():
    from moviegraph.similarity.evidence import has_shared, shared_kind, split_kind

    assert split_kind("Sci-fi survival drama. A father and son crash-land.") == ("Sci-fi survival drama",
                                                                                 "A father and son crash-land.")
    assert shared_kind("Sci-fi survival drama", "Sci-fi disaster") == "sci-fi"
    assert shared_kind("Psychological thriller, Mystery drama",
                       "Psychological thriller, slow-burning mystery") == "psychological thriller, mystery"
    assert not has_shared({"shared_kind": "", "shared_tone": [], "shared_genres": [], "shared_themes": [],
                           "shared_people": []})
    assert has_shared({"shared_kind": "sci-fi", "shared_genres": []})
    assert shared_kind("Korean neo-noir", "South Korean neo-noir") == "korean neo-noir"
    assert shared_kind("Indian melodrama", "Bollywood melodrama") == "melodrama"
    assert shared_kind("Thai neo-realism", "British social realism") == ""


def test_reason_v7_shared_style_line():
    from moviegraph.similarity.evidence import pair, render

    fa = {"qid": "Q1", "title": "A", "year": 2000, "genre_qids": [], "director_qids": [], "writer_qids": [],
          "cast_qids": []}
    fb = fa | {"qid": "Q2", "title": "B"}
    ctx = {"labels": {}, "themes": {}, "block_files": {"style_v3": "v3.parquet"},
           "premises": {"v3.parquet": {"Q1": "Crime drama. X. Tone: tense. Style: Korean neo-noir.",
                                       "Q2": "Crime drama. Y. Tone: bleak. Style: South Korean neo-noir."}}}
    _, ev = pair(fa, fb, ["style_v3"], ctx)
    text = render(ev)
    assert "Shared style: korean neo-noir" in text and "Style of A" not in text
    assert ev["styles"]["film_b"] == "South Korean neo-noir"


def test_reason_postprocess():
    from moviegraph.llm.jobs.reasons import postprocess

    assert postprocess('Sentence: "Both are tense heist dramas."\n\nExtra') == "Both are tense heist dramas."


def test_reason_era_label_only_when_close():
    from moviegraph.similarity.evidence import pair

    ctx = {"labels": {}, "themes": {}, "premises": {}, "block_files": {}}
    fa = {"qid": "Q1", "title": "A", "year": 2016}
    assert pair(fa, {"qid": "Q2", "title": "B", "year": 2025}, ["style_v3", "era"], ctx)[0] == ["similar style"]
    assert pair(fa, {"qid": "Q2", "title": "B", "year": 2019}, ["style_v3", "era"], ctx)[0] == ["similar style", "same era"]


def test_judge_reason_items_and_postprocess(tmp_path):
    import json

    from moviegraph.llm.jobs.judge_reasons import benchmark_items, postprocess

    f = tmp_path / "reason.jsonl"
    rows = [{"summary": {}}, {"qid": "Q1|Q2:ab", "ok": True, "output": "Both are heists.", "inputs": {"evidence": "E"}},
            {"qid": "Q3|Q4:cd", "ok": False, "inputs": {"evidence": "E"}}]
    f.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    items = benchmark_items(None, f)
    assert len(items) == 1 and items[0][0].startswith("Q1|Q2:ab:") and items[0][2] == {"evidence": "E",
                                                                                      "sentence": "Both are heists."}
    assert postprocess({"supported": True, "unsupported_claims": [" x "]}) == {"supported": False,
                                                                              "unsupported_claims": ["x"]}
    assert postprocess({"supported": True, "unsupported_claims": [""]})["supported"] is True


def test_judge_reason_prompt_option_in_request_and_fingerprint(monkeypatch):
    from moviegraph.llm import runner
    from moviegraph.llm.ollama_client import OllamaClient
    from moviegraph.llm.prompts import load_prompt

    judge, name = load_prompt("judge_reason"), load_prompt("judge_cluster_name")
    c = OllamaClient({"judge_model": "qwen3:8b"}, tag_options={"qwen3:8b": {"think": False}},
                     prompt_options={"judge_reason": {"think": True}})
    assert c.body(judge, "x")["think"] is True and c.body(name, "x")["think"] is False
    with_opt = runner.queue_fingerprint(judge, "qwen3:8b")
    real = runner.load_config
    monkeypatch.setattr(runner, "load_config", lambda n: {"llm": {}} if n == "models" else real(n))
    assert runner.queue_fingerprint(judge, "qwen3:8b") != with_opt


def test_reason_postprocess_rejects_copied_line_names():
    import pytest

    from moviegraph.llm.jobs.reasons import postprocess

    with pytest.raises(ValueError):
        postprocess("Both are irreverent romantic comedies with a Shared style and Shared genres of comedy.")
    assert postprocess("Both are horror films that share themes of grief.") == "Both are horror films that share themes of grief."


def test_reason_check_rejects_mixed_up_lines():
    import pytest

    from moviegraph.llm.jobs.reasons import check, mixed_lines

    evidence = ("Film A: X (2000)\nFilm B: Y (2001)\nShared style: hong kong wuxia\n"
                "Shared kind: martial arts, adventure\nShared tone: tense, dark\nShared genres: action, comedy\n"
                "Shared themes: redemption\nShared people: none")
    assert mixed_lines("Both are martial arts films with an action style.", evidence) == [("action", "style")]
    assert mixed_lines("Both are set in the Hong Kong wuxia genre.", evidence) == [("hong kong wuxia", "genre")]
    assert mixed_lines("Both share a tense, dark style.", evidence) == [("tense", "style"), ("dark", "style")]
    assert mixed_lines("Both share the genres of action and redemption.", evidence) == [("redemption", "genres")]
    # each value under its own line's word, and words the evidence does not list, pass
    assert mixed_lines("Both are action comedies in the Hong Kong wuxia style with a tense, dark tone, "
                       "sharing the theme of redemption and the action and comedy genres.", evidence) == []
    assert mixed_lines("Both have a similar style.", evidence) == []
    assert mixed_lines("Both have an action style.", "Shared style: none\nShared genres: none") == []
    with pytest.raises(ValueError):
        check("Both share a comedy style.", {"evidence": evidence})
    check("Both are comedies.", {"evidence": evidence})


def test_judge_sample_is_stable_when_pairs_leave():
    import polars as pl

    from moviegraph.llm.jobs.judge_reasons import sample

    df = pl.DataFrame({"item_id": [f"Q{i}|Q{i + 1}:abcd" for i in range(100)]})
    s = sample(df, 10)["item_id"].to_list()
    assert len(s) == 10 and sample(df, 10)["item_id"].to_list() == s
    gone = s[0]
    s2 = sample(df.filter(pl.col("item_id") != gone), 10)["item_id"].to_list()
    assert len(set(s) & set(s2)) == 9 and gone not in s2
    # a new evidence hash keeps the pair in the sample
    renamed = df.with_columns(pl.col("item_id").str.replace(":abcd", ":ffff"))
    assert [i.split(":")[0] for i in sample(renamed, 10)["item_id"]] == [i.split(":")[0] for i in s]
    assert sample(df, 10, seed=1)["item_id"].to_list() != s


def test_cluster_name_v5_countries_and_series():
    from moviegraph.llm.jobs.cluster_names import title_series, top_countries

    countries = {"a": ["United States"], "b": ["United States", "Italy"], "c": ["Italy", "Italy"], "d": []}
    assert top_countries(["a", "b", "c", "d"], countries, n=2) == ["United States (50%)", "Italy (50%)"]
    series = {"a": ["Fast & Furious"], "b": ["Fast & Furious"], "c": ["Die Hard"], "d": []}
    assert title_series(["a", "b", "c", "d"], series) == ["Fast & Furious (2 of 4)"]  # a series on one title is left out
    assert title_series(["c", "d"], series) == []


def test_cluster_name_v6_dedupe_keeps_broad_then_popular():
    from moviegraph.llm.jobs.cluster_names import dedupe, norm_name

    def rec(i, level, parent, prio, parent_name=""):
        return {"item_id": i, "level": level, "parent_id": parent, "priority": prio,
                "inputs": {"parent_name": parent_name}}
    recs = [rec("b1", "broad", 1, 5.0), rec("s1", "sub", 1, 9.0, "Westerns"), rec("s2", "sub", 1, 3.0, "Westerns"),
            rec("s3", "sub", 1, 1.0, "Westerns"), rec("b1", "sub", 2, 5.0)]  # an unsplit cluster's sub shares b1
    base = {"b1": "Westerns", "s1": "Gritty Westerns", "s2": "gritty westerns!", "s3": "Revisionist Westerns"}
    assert norm_name("Gritty  Westerns!") == "gritty westerns"
    out = dedupe(recs, base)
    assert set(out) == {"s2"}  # the more popular sibling keeps the name; b1 is one item, not a duplicate
    assert out["s2"] == ["Gritty Westerns", "Revisionist Westerns", "Westerns"]  # one spelling per name
    out = dedupe(recs, base | {"s3": "Westerns"})
    assert set(out) == {"s2", "s3"}  # the broad cluster keeps "Westerns" over its more popular sub-clusters



def test_theme_shares_show_member_share():
    from moviegraph.llm.jobs.cluster_names import theme_shares

    themes = {"a": ["revenge", "family"], "b": ["revenge"], "c": [], "d": ["family", "family"]}
    assert theme_shares(["revenge", "family"], ["a", "b", "c", "d"], themes) == ["revenge (50%)", "family (50%)"]


def test_false_claims_feed_the_rename_round():
    import polars as pl

    from moviegraph.llm.jobs.cluster_names import false_claims

    films = pl.DataFrame({"qid": [f"q{i}" for i in range(10)],
                          "overview": ["X is a 2015 Indian Telugu-language action film."] * 9
                          + ["X is a 2013 Indian Hindi-language action film."],
                          "country_qids": [["Q668"]] * 10, "series_qids": [[]] * 10, "genre_qids": [[]] * 10})
    recs = [{"item_id": "a", "representative_qids": [f"q{i}" for i in range(10)]}]
    labels = {"Q668": "India"}
    assert false_claims(recs, {"a": "Bollywood Action"}, films, labels) == {"a": ['"bollywood" fits 1 of the 10 titles']}
    assert false_claims(recs, {"a": "Indian Action Films"}, films, labels) == {}


def test_rename_check_rejects_a_kept_false_claim(monkeypatch):
    import pytest

    from moviegraph.llm.jobs import cluster_names
    from moviegraph.llm.jobs.cluster_names import check

    base = {"countries": set(), "series": "", "has_series": False, "genres": "", "lead": "", "first": ""}
    facts = {f"q{i}": base | {"countries": {"Italy"} if i < 7 else {"France"}} for i in range(10)}
    by_label = {f"T{i} (1950)": f"q{i}" for i in range(10)}
    monkeypatch.setattr(cluster_names, "_claim_context", lambda: (by_label, facts))
    titles = "; ".join(by_label)
    inputs = {"rejected": '"italian" fits 7 of the 10 titles; "neo realist" fits 0 of the 10 titles', "titles": titles}
    with pytest.raises(ValueError):
        check({"name": "Italian Art House Cinema"}, inputs)
    with pytest.raises(ValueError):
        check({"name": "Neo-Realist Dramas"}, inputs)
    check({"name": "Art House Dramas"}, inputs)
    with pytest.raises(ValueError):
        check({"name": "French Art House Dramas"}, inputs)  # a new false claim (3 of 10) is caught too
    check({"name": "Italian Dramas"}, {"rejected": "", "titles": titles})  # first naming: nothing to check


def test_repaired_name_drops_false_words_or_falls_back_to_genre():
    from moviegraph.llm.jobs.cluster_names import repaired_name

    assert repaired_name("Bollywood Heist Thrillers", ["bollywood"], "action (90%)") == "Heist Thrillers"
    assert repaired_name("Italian Neo-Realist Revival", ["italian", "neo realist"], "drama (95%), romance (20%)") \
        == "Drama Films"
    assert repaired_name("Pixar's Whimsical Animated Classics", ["pixar"], "animation (99%)") \
        == "Whimsical Animated Classics"


def test_site_movie_and_cluster_files():
    from moviegraph.site import candidates, cluster_files, movie_files

    films = pl.DataFrame({"qid": ["Q1", "Q2", "Q3"], "title": ["A", "B", "C"], "year": [2000, 2001, 1990],
                          "popularity": [9.0, 5.0, 7.0], "overview": ["o", None, "c"], "wikipedia_url": ["u"] * 3,
                          "tmdb_id": [None, "1", None], "imdb_id": [None, None, "tt1"],
                          "series_qids": [["S"], ["S"], []], "director_qids": [["D"], ["D"], ["D"]]})
    sim = pl.DataFrame({"qid": ["Q1", "Q1"], "similar_qid": ["Q3", "Q2"], "rank": [1, 2], "score": [0.9, 0.8],
                        "bs_movie_doc": [0.9, 0.7], "bs_era": [1.0, 0.5], "same_director": [True, False]})
    labels = pl.DataFrame({"qid": ["Q1"], "similar_qid": ["Q3"], "reason_labels": [["similar premise"]]})
    reasons = pl.DataFrame({"source": ["Q1"], "target": ["Q3"], "reason_text": ["Both are tense."]})
    c = candidates(sim, labels, reasons, films)["Q1"]
    assert [x["qid"] for x in c] == ["Q3", "Q2"] and c[0]["reason_text"] == "Both are tense."
    assert c[1]["reason_text"] is None and c[1]["reason_labels"] == [] and c[0]["block_scores"] == {"movie_doc": 0.9, "era": 1.0}
    m = movie_files(films, {"Q1": {"drama"}}, {"Q1": 0, "Q2": 0, "Q3": 1}, {"Q1": c}, 2)
    assert set(m) == {"Q1"}
    m = m["Q1"]
    assert m["same_series"] == [{"qid": "Q2", "title": "B", "year": 2001}]
    assert [x["qid"] for x in m["more_from_director"]] == ["Q3"] and m["director_cap"] == 2 and m["genres"] == ["drama"]
    table = pl.DataFrame({"cluster_id": [0, 5], "parent_id": [None, 0], "name": ["Broad", "Sub"], "description": ["d", "s"],
                          "size": [3, 2], "top_keywords": [["k"], []], "representative_qids": [["Q1"], ["Q2"]]})
    a = pl.DataFrame({"qid": ["Q1", "Q2", "Q3"], "cluster_id": [0, 0, 0], "subcluster_id": [5, 5, None]})
    cl = cluster_files(table, a, films)
    assert [f["qid"] for f in cl[0]["films"]] == ["Q1", "Q3", "Q2"] and cl[0]["subclusters"][0]["cluster_id"] == 5
    assert cl[5]["parent"] == {"cluster_id": 0, "name": "Broad"} and len(cl[5]["films"]) == 2


def test_edges_take_pair_reasons():
    from moviegraph.graph.edges import build

    sim = pl.DataFrame({"qid": ["Q2"], "similar_qid": ["Q1"], "rank": [1], "score": [0.9]})
    a = pl.DataFrame({"qid": ["Q1", "Q2"], "cluster_id": [0, 0]})
    r = pl.DataFrame({"source": ["Q1"], "target": ["Q2"], "reason_text": ["Both are tense."]})
    assert build(sim, a, 5, r)["reason_text"].to_list() == ["Both are tense."]
