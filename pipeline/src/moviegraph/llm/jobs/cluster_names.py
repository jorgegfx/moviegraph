"""Builds queue items for the 'cluster_name' job: a 2-5 word name and a one-line description per cluster
(prompt llm/prompts/cluster_name.md; spec "Groups" step 4).

Clusters come from `moviegraph clusters` for the active variant (data/clusters/<variant>/), both levels. Inputs:
- top_themes: the 10 LLM themes (data/llm/themes.parquet) with the highest TF-IDF for the cluster (tf = share of
  its members with the theme, idf = log of films over films with the theme), among themes held by at least
  `MIN_THEME_SHARE` of its members; from prompt v7 each with that share, "theme (NN%)";
- top_genres: the 3 most common top-level genres, with their share of members;
- top_countries (prompt v5): the 3 most common production countries (Wikidata P495), with their share of members;
- series (prompt v5): each series (Wikidata P179) that 2 or more of the 10 titles belong to, as "<series> (k of 10)",
  or "none". With the countries, these are facts that contradict an over-specific name ("Spaghetti Western" for a
  mostly American cluster, a franchise name for 5 of 10 titles; eval-runs E27, "Challenged");
- titles: the 10 most popular core members (not soft-assigned at that level; soft ones fill in if too few), as
  "Title (year)". These are also the cluster's `representative_qids`, which the name-fit judge sees.

Cache (spec: regenerate only when membership changes by more than 20%): each cluster's queue item id is
"<variant>:<level>:<hash of members>". When a cached name (data/clusters/<variant>/names.parquet) has members
with Jaccard >= 0.8 to a new cluster, the new cluster keeps the cached item id, whose queue row is already done,
so it is not named again.

Sub-clusters of a split broad cluster also get the parent's name, not to be repeated (prompt v4; v2 also sent each
sibling's 3 most popular titles and asked what sets the group apart, which made names worse: eval-runs E25; v3's
rule listing decades and countries primed them: llm-findings F19); they are built only once the parent has a name from the current prompt (names.parquet
`fingerprint`), so a session names broad clusters first and sub-clusters in a second round (runner: a job is
re-enqueued while new items appear). `benchmark_items` gives the sub-clusters of `BENCH_PARENTS` plus
`BENCH_RANDOM` other clusters (seed 0), with whatever parent names are cached. The only sub-cluster of an unsplit broad cluster has the same members and shares the
broad cluster's item, so it gets the same name (benchmarks.md, cluster_name v1). Results: names.parquet (cluster_id, parent_id, level, size, name, description,
top_themes, representative_qids, item_id, members, base_name).

Duplicate names (prompt v6; v5 doubled them, llm-findings F36): once every cluster has a name from the current
prompt, clusters whose names are equal (case and punctuation ignored) keep one: a broad cluster before a sub-cluster,
then the most popular. Each of the others gets a second item, "<item id>:dedupe:<hash>", with the `taken` input:
the duplicated name, its siblings' names and its parent's name. Its output becomes the cluster's name; the first
output stays as `base_name`, which is what duplicates are found on, so the result is stable across sessions. One
regeneration only: a name that still repeats is kept and counted (`cluster_name_measures`).

False membership claims (prompt v9; spec Decisions 2026-12-26, llm-findings F46): in the same round, a cluster whose
base name claims a country, industry, franchise, studio or movement that fewer than 8 of its 10 titles have
(`evals/metrics/name_claims.py`, the gate's check) gets the `rejected` input ('"Bollywood" fits 1 of the 10 titles')
and `rejected_name`, alongside `taken` if it is also a duplicate. One regeneration covers both. `benchmark_items(films,
"claims")` gives these items for the cached names of any prompt version.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from typing import Any

import polars as pl

from ...settings import DATA, RAW, load_config

PROMPT = "cluster_name"
N_THEMES, N_GENRES, N_COUNTRIES, N_TITLES = 10, 3, 3, 10
MIN_THEME_SHARE = 0.05
SHARE_VERSIONS = {7, 8}  # prompt versions shown each theme's member share (benchmarked only: F42, F43)
REUSE_JACCARD = 0.8  # membership changed by at most 20%
BENCH_RANDOM = 20
BENCH_PARENTS = (2, 3, 13, 22)  # split broad clusters whose v1 sub-cluster names repeated (eval-runs E24)
OUTPUT = DATA / "clusters"  # per variant: <variant>/names.parquet (set in `export`)


def _variant() -> str:
    return load_config("weights")["active_variant"]


def _paths(variant: str):
    d = DATA / "clusters" / variant
    return d / "assignments.parquet", d / "clusters.parquet", d / "names.parquet"


def tfidf_themes(members: dict[int, list[str]], themes: dict[str, list[str]], n: int = N_THEMES,
                 min_share: float = MIN_THEME_SHARE) -> dict[int, list[str]]:
    """Cluster id -> its top `n` themes by TF-IDF: tf = share of the cluster's members with the theme, idf =
    log(films / films with the theme) over every film in `themes`. Document frequency is counted over films, not
    clusters: generic themes ("redemption") reach 5% in nearly every cluster, so a cluster-level idf barely
    penalises them (eval: benchmarks.md, cluster_name v1)."""
    n_films = len(themes)
    df = Counter(t for ts in themes.values() for t in set(ts))
    out = {}
    for c, qids in members.items():
        counts = Counter(t for q in qids for t in set(themes.get(q, [])))
        scored = [(k / len(qids) * math.log(n_films / df[t]), t) for t, k in counts.items()
                  if k / len(qids) >= min_share and df[t]]
        out[c] = [t for _, t in sorted(scored, key=lambda x: (-x[0], x[1]))[:n]]
    return out


def theme_shares(top: list[str], qids: list[str], themes: dict[str, list[str]]) -> list[str]:
    """The TF-IDF themes as "theme (NN%)", NN the share of the cluster's members with it (prompt v7): v6 showed
    them bare, so the namer took a theme of 20% for the group's subject (llm-findings F38, the labels' causes)."""
    counts = Counter(t for q in qids for t in set(themes.get(q, [])))
    return [f"{t} ({counts[t] / len(qids):.0%})" for t in top]


def top_genres(qids: list[str], genres: dict[str, set[str]], n: int = N_GENRES) -> list[str]:
    counts = Counter(g for q in qids for g in genres.get(q, set()))
    return [f"{g} ({k / len(qids):.0%})" for g, k in counts.most_common(n)]


def top_countries(qids: list[str], countries: dict[str, list[str]], n: int = N_COUNTRIES) -> list[str]:
    counts = Counter(c for q in qids for c in set(countries.get(q, [])))
    return [f"{c} ({k / len(qids):.0%})" for c, k in counts.most_common(n)]


def title_series(reps: list[str], series: dict[str, list[str]], min_titles: int = 2) -> list[str]:
    counts = Counter(s for q in reps for s in set(series.get(q, [])))
    return [f"{s} ({k} of {len(reps)})" for s, k in sorted(counts.items(), key=lambda x: (-x[1], x[0]))
            if k >= min_titles]


def norm_name(name: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", name.lower()).split())


def dedupe(records: list[dict[str, Any]], base: dict[str, str]) -> dict[str, list[str]]:
    """item id -> the names it must not take, for every item whose `base` name (first output) repeats another
    item's: all but the one kept (a broad cluster first, then the highest priority, then the item id)."""
    items: dict[str, dict[str, Any]] = {}
    for r in records:
        items.setdefault(r["item_id"], r)
    groups: dict[str, list[dict[str, Any]]] = {}
    for i, r in items.items():
        if i in base:
            groups.setdefault(norm_name(base[i]), []).append(r)
    out = {}
    for rs in groups.values():
        rs.sort(key=lambda r: (r["level"] != "broad", -r["priority"], r["item_id"]))
        for r in rs[1:]:
            near = {base[x["item_id"]] for x in items.values() if x["item_id"] in base and x is not r
                    and r["level"] == x["level"] == "sub" and x["parent_id"] == r["parent_id"]}
            taken: dict[str, str] = {}  # one spelling per normalised name
            for t in [*sorted(near), base[r["item_id"]], r["inputs"]["parent_name"]]:
                if t:
                    taken.setdefault(norm_name(t), t)
            out[r["item_id"]] = sorted(taken.values(), key=str.lower)
    return out


