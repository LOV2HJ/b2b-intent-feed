"""Reddit official OAuth collector (optional, off unless credentials are set).

Register a free 'script' app at https://www.reddit.com/prefs/apps and set
REDDIT_CLIENT_ID / REDDIT_CLIENT_SECRET. The client_credentials flow allows
100 queries per minute; without the two environment variables the source is
reported as ``skipped`` and nothing is requested.
"""
from __future__ import annotations

import os
import time
from datetime import datetime, timedelta, timezone

from .. import config
from ..guard import GuardedHttp, SourceAbort, UA_INTENTWIRE
from ..model import Candidate

SOURCE = "reddit"
LABEL = "Reddit (official OAuth)"
TOKEN_URL = "https://www.reddit.com/api/v1/access_token"
REQUIRED_ENV = ("REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET")
MIN_INTERVAL = 0.65  # 100 QPM free limit -> ~0.6 s between requests


def fetch(http: GuardedHttp, days: int = config.DEFAULT_WINDOW_DAYS,
          client_id: str | None = None, client_secret: str | None = None,
          subreddits: list[tuple[str, str]] | None = None) -> list[Candidate]:
    client_id = client_id or os.environ.get("REDDIT_CLIENT_ID")
    client_secret = client_secret or os.environ.get("REDDIT_CLIENT_SECRET")
    if not client_id or not client_secret:
        raise SourceAbort("reddit oauth: REDDIT_CLIENT_ID/SECRET not set")
    out: list[Candidate] = []
    fetch.last_out = out

    r = http.session.post(TOKEN_URL, data={"grant_type": "client_credentials"},
                          auth=(client_id, client_secret),
                          headers={"User-Agent": UA_INTENTWIRE}, timeout=15)
    if r.status_code != 200:
        raise SourceAbort(f"reddit oauth token: HTTP {r.status_code}")
    try:
        token = r.json().get("access_token")
    except ValueError:
        token = None
    if not token:
        raise SourceAbort("reddit oauth token: no access_token")

    since = int((datetime.now(timezone.utc) - timedelta(days=days)).timestamp())
    subs = subreddits or config.REDDIT_SUBREDDITS
    for idx, (sub, niche) in enumerate(subs):
        rr = http.get(f"https://oauth.reddit.com/r/{sub}/new",
                      params={"limit": 100, "raw_json": 1},
                      headers={"Authorization": f"bearer {token}"}, timeout=15)
        if rr.status_code != 200:
            continue
        try:
            children = rr.json().get("data", {}).get("children", [])
        except ValueError:
            continue
        for child in children:
            p = child.get("data") or {}
            try:
                created_utc = int(p.get("created_utc", 0))
            except (TypeError, ValueError):
                continue
            if created_utc < since:
                continue
            permalink = p.get("permalink") or ""
            if not permalink:
                continue
            out.append(Candidate(
                source=SOURCE,
                source_id="t3_" + str(p.get("id")),
                url="https://www.reddit.com" + permalink,
                title=(p.get("title") or "").strip(),
                body=(p.get("selftext") or "").strip(),
                author=p.get("author") or "",
                created_at=datetime.fromtimestamp(created_utc, tz=timezone.utc),
                points=p.get("score"),
                comments=p.get("num_comments"),
                meta={"kind": "post", "subreddit": p.get("subreddit"), "niche_prior": niche},
            ))
        if idx < len(subs) - 1:
            time.sleep(MIN_INTERVAL)
    return out
