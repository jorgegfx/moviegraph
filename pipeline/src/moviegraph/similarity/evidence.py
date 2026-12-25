"""Reason evidence and short reason labels for every similar pair (spec "Similars" step 4, data model
`similar_movies.reason_labels`, `reason_evidence`) -> data/similars/<variant>-evidence.parquet.

For each (qid, similar_qid) of the 50 candidates:

- top_blocks: the two strongest kinds of block for the pair (versions of one block, premise_v3 and premise_v5,
  count as one kind, named by the stronger version). `reasons.block_rank: weighted` (the spec's rule) ranks by
  weight x block cosine; on B9 that is always the movie document and a premise block, since the document has 0.60 of
  the weight. `standardized` ranks by how unusual the block's cosine is for the pair, (cos - mean) / sd over all
  candidate pairs, which separates pairs (journal 2026-12-24). The redistribution of missing blocks' weight is
  ignored; a missing block (cosine 0) ranks last under both rules.
- reason_labels: short labels shown where there is no LLM sentence: shared people first ("same director"), then the
  top blocks' labels ("similar premise"; "same era" only within ERA_LABEL_YEARS), then "shared themes" when they
  share any.
- evidence (top `reasons.llm_top_n` only, else null): what the LLM may cite and the judge checks against, as JSON:
  both titles and years, the top blocks, shared genres, shared themes, shared people with their role, the block
  content behind the top blocks (both premise lines, without their tone, for a premise block; both styles for a
  style block), and the tone words both premise lines have (`shared_tone`; each film's full list is kept in
  `tones` for checks, not shown to the LLM). Since reason v6 the premise lines also lose their kind ("Sci-fi
  survival drama."): only the kind words both films have are shown (`shared_kind`; each film's kind is kept in
  `kinds`), because one film's kind given to both was most of the judge's rejections (eval-runs E28). The movie
  document's own content is the shared fields; its plot text is never evidence. Since reason v7 the style lines go
  the same way: one "Shared style" line with the words both films' styles have (`shared_style`; each film's style
  is kept in `styles`), because per-film styles were then given to both, and near-identical names ("Korean" and
  "South Korean neo-noir") read as different (llm-findings F30).
- has_shared: false when a pair shares no kind, tone, genre, theme or person; such pairs get no LLM sentence (their
  reason labels stand in), since the writer then refused or invented (E28).
"""

from __future__ import annotations

import json
import re
from typing import Any

import polars as pl

from ..features.blocks import split_style
from ..features.movie_docs import _genre, _names
from ..settings import CATALOG, DATA, RAW, SIMILARS, load_config

LLM = DATA / "llm"
BLOCK_LABELS = {  # label shown to users, and the evidence description given to the LLM
    "movie_doc": "similar story and themes", "plot": "similar plot", "premise_v3": "similar premise",
    "premise_v5": "similar premise", "premise": "similar premise", "style_v3": "similar style",
    "style_v5": "similar style", "style": "similar style", "era": "same era", "genre": "same genres",
    "themes": "shared themes", "director": "same director", "writer_style": "similar writing", "cast": "shared cast",
}
ROLES = [("director_qids", "director", None), ("writer_qids", "writer", None), ("cast_qids", "cast", 5)]
PERSON_LABELS = {"director": "same director", "writer": "same writer", "cast": "shared cast"}
MAX_LABELS = 3
MAX_THEMES = 6
ERA_LABEL_YEARS = 5  # "same era" only this close: era ranks in the top 2 for half of all candidates, 58% of them
                     # more than 5 years apart (journal 2026-12-24)


def kind(block: str) -> str:
    return re.sub(r"_v\d+$", "", block)


def top_blocks(row: dict[str, Any], weights: dict[str, float], n: int = 2,
               stats: dict[str, tuple[float, float]] | None = None) -> list[str]:
    """The n strongest block kinds: by weight x cosine, or by standardized cosine when `stats` (mean, sd) is given."""
    def key(b: str) -> float:
        cos = row.get(f"bs_{b}") or 0.0
        if stats is None:
            return weights[b] * cos
        mean, sd = stats[b]
        return (cos - mean) / sd if cos and sd else float("-inf")

    out: dict[str, str] = {}
    for b in sorted(weights, key=key, reverse=True):
        out.setdefault(kind(b), b)
        if len(out) == n:
            break
    return list(out.values())


def block_stats(similars: pl.DataFrame, blocks: list[str]) -> dict[str, tuple[float, float]]:
    """(mean, sd) of each block's cosine over the candidate pairs where the block is present (non-zero)."""
    out = {}
    for b in blocks:
        col = similars[f"bs_{b}"].filter(similars[f"bs_{b}"] != 0)
        out[b] = (float(col.mean()), float(col.std()))
    return out


TONE = re.compile(r"\s*Tone: (.+?)\.?\s*$")