def false_claims(records: list[dict[str, Any]], base: dict[str, str], films: pl.DataFrame,
                 labels: dict[str, str]) -> dict[str, list[str]]:
    """item id -> its base name's false membership claims, as '"Bollywood" fits 1 of the 10 titles' (prompt v9;
    the gate's check, evals/metrics/name_claims.py, spec Decisions 2026-12-26)."""
    from evals.metrics.name_claims import check, film_facts

    facts = film_facts(films, labels)
    out: dict[str, list[str]] = {}
    for r in records:
        i = r["item_id"]
        if i in base and i not in out:
            bad = [f'"{c["claim"]}" fits {c["titles"]} of the {c["of"]} titles'
                   for c in check(base[i], r["representative_qids"], facts) if not c["holds"]]
            if bad:
                out[i] = bad
    return out


def jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0


def _fingerprint() -> str:
    from ..prompts import load_prompt

    return load_prompt(PROMPT).fingerprint


def plan(films: pl.DataFrame, variant: str | None = None, any_parent: bool = False,
         with_dedupe: bool = True, any_base: bool = False) -> list[dict[str, Any]]:
    """One record per cluster: ids, level, size, members, representative qids, prompt inputs and item id. A
    sub-cluster of a split broad cluster gets `needs_parent` and, if its parent has a cached name from the current
    prompt (any prompt with `any_parent`), the `parent_name` input."""
    from ...features.genres import top_level_genres

    variant = variant or _variant()
    a_path, c_path, n_path = _paths(variant)
    a = pl.read_parquet(a_path)
    clusters = pl.read_parquet(c_path)
    info = films.select("qid", "title", "year", "popularity")
    pop = {q: p or 0.0 for q, p in info.select("qid", "popularity").iter_rows()}
    label = {q: f"{t} ({y})" if y else t for q, t, y in info.select("qid", "title", "year").iter_rows()}
    themes = dict(pl.read_parquet(DATA / "llm" / "themes.parquet").iter_rows())
    genres = top_level_genres(films, load_config("genres"))
    names = dict(pl.read_parquet(RAW / "labels.parquet").select("qid", "label").iter_rows())
    countries = {q: [names[c] for c in cs or [] if names.get(c)]  # unlabelled ids are left out, not shown
                 for q, cs in films.select("qid", "country_qids").iter_rows()}
    series = {q: [names[x] for x in ss or [] if names.get(x)] for q, ss in films.select("qid", "series_qids").iter_rows()}
    cached = pl.read_parquet(n_path).to_dicts() if n_path.exists() else []
    fp = _fingerprint()
    from ..prompts import load_prompt

    shares = load_prompt(PROMPT).version in SHARE_VERSIONS
    parent_names = {x["cluster_id"]: x.get("base_name") or x["name"] for x in cached if x["level"] == "broad"
                    and (any_parent or x.get("fingerprint") == fp)}

    records = []
    broad_item: dict[int, str] = {}
    subs_of = Counter(clusters.filter(pl.col("level") == "sub")["parent_id"].to_list())
    for level, id_col, soft_col in (("broad", "cluster_id", "soft"), ("sub", "subcluster_id", "sub_soft")):
        members: dict[int, list[str]] = {}
        core: dict[int, list[str]] = {}
        for q, c, soft in a.select("qid", id_col, soft_col).iter_rows():
            members.setdefault(c, []).append(q)
            if not soft:
                core.setdefault(c, []).append(q)
        top = tfidf_themes(members, themes)
        for row in clusters.filter(pl.col("level") == level).iter_rows(named=True):
            c = row["cluster_id"]
            qs = members[c]
            by_pop = sorted(core.get(c, []), key=lambda q: -pop.get(q, 0))
            rest = sorted(set(qs) - set(by_pop), key=lambda q: -pop.get(q, 0))
            reps = (by_pop + rest)[:N_TITLES]
            item_id = f"{variant}:{level}:{hashlib.sha256(','.join(sorted(qs)).encode()).hexdigest()[:12]}"
            mset = set(qs)
            best = max((x for x in cached if x["level"] == level), key=lambda x: jaccard(mset, set(x["members"])),
                       default=None)
            if best and jaccard(mset, set(best["members"])) >= REUSE_JACCARD:
                item_id = best["item_id"]
            if level == "broad":
                broad_item[c] = item_id
            elif subs_of[row["parent_id"]] == 1:  # the only sub-cluster of an unsplit broad one: same name
                item_id = broad_item[row["parent_id"]]
            needs_parent = level == "sub" and subs_of[row["parent_id"]] > 1
            records.append({
                "cluster_id": c, "parent_id": row["parent_id"], "level": level, "size": len(qs),
                "members": sorted(qs), "representative_qids": reps, "top_themes": top[c], "item_id": item_id,
                "priority": float(sum(pop.get(q, 0) for q in reps)), "needs_parent": needs_parent,
                "inputs": {"top_themes": ", ".join(theme_shares(top[c], qs, themes) if shares else top[c]) or "(none)",
                           "top_genres": ", ".join(top_genres(qs, genres)) or "(none)",
                           "top_countries": ", ".join(top_countries(qs, countries)) or "(none)",
                           "series": ", ".join(title_series(reps, series)) or "none",
                           "titles": "; ".join(label[q] for q in reps), "parent_name": "", "taken": "",
                           "rejected": "", "rejected_name": ""},
            })
    for r in records:  # parent name for sub-clusters of split broad clusters
        if r["needs_parent"] and r["parent_id"] in parent_names:
            r["inputs"]["parent_name"] = parent_names[r["parent_id"]]
    current = [x for x in cached if any_base or x.get("fingerprint") == fp]
    ids = {r["item_id"] for r in records}
    if with_dedupe and current:
        base = {x["item_id"]: x.get("base_name") or x["name"] for x in current if x["item_id"] in ids}
        if len(base) == len(ids):  # every cluster named: duplicates can be told apart
            taken_of = dedupe(records, base)
            rejected_of = false_claims(records, base, films, names) if "rejected" in _inputs() else {}
            for item_id in sorted(set(taken_of) | set(rejected_of)):
                taken, rejected = taken_of.get(item_id, []), rejected_of.get(item_id, [])
                key = "|".join(taken) + ("#" + "|".join(rejected) if rejected else "")  # v6 ids when none rejected
                h = hashlib.sha256(key.encode()).hexdigest()[:8]
                for r in records:
                    if r["item_id"] == item_id:
                        r["dedupe_id"] = f"{item_id}:dedupe:{h}"
                        r["dedupe_inputs"] = r["inputs"] | {"taken": ", ".join(f'"{t}"' for t in taken),
                                                            "rejected": "; ".join(rejected),
                                                            "rejected_name": base[item_id] if rejected else ""}
    return records


