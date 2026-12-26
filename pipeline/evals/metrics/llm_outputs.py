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
  which the prompt forbids ("black comedy" is not counted, since 2026-12-21); a fixed list, so it misses names and places it does not hold.
- example_echo: answers repeating a prompt version's own examples: its premise sentence, or two or more of its
  tone adjectives (v1: EXAMPLE_PREMISE, EXAMPLE_TONE; v2: EXAMPLE_PREMISE_V2, EXAMPLE_TONE_V2).
- distinct_kind_share: distinct `kind` values (lowercased) per answer; premise_words: mean words of `premise`.
- v3 only (`style`): style_named_share, answers whose style is not "none"; distinct_style_share, distinct named
  styles per named style; style_example_echo, styles equal to an example (EXAMPLE_STYLE_V3); title_in_answer,
  answers whose premise, kind or tone uses a title word of 5+ letters; style_place_share, answers whose style names a
  country, region or industry (STYLE_PLACE); style_american_share, those saying American or Hollywood; top_styles,
  the five most common.
  forbidden_words leaves `style` out, since v3 allows countries and periods there.
- Any version, when `comedies` (catalog films with comedy among their top-level genres) is given, as bench-report
  does: comedies, how many valid answers are for comedies; comedy_kind_share, comedies whose `kind` names a kind of
  comedy (COMEDY_KIND: satire, parody, slapstick, deadpan ...; v4 asks for it); comedy_kind_noncomedy, non-comedies
  whose kind names one (a false positive, or a comic film Wikidata doesn't call a comedy); comedy_kind_bare,
  comedies whose kind is comedy-kind words alone ("absurdist comedy"), with no subject (COMEDY_BARE).
- kind_example_echo (any version): kinds containing one of the prompt's kind examples (EXAMPLE_KIND).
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
    r"Indian|Iranian|Russian|Soviet|Irish|Scottish|Australian|Jewish|Black(?! comedy)|African|Asian|Arab|Comanche|Nazi|"
    r"WWI|WWII|World War|Cold War|Vietnam|Holocaust|Middle East|(1[89]|20)\d\d)\b")
EXAMPLE_PREMISE = "relives the same day until he changes"  # premise v1's examples; v2's are below
EXAMPLE_TONE = ("melancholy", "slow-burn", "cerebral")
EXAMPLE_PREMISE_V2 = "agrees to one last job"
EXAMPLE_TONE_V2 = ("tense", "wry", "bleak")  # kept in v3
EXAMPLE_STYLE_V3 = ("dogme 95", "british kitchen-sink realism", "hong kong wuxia")
EXAMPLE_KIND = ("heist thriller", "survival drama", "body-swap comedy")  # v2-v4 kind examples (v5 drops the last)
COMEDY_BARE = re.compile(  # a kind with nothing but comedy-kind words: no subject left
    r"^(?:(?:satir\w*|parod\w*|spoof|slapstick|deadpan|absurd\w*|black|dark|screwball|romantic|rom-?com|farc\w*|"
    r"cringe|mockumentary|comed\w*|comic|film|and)[\s,/-]*)+$", re.IGNORECASE)
COMEDY_KIND = re.compile(  # the kinds of comedy premise v4 lists, and near variants, in a `kind` answer
    r"satir|parod|spoof|slapstick|deadpan|absurd|black comedy|dark comedy|screwball|romantic comedy|rom-?com|farc"
    r"|cringe|mockumentary", re.IGNORECASE)
STYLE_PLACE = re.compile(  # country, region or industry words in a v3 style answer
    r"\b(American|Hollywood|British|English|French|Italian|German|Japanese|Korean|Indian|Bollywood|Telugu|Tamil|"
    r"Hong Kong|Chinese|Iranian|Brazilian|Spanish|Mexican|Australian|Soviet|Russian|European|Latin American)\b",
    re.IGNORECASE)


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


