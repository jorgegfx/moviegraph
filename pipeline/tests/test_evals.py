import numpy as np
import polars as pl
import pytest

from evals.metrics.movielens import CoLikes, colike_counts, join
from evals.metrics.similars import (
    co_rating,
    coverage,
    genre_coherence,
    top_level_genres,
)


def test_colike_counts_match_brute_force():
    rng = np.random.default_rng(0)
    likes = {(u, m) for u, m in zip(rng.integers(0, 50, 400), rng.integers(0, 7, 400))}
    users, movies = (np.array(x) for x in zip(*likes))
    counts = colike_counts(users, movies, 7, chunk=8)
    for a in range(7):
        for b in range(7):
            expect = sum((u, a) in likes and (u, b) in likes for u in range(50))
            assert counts[a, b] == expect


def test_join_adds_tt_prefix(tmp_path):
    (tmp_path / "links.csv").write_text("movieId,imdbId,tmdbId\n1,0114709,862\n2,0113497,8844\n")
    films = pl.DataFrame({"qid": ["Q1", "Q2", "Q3"], "imdb_id": ["tt0114709", None, "tt9999999"]})
    assert join(films, tmp_path).rows() == [("Q1", 1)]


def test_co_rating_beats_random_when_similars_share_fans():
    # films 0-1 and 2-3 share all their fans; 4-9 have unrelated fans
    n = 10
    likes = np.array([100] * n)
    counts = np.diag(likes).astype(np.int32)
    counts[0, 1] = counts[1, 0] = counts[2, 3] = counts[3, 2] = 100
    cl = CoLikes(np.arange(n), likes, counts, n_users=1000)
    ml = pl.DataFrame({"qid": [f"Q{i}" for i in range(n)], "movieId": list(range(n))})
    sims = pl.DataFrame({"qid": ["Q0", "Q2"], "similar_qid": ["Q1", "Q3"], "rank": [1, 1]})
    s = co_rating(sims, ml, cl, top_n=10, seed=0)
    assert s["co_rating_jaccard_top"] == pytest.approx(1.0)
    assert s["co_rating_vs_random"] > 3
    assert s["co_rating_pairs"] == 2


def test_genres_from_mapping_and_classes():
    films = pl.DataFrame({"qid": ["Q1", "Q2"], "genre_qids": [["G1", "G9"], ["G2"]], "class_qids": [[], ["C1"]]})
    cfg = {"mapping": {"G1": "drama", "G2": ["romance", "comedy"]}, "classes": {"C1": "animation"}}
    assert top_level_genres(films, cfg) == {"Q1": {"drama"}, "Q2": {"romance", "comedy", "animation"}}


def test_genre_coherence_skips_pairs_without_genres_and_coverage():
    genres = {"A": {"drama"}, "B": {"drama", "war"}, "C": {"comedy"}, "D": set()}
    sims = pl.DataFrame({"qid": ["A", "A", "A", "B"], "similar_qid": ["B", "C", "D", "A"], "rank": [1, 2, 3, 1]})
    assert genre_coherence(sims, genres)["genre_coherence"] == pytest.approx(2 / 3)
    assert coverage(sims, ["A", "B", "C", "D"], shown=3)["coverage"] == 0.25


def test_llm_output_measures():
    from evals.metrics import llm_outputs as m

    sources = {"Q1": "A slow, sombre and meditative drama.", "Q2": "Critics loved the gorgeous visuals."}
    rows = [
        {"qid": "Q1", "ok": True, "raw": "x", "output": 'A "sombre" and meditative drama.'},
        {"qid": "Q2", "ok": True, "raw": "Here is a summary:", "output": "The pacing was not mentioned. Overall cohesive."},
        {"qid": "Q2", "ok": False, "raw": ""},
    ]
    out = m.summary_measures(rows, sources)
    assert out["items"] == 3 and out["valid"] == 2
    assert out["unsupported_pacing"] == 1 and out["not_mentioned"] == 1 and out["generic_filler"] == 1
    assert out["with_quotes"] == 1 and out["preamble"] == 1
    assert m.source_word_share('A "sombre" and meditative drama.', sources["Q1"]) == 1.0
    themes = m.themes_measures([{"ok": True, "output": ["heist", "grief"]}, {"ok": True, "output": ["heist"]}])
    assert themes["distinct_themes"] == 2 and themes["shared_use_share"] == round(2 / 3, 3)


def test_run_record_names_llm_inputs_of_blocks():
    from moviegraph.llm import load_prompt
    from moviegraph.publish import run_registry

    mv = run_registry.model_versions("hand_built")
    assert mv["plot.embedding"] == mv["writer_style.embedding"] == "BAAI/bge-base-en-v1.5"
    assert mv["themes.llm"] == "llama3.1:latest"
    assert run_registry.block_prompt_fingerprints("hand_built") == {"themes": load_prompt("themes").fingerprint}
    assert set(run_registry.block_prompt_fingerprints("hybrid")) == {"themes", "reception_summary"}
    assert run_registry.block_prompt_fingerprints("plot_only") == {}
    assert set(run_registry.config_hashes()) == {"ingest", "weights", "genres", "models"}
