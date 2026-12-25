"""Discourse communities collector (public /search.json, keyless).

Anonymous search allows only a few queries per host before HTTP 429, so a 429
(soft rate limit) stops the remaining queries for that host and moves on.
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

from .. import config
from ..guard import GuardedHttp, HttpRequestError
from ..model import Candidate

SOURCE = "discourse"
LABEL = "Discourse communities"


def _parse_ts(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def fetch(http: GuardedHttp, days: int = config.DEFAULT_WINDOW_DAYS) -> list[Candidate]:
    after = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
    out: list[Candidate] = []
    fetch.last_out = out
    seen: set[str] = set()

    for host in config.DISCOURSE_HOSTS:
        for q in config.DISCOURSE_QUERIES:
            try:
                r = http.get(f"https://{host}/search.json",
                             params={"q": f'"{q}" after:{after} order:latest'}, timeout=12,
                             soft_429=True)
            except HttpRequestError:
                break  # 429 (anonymous search quota) or 5xx -> stop this host only
            if r.status_code != 200:
                break
            try:
                j = r.json()
            except ValueError:
                break
            topics = {t.get("id"): t for t in (j.get("topics") or [])}
            for p in (j.get("posts") or []):
                pid = f"{host}:{p.get('id')}"
                if pid in seen:
                    continue
                t = topics.get(p.get("topic_id"), {})
                try:
                    dt = _parse_ts(p.get("created_at") or "")
                except ValueError:
                    continue
                blurb = (p.get("blurb") or "").strip()
                if not blurb:
                    continue
                seen.add(pid)
                out.append(Candidate(
                    source=SOURCE,
                    source_id=pid,
                    url=(f"https://{host}/t/{t.get('slug', 'topic')}/{p.get('topic_id')}/"
                         f"{p.get('post_number', 1)}"),
                    title=(t.get("title") or "").strip(),
                    body=blurb,
                    author=p.get("username") or "",
                    created_at=dt,
                    points=None,
                    comments=t.get("posts_count"),
                    meta={"kind": "post", "host": host, "query": q},
                ))
            time.sleep(0.5)  # anonymous search rate limit (4-5 queries per host)
    return out
