import json

import pytest

from moviegraph.llm import PromptError, list_prompts, load_prompt
from moviegraph.llm.prompts import _parse


def test_every_prompt_file_loads():
    ids = list_prompts()
    assert {"reason", "themes", "reception_summary", "cluster_name", "judge_reason", "judge_cluster_name"} <= set(ids)
    for pid in ids:
        p = load_prompt(pid)
        assert p.fingerprint and p.version >= 1


def test_render_and_missing_input():
    p = load_prompt("reason")
    out = p.render(title_a="Heat", title_b="The Town", top_blocks="plot, themes",
                   shared_themes="heist, bank robbery", shared_people="none")
    assert "Heat" in out and "{{" not in out
    with pytest.raises(PromptError):
        p.render(title_a="Heat")


def test_unexpected_input_rejected():
    with pytest.raises(PromptError):
        load_prompt("reason").render(title_a="a", title_b="b", top_blocks="x", shared_themes="y",
                                     shared_people="z", extra="nope")


def test_json_validation():
    p = load_prompt("judge_reason")
    assert p.validate('{"supported": true, "unsupported_claims": []}')["supported"] is True
    assert p.validate('```json\n{"supported": false, "unsupported_claims": ["stars Pacino"]}\n```')
    with pytest.raises(PromptError):
        p.validate('{"supported": "yes"}')
    with pytest.raises(PromptError):
        p.validate("not json")


def test_inputs_must_match_template(tmp_path):
    bad = tmp_path / "bad.md"
    bad.write_text("---\nid: bad\nversion: 1\nmodel: m\ntemperature: 0\nmax_tokens: 5\n"
                   "inputs: [a]\noutput: text\n---\nHello {{ a }} and {{ b }}\n")
    with pytest.raises(PromptError, match="do not match"):
        _parse(bad)


def test_fingerprint_changes_with_body(tmp_path):
    def write(body):
        f = tmp_path / "x.md"
        f.write_text(f"---\nid: x\nversion: 1\nmodel: m\ntemperature: 0\nmax_tokens: 5\ninputs: []\noutput: text\n---\n{body}\n")
        return _parse(f).fingerprint
    assert write("one") != write("two")
