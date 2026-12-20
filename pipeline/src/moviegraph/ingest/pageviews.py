"""English Wikipedia pageviews: popularity and the catalog cutoff.

- ``recent``: last N days (max 60) for 50 articles per request, through the action API's
  prop=pageviews. Cheap, so it ranks every candidate; used only as a pre-filter.
- ``fetch``: the last N full months per article through the Wikimedia REST endpoint (user agents only),
  one request per article. This is the popularity the catalog is ranked by.
"""

from __future__ import annotations

import datetime as dt
from typing import Any
from urllib.parse import quote

from ..fetch import CachedClient, parallel_map

API = "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user"
ACTION_API = "https://en.wikipedia.org/w/api.php"
BATCH = 50


def recent(client: CachedClient, titles: list[str], days: int, workers: int) -> list[dict[str, Any]]:
    def one(batch: list[str]) -> list[dict[str, Any]]:
        params = {"action": "query", "prop": "pageviews", "pvipdays": str(days), "titles": "|".join(batch),
                  "format": "json", "formatversion": "2", "maxlag": "5"}
        totals: dict[str, int] = {}
        cont: dict[str, str] = {}
        while True:
            _, body = client.get_json(ACTION_API, params={**params, **cont})
            if "error" in body:
                raise RuntimeError(f"prop=pageviews: {body['error']}")
            q = body.get("query", {})
            back = {n["to"]: n["from"] for n in q.get("normalized", [])}
            for page in q.get("pages", []):
                title = back.get(page["title"], page["title"])
                views = page.get("pageviews") or {}
                totals[title] = totals.get(title, 0) + sum(v or 0 for v in views.values())
            if "continue" not in body:
                break
            cont = body["continue"]
        return [{"wikipedia_title": t, "recent_views": totals.get(t, 0)} for t in batch]

    batches = [titles[i:i + BATCH] for i in range(0, len(titles), BATCH)]
    return [row for rows in parallel_map(one, batches, workers, "recent pageviews", every=200) for row in rows]


def window(months: int, end_month: str = "auto", today: dt.date | None = None) -> tuple[str, str]:
    """Return (start, end) as YYYYMMDD00 covering `months` full calendar months ending at end_month."""
    if end_month == "auto":
        first = (today or dt.date.today()).replace(day=1)
        end = first - dt.timedelta(days=1)  # last day of the previous month
    else:
        y, m = map(int, end_month.split("-"))
        nxt = dt.date(y + (m == 12), m % 12 + 1, 1)
        end = nxt - dt.timedelta(days=1)
    y, m = end.year, end.month - months + 1
    while m <= 0:
        y, m = y - 1, m + 12
    return dt.date(y, m, 1).strftime("%Y%m%d00"), end.strftime("%Y%m%d00")


def article_path(title: str) -> str:
    return quote(title.replace(" ", "_"), safe="")


def fetch(client: CachedClient, titles: list[str], months: int, end_month: str, workers: int) -> list[dict]:
    start, end = window(months, end_month)

    def one(title: str) -> dict:
        status, body = client.get_json(f"{API}/{article_path(title)}/monthly/{start}/{end}", ok_status=(200, 404))
        views = sum(i["views"] for i in body.get("items", [])) if status == 200 and body else 0
        return {"wikipedia_title": title, "pageviews": views}

    rows = parallel_map(one, titles, workers, "pageviews", every=2000)
    for r in rows:
        r["window"] = f"{start[:6]}-{end[:6]}"
    return rows