def _inputs() -> list[str]:
    from ..prompts import load_prompt

    return load_prompt(PROMPT).inputs


def _items(records: list[dict[str, Any]]) -> list[tuple[str, float, dict[str, Any]]]:
    seen: dict[str, tuple[str, float, dict[str, Any]]] = {}
    for r in records:
        if r["needs_parent"] and not r["inputs"]["parent_name"]:
            continue  # named in a later round, once the parent has a name
        seen.setdefault(r["item_id"], (r["item_id"], r["priority"], r["inputs"]))
        if "dedupe_id" in r:
            seen.setdefault(r["dedupe_id"], (r["dedupe_id"], r["priority"], r["dedupe_inputs"]))
    return list(seen.values())


def build_items(films: pl.DataFrame) -> list[tuple[str, float, dict[str, Any]]]:
    """(item id, priority = popularity of the representatives, prompt inputs) per cluster that can be named now:
    broad clusters, and sub-clusters whose parent has a name from the current prompt."""
    return _items(plan(films))


def benchmark_items(films: pl.DataFrame, source: str | None = None) -> list[tuple[str, float, dict[str, Any]]]:
    """The sub-clusters of BENCH_PARENTS, then BENCH_RANDOM other items (seed 0), with the cached parent names
    (any prompt version). With `source`, a name-label CSV (evals/datasets/cluster_name_labels.csv): the labelled
    clusters, to set a new version's names beside the labelled ones (its `item_id` is the judge's, "<name item>:
    <hash>"). No `taken` line: a cluster whose v6 name came from the dedupe round is named afresh."""
    import random

    if source == "claims":  # the clusters whose cached name has a false claim, with the v9 line (F47)
        fix = [r for r in plan(films, any_parent=True, any_base=True) if r.get("dedupe_inputs", {}).get("rejected")]
        return list({r["dedupe_id"]: (r["dedupe_id"], r["priority"], r["dedupe_inputs"]) for r in fix}.values())
    recs = {r["item_id"]: r for r in plan(films, any_parent=True, with_dedupe=False)}
    items = _items(list(recs.values()))
    if source is not None:
        ids = {i.rsplit(":", 1)[0] for i in pl.read_csv(source, infer_schema=False)["item_id"]}
        return [it for it in items if it[0] in ids]
    fixed = [it for it in items if recs[it[0]]["level"] == "sub" and recs[it[0]]["parent_id"] in BENCH_PARENTS]
    rest = [it for it in items if it not in fixed]
    return fixed + random.Random(0).sample(rest, min(BENCH_RANDOM, len(rest)))


