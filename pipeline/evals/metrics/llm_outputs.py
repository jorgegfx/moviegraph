"""Automatic measures of saved LLM benchmark outputs (data/llm/benchmarks/*.jsonl), used by `moviegraph bench-report`.

These are cheap proxies for comparing models and prompt versions on the same sample, not judgments of quality:
the LLM judge and human labels come in milestone 5. Their definitions are fixed here so every number in
docs/benchmarks.md and docs/llm-findings.md can be recomputed from the saved files; change a definition only
together with a note in those docs. Known blind spots are listed in docs/llm-findings.md ("Measures").

Reception summaries (text output, compared against the film's Reception section):
- source_word_share: share of the summary's content words (letters only, lowercased, more than 3 letters, not in
  STOP_WORDS) found as substrings of the lowercased Reception text, averaged over summaries.
- unsupported_pacing: summaries that mention pace/pacing/paced while the Reception text has none of PACING_WORDS.
- generic_filler: summaries matching GENERIC_FILLER (stock phrases that carry no film-specific content).
- quotes_per_summary / with_quotes: double-quoted spans per summary / summaries with at least one.
- not_mentioned: summaries with a sentence saying a topic was not mentioned (NOT_MENTIONED).
- preamble (raw output starts with "Here..." or "Summary"), names_source (a critic or publication from
  PUBLICATIONS), has_digit, money_or_percent.

Themes (JSON output):
- themes_per_film, distinct_themes, shared_use_share (share of theme uses whose theme appears in >= 2 sample
  films: the themes block keeps only themes with min_films 2), and the most common themes.

Premise (JSON output, read from the raw answer):
- nonlinear_share / linear_share: answers whose `structure` says "nonlinear" (or "non-linear") / "linear" alone.
- forbidden_words: answers using a word from FORBIDDEN (nationalities, ethnicities, wars and periods, years),
  which the prompt forbids; a fixed list, so it misses names and places it does not hold.
- example_echo: answers repeating a prompt version's own examples: its premise sentence, or two or more of its
  tone adjectives (v1: EXAMPLE_PREMISE, EXAMPLE_TONE; v2: EXAMPLE_PREMISE_V2, EXAMPLE_TONE_V2).
- distinct_kind_share: distinct `kind` values (lowercased) per answer; premise_words: mean words of `premise`.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

_STOP = (
    "the a an and or of to in is was were with its it for as on by but that this film films movie critics critic "
    "some others also be been being from at their his her which while one more most than not no into has have had "
    "about")
STOP_WORDS = frozenset(_STOP.split())
PACING_CLAIM = re.compile(r"pac(e|ing|ed)", re.IGNORECASE)
PACING_WORDS = re.compile(r"pac(e|ing|ed)|slow|fast|brisk|drag|plodding|languid|tempo|rhythm")
GENERIC_FILLER = re.compile(r"themes (were|are) (appreciated|explored|noted)|overall|cohesive|engaging", re.IGNORECASE)
NOT_MENTIONED = re.compile(r"not (specifically |explicitly )?(mentioned|commented|discussed|addressed)|no mention",
                           re.IGNORECASE)
PREAMBLE = re.compile(r"\s*(here|summary)", re.IGNORECASE)
PUBLICATIONS = re.compile(r"Rotten Tomatoes|Metacritic|CinemaScore|Ebert|Variety|New York Times|Guardian|Times|"
                          r"Chronicle|Post|Empire|Hollywood Reporter|Tribune|Siskel|Kael|Rolling Stone")


FORBIDDEN = re.compile(
    r"\b(American|British|English|German|French|Italian|Spanish|Mexican|Brazilian|Japanese|Chinese|Korean|"
    r"Indian|Iranian|Russian|Soviet|Irish|Scottish|Australian|Jewish|Black|African|Asian|Arab|Comanche|Nazi|"
    r"WWI|WWII|World War|Cold War|Vietnam|Holocaust|Middle East|(1[89]|20)\d\d)\b")
EXAMPLE_PREMISE = "relives the same day until he changes"  # premise v1's examples; v2's are below
EXAMPLE_TONE = ("melancholy", "slow-burn", "cerebral")
EXAMPLE_PREMISE_V2 = "agrees to one last job"
EXAMPLE_TONE_V2 = ("tense", "wry", "bleak")


def load_run(path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """(summary, rows) of one benchmark file: the first line is {"summary": ...}, then one row per item."""
    lines = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return lines[0]["summary"], lines[1:]


def source_word_share(summary: str, source: str) -> float:
    words = [w for w in re.findall(r"[a-z]+", summary.lower()) if w not in STOP_WORDS and len(w) > 3]
    src = source.lower()
    return sum(w in src for w in words) / max(len(words), 1)


def summary_measures(rows: list[dict[str, Any]], sources: dict[str, str]) -> dict[str, Any]:
    """Measures for a reception_summary run; `sources` maps qid -> Reception text the model was given."""
    ok = [r for r in rows if r.get("ok")]
    outs = [r["output"] for r in ok]
    quotes = [len(re.findall(r'"[^"]+"', o)) for o in outs]
    n = max(len(outs), 1)
    return {
        "items": len(rows), "valid": len(ok),
        "mean_words": round(sum(len(o.split()) for o in outs) / n, 1),
        "source_word_share": round(sum(source_word_share(r["output"], sources[r["qid"]]) for r in ok) / n, 3),
        "unsupported_pacing": sum(bool(PACING_CLAIM.search(r["output"]))
                                  and not PACING_WORDS.search(sources[r["qid"]].lower()) for r in ok),
        "generic_filler": sum(bool(GENERIC_FILLER.search(o)) for o in outs),
        "quotes_per_summary": round(sum(quotes) / n, 1),
        "with_quotes": sum(q > 0 for q in quotes),
        "not_mentioned": sum(bool(NOT_MENTIONED.search(o)) for o in outs),
        "preamble": sum(bool(PREAMBLE.match(r.get("raw", ""))) for r in rows),
        "names_source": sum(bool(PUBLICATIONS.search(o)) for o in outs),
        "has_digit": sum(bool(re.search(r"\d", o)) for o in outs),
        "money_or_percent": sum(bool(re.search(r"[%$]", o)) for o in outs),
    }


def themes_measures(rows: list[dict[str, Any]], top: int = 5) -> dict[str, Any]:
    ok = [r for r in rows if r.get("ok")]
    films_per_theme = Counter(t for r in ok for t in set(r["output"]))
    uses = [t for r in ok for t in r["output"]]
    return {
        "items": len(rows), "valid": len(ok),
        "themes_per_film": round(len(uses) / max(len(ok), 1), 1),
        "distinct_themes": len(films_per_theme),
        "shared_use_share": round(sum(films_per_theme[t] >= 2 for t in uses) / max(len(uses), 1), 3),
        "most_common": ", ".join(f"{t} ({c})" for t, c in films_per_theme.most_common(top)),
    }


def premise_measures(rows: list[dict[str, Any]]) -> dict[str, Any]:
    ok = []
    for r in rows:
        if not r.get("ok"):
            continue
        try:
            ok.append(json.loads(re.search(r"\{.*\}", r["raw"], re.DOTALL).group(0)))
        except (AttributeError, json.JSONDecodeError):
            continue
    n = max(len(ok), 1)
    structure = [d.get("structure", "").lower() for d in ok]
    text = [" ".join(str(d.get(k, "")) for k in ("premise", "kind", "tone", "structure")) for d in ok]
    return {
        "items": len(rows), "valid": len(ok),
        "nonlinear_share": round(sum(bool(re.search(r"non-?linear", s)) for s in structure) / n, 2),
        "linear_share": round(sum(bool(re.search(r"(?<!non)(?<!non-)\blinear", s)) for s in structure) / n, 2),
        "forbidden_words": sum(bool(FORBIDDEN.search(t)) for t in text),
        "example_echo": sum(any(p in d.get("premise", "").lower()
                                or sum(w in d.get("tone", "").lower() for w in t) >= 2
                                for p, t in [(EXAMPLE_PREMISE, EXAMPLE_TONE), (EXAMPLE_PREMISE_V2, EXAMPLE_TONE_V2)])
                            for d in ok),
        "distinct_kind_share": round(len({d.get("kind", "").lower().strip() for d in ok}) / n, 2),
        "premise_words": round(sum(len(d.get("premise", "").split()) for d in ok) / n, 1),
    }
