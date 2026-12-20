"""Build the 'Same series' rows from Wikidata film series (P179).

Wikidata is uneven here, so a film's series group is the connected component over three kinds of link:
- film -> each of its series (P179), except Wikimedia list articles ("list of Pixar films" on Toy Story) and
  studio catalogues listed in weights.yaml `similars.series_ignore` (Wikidata classes can't tell them apart);
- series -> its parent series (P179 on the series item: "Star Wars Anthology" -> "Star Wars");
- film -> the films it follows or is followed by (P155/P156; Blade Runner 2049 has no P179 at all).
"""

from __future__ import annotations

import polars as pl

LIST_ARTICLE = "Q13406463"  # Wikimedia list article


class _UnionFind:
    def __init__(self) -> None:
        self.parent: dict[str, str] = {}

    def find(self, x: str) -> str:
        self.parent.setdefault(x, x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def groups(films: pl.DataFrame, series: pl.DataFrame | None = None, ignore: set[str] = frozenset()) -> list[str | None]:
    """One group key per film (catalog order), or None for a film with no series or sequel in the catalog."""
    info = {} if series is None else {r["qid"]: r for r in series.iter_rows(named=True)}
    lists = {q for q, r in info.items() if LIST_ARTICLE in (r["class_qids"] or [])} | set(ignore)
    catalog = set(films["qid"].to_list())
    uf = _UnionFind()
    for row in films.iter_rows(named=True):
        film = row["qid"]
        for s in row["series_qids"] or []:
            if s in lists:
                continue
            uf.union(film, s)
            for parent in info.get(s, {}).get("parent_qids") or []:
                if parent not in lists:
                    uf.union(s, parent)
        for other in row["sequel_qids"] or []:
            if other in catalog:
                uf.union(film, other)
    roots = [uf.find(q) for q in films["qid"].to_list()]
    sizes: dict[str, int] = {}
    for r in roots:
        sizes[r] = sizes.get(r, 0) + 1
    return [r if sizes[r] > 1 else None for r in roots]


def run(*args, **kwargs):
    raise NotImplementedError("Same series rows for the movie pages (milestone 7, with publish).")
