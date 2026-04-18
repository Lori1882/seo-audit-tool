from __future__ import annotations


def calculate_health_score(issue_counts: dict[str, int], pages_crawled: int) -> int:
    if pages_crawled <= 0:
        return 100
    weighted_penalty = (
        issue_counts.get("critical", 0) * 8
        + issue_counts.get("high", 0) * 5
        + issue_counts.get("medium", 0) * 3
        + issue_counts.get("low", 0) * 1
    )
    ratio = weighted_penalty / max(1, pages_crawled)
    return max(0, min(100, int(100 - ratio * 10)))