def split_tone(text: str) -> tuple[str, list[str]]:
    """("<Kind>. <Premise>.", [tone words]) from a premise line without its style."""
    m = TONE.search(text)
    if not m:
        return text, []
    return text[: m.start()].rstrip(), [t.strip().lower() for t in re.split(r",|\band\b", m.group(1)) if t.strip()]


KIND_STOP = {"a", "an", "and", "of", "the", "with", "in", "on", "film", "story", "elements", "about", "for"}


def split_kind(text: str) -> tuple[str | None, str]:
    """("<Kind>", "<Premise>.") from a premise without its tone; (None, text) when there is no "<Kind>. " prefix."""
    head, sep, rest = text.partition(". ")
    if not sep or len(head.split()) > 8:
        return None, text
    return head.strip(), rest.strip()


def _kw(w: str) -> str:
    return re.sub(r"[^a-z]", "", w.lower())


def shared_kind(a: str, b: str) -> str:
    """The words of A's kind that B's kind also has, in A's order, comma parts kept: "Psychological thriller,
    Mystery drama" and "Psychological thriller, slow-burning mystery" -> "psychological thriller, mystery"."""
    wb = {_kw(w) for w in re.split(r"[\s,/]+", b)} - {""}
    parts = []
    for part in a.split(","):
        words = [w.lower() for w in part.split() if _kw(w) in wb and _kw(w) not in KIND_STOP]
        if words:
            parts.append(" ".join(words))
    return ", ".join(dict.fromkeys(parts))


def has_shared(ev: dict[str, Any]) -> bool:
    return bool(ev.get("shared_kind") or ev.get("shared_style") or ev.get("shared_tone") or ev.get("shared_genres") or ev.get("shared_themes")
                or ev.get("shared_people"))


def _premise_parts(line: str | None) -> tuple[str | None, str | None]:
    if not line:
        return None, None
    text, style = split_style(line)
    return text, style


def _shared_people(fa: dict[str, Any], fb: dict[str, Any], labels: dict[str, str]) -> list[dict[str, str]]:
    out = []
    for key, role, limit in ROLES:
        a = _names(fa.get(key), labels, limit)
        b = set(_names(fb.get(key), labels, limit))
        out += [{"name": n, "role": role} for n in a if n in b]
    return out


def pair(fa: dict[str, Any], fb: dict[str, Any], blocks: list[str], ctx: dict[str, Any]) -> tuple[list[str], dict]:
    """(reason_labels, evidence) for one pair; ctx holds labels, themes and premise lines by file."""
    labels = ctx["labels"]
    people = _shared_people(fa, fb, labels)
    ga = [_genre(g) for g in _names(fa.get("genre_qids"), labels)]
    gb = {_genre(g) for g in _names(fb.get("genre_qids"), labels)}
    tb = set(ctx["themes"].get(fb["qid"]) or [])
    themes = [t for t in (ctx["themes"].get(fa["qid"]) or []) if t in tb][:MAX_THEMES]
    ev: dict[str, Any] = {
        "film_a": {"title": fa["title"], "year": fa["year"]}, "film_b": {"title": fb["title"], "year": fb["year"]},
        "top_blocks": [BLOCK_LABELS.get(b, b) for b in blocks],
        "shared_genres": list(dict.fromkeys(g for g in ga if g in gb)), "shared_themes": themes, "shared_people": people,
    }
    # tone: per-film lists are kept for checks but only the shared words are shown (reason v5; llm-findings F25,
    # F26: one film's tone word given to both was the most common unsupported claim). From the top premise block,
    # else the variant's first premise block.
    tone_block = next((b for b in blocks if kind(b) == "premise"),
                      next((b for b in ctx["block_files"] if kind(b) == "premise"), None))
    if tone_block:
        file = ctx["block_files"][tone_block]
        ta = split_tone(_premise_parts(ctx["premises"].get(file, {}).get(fa["qid"]))[0] or "")[1]
        tb = split_tone(_premise_parts(ctx["premises"].get(file, {}).get(fb["qid"]))[0] or "")[1]
        if ta and tb:
            ev["tones"] = {"film_a": ta, "film_b": tb}
            ev["shared_tone"] = [t for t in ta if t in set(tb)]
    for b in blocks:
        k = kind(b)
        if k in ("premise", "style"):
            file = ctx["block_files"].get(b)
            pa, sa = _premise_parts(ctx["premises"].get(file, {}).get(fa["qid"]))
            pb, sb = _premise_parts(ctx["premises"].get(file, {}).get(fb["qid"]))
            if k == "premise" and pa and pb and "premises" not in ev:
                (ka, ra), (kb, rb) = split_kind(split_tone(pa)[0]), split_kind(split_tone(pb)[0])
                ev["premises"] = {"film_a": ra, "film_b": rb}
                if ka and kb:
                    ev["kinds"] = {"film_a": ka, "film_b": kb}
                    ev["shared_kind"] = shared_kind(ka, kb)
            if k == "style" and sa and sb and "styles" not in ev:
                ev["styles"] = {"film_a": sa, "film_b": sb}
                ev["shared_style"] = shared_kind(sa, sb)
    lab = list(dict.fromkeys(PERSON_LABELS[p["role"]] for p in people))
    close = fa.get("year") is not None and fb.get("year") is not None and abs(fa["year"] - fb["year"]) <= ERA_LABEL_YEARS
    lab += [BLOCK_LABELS.get(b, b) for b in blocks if b != "era" or close]
    if themes:
        lab.append("shared themes")
    return list(dict.fromkeys(lab))[:MAX_LABELS], ev


