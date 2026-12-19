"""Popularity re-rank: 0.9 * cosine + 0.1 * normalized log(pageviews). Off in v1 (weights.yaml similars.rerank.enabled)."""


def run(*args, **kwargs):
    raise NotImplementedError("Popularity re-rank: 0.9 * cosine + 0.1 * normalized log(pageviews).")