def premise_measures(rows: list[dict[str, Any]], comedies: set[str] | None = None) -> dict[str, Any]:
    ok, qids = [], []
    for r in rows:
        if not r.get("ok"):
            continue
        try:
            ok.append(json.loads(re.search(r"\{.*\}", r["raw"], re.DOTALL).group(0)))
        except (AttributeError, json.JSONDecodeError):
            continue
        qids.append(r.get("qid"))
    n = max(len(ok), 1)
    out: dict[str, Any] = {"items": len(rows), "valid": len(ok)}
    if any("structure" in d for d in ok):  # v1, v2
        structure = [d.get("structure", "").lower() for d in ok]
        out["nonlinear_share"] = round(sum(bool(re.search(r"non-?linear", s)) for s in structure) / n, 2)
        out["linear_share"] = round(sum(bool(re.search(r"(?<!non)(?<!non-)\blinear", s)) for s in structure) / n, 2)
    # v3 allows countries and periods in `style` only, so style is not searched for forbidden words
    text = [" ".join(str(d.get(k, "")) for k in ("premise", "kind", "tone", "structure")) for d in ok]
    out["forbidden_words"] = sum(bool(FORBIDDEN.search(t)) for t in text)
    out["example_echo"] = sum(any(p in d.get("premise", "").lower()
                                  or sum(w in d.get("tone", "").lower() for w in t) >= 2
                                  for p, t in [(EXAMPLE_PREMISE, EXAMPLE_TONE), (EXAMPLE_PREMISE_V2, EXAMPLE_TONE_V2)])
                              for d in ok)
    out["distinct_kind_share"] = round(len({d.get("kind", "").lower().strip() for d in ok}) / n, 2)
    out["premise_words"] = round(sum(len(d.get("premise", "").split()) for d in ok) / n, 1)
    if any("style" in d for d in ok):  # v3
        styles = [d.get("style", "").strip().rstrip(".").lower() for d in ok]
        named = [s for s in styles if s not in ("none", "n/a", "no", "")]
        out["style_named_share"] = round(len(named) / n, 2)
        out["distinct_style_share"] = round(len(set(named)) / max(len(named), 1), 2)
        out["style_example_echo"] = sum(s in EXAMPLE_STYLE_V3 for s in named)
        out["style_place_share"] = round(sum(bool(STYLE_PLACE.search(s)) for s in named) / n, 2)
        out["style_american_share"] = round(sum(bool(re.search(r"american|hollywood", s)) for s in named) / n, 2)
        out["title_in_answer"] = sum(_title_words_in(r, d) for r, d in zip([r for r in rows if r.get("ok")], ok))
        out["top_styles"] = ", ".join(f"{s} ({c})" for s, c in Counter(named).most_common(5))
    if comedies is not None:  # any version: does `kind` name a kind of comedy (v4 asks for it on comedies)
        hit = [bool(COMEDY_KIND.search(d.get("kind", ""))) for d in ok]
        com = [q in comedies for q in qids]
        out["comedies"] = sum(com)
        out["comedy_kind_share"] = round(sum(h for h, c in zip(hit, com) if c) / max(sum(com), 1), 2)
        out["comedy_kind_noncomedy"] = sum(h for h, c in zip(hit, com) if not c)
        out["comedy_kind_bare"] = sum(bool(COMEDY_BARE.match(d.get("kind", "").strip(" ."))) for d, c in zip(ok, com) if c)
    out["kind_example_echo"] = sum(any(e in d.get("kind", "").lower() for e in EXAMPLE_KIND) for d in ok)
    return out


PREMISE_LINE = re.compile(r"^(?P<kind>.+?)\. (?P<premise>.+?)\.(?: Tone: (?P<tone>.+?)\.)?(?: Style: (?P<style>.+?)\.)?$",
                          re.DOTALL)


def premise_rows(lines: dict[str, str], titles: dict[str, str] | None = None) -> list[dict[str, Any]]:
    """Benchmark-style rows from a full run's joined lines (`data/llm/premise*.parquet`), so `premise_measures`
    measures a full run with the same code as a benchmark. The queue keeps only the line `postprocess` joined
    ("<Kind>. <Premise>. Tone: <tone>. Style: <style>."), so the fields are split back out: kind is the text before
    the first ". ", which mis-splits a kind with a full stop inside. A missing style becomes "none" (postprocess drops
    it then); a line that does not parse gets `ok: False`."""
    rows = []
    for q, line in lines.items():
        m = PREMISE_LINE.match((line or "").strip())
        row: dict[str, Any] = {"qid": q, "title": (titles or {}).get(q, ""), "ok": bool(m)}
        if m:
            d = {k: v or "" for k, v in m.groupdict().items()}
            d["style"] = d["style"] or "none"
            row["raw"] = json.dumps(d)
        rows.append(row)
    return rows


def _title_words_in(row: dict[str, Any], d: dict[str, Any]) -> bool:
    """Whether premise, kind or tone uses a title word of 5+ letters (v3 forbids the title)."""
    words = {w.lower() for w in re.findall(r"[^\W\d_]{5,}", row.get("title", ""))}
    text = " ".join(str(d.get(k, "")) for k in ("premise", "kind", "tone")).lower()
    return any(re.search(rf"\b{re.escape(w)}\b", text) for w in words)


