"""Search v1 (spec "Natural-language search (RAG)", steps 1-2; step 6 of the plan): parse a query with rules, then
retrieve by cosine over the movie documents. No LLM. This is the pipeline's reference implementation, used by the
offline search eval; the web route must give the same results (rules in config/search.yaml, shared parse cases in
contracts/search_parse_cases.json).

Parse (`parse`): "like <title>" (to the end of the query or a comma; exact title first, else a difflib match of at
least `title_cutoff`, the most popular film breaking ties), genre words (`genre_words`, longest phrase first) and
years ("90s", "1990s", "from 1995", "after 2010", "before 2000", "1995-2005", a bare year). The search text is the
query without the "like" clause and the year phrases; genre words stay in it.

Retrieve (`Searcher.search`): the text is embedded with the model of the movie documents (bge_small; web/lib/embed.ts
uses the same model, CLS pooling, normalized). Only films with a movie document and a Reception section of 100+
words are searchable (spec, Data). Filters remove candidates; the top `candidates` by cosine are kept, plus a
reference's `like_similars` precomputed similars; the reference itself is left out. With a reference, the score
mixes the query and the reference document (`like_weight`). The top `results` are returned, each from the
candidates (`grounding` checks it).
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import polars as pl

from ..settings import load_config

YEAR = r"(?:19|20)\d\d"


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", text.lower())).strip()


@dataclass
class Parsed:
    text: str
    genres: list[str] = field(default_factory=list)
    years: tuple[int | None, int | None] | None = None
    like: str | None = None          # the reference film's qid
    like_text: str | None = None     # the reference as written

    def as_dict(self) -> dict[str, Any]:
        return {"text": self.text, "genres": self.genres, "years": list(self.years) if self.years else None,
                "like": self.like, "like_text": self.like_text}


def _decade(d: int) -> tuple[int, int]:
    """A two-digit decade: "80s" is 1980-1989; "00s", "10s" and "20s" are this century."""
    lo = (2000 if d <= 2 else 1900) + d * 10
    return lo, lo + 9


def parse_years(q: str) -> tuple[str, tuple[int | None, int | None] | None]:
    """(query without its year phrase, (from, to) inclusive, either side open) for the first year phrase."""
    pats = [
        (rf"\b({YEAR})\s*(?:-|–|to)\s*({YEAR})\b", lambda m: (int(m[1]), int(m[2]))),
        (r"\b(?:from the |in the |the )?((?:19|20)\d)0s\b", lambda m: (int(m[1]) * 10, int(m[1]) * 10 + 9)),
        (r"\b(?:from the |in the |the )?'?(\d)0s\b", lambda m: _decade(int(m[1]))),
        (rf"\b(?:after|since|from)\s+({YEAR})\b", lambda m: (int(m[1]), None)),
        (rf"\b(?:before|until)\s+({YEAR})\b", lambda m: (None, int(m[1]) - 1)),
        (rf"\b(?:from|in)?\s*({YEAR})\b", lambda m: (int(m[1]), int(m[1]))),
    ]
    for pat, span in pats:
        m = re.search(pat, q, flags=re.IGNORECASE)
        if m:
            return (q[:m.start()] + q[m.end():]).strip(" ,"), span(m)
    return q, None


class Parser:
    def __init__(self, films: pl.DataFrame, cfg: dict[str, Any] | None = None):
        self.cfg = cfg or load_config("search")
        self.words = {}
        for w, g in (self.cfg.get("genre_words") or {}).items():
            self.words[_norm(w)] = [g] if isinstance(g, str) else list(g)
        pop = {q: p or 0.0 for q, p in films.select("qid", "popularity").iter_rows()}
        self.titles: dict[str, str] = {}  # normalized title -> most popular qid
        for q, t in sorted(films.select("qid", "title").iter_rows(), key=lambda r: -pop.get(r[0], 0)):
            if t:
                self.titles.setdefault(_norm(t), q)

    def match_title(self, text: str) -> str | None:
        n = _norm(text)
        if n in self.titles:
            return self.titles[n]
        close = difflib.get_close_matches(n, list(self.titles), n=1, cutoff=self.cfg.get("title_cutoff", 0.85))
        return self.titles[close[0]] if close else None

    def parse(self, query: str) -> Parsed:
        q = query.strip()
        like = like_text = None
        m = re.search(r"\b(?:like|similar to)\s+([^,]+)$|\b(?:like|similar to)\s+([^,]+),", q, flags=re.IGNORECASE)
        if m:
            cand = (m[1] or m[2]).strip()
            qid = self.match_title(cand)
            if qid:
                like, like_text = qid, cand
                q = (q[:m.start()] + q[m.end():]).strip(" ,")
        q, years = parse_years(q)
        genres: list[str] = []
        n = f" {_norm(q.replace('-', ' '))} "
        for w in sorted(self.words, key=len, reverse=True):
            key = f" {w.replace('-', ' ')} "
            if key in n:
                genres += [g for g in self.words[w] if g not in genres]
                n = n.replace(key, " ")
        q = re.sub(r"\s+", " ", q).strip(" ,")
        return Parsed(text=q or query.strip(), genres=genres, years=years, like=like, like_text=like_text)


def grounding(returned: list[str], candidates: list[str]) -> float:
    """Share of returned titles that are among the retrieved candidates (spec eval table; 1.0 in v1 by
    construction, kept so a later rerank cannot add films)."""
    if not returned:
        return 1.0
    cand = set(candidates)
    return sum(q in cand for q in returned) / len(returned)


class Searcher:
    """Offline v1 search over the active variant's movie documents."""

    def __init__(self, variant: str | None = None, embed=None):
        from ..features.genres import top_level_genres
        from ..settings import CATALOG, FEATURES, SIMILARS

        self.cfg = load_config("search")
        weights = load_config("weights")
        self.variant = variant or weights["active_variant"]
        films = pl.read_parquet(CATALOG / "films.parquet")
        docs = pl.read_parquet(FEATURES / self.variant / "movie_doc.parquet")
        searchable = set(films.filter(pl.col("has_reception"))["qid"])
        docs = docs.filter(pl.col("qid").is_in(list(searchable)))
        self.qids = docs["qid"].to_list()
        self.vectors = np.asarray(docs["vector"].to_list(), dtype=np.float32)
        self.vectors /= np.linalg.norm(self.vectors, axis=1, keepdims=True)
        self.row = {q: i for i, q in enumerate(self.qids)}
        self.genres = top_level_genres(films, load_config("genres"))
        self.year = dict(films.select("qid", "year").iter_rows())
        sim = pl.read_parquet(SIMILARS / f"{self.variant}.parquet")
        self.similars = self._similars(sim)
        self.parser = Parser(films, self.cfg)
        self._embed = embed

    @staticmethod
    def _similars(sim: pl.DataFrame) -> dict[str, list[str]]:
        cols = sim.columns
        src = "source" if "source" in cols else "qid"
        tgt = "target" if "target" in cols else "similar_qid"
        rank = "rank" if "rank" in cols else None
        sim = sim.sort([src, rank]) if rank else sim
        out: dict[str, list[str]] = {}
        for s, t in sim.select(src, tgt).iter_rows():
            out.setdefault(s, []).append(t)
        return out

    def embed(self, text: str) -> np.ndarray:
        """The query vector: bge_small (config/models.yaml), normalized, loaded once. Not through
        features.blocks.embed, whose content cache is for movie documents and is rewritten on every new text."""
        if self._embed is None:
            from sentence_transformers import SentenceTransformer

            model = SentenceTransformer(load_config("models")["embeddings"]["bge_small"], device="cpu")
            self._embed = lambda t: model.encode([t], normalize_embeddings=True, show_progress_bar=False,
                                                 convert_to_numpy=True)[0].astype(np.float32)
        return self._embed(text)

    def allowed(self, qid: str, p: Parsed) -> bool:
        if p.genres and not set(p.genres) <= self.genres.get(qid, set()):
            return False
        if p.years:
            y, (lo, hi) = self.year.get(qid), p.years
            if y is None or (lo is not None and y < lo) or (hi is not None and y > hi):
                return False
        return qid != p.like

    def search(self, query: str) -> dict[str, Any]:
        p = self.parser.parse(query)
        cos = self.vectors @ self.embed(p.text)
        order = np.argsort(-cos)
        cands = [self.qids[i] for i in order if self.allowed(self.qids[i], p)][: self.cfg["candidates"]]
        if p.like:
            extra = [q for q in self.similars.get(p.like, [])[: self.cfg["like_similars"]]
                     if q in self.row and self.allowed(q, p) and q not in cands]
            cands += extra
        score = {q: float(cos[self.row[q]]) for q in cands}
        if p.like and p.like in self.row:
            w, ref = self.cfg["like_weight"], self.vectors[self.row[p.like]]
            score = {q: (1 - w) * s + w * float(self.vectors[self.row[q]] @ ref) for q, s in score.items()}
        results = sorted(cands, key=lambda q: -score[q])[: self.cfg["results"]]
        return {"query": query, "parsed": p.as_dict(), "candidates": cands, "results": results,
                "scores": [round(score[q], 4) for q in results], "grounding": grounding(results, cands)}


RULES_JSON = "web/lib/search-rules.json"  # generated from config/search.yaml by `moviegraph search-parity`


def rules(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """The parse and retrieval settings the web route needs, in config order (the order breaks ties in genre
    matching, as in `Parser`)."""
    cfg = cfg or load_config("search")
    keys = ["candidates", "results", "like_similars", "like_weight", "title_cutoff"]
    return {"generated_from": "pipeline/config/search.yaml (moviegraph search-parity); do not edit",
            "version": cfg["version"], "genre_words": cfg["genre_words"], **{k: cfg[k] for k in keys}}


def parity(searcher: Searcher, queries: list[str]) -> dict[str, Any]:
    """Python's parses and top-10 results for `queries`, with the title index in the parser's order, for the web
    route's parity checks (web/scripts/check-search-parse.ts)."""
    return {"titles": list(searcher.parser.titles.items()),
            "cases": [{"query": q, "parsed": searcher.parser.parse(q).as_dict(), "results": searcher.search(q)["results"]}
                      for q in queries]}
