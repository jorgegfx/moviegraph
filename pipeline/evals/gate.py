"""Eval gate: a run is published only if every check passes (thresholds from docs/spec.md)."""

THRESHOLDS = {
    "co_rating_vs_random": 3.0,
    "genre_coherence": 0.80,
    "coverage": 0.99,
    "dbcv": 0.30,  # noise share is reported, not gated (spec Decisions 2026-12-23)
    "largest_cluster_share_max": 0.10,
    "cluster_name_false_claims_max": 0,  # names with a membership claim on < 8 of 10 titles (spec Decisions 2026-12-26)
    # cluster_name_fit (the calibrated 95% lower bound) is reported, not gated (spec Decisions 2026-12-26)
    "reason_faithfulness": 0.95,  # 95% lower bound on a judged sample of 1,000 (spec Decisions 2026-12-24)
    "judge_human_agreement": 0.90,
    "search_ndcg10": 0.60,
    "search_grounding": 1.00,
}


def passes(scores: dict[str, float]) -> tuple[bool, list[str]]:
    failures = []
    for key, limit in THRESHOLDS.items():
        if key not in scores:
            failures.append(f"{key}: missing")
            continue
        ok = scores[key] <= limit if key.endswith("_max") else scores[key] >= limit
        if not ok:
            failures.append(f"{key}: {scores[key]} vs {limit}")
    return not failures, failures
