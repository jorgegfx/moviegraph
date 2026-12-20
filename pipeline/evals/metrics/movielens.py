"""MovieLens 25M: join to the catalog and count co-likes (both films rated >= 4 by the same user).

Local only (spec, Data licensing): nothing here is published. links.csv stores IMDb IDs as 7 digits without
"tt"; Wikidata P345 has "tt0114709", so the join adds the prefix. The tmdbId column is ignored (ADR 0001).
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import polars as pl

from moviegraph.settings import DATA, EVALS

log = logging.getLogger("moviegraph.evals")

ML_DIR = DATA / "movielens" / "ml-25m"
LIKE_MIN = 4.0


def links(ml_dir: Path = ML_DIR) -> pl.DataFrame:
    """imdb_id ("tt" + 7 digits) -> movieId. Duplicate IMDb IDs keep the lowest movieId."""
    df = pl.read_csv(ml_dir / "links.csv", columns=["movieId", "imdbId"], schema_overrides={"imdbId": pl.Utf8})
    return (df.with_columns(("tt" + pl.col("imdbId").str.zfill(7)).alias("imdb_id"))
            .sort("movieId").unique("imdb_id", keep="first").select("imdb_id", "movieId"))


def join(films: pl.DataFrame, ml_dir: Path = ML_DIR) -> pl.DataFrame:
    """qid -> movieId for catalog films found in MovieLens (one movieId per qid)."""
    return (films.select("qid", "imdb_id").join(links(ml_dir), on="imdb_id", how="inner")
            .unique("movieId", keep="first").select("qid", "movieId"))


@dataclass
class CoLikes:
    movie_ids: np.ndarray   # (m,) MovieLens movieIds, sorted
    likes: np.ndarray       # (m,) users who rated the film >= 4
    counts: np.ndarray      # (m, m) users who rated both >= 4 (diagonal = likes)
    n_users: int

    def index(self) -> dict[int, int]:
        return {int(m): i for i, m in enumerate(self.movie_ids)}


def colike_counts(user_ids: np.ndarray, movie_cols: np.ndarray, m: int, chunk: int = 8192) -> np.ndarray:
    """Count, for every pair of columns, the users who liked both. Inputs are one row per (user, movie) like.

    Dense chunks of users x movies multiplied in float32 (exact for counts below 2^24): the sparse product
    would cost the sum of squared user degrees, which heavy raters make slow.
    """
    users, uidx = np.unique(user_ids, return_inverse=True)
    counts = np.zeros((m, m), dtype=np.float32)
    for start in range(0, len(users), chunk):
        sel = (uidx >= start) & (uidx < start + chunk)
        block = np.zeros((min(chunk, len(users) - start), m), dtype=np.float32)
        block[uidx[sel] - start, movie_cols[sel]] = 1.0
        counts += block.T @ block
    return counts.astype(np.int32)


def colikes(movie_ids: list[int], ml_dir: Path = ML_DIR) -> CoLikes:
    """Co-like counts for these movieIds, cached in data/evals/ by the set of IDs."""
    ids = np.array(sorted(set(movie_ids)), dtype=np.int64)
    key = hashlib.sha256(ids.tobytes()).hexdigest()[:12]
    path = EVALS / f"colikes-{key}.npz"
    if path.exists():
        z = np.load(path)
        return CoLikes(z["movie_ids"], z["likes"], z["counts"], int(z["n_users"]))
    log.info("counting MovieLens co-likes for %d films (first run only)", len(ids))
    ratings = pl.read_csv(ml_dir / "ratings.csv", columns=["userId", "movieId", "rating"])
    n_users = ratings["userId"].n_unique()
    liked = ratings.filter((pl.col("rating") >= LIKE_MIN) & pl.col("movieId").is_in(ids.tolist()))
    col = np.searchsorted(ids, liked["movieId"].to_numpy())
    counts = colike_counts(liked["userId"].to_numpy(), col, len(ids))
    out = CoLikes(ids, np.diag(counts).copy(), counts, n_users)
    EVALS.mkdir(parents=True, exist_ok=True)
    np.savez(path, movie_ids=out.movie_ids, likes=out.likes, counts=out.counts, n_users=n_users)
    return out
