import threading
import time

from moviegraph.llm import load_prompt
from moviegraph.llm.jobs import call_with_validation, themes
from moviegraph.llm.ollama_client import OllamaClient
from moviegraph.llm.queue import WorkQueue
from moviegraph.llm.runner import queue_fingerprint


def test_request_body_adds_tag_options_and_schema():
    prompt = load_prompt("themes")
    client = OllamaClient({prompt.model: "qwen3:8b"}, host="http://unused", num_ctx=4096,
                          tag_options={"qwen3:8b": {"think": False}})
    body = client.body(prompt, "rendered")
    assert body["model"] == "qwen3:8b" and body["think"] is False
    assert body["format"] == prompt.schema
    assert body["options"] == {"temperature": prompt.temperature, "num_predict": prompt.max_tokens, "num_ctx": 4096}
    llama = OllamaClient({prompt.model: "llama3.1:latest"}, host="http://unused",
                         tag_options={"qwen3:8b": {"think": False}})
    assert "think" not in llama.body(prompt, "rendered")


def test_queue_fingerprint_changes_with_model_tag():
    prompt = load_prompt("themes")
    assert queue_fingerprint(prompt, "qwen3:8b") != queue_fingerprint(prompt, "llama3.1:latest")


def test_themes_items_and_postprocess():
    import polars as pl

    films = pl.DataFrame({"qid": ["Q1"], "popularity": [5.0], "title": ["Heat"], "plot": ["word " * 1000]})
    [(qid, prio, inputs)] = themes.build_items(films)
    assert qid == "Q1" and prio == 5.0 and inputs["title"] == "Heat"
    assert len(inputs["plot"].split()) == themes.MAX_PLOT_WORDS + 1  # + the "..." marker
    assert themes.postprocess({"themes": ["Heist ", "heist", "Cat-and-mouse.", "  Obsession", "self discovery",
                                          "Self-Discovery"]}) == ["heist", "cat and mouse", "obsession", "self discovery"]


def test_call_with_validation_retries_bad_json():
    prompt = load_prompt("themes")
    replies = iter(['{"themes": ["too few"]}', '{"themes": ' + str([f"t{i}" for i in range(8)]).replace("'", '"') + "}"])

    class Fake:
        def complete(self, prompt, rendered):
            return next(replies)

    out = call_with_validation(Fake(), prompt, {"title": "Heat", "plot": "A thief and a cop."})
    assert len(out["themes"]) == 8


def test_queue_runs_handlers_in_parallel(tmp_path):
    q = WorkQueue(tmp_path / "q.db")
    q.enqueue("themes", "fp", [(f"Q{i}", float(i), {"n": i}) for i in range(8)])
    active = peak = 0
    lock = threading.Lock()

    def handler(inp):
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
        time.sleep(0.05)
        with lock:
            active -= 1
        if inp["n"] == 3:
            raise ValueError("bad")
        return inp["n"]

    stats = q.run("themes", "fp", handler, hours=1, workers=4, max_attempts=1)
    assert peak > 1
    assert stats["done"] == 7 and stats["failed"] == 1
    assert [o for _, o in q.outputs("themes", "fp")] == [0, 1, 2, 4, 5, 6, 7]


def test_reception_summary_items_and_postprocess():
    import polars as pl
    import pytest

    from moviegraph.llm.jobs import reception_summary

    films = pl.DataFrame({"qid": ["Q1", "Q2"], "popularity": [5.0, 3.0], "title": ["Heat", "Short"],
                          "year": [1995, None], "reception": ["Critics praised it.", "x"],
                          "has_reception": [True, False]})
    [(qid, prio, inputs)] = reception_summary.build_items(films)
    assert qid == "Q1" and prio == 5.0
    assert inputs == {"title": "Heat", "year": 1995, "reception_text": "Critics praised it."}
    prompt = load_prompt("reception_summary")
    assert set(prompt.inputs) == set(inputs)
    pp = reception_summary.postprocess
    assert pp("Here is a summary of the critics' views:\n\nA tense,\n  slow crime epic.") == "A tense, slow crime epic."
    assert pp('Summary: "Quiet and melancholy."') == "Quiet and melancholy."
    assert pp("Here, critics found it slow.") == "Here, critics found it slow."
    with pytest.raises(ValueError):
        pp("Here is the summary:")


def test_reception_summary_drops_not_mentioned_sentences():
    from moviegraph.llm.jobs import reception_summary

    out = reception_summary.postprocess("Tense and patient. The pacing was not mentioned. Themes were not specifically "
                                        "discussed, but the score was praised.")
    assert out == "Tense and patient. Themes were not specifically discussed, but the score was praised."


def test_reception_summary_drops_cut_off_last_sentence():
    from moviegraph.llm.jobs import reception_summary

    assert reception_summary.postprocess('Lush and "gorgeous." Some found it "too busy", with a "vein of') == \
        'Lush and "gorgeous."'
    assert reception_summary.postprocess("Only one unfinished sentence") == "Only one unfinished sentence"


def test_premise_items_and_postprocess():
    import polars as pl

    from moviegraph.llm import load_prompt
    from moviegraph.llm.jobs import premise

    films = pl.DataFrame({"qid": ["Q1"], "popularity": [5.0], "title": ["Groundhog Day"], "plot": ["A day. " * 900]})
    [(qid, _, inputs)] = premise.build_items(films)
    assert qid == "Q1" and set(inputs) == set(load_prompt("premise").inputs)
    assert len(inputs["plot"].split()) == premise.MAX_PLOT_WORDS + 1
    out = premise.postprocess({"premise": "a weatherman relives the same day.", "kind": "time-loop comedy",
                               "tone": "Wry, Warm", "structure": "repeating day"})
    assert out == "Time-loop comedy. A weatherman relives the same day. Tone: wry, warm."  # structure left out (F13)
    assert premise.postprocess({"premise": "a man waits", "kind": "drama", "tone": " ", "structure": "linear"}) \
        == "Drama. A man waits."
    # v3: style is appended unless "none"; v2 answers (structure, no style) still work
    assert premise.postprocess({"premise": "a thief on the run", "kind": "crime drama", "tone": "cool",
                                "style": "Dogme 95."}) == "Crime drama. A thief on the run. Tone: cool. Style: Dogme 95."
    assert premise.postprocess({"premise": "a man waits", "kind": "drama", "tone": "flat", "style": "None"}) \
        == "Drama. A man waits. Tone: flat."