_CLAIMS: dict[str, Any] = {}


def _claim_context() -> tuple[dict[str, str], dict[str, dict[str, Any]]]:
    """("Title (year)" -> qid, the claim check's per-film facts), loaded once per process."""
    if not _CLAIMS:
        from evals.metrics.name_claims import film_facts

        from ...settings import CATALOG

        films = pl.read_parquet(CATALOG / "films.parquet")
        labels = dict(pl.read_parquet(RAW / "labels.parquet").select("qid", "label").iter_rows())
        by_label: dict[str, str] = {}
        for q, t, y in films.select("qid", "title", "year").iter_rows():
            by_label.setdefault(f"{t} ({y})" if y else t, q)
        _CLAIMS.update(by_label=by_label, facts=film_facts(films, labels))
    return _CLAIMS["by_label"], _CLAIMS["facts"]


def name_false_claims(name: str, titles: str) -> list[str]:
    """The false membership claims of `name` against the shown titles ("Title (year); …"), by the gate's check."""
    from evals.metrics.name_claims import check as claim_check

    by_label, facts = _claim_context()
    reps = [by_label[t] for t in titles.split("; ") if t in by_label]
    return [c["claim"] for c in claim_check(name, reps, facts) if not c["holds"]]


def check(output: dict[str, str], inputs: dict[str, Any]) -> None:
    """Rejects a renamed name (prompt v9: `rejected` set) that keeps a claim it was told is false or makes a new
    false one, by the gate's check on the shown titles; the queue retries it once, as for reasons (F34). If the retry
    fails too, `export` repairs the base name (`repaired_name`)."""
    if not inputs.get("rejected"):
        return
    if bad := name_false_claims(output["name"], inputs["titles"]):
        raise ValueError(f"name makes a false claim {bad}: {output['name']}")


