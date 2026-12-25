"""Stack Exchange collector (public API, keyless quota; opt-in).

Newest indexed question in this environment is 2025-10 (zero in-window items),
so the source stays out of the default list. Kept for completeness.
"""
from __future__ import annotations

import urllib.parse
from datetime import datetime, timedelta, timezone

from .. import config
from ..guard import GuardedHttp, HttpRequestError
from ..model import Candidate
from ..textutil import clean_html

API = "https://api.stackexchange.com/2.3/search/advanced"
SOURCE = "stackexchange"
LABEL = "Stack Exchange"


def fetch(http: GuardedHttp, days: int = config.DEFAULT_WINDOW_DAYS) -> list[Candidate]:
    fromdate = int((datetime.now(timezone.utc) - timedelta(days=days)).timestamp())
    out: list[Candidate] = []
    fetch.last_out = out

    for site in config.STACKEXCHANGE_SITES:
        for q in config.STACKEXCHANGE_QUERIES:
            params = {
                "order": "desc",
                "sort": "creation",
                "q": q,
                "site": site,
                "fromdate": fromdate,
                "pagesize": 40,
                "filter": "withbody",
            }
            url = API + "?" + urllib.parse.urlencode(params)
            try:
                r = http.get(url, timeout=20)
                data = r.json()
            except (HttpRequestError, ValueError):
                continue
            for item in data.get("items", []):
                link = item.get("link") or ""
                if not link:
                    continue
                out.append(Candidate(
                    source=SOURCE,
                    source_id=f"{site}:{item.get('question_id')}",
                    url=link,
                    title=clean_html(item.get("title") or ""),
                    body=clean_html(item.get("body") or ""),
                    author=(item.get("owner") or {}).get("display_name") or "",
                    created_at=datetime.fromtimestamp(int(item.get("creation_date", 0)),
                                                      tz=timezone.utc),
                    points=item.get("score"),
                    comments=item.get("answer_count"),
                    meta={"kind": "question", "site": site, "tags": item.get("tags", []),
                          "niche_prior": "devtools-infra"},
                ))
    return out
