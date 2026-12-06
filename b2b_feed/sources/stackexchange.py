"""Stack Exchange collector (public API, keyless quota)."""
from __future__ import annotations

import urllib.parse
from datetime import datetime, timedelta, timezone

from .. import config
from ..http import HttpError, budget_left, get_json
from ..model import Candidate
from ..textutil import clean_html

API = "https://api.stackexchange.com/2.3/search/advanced"
SOURCE = "stackexchange"
LABEL = "Stack Exchange"


def fetch(days: int = config.DEFAULT_WINDOW_DAYS, errors: list | None = None) -> list[Candidate]:
    fromdate = int((datetime.now(timezone.utc) - timedelta(days=days)).timestamp())
    out: list[Candidate] = []

    for site in config.STACKEXCHANGE_SITES:
        for q in config.STACKEXCHANGE_QUERIES:
            if budget_left() <= 3:
                if errors is not None:
                    errors.append("stackexchange: time budget reached")
                return [c for c in out if c.url]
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
                data = get_json(url)
                for item in data.get("items", []):
                    out.append(Candidate(
                        source=SOURCE,
                        source_id=f"{site}:{item.get('question_id')}",
                        url=item.get("link") or "",
                        title=clean_html(item.get("title") or ""),
                        body=clean_html(item.get("body") or ""),
                        author=(item.get("owner") or {}).get("display_name") or "",
                        created_at=datetime.fromtimestamp(int(item.get("creation_date", 0)), tz=timezone.utc),
                        points=item.get("score"),
                        comments=item.get("answer_count"),
                        meta={"kind": "question", "site": site, "tags": item.get("tags", []),
                              "niche_prior": "devtools-infra"},
                    ))
            except HttpError as e:
                if errors is not None:
                    errors.append(f"stackexchange {site}/{q}: {e}")

    return [c for c in out if c.url]
