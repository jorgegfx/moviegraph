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


def test_co_rating_seeds_and_bootstrap():
    from evals.metrics.similars import co_rating_bootstrap, co_rating_seeds

    rng = np.random.default_rng(1)
    n = 30
    likes = rng.integers(50, 150, n)
    counts = rng.integers(0, 20, (n, n))
    counts = np.minimum((counts + counts.T) // 2, np.minimum.outer(likes, likes))
    np.fill_diagonal(counts, likes)
    cl = CoLikes(np.arange(n), likes, counts.astype(np.int32), n_users=1000)
    ml = pl.DataFrame({"qid": [f"Q{i}" for i in range(n)], "movieId": list(range(n))})
    src = [f"Q{i}" for i in range(n) for _ in range(3)]
    good = pl.DataFrame({"qid": src, "similar_qid": [f"Q{(i + k) % n}" for i in range(n) for k in (1, 2, 3)],
                         "rank": [1, 2, 3] * n})
    by_seed = co_rating_seeds(good, ml, cl, range(5), top_n=10)
    assert by_seed[0] == pytest.approx(co_rating(good, ml, cl, seed=0)["co_rating_vs_random"])
    assert len(set(by_seed.round(6))) > 1  # the random draw moves the score
    boot = co_rating_bootstrap(good, ml, cl, n_boot=200)
    assert boot.shape == (200,) and boot.min() <= by_seed[0] <= boot.max()
    assert np.allclose(co_rating_bootstrap(good, ml, cl, n_boot=50, against=good), 0.0)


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


def test_same_director_share():
    from evals.metrics.similars import same_director

    films = pl.DataFrame({"qid": ["S", "T", "A", "B"], "director_qids": [["X"], [], ["X"], ["Y"]]})
    sims = pl.DataFrame({"qid": ["S", "S", "T"], "similar_qid": ["A", "B", "A"], "rank": [1, 2, 1]})
    out = same_director(sims, films, dominated=1)
    assert out == {"same_director_share": 0.5, "director_dominated_share": 1.0}


def test_same_year_and_country_share():
    from evals.metrics.similars import same_year_country

    films = pl.DataFrame({"qid": ["S", "A", "B"], "year": [1993, 1993, 1970],
                          "country_qids": [["US"], ["US", "FR"], ["IT"]]})
    sims = pl.DataFrame({"qid": ["S", "S"], "similar_qid": ["A", "B"], "rank": [1, 2]})
    out = same_year_country(sims, films)
    assert out["same_year_share"] == 0.5 and out["same_country_share"] == 0.5
    assert 0 <= out["same_year_share_random"] <= 1


def test_year_matched_baseline_draws_partners_from_nearby_years():
    from evals.metrics.similars import pair_scores

    n = 20
    likes = np.full(n, 100)
    counts = np.diag(likes).astype(np.int32)
    counts[:10, :10] = 100  # the 1950 films share every fan; the 2010 films share none with them
    cl = CoLikes(np.arange(n), likes, counts, n_users=1000)
    ml = pl.DataFrame({"qid": [f"Q{i}" for i in range(n)], "movieId": list(range(n))})
    years = {f"Q{i}": (1950 if i < 10 else 2010) for i in range(n)}
    sims = pl.DataFrame({"qid": ["Q0"] * 9, "similar_qid": [f"Q{i}" for i in range(1, 10)], "rank": list(range(1, 10))})
    plain = pair_scores(sims, ml, cl, seed=0)
    matched = pair_scores(sims, ml, cl, seed=0, years=years, window=2)
    assert (plain[0] == matched[0]).all() and len(matched[0]) == 9
    assert np.allclose(matched[2], 1.0)  # every year-matched partner is a 1950 film
    assert plain[2].min() == 0.0  # the plain baseline also draws 2010 films
    # unchanged default: same as before the option existed
    assert np.allclose(plain[2], pair_scores(sims, ml, cl, seed=0)[2])


def test_premise_measures():
    from evals.metrics import llm_outputs as m

    rows = [
        {"ok": True, "raw": '{"premise": "A man relives the same day until he changes.", "kind": "Time-loop comedy",'
                            ' "tone": "wry", "structure": "nonlinear, repetitive"}'},
        {"ok": True, "raw": '{"premise": "A German officer leads a war.", "kind": "war epic",'
                            ' "tone": "melancholy, cerebral", "structure": "linear"}'},
        {"ok": False, "raw": ""},
    ]
    out = m.premise_measures(rows)
    assert out["valid"] == 2 and out["nonlinear_share"] == 0.5 and out["linear_share"] == 0.5
    assert out["forbidden_words"] == 1 and out["example_echo"] == 2 and out["distinct_kind_share"] == 1.0
    assert "style_named_share" not in out


def test_premise_rows_split_the_joined_line():
    import json

    from evals.metrics import llm_outputs as m

    rows = m.premise_rows({
        "Q1": "Time travel comedy. A teenager is sent back in time. Tone: playful, nostalgic. Style: none-free style.",
        "Q2": "Heist thriller. A crew plans one last job. Tone: tense.",
        "Q3": "War drama. Soldiers wait.",
        "Q4": "no full stop",
    }, {"Q1": "Back to the Future"})
    d = [json.loads(r["raw"]) if r["ok"] else None for r in rows]
    assert d[0] == {"kind": "Time travel comedy", "premise": "A teenager is sent back in time",
                    "tone": "playful, nostalgic", "style": "none-free style"}
    assert d[1]["tone"] == "tense" and d[1]["style"] == "none"
    assert d[2] == {"kind": "War drama", "premise": "Soldiers wait", "tone": "", "style": "none"}
    assert rows[3]["ok"] is False and rows[0]["title"] == "Back to the Future"
    assert m.premise_measures(rows)["valid"] == 3


def test_premise_measures_v3_style():
    from evals.metrics import llm_outputs as m

    rows = [
        {"ok": True, "title": "Breathless", "raw": '{"premise": "A thief runs.", "kind": "crime drama",'
                                                   ' "tone": "cool", "style": "French New Wave"}'},
        {"ok": True, "title": "Metropolis", "raw": '{"premise": "Workers revolt in Metropolis.", "kind": "sci-fi",'
                                                   ' "tone": "grand", "style": "Dogme 95"}'},
        {"ok": True, "title": "Heat", "raw": '{"premise": "A cop hunts a thief.", "kind": "heist thriller",'
                                             ' "tone": "tense", "style": "none"}'},
    ]
    out = m.premise_measures(rows)
    assert "nonlinear_share" not in out and out["forbidden_words"] == 0  # "French" in style is allowed
    assert out["style_named_share"] == 0.67 and out["distinct_style_share"] == 1.0
    assert out["style_example_echo"] == 1 and out["title_in_answer"] == 1
    assert out["style_place_share"] == 0.33 and out["style_american_share"] == 0.0


def test_run_record_uses_the_premise_snapshot_fingerprint(tmp_path, monkeypatch):
    import json

    from moviegraph.publish import run_registry

    (tmp_path / "llm").mkdir()
    (tmp_path / "llm" / "premise-v2.json").write_text(json.dumps({"fingerprint": "8b011005502dc321"}))
    monkeypatch.setattr(run_registry, "DATA", tmp_path)
    (tmp_path / "llm" / "premise-v3.json").write_text(json.dumps({"fingerprint": "262333ea00e1c6fc"}))
    fp = run_registry._premise_fingerprint
    assert fp({"movie_doc": {}, "premise": {"premise_file": "premise-v2.parquet"}}, "now") == "8b011005502dc321"
    assert fp({"premise": {}, "style": {}}, "now") == "now"
    assert fp({"movie_doc": {"premise": True, "premise_file": "premise-v2.parquet"}}, "now") == "8b011005502dc321"
    assert "missing" in fp({"premise": {"premise_file": "premise-v9.parquet"}}, "now")
    blend = {"movie_doc": {}, "premise_v3": {"builder": "premise", "premise_file": "premise-v3.parquet"},
             "premise_v5": {"builder": "premise"}, "style_v3": {"builder": "style", "premise_file": "premise-v3.parquet"}}
    assert run_registry._prompts(blend) == {"themes", "reception_summary", "premise"}
    assert fp(blend, "now") == "262333ea00e1c6fc+now"


def test_block_builder_setting():
    from moviegraph.features.blocks import builder_of

    assert builder_of("premise_v3", {"builder": "premise"}) == "premise" and builder_of("era", {}) == "era"


def test_pairs_resolve_flags_missing_ambiguous_and_same_series():
    from evals.metrics.pairs import resolve

    films = pl.DataFrame({"qid": ["a", "b", "c", "d1", "d2"], "title": ["A", "B", "C", "D", "D"],
                          "year": [2000, 2001, 2002, 2003, 2003]})
    pairs = pl.DataFrame({"source_title": ["A", "A", "A", "A"], "source_year": [2000] * 4,
                          "target_title": ["B", "C", "D", "Z"], "target_year": [2001, 2002, 2003, 1999],
                          "source_qid": [None] * 4, "target_qid": [None] * 4},
                         schema_overrides={"source_qid": pl.String, "target_qid": pl.String})
    out, problems = resolve(pairs, films, {"a": "s1", "c": "s1"})
    assert out["target_qid"].to_list()[:2] == ["b", "c"]
    assert len(problems) == 3
    assert any("same series" in p for p in problems)
    assert any("D (2003): 2 catalog matches" in p for p in problems)
    assert any("Z (1999): 0 catalog matches" in p for p in problems)


def test_pairs_ranks_and_recall():
    from evals.metrics.pairs import paired_bootstrap, recall, target_ranks

    sims = pl.DataFrame({"qid": ["a", "a", "a"], "similar_qid": ["x", "y", "z"], "rank": [1, 7, 30]})
    pairs = pl.DataFrame({"source_qid": ["a", "a", "a", "a"], "target_qid": ["x", "y", "z", "w"]})
    r = target_ranks(sims, pairs)
    assert r.tolist() == [1, 7, 30, 0]                     # w is not among the candidates
    assert recall(r, 5) == 0.25 and recall(r, 20) == 0.5 and recall(r, 50) == 0.75
    d = paired_bootstrap(r, np.zeros(4, dtype=int), ["a"] * 4, 20, n_boot=50)
    assert np.allclose(d, 0.5)                             # one source: every resample is the whole set


def test_premise_measures_comedy_kind():
    import json as _json

    from evals.metrics.llm_outputs import premise_measures

    def row(qid, kind):
        return {"ok": True, "qid": qid, "title": "X", "raw": _json.dumps(
            {"premise": "a man does a thing", "kind": kind, "tone": "wry, dry", "style": "none"})}
    rows = [row("c1", "political satire"), row("c2", "buddy comedy"), row("d1", "deadpan crime drama"),
            row("d2", "survival drama")]
    out = premise_measures(rows, comedies={"c1", "c2"})
    assert out["comedies"] == 2 and out["comedy_kind_share"] == 0.5 and out["comedy_kind_noncomedy"] == 1
    assert "comedy_kind_share" not in premise_measures(rows)


def test_forbidden_words_skip_black_comedy():
    from evals.metrics.llm_outputs import FORBIDDEN

    assert not FORBIDDEN.search("Psychological thriller, Black comedy")
    assert FORBIDDEN.search("A young Black man")


def test_premise_measures_bare_comedy_kind_and_kind_echo():
    import json as _json

    from evals.metrics.llm_outputs import premise_measures

    def row(qid, kind):
        return {"ok": True, "qid": qid, "title": "X", "raw": _json.dumps(
            {"premise": "a man does a thing", "kind": kind, "tone": "wry, dry", "style": "none"})}
    rows = [row("c1", "absurdist comedy"), row("c2", "multiverse absurdist comedy"), row("c3", "Black comedy, satire"),
            row("d1", "Absurdist body-swap comedy")]
    out = premise_measures(rows, comedies={"c1", "c2", "c3"})
    assert out["comedy_kind_bare"] == 2 and out["kind_example_echo"] == 1


def test_spotcheck_names_same_director_films_in_the_main_list(tmp_path, monkeypatch):
    import polars as pl

    from evals import run

    csv = tmp_path / "spot.csv"
    csv.write_text("title,year,country,genre,what_to_check,qid\nS,2000,,,,S\n", encoding="utf-8")
    monkeypatch.setattr(run, "SPOTCHECK", csv)
    films = pl.DataFrame({"qid": ["S", "A", "B", "C"], "title": ["S", "A", "B", "C"], "year": [2000, 2001, 2002, 2003]})
    sims = pl.DataFrame({"qid": ["S"] * 3, "similar_qid": ["A", "B", "C"], "rank": [1, 2, 3],
                         "score": [0.9, 0.8, 0.7], "same_director": [False, True, True]})
    out = run.spotcheck_report(films, sims, "v", top_n=1, director_rows={"S": []}, shown=2)
    assert "*Same director, in the main list below the top 1:* B (2002) #2" in out
    assert "C (2003)" not in out   # rank 3 is outside the main list, so the director row shows it instead


def test_cluster_name_measures_count_repeats():
    from evals.metrics.llm_outputs import cluster_name_measures

    recs = [{"name": "War Epics", "parent_name": "War Epics", "group": 1},
            {"name": "Rom-Com Revival", "parent_name": "Romance", "group": 2},
            {"name": "rom com revival", "parent_name": "Romance", "group": 2},
            {"name": "Pixar Anthology", "parent_name": "Romance", "group": 2}]
    m = cluster_name_measures(recs)
    assert (m["same_as_parent"], m["sibling_repeats"], m["anthology"], m["brand_words"]) == (1, 2, 1, 1)


def test_name_label_score_is_stratified():
    import polars as pl

    from evals.metrics.name_labels import score

    fit = pl.DataFrame({"item_id": [f"i{k}" for k in range(10)], "fits": [True] * 8 + [False] * 2})
    labels = pl.DataFrame({"item_id": ["i0", "i1", "i8", "i9"], "fits": ["y", "n", "y", "n"]})
    s = score(labels, fit)
    assert (s["precision"], s["fit_among_rejected"], s["agreement"]) == (0.5, 0.5, 0.5)
    assert s["est_fit"] == 0.5 and s["est_fit_low"] < 0.5 < s["est_fit_high"]


def test_name_fit_gate_value_uses_labels_only_when_current(tmp_path):
    import polars as pl

    from evals.metrics.name_labels import gate_value

    fit = pl.DataFrame({"item_id": [f"i{k}" for k in range(10)], "fits": [True] * 8 + [False] * 2})
    path = tmp_path / "labels.csv"
    assert gate_value(fit, path)["cluster_name_fit_source"] == "uncalibrated" and "cluster_name_fit" not in gate_value(fit, path)  # no labels file: missing, the gate fails
    pl.DataFrame({"item_id": ["i0", "i1", "i8", "i9"], "fits": ["y", "y", "y", "y"]}).write_csv(path)
    g = gate_value(fit, path)
    assert g["cluster_name_fit_source"] == "calibrated_low95" and g["cluster_name_fit_judge"] == 0.8
    assert g["cluster_name_fit"] == g["cluster_name_labels"]["est_fit_low"]
    pl.DataFrame({"item_id": ["i0", "gone"], "fits": ["y", "y"]}).write_csv(path)  # names changed since labelling
    g = gate_value(fit, path)
    assert g["cluster_name_fit_source"] == "uncalibrated" and g["cluster_name_labels"]["stale"]
    # a sample drawn on another judge's verdicts is stale too (eval-runs E35); unknown either side: not checked
    judged = fit.with_columns(pl.lit("fpA").alias("judge"))
    labels = pl.DataFrame({"item_id": ["i0", "i1", "i8", "i9"], "fits": ["y", "y", "y", "y"]})
    labels.with_columns(pl.lit("fpA").alias("sampled_by")).write_csv(path)
    assert gate_value(judged, path)["cluster_name_fit_source"] == "calibrated_low95"
    labels.with_columns(pl.lit("fpB").alias("sampled_by")).write_csv(path)
    g = gate_value(judged, path)
    assert g["cluster_name_fit_source"] == "uncalibrated" and g["cluster_name_labels"]["sampled_by"] == ["fpB"]
    assert gate_value(fit, path)["cluster_name_fit_source"] == "calibrated_low95"


def test_reason_label_score():
    import polars as pl

    from evals.metrics.reason_labels import score

    labels = pl.DataFrame({"item_id": ["a", "b", "c", "d", "e"], "supported": ["y", "Yes", "n", "no", ""]})
    verdicts = pl.DataFrame({"item_id": ["a", "b", "c", "d", "e"], "judge": [True, False, True, False, True]})
    s = score(labels, verdicts)
    assert (s["labelled"], s["judged"], s["human_supported"], s["agreement"]) == (4, 4, 0.5, 0.5)
    assert (s["false_accepts"], s["false_rejects"], s["unsupported_precision"], s["unsupported_recall"]) == (1, 1, 0.5, 0.5)


def test_one_film_tone_words():
    from evals.metrics.llm_outputs import one_film_tone_words

    ev = "Premise of A: Thriller. A heist. Tone: tense, wry, suspenseful.\nPremise of B: Drama. A trial. Tone: tense, bleak."
    assert one_film_tone_words(ev, "Both are tense and suspenseful thrillers.") == {"suspenseful"}
    assert one_film_tone_words(ev, "Both are tense crime stories.") == set()


def test_one_film_tone_words_normalizes():
    from evals.metrics.llm_outputs import tone_words_one_film

    assert tone_words_one_film(["light-hearted", "playful"], ["lighthearted", "witty"], "Both are lighthearted.") == set()
    assert tone_words_one_film(["bittersweet"], ["slightly bittersweet"], "Both are bittersweet.") == set()
    assert tone_words_one_film(["lighthearted humorous"], ["lighthearted"], "Both are humorous.") == {"humorous"}


def test_tone_words_unlisted_drops_words_listed_for_both():
    from evals.metrics.llm_outputs import tone_words_unlisted

    ev = ("Premise of A: Dark comedy thriller. A plot. Tone: wry, tense.\n"
          "Premise of B: Dark comedy thriller. A plot. Tone: bleak, tense.\nShared genres: thriller\n"
          "Shared themes: none\nShared people: none")
    assert tone_words_unlisted(ev, ["wry", "tense"], ["bleak", "dark", "tense"], "Both are dark, wry thrillers.") == {"wry"}


def test_name_coverage_words_phrases_and_eras():
    from collections import Counter

    from evals.metrics.name_coverage import grams, name_coverage

    bag = {"a": grams("a French New Wave crime film"), "b": grams("a French crime drama"), "c": grams("Hindi drama")}
    vocab = Counter({g: 99 for b in bag.values() for g in b}) | Counter()
    vocab["frenc new"] = 1  # phrases are paired greedily from the left: a rare "french new" leaves "new wave"
    years = {"a": 1960, "b": 1995, "c": 2010}
    r = name_coverage("French New Wave Classics", ["a", "b"], bag, years, vocab)
    assert r["words"] == {"new wave": 0.5, "french": 1.0, "classics": 1.0}  # the phrase is checked as one
    assert name_coverage("Bollywood Dramas", ["b", "c"], bag, years, vocab)["words"]["bollywood"] == 0.5  # -> hindi
    assert name_coverage("Fangtastic Sagas", ["a"], bag, years, vocab)["coverage"] is None  # nothing checkable
    assert name_coverage("90s Crime", ["a", "b"], bag, years, vocab)["words"]["90s"] == 0.5


def test_cluster_coherence_and_auc():
    import numpy as np

    from evals.metrics.cluster_coherence import auc, coherence, normalize

    v = normalize(np.array([[1, 0], [1, 0.1], [0, 1], [1, -0.1]], dtype=float))
    idx = {"a": 0, "b": 1, "c": 2, "d": 3}
    tight = coherence(v, idx, ["a", "b", "d"], ["a", "b"])
    loose = coherence(v, idx, ["a", "b", "c"], ["a", "c"])
    assert tight["rep_centroid"] > loose["rep_centroid"] and tight["rep_pairwise"] > loose["rep_pairwise"]
    assert auc([2, 3], [1]) == 1.0 and auc([1], [1]) == 0.5


def test_coherence_representatives_rule():
    from evals.metrics.cluster_coherence import representatives

    soft = {"a": False, "b": True, "c": False}
    assert representatives(["a", "b", "c"], soft, {"a": 1, "b": 9, "c": 5}, n=2) == ["c", "a"]  # core first
    assert representatives(["a", "b"], soft, {"a": 1, "b": 9}, n=2) == ["a", "b"]  # soft fills in


def test_name_fit_blank_label_sheet_is_unreported(tmp_path):
    import polars as pl

    from evals.gate import passes
    from evals.metrics.name_labels import gate_value

    fit = pl.DataFrame({"item_id": ["a", "b"], "fits": [True, True]})
    path = tmp_path / "labels.csv"
    pl.DataFrame({"item_id": ["a", "b"], "fits": ["", ""]}).write_csv(path)
    g = gate_value(fit, path)
    assert "cluster_name_fit" not in g and g["cluster_name_fit_judge"] == 1.0
    _ok, failures = passes(g)  # reported, not gated, since spec Decisions 2026-12-26: a blank sheet is just unreported
    assert not any(f.startswith("cluster_name_fit") for f in failures)
    assert "cluster_name_false_claims_max: missing" in failures


def test_name_claims_longest_match_and_threshold():
    from evals.metrics.name_claims import check, claims

    assert [c[0] for c in claims("Latin American Social Realism")] == ["latin american"]  # not also "american"
    assert [c[0] for c in claims("Marvel Cinematic Universe Films")] == ["marvel cinematic universe"]
    assert claims("Gritty Crime Thrillers") == []
    base = {"countries": set(), "series": "", "has_series": False, "genres": "", "lead": "", "first": ""}
    hindi = base | {"first": "x is a 2013 indian hindi-language heist film", "countries": {"India"}}
    telugu = base | {"first": "x is a 2015 indian telugu-language action film", "countries": {"India"}}
    facts = {f"h{i}": hindi for i in range(8)} | {"t1": telugu, "t2": telugu}
    reps = list(facts)
    assert check("Bollywood Heist Thrillers", reps, facts) == [
        {"claim": "bollywood", "kind": "language", "titles": 8, "of": 10, "holds": True}]
    facts["h0"] = telugu
    assert not check("Bollywood Heist Thrillers", reps, facts)[0]["holds"]  # 7 of 10
    assert check("Indian Heist Thrillers", reps, facts)[0]["holds"]


def test_label_page_marks_and_merge(tmp_path):
    import polars as pl

    from evals.metrics.label_page import marks, merge, write_page

    ev = "Premise of A: Corporate thriller. Tone: tense, wry.\nPremise of B: Crime drama. Tone: tense.\nShared genres: thriller\nShared people: none"
    m = dict(marks("Both films are wry corporate thrillers, tense crime dramas set in Mumbai.", ev))
    assert m["thrillers"] == "both" and m["tense"] == "both" and m["wry"] == "a" and m["corporate"] == "a"
    assert m["crime"] == "b" and m["Mumbai"] == "miss" and m["Both"] == "" and m["none" if "none" in m else "set"] == ""
    path = tmp_path / "labels.csv"
    pl.DataFrame({"item_id": ["a", "b"], "film_a": ["X", "Y"], "film_b": ["Z", "W"], "evidence": ["e", "f"],
                  "sentence": ["s", "t"], "supported": ["", ""], "note": ["", ""]}).write_csv(path)
    out = tmp_path / "page.html"
    assert write_page(out, path) == 2 and "localStorage" in out.read_text(encoding="utf-8")
    export = tmp_path / "export.csv"
    pl.DataFrame({"item_id": ["b", "a"], "supported": ["N", "y"], "note": ["no Mumbai", ""]}).write_csv(export)
    assert merge(export, path) == {"rows": 2, "y": 1, "n": 1}
    filled = pl.read_csv(path, infer_schema=False)
    assert filled.columns[-2:] == ["supported", "note"] and filled.filter(pl.col("item_id") == "b")["note"][0] == "no Mumbai"


def test_label_page_recheck_is_blind_and_compares(tmp_path):
    import polars as pl

    from evals.metrics.label_page import compare, write_page

    path = tmp_path / "labels.csv"
    ids = [f"i{k}" for k in range(10)]
    pl.DataFrame({"item_id": ids, "film_a": ["X"] * 10, "film_b": ["Z"] * 10, "evidence": ["e"] * 10,
                  "sentence": ["s"] * 10, "supported": [""] * 10, "note": [""] * 10}).write_csv(path)
    out = tmp_path / "recheck.html"
    assert write_page(out, path, recheck=4) == 4
    html = out.read_text(encoding="utf-8")
    assert "reason-labels-recheck:" in html and "reason_labels_recheck_export.csv" in html and "Recheck, slowly" in html
    first, second = tmp_path / "a.csv", tmp_path / "b.csv"
    pl.DataFrame({"item_id": ids, "supported": ["y"] * 10, "note": [""] * 10}).write_csv(first)
    pl.DataFrame({"item_id": ["i1", "i2"], "supported": ["y", "n"], "note": ["", "no style line"]}).write_csv(second)
    assert compare(first, second) == {"rechecked": 2, "same": 1, "changed": [("i2", "y", "n", "no style line")]}


def test_label_page_judged_shows_only_rejections(tmp_path):
    import polars as pl

    from evals.metrics.label_page import write_page

    path = tmp_path / "labels.csv"
    pl.DataFrame({"item_id": ["row_a", "row_b"], "film_a": ["X", "Y"], "film_b": ["Z", "W"], "evidence": ["e", "f"],
                  "sentence": ["s", "t"], "supported": ["", ""], "note": ["", ""]}).write_csv(path)
    out = tmp_path / "judged.html"
    assert write_page(out, path, judged={"row_b": "unsupported: tone"}) == 1
    html = out.read_text(encoding="utf-8")
    assert "unsupported: tone" in html and 'row_a' not in html and "reason_labels_judged_export.csv" in html


def test_judge_human_agreement_uses_only_the_gated_judge(tmp_path):
    import json

    import polars as pl

    from evals.metrics.reason_labels import COLUMNS, gate_agreement
    from moviegraph.llm import load_prompt
    from moviegraph.settings import load_config

    fp = load_prompt("judge_reason").fingerprint
    opts = load_config("models")["llm"]["prompt_options"]["judge_reason"]
    labels = tmp_path / "labels.csv"
    rows = [{c: "" for c in COLUMNS} | {"item_id": f"i{k}", "supported": s} for k, s in enumerate("yyyn")]
    pl.DataFrame(rows).write_csv(labels)

    def run(name, summary, verdicts):
        lines = [json.dumps({"summary": summary})] + [
            json.dumps({"qid": q, "ok": v is not None, "output": {"supported": v} if v is not None else None})
            for q, v in verdicts.items()]
        (tmp_path / name).write_text("\n".join(lines), encoding="utf-8")

    # an older judge version that agrees on everything must not count
    run("judge_reason-old.jsonl", {"fingerprint": "old", "prompt_options": opts},
        {"i0": True, "i1": True, "i2": True, "i3": False})
    run("judge_reason-now.jsonl", {"fingerprint": fp, "prompt_options": opts},
        {"i0": True, "i1": False, "i2": None})  # i2 no valid verdict, i3 not judged yet
    out = gate_agreement(labels, tmp_path)
    assert out["judge_human_runs"] == ["judge_reason-now.jsonl"]
    assert "judge_human_agreement" not in out  # i3 never judged: missing, so the gate fails
    run("judge_reason-now2.jsonl", {"fingerprint": fp, "prompt_options": opts}, {"i3": False})
    out = gate_agreement(labels, tmp_path)
    # agree on i0 and i3; i1 a false reject; i2 no verdict counts against: 2 of 4
    assert out["judge_human_agreement"] == 0.5 and out["judge_human_false_rejects"] == 1
    assert out["judge_human_no_verdict"] == 1
    # unlabelled rows: nothing gated
    pl.DataFrame([r | {"supported": ""} for r in rows]).write_csv(labels)
    assert gate_agreement(labels, tmp_path) == {}