BRAND_WORDS = re.compile(r"\b(marvel|mcu|dc|dceu|pixar|ghibli|disney|dreamworks|franchise|universe|bollywood|"
                         r"tollywood|kollywood|mollywood|telugu|tamil|hindi|malayalam|kannada)\b", re.IGNORECASE)


COUNTRY_WORDS = re.compile(r"\b(american|us|u\.s\.|british|english|indian|japanese|french|italian|korean|spanish|"
                           r"mexican|chinese|hong kong|german|latin american|nordic|scandinavian|european|asian|"
                           r"australian|canadian|irish|russian|soviet)\b", re.IGNORECASE)  # cluster_name v7 (F42)


ERA_WORDS = re.compile(r"\b(\d0s|19\d0s|20\d0s|classic|classics|modern|recent|retro|golden age|new wave|"
                       r"contemporary|vintage|old school)\b", re.IGNORECASE)


def _norm_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()


def cluster_name_measures(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Names of sub-clusters: records with `name`, `parent_name` and `group` (the parent). Counts names equal to
    the parent's (`same_as_parent`), names shared with a sibling (`sibling_repeats`: clusters whose name another
    cluster of the same group also has), `anthology`, and franchise, studio or industry words (`brand_words`, a
    proxy: these are right when every title shares them) and era words (`era_words`: a decade, "classic", "modern"
    and the like, which the name-fit judge often rejects: eval-runs E25). Records may have an empty parent_name."""
    groups: dict[Any, list[str]] = {}
    for r in records:
        groups.setdefault(r["group"], []).append(_norm_name(r["name"]))
    return {
        "items": len(records),
        "same_as_parent": sum(_norm_name(r["name"]) == _norm_name(r["parent_name"] or "") for r in records),
        "sibling_repeats": sum(n - len(set(ns)) + (n > len(set(ns))) for ns in groups.values() for n in [len(ns)]),
        "distinct_share": round(sum(len(set(ns)) for ns in groups.values()) / max(len(records), 1), 3),
        "anthology": sum("antholog" in r["name"].lower() for r in records),
        "brand_words": sum(bool(BRAND_WORDS.search(r["name"])) for r in records),
        "era_words": sum(bool(ERA_WORDS.search(r["name"])) for r in records),
        "country_words": sum(bool(COUNTRY_WORDS.search(r["name"])) for r in records),
    }


def cluster_name_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """A cluster_name benchmark's valid rows as `cluster_name_measures` records; a row without a parent is its own group."""
    return [{"name": r["output"]["name"], "parent_name": r["inputs"].get("parent_name", ""),
             "group": r["inputs"].get("parent_name") or r["qid"]}
            for r in rows if r.get("ok") and "inputs" in r]


SIGNAL_PARROT = re.compile(  # restating the evidence's signal labels instead of saying what is shared
    r"similar (style|styles|premise|premises|story|stories|themes)|same era|shared (genres|themes)|different premises",
    re.IGNORECASE)
_SENTENCE_START = {"Both", "The", "A", "An", "In", "While", "This", "These", "Each", "Like", "With"}


def unlisted_names(sentence: str, evidence: str) -> list[str]:
    """Capitalised word runs in the sentence that the evidence does not contain (a cheap proxy for invented
    people, places or titles; the judge is the real check)."""
    runs = re.findall(r"\b[A-Z][\w'’-]*(?:\s+[A-Z][\w'’-]*)*", sentence)
    out = []
    for run in runs:
        words = run.split()
        if words[0] in _SENTENCE_START:
            words = words[1:]
        if words and " ".join(words).lower() not in evidence.lower():
            out.append(" ".join(words))
    return out


