"""Bluesky public search collector (api.bsky.app, keyless).

Volume is high and noisy: candidates from this source go through the strict
social gate in ``b2b_feed.social`` before scoring.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .. import config
from ..guard import GuardedHttp, HttpRequestError
from ..model import Candidate

SOURCE = "bluesky"
LABEL = "Bluesky"


def _parse_ts(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def fetch(http: GuardedHttp, days: int = config.DEFAULT_WINDOW_DAYS) -> list[Candidate]:
    since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    out: list[Candidate] = []
    fetch.last_out = out
    seen: set[str] = set()

    for q in config.BSKY_QUERIES:
        try:
            r = http.get(config.BSKY_SEARCH,
                         params={"q": q, "limit": 100, "sort": "latest", "since": since, "lang": "en"})
        except HttpRequestError:
            continue
        if r.status_code != 200:
            continue
        try:
            posts = r.json().get("posts", [])
        except ValueError:
            continue
        for p in posts:
            uri = p.get("uri")
            if not uri or uri in seen:
                continue
            rec = p.get("record", {}) or {}
            text = (rec.get("text") or "").strip()
            if not text:
                continue
            try:
                dt = _parse_ts(rec.get("createdAt") or "")
            except ValueError:
                continue
            author = (p.get("author") or {}).get("handle") or ""
            rkey = uri.rsplit("/", 1)[-1]
            seen.add(uri)
            out.append(Candidate(
                source=SOURCE,
                source_id=uri,
                url=f"https://bsky.app/profile/{author}/post/{rkey}",
                title=text.split("\n", 1)[0].strip()[:180],
                body=text,
                author=author,
                created_at=dt,
                points=p.get("likeCount"),
                comments=p.get("replyCount"),
                meta={"kind": "post", "query": q},
            ))
    return out