def render(ev: dict[str, Any]) -> str:
    """The evidence as the plain lines the reason prompt and the judge read. The "Shared …" names stay: renaming
    them "Both films' …" (reason v8) made reasons worse (llm-findings F32); copied names are caught by
    `reasons.postprocess` instead."""
    a, b = ev["film_a"], ev["film_b"]
    lines = [f"Film A: {a['title']} ({a['year']})", f"Film B: {b['title']} ({b['year']})"]
    # no line naming the top blocks: reason v2 restated those labels in 86 of 100 sentences (llm-findings F21);
    # the top blocks still choose which premise and style lines appear
    # no per-film premise lines since 2026-12-25: the writer gave one film's plot or setting to both (eval-runs
    # E30, about 16 of 37 rejections). The premises stay in the evidence JSON; their kind and tone reach the
    # prompt only as the shared kind and tone below
    if "shared_style" in ev:  # reason v7: the overlap only; per-film styles stay in `styles` for checks
        lines.append("Shared style: " + (ev["shared_style"] or "none"))
    if "shared_kind" in ev:
        lines.append("Shared kind: " + (ev["shared_kind"] or "none"))
    if "shared_tone" in ev:
        lines.append("Shared tone: " + (", ".join(ev["shared_tone"]) or "none"))
    lines.append("Shared genres: " + (", ".join(ev["shared_genres"]) or "none"))
    lines.append("Shared themes: " + (", ".join(ev["shared_themes"]) or "none"))
    people = ", ".join(f"{p['name']} ({p['role']})" for p in ev["shared_people"])
    lines.append("Shared people: " + (people or "none"))
    return "\n".join(lines)


def build(similars: pl.DataFrame, films: pl.DataFrame, block_cfg: dict[str, dict], ctx: dict[str, Any],
          llm_top_n: int = 5, block_rank: str = "weighted", n_blocks: int = 2) -> pl.DataFrame:
    if block_rank not in ("weighted", "standardized"):
        raise ValueError(f"reasons.block_rank must be weighted or standardized, not {block_rank!r}")
    weights = {b: c["weight"] for b, c in block_cfg.items()}
    stats = block_stats(similars, list(weights)) if block_rank == "standardized" else None
    by_qid = {f["qid"]: f for f in films.iter_rows(named=True)}
    rows = []
    for r in similars.iter_rows(named=True):
        blocks = top_blocks(r, weights, n_blocks, stats)
        lab, ev = pair(by_qid[r["qid"]], by_qid[r["similar_qid"]], blocks, ctx)
        rows.append({"qid": r["qid"], "similar_qid": r["similar_qid"], "rank": r["rank"], "top_blocks": blocks,
                     "reason_labels": lab,
                     "evidence": json.dumps(ev, ensure_ascii=False) if r["rank"] <= llm_top_n else None})
    return pl.DataFrame(rows, schema={"qid": pl.Utf8, "similar_qid": pl.Utf8, "rank": pl.Int16,
                                      "top_blocks": pl.List(pl.Utf8), "reason_labels": pl.List(pl.Utf8),
                                      "evidence": pl.Utf8})


def context(block_cfg: dict[str, dict]) -> dict[str, Any]:
    files = {b: c.get("premise_file") or "premise.parquet" for b, c in block_cfg.items()
             if c.get("builder") in ("premise", "style") or b in ("premise", "style")}
    premises = {f: dict(pl.read_parquet(LLM / f).select("qid", "premise").iter_rows()) for f in set(files.values())}
    return {"labels": dict(pl.read_parquet(RAW / "labels.parquet").select("qid", "label").iter_rows()),
            "themes": dict(pl.read_parquet(LLM / "themes.parquet").select("qid", "themes").iter_rows()),
            "premises": premises, "block_files": files}


def path(variant: str):
    return SIMILARS / f"{variant}-evidence.parquet"


def run(variant: str | None = None) -> pl.DataFrame:
    weights = load_config("weights")
    variant = variant or weights["active_variant"]
    block_cfg = weights["variants"][variant]["blocks"]
    df = build(pl.read_parquet(SIMILARS / f"{variant}.parquet"), pl.read_parquet(CATALOG / "films.parquet"),
               block_cfg, context(block_cfg), weights["reasons"]["llm_top_n"],
               weights["reasons"].get("block_rank", "weighted"), weights["reasons"]["evidence_blocks"])
    df.write_parquet(path(variant))
    return df