def reason_measures(rows: list[dict[str, Any]], tones: dict[str, tuple[list[str], list[str]]] | None = None
                    ) -> dict[str, Any]:
    """Benchmark rows of the reason prompt (each with inputs.evidence and output). `tones`: "<qid>|<qid>" -> both
    films' tone lists (from the evidence JSON), for `one_film_tone`: sentences that give one film's tone word to
    both (llm-findings F25, F26), comparable across versions whether or not the tone is shown."""
    ok = [r for r in rows if r.get("ok")]
    words = [len(r["output"].split()) for r in ok]
    extra = {}
    if tones is not None:
        keyed = [(r, tones[k]) for r in ok if (k := r["qid"].split(":")[0]) in tones]
        hits = [tone_words_one_film(*t, r["output"]) for r, t in keyed]
        unlisted = [tone_words_unlisted(r["inputs"]["evidence"], *t, r["output"]) for r, t in keyed]
        extra = {"one_film_tone": sum(bool(h) for h in hits), "one_film_tone_unlisted": sum(bool(h) for h in unlisted),
                 "tone_checked": len(hits)}
    return extra | {
        "valid": len(ok),
        "mean_words": round(sum(words) / len(words), 1) if words else 0.0,
        "over_25_words": sum(w > 25 for w in words),
        "starts_both": sum(r["output"].startswith("Both") for r in ok),
        "signal_parrot": sum(bool(SIGNAL_PARROT.search(r["output"])) for r in ok),
        "unlisted_names": sum(bool(unlisted_names(r["output"], r["inputs"]["evidence"])) for r in ok),
    }


def judge_reason_measures(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Benchmark rows of the judge_reason prompt: the supported share is the faithfulness check (spec: >= 95%)."""
    ok = [r for r in rows if r.get("ok")]
    sup = sum(r["output"]["supported"] for r in ok)
    return {"valid": len(ok), "supported": sup, "supported_share": round(sup / len(ok), 3) if ok else 0.0,
            "claims": sum(len(r["output"]["unsupported_claims"]) for r in ok)}


TONE_PART = re.compile(r"Tone: (.+?)\.?\s*$")


def _tones(line: str) -> set[str]:
    m = TONE_PART.search(line)
    return {t.strip().lower() for t in re.split(r",|\band\b", m.group(1)) if t.strip()} if m else set()


def _word(w: str) -> str:
    return re.sub(r"[^a-z]", "", w.lower())  # "light-hearted," -> "lighthearted"


def one_film_tone_words(evidence: str, sentence: str) -> set[str]:
    """Single-word tone words that only one film's premise line has ("Tone: tense, wry, suspenseful.") and that the
    sentence uses: the most common unsupported claim in the reason labels (llm-findings F25), checked without an
    LLM. Multi-word tones and words found elsewhere in a sentence's sense are not handled."""
    a: set[str] = set()
    b: set[str] = set()
    for line in evidence.replace("\r", "").splitlines():
        if line.startswith("Premise of A:"):
            a = _tones(line)
        elif line.startswith("Premise of B:"):
            b = _tones(line)
    return tone_words_one_film(a, b, sentence)


TONE_STOP = {"", "a", "an", "and", "of", "the", "with", "in", "at", "times", "but", "yet", "very", "slightly"}


def tone_words_unlisted(evidence: str, a: set[str] | list[str], b: set[str] | list[str], sentence: str) -> set[str]:
    """`tone_words_one_film`, less the words the evidence lists for both films in another way: in a shared line
    (genres, themes, tone) or in both films' premise or style lines outside their tone parts ("Dark comedy
    thriller" in both premises, "dark fantasy" as a shared genre). The labels' rule (journal 2026-12-24); added
    after the full v5 run showed many of `one_film_tone`'s hits were such words."""
    hits = tone_words_one_film(a, b, sentence)
    if not hits:
        return hits
    shared: set[str] = set()
    side: dict[str, set[str]] = {"A": set(), "B": set()}
    for line in evidence.replace("\r", "").splitlines():
        text = TONE_PART.sub("", line)
        words = {_word(w) for w in text.split(":", 1)[-1].split()}
        if line.startswith(("Shared", "Both films'")) and not line.startswith("Shared people"):  # v8 names
            shared |= words
        elif m := re.match(r"(?:Premise|Style) of ([AB]):", line):
            side[m.group(1)] |= words
    return hits - shared - (side["A"] & side["B"])


def tone_words_one_film(a: set[str] | list[str], b: set[str] | list[str], sentence: str) -> set[str]:
    """The sentence's single-word tone words that are in only one of the two films' tone lists."""
    # compare normalized single words: "light-hearted" = "lighthearted", and multi-word tones ("slightly
    # bittersweet", "lighthearted humorous" with a missing comma) count by their words (fixed 2026-12-24: the first
    # version compared raw strings and skipped multi-word tones)
    wa = {_word(w) for t in a for w in t.split()} - TONE_STOP
    wb = {_word(w) for t in b for w in t.split()} - TONE_STOP
    return (wa ^ wb) & {_word(w) for w in sentence.split()}
