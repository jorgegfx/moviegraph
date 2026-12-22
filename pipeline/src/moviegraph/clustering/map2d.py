"""2D UMAP projection for the map and graph layout (spec, "Groups" step 5 and "Graph").

A separate UMAP to 2 dimensions of the same combined film vectors, with `clusters.map` settings (min_dist above 0
so points spread out for display). Output: data/clusters/<variant>/map.parquet (qid, map_x, map_y), the
`movies.map_x`, `map_y` columns of the data model. Cached like the 10-dimension projection.
"""

from __future__ import annotations

import logging

import polars as pl

from ..settings import load_config
from .umap_hdbscan import CLUSTERS, reduce_cached

log = logging.getLogger("moviegraph.clusters")


def run(variant: str | None = None) -> pl.DataFrame:
    from ..features.combine import run as combine_run

    weights = load_config("weights")
    variant = variant or weights["active_variant"]
    c = combine_run(variant)
    xy = reduce_cached(c.vectors, variant, weights["clusters"]["map"], name="map2d")
    df = pl.DataFrame({"qid": c.qids, "map_x": xy[:, 0], "map_y": xy[:, 1]})
    df.write_parquet(CLUSTERS / variant / "map.parquet")
    log.info("map %s: %d films", variant, df.height)
    return df