def repaired_name(base: str, bad: list[str], top_genres: str) -> str:
    """`base` without its false claim words; if fewer than 2 words are left, "<Top genre> Films" (the first of
    the "genre (NN%)" input). The last resort after a failed rename (F48)."""
    text = re.sub(r"[-–]", " ", base)
    for w in bad:
        text = re.sub(rf"\b{re.escape(w)}\b", " ", text, flags=re.IGNORECASE)
    words = [w for w in re.sub(r"'s\b", "", text).split() if w.lower() not in ("of", "the", "and")]
    if len(words) >= 2:
        return " ".join(words)
    genre = re.sub(r"\s*\(.*", "", top_genres.split(",")[0]).strip() or "Film"
    return f"{genre.title()} Films"


def postprocess(data: dict[str, Any]) -> dict[str, str]:
    return {"name": data["name"].strip().strip('"'), "description": data["description"].strip()}


def export(rows: list[tuple[str, Any]]) -> pl.DataFrame:
    """names.parquet for the active variant: every current cluster whose item has an output."""
    from ...settings import CATALOG

    out = dict(rows)
    films = pl.read_parquet(CATALOG / "films.parquet")
    variant = _variant()
    fp = _fingerprint()
    recs = []
    for r in plan(films, variant):
        if r["item_id"] not in out:
            continue
        named = out.get(r.get("dedupe_id"), out[r["item_id"]])
        rejected = r.get("dedupe_inputs", {}).get("rejected")
        if rejected and r.get("dedupe_id") not in out:  # the rename failed twice: repair the base name (F48)
            base = out[r["item_id"]]
            bad = name_false_claims(base["name"], r["inputs"]["titles"])
            named = {"name": repaired_name(base["name"], bad, r["inputs"]["top_genres"]),
                     "description": base["description"]}
        recs.append({k: r[k] for k in ("cluster_id", "parent_id", "level", "size", "top_themes",
                                       "representative_qids", "item_id", "members")} | named
                    | {"fingerprint": fp, "base_name": out[r["item_id"]]["name"]})
    schema = {"cluster_id": pl.Int32, "parent_id": pl.Int32, "level": pl.Utf8, "size": pl.Int32,
              "top_themes": pl.List(pl.Utf8), "representative_qids": pl.List(pl.Utf8), "item_id": pl.Utf8,
              "members": pl.List(pl.Utf8), "name": pl.Utf8, "description": pl.Utf8, "fingerprint": pl.Utf8,
              "base_name": pl.Utf8}
    df = pl.DataFrame(recs, schema=schema)
    path = _paths(variant)[2]
    df.write_parquet(path)
    return df
