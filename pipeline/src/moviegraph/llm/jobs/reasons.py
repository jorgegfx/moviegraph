"""Builds queue items for the 'reason' job (prompt llm/prompts/reason.md): one sentence per similar pair, citing only
its evidence (similarity/evidence.py, run by `moviegraph evidence`).

Items: each of the `reasons.catalog_top_n` most popular films' top `reasons.llm_top_n` similars, as unordered pairs:
a pair in both films' top lists gets one sentence ("Both ..."), so B9's 50,000 directed pairs need 40,303 items.
The evidence comes from the direction where the pair ranks higher. Item id: "<qid>|<qid>:<hash of the evidence>",
so changing the evidence (e.g. `reasons.block_rank`) re-queues the pair. Priority: the more popular film's
popularity. Pairs that share nothing (`evidence.has_shared`) get no item since reason v6 (eval-runs E28); the
benchmark keeps them (`benchmark_items`) so its seeded sample stays the same 200 pairs as earlier versions.
Results: data/llm/reasons.parquet (source, target, item_id, reason_text, evidence).
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

import polars as pl

from ...settings import DATA, load_config
from ...similarity import evidence as ev

PROMPT = "reason"
# an evidence line name copied into the sentence ("with a Shared style and Shared genres of comedy"; llm-findings F31,
# F32): rejected, so the queue retries it once
LINE_NAME = re.compile(r"(?<!^)\bShared (kind|style|tone|genres|themes|people)\b")
OUTPUT = DATA / "llm" / "reasons.parquet"


def pairs(films: pl.DataFrame) -> list[dict[str, Any]]:
    """One record per unordered pair: source < target, the evidence JSON, and the more popular film's popularity."""
    weights = load_config("weights")
    variant, cfg = weights["active_variant"], weights["reasons"]
    path = ev.path(variant)
    if not path.exists():
        raise FileNotFoundError(f"{path} not found: run `moviegraph evidence` first")
    pop = films.select("qid", pl.col("popularity").fill_null(0.0))
    top = pop.sort("popularity", descending=True).head(cfg["catalog_top_n"])["qid"]
    e = (pl.read_parquet(path).filter((pl.col("rank") <= cfg["llm_top_n"]) & pl.col("qid").is_in(top))
         .join(pop, on="qid"))
    e = (e.with_columns(pl.min_horizontal("qid", "similar_qid").alias("source"),
                        pl.max_horizontal("qid", "similar_qid").alias("target"))
         .sort(["rank", "popularity"], descending=[False, True])
         .group_by("source", "target", maintain_order=True)
         .agg(pl.col("evidence").first(), pl.col("popularity").max()))
    out = []
    for r in e.iter_rows(named=True):
        text = ev.render(json.loads(r["evidence"]))
        h = hashlib.sha256(text.encode()).hexdigest()[:8]
        out.append(r | {"item_id": f"{r['source']}|{r['target']}:{h}", "text": text,
                        "shared": ev.has_shared(json.loads(r["evidence"]))})
    return out


def build_items(films: pl.DataFrame) -> list[tuple[str, float, dict[str, Any]]]:
    return [(p["item_id"], float(p["popularity"]), {"evidence": p["text"]}) for p in pairs(films) if p["shared"]]


def benchmark_items(films: pl.DataFrame) -> list[tuple[str, float, dict[str, Any]]]:
    return [(p["item_id"], float(p["popularity"]), {"evidence": p["text"]}) for p in pairs(films)]


def postprocess(text: str) -> str:
    """First line, without surrounding quotes or a "Sentence:" style prefix. Length is measured, not enforced."""
    line = next((ln for ln in text.strip().splitlines() if ln.strip()), "").strip()
    line = re.sub(r"^(sentence|answer|reason)\s*:\s*", "", line, flags=re.IGNORECASE).strip().strip('"\u201c\u201d').strip()
    if not line:
        raise ValueError("empty reason")
    if LINE_NAME.search(line):  # the queue retries once; a second failure leaves the pair to its reason labels
        raise ValueError(f"reason copies an evidence line name: {line}")
    return line


# a category word in the sentence and the evidence line it names (llm-findings F34): "comedy style" when comedy is
# listed only as a genre, "the Hong Kong wuxia genre" when that is the style
CATEGORY = {"style": "style", "styles": "style", "genre": "genres", "genres": "genres", "tone": "tone",
            "tones": "tone", "theme": "themes", "themes": "themes"}
LISTED = ("style", "kind", "tone", "genres", "themes")


def listed_values(evidence_text: str) -> dict[str, set[str]]:
    """Each value of a "Shared <line>: a, b" evidence line (lowercase) -> the lines that list it. A style is kept
    whole and in its comma parts ("neo-noir, american independent cinema")."""
    out: dict[str, set[str]] = {}
    for ln in evidence_text.splitlines():
        m = re.match(r"Shared (\w+): (.*)$", ln)
        if not m or m[1] not in LISTED or m[2].strip() == "none":
            continue
        text = m[2].strip().lower()
        for v in {text, *(p.strip() for p in text.split(","))} if m[1] == "style" else (p.strip() for p in text.split(",")):
            if v:
                out.setdefault(v, set()).add(m[1])
    return out


def mixed_lines(sentence: str, evidence_text: str) -> list[tuple[str, str]]:
    """(value, category word) pairs where the sentence puts a listed value under another line's category word:
    a list of listed values right before "style", "genre(s)", "tone(s)" or "theme(s)", or right after
    "<category> of". Unlisted words are not checked: this finds mixed-up lines, not invented ones."""
    values = listed_values(evidence_text)
    if not values:
        return []
    alt = "|".join(re.escape(v) for v in sorted(values, key=len, reverse=True))
    val = rf"(?:{alt})(?:s|es)?"
    lst = rf"{val}(?:\s*,?\s*(?:and|or)?\s+{val})*"
    cats = "|".join(CATEGORY)
    s = sentence.lower()
    found: list[tuple[str, str]] = []
    for pat in (rf"(?<![\w-])(?P<list>{lst})\s+(?P<cat>{cats})\b", rf"\b(?P<cat>{cats})\s+of\s+(?P<list>{lst})(?![\w-])"):
        for m in re.finditer(pat, s):
            line = CATEGORY[m["cat"]]
            for v in re.findall(rf"(?<![\w-])(?:{alt})(?![\w-])|(?<![\w-])(?:{alt})(?=e?s\b)", m["list"]):
                if line not in values[v]:
                    found.append((v, m["cat"]))
    return found


def check(output: str, inputs: dict[str, Any]) -> None:
    """Rejects a sentence that mixes up evidence lines; the queue retries it once, as for copied line names."""
    if bad := mixed_lines(output, inputs["evidence"]):
        raise ValueError(f"reason mixes up evidence lines {bad}: {output}")


def export(rows: list[tuple[str, Any]]) -> pl.DataFrame:
    from ...settings import CATALOG

    out = dict(rows)
    recs = [{"source": p["source"], "target": p["target"], "item_id": p["item_id"], "reason_text": out[p["item_id"]],
             "evidence": p["evidence"]}
            for p in pairs(pl.read_parquet(CATALOG / "films.parquet")) if p["item_id"] in out]
    df = pl.DataFrame(recs, schema={"source": pl.Utf8, "target": pl.Utf8, "item_id": pl.Utf8,
                                    "reason_text": pl.Utf8, "evidence": pl.Utf8})
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    df.write_parquet(OUTPUT)
    return df
