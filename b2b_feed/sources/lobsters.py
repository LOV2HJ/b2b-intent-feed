"""Lobsters collector (public JSON feeds, no key)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .. import config
from ..guard import GuardedHttp, HttpRequestError
from ..model import Candidate

SOURCE = "lobsters"
LABEL = "Lobsters"


def _parse_ts(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def fetch(http: GuardedHttp, days: int = config.DEFAULT_WINDOW_DAYS) -> list[Candidate]:
    since = datetime.now(timezone.utc) - timedelta(days=days)
    out: list[Candidate] = []
    fetch.last_out = out
    seen: set[str] = set()

    for feed in config.LOBSTERS_FEEDS:
        try:
            r = http.get(feed)
        except HttpRequestError:
            continue
        try:
            data = r.json()
        except ValueError:
            continue
        for story in data if isinstance(data, list) else []:
            sid = story.get("short_id") or ""
            if not sid or sid in seen:
                continue
            try:
                created = _parse_ts(story.get("created_at", ""))
            except ValueError:
                continue
            if created < since:
                continue
            seen.add(sid)
            out.append(Candidate(
                source=SOURCE,
                source_id=sid,
                url=story.get("comments_url") or story.get("url") or "",
                title=story.get("title") or "",
                body=story.get("description") or "",
                author=story.get("submitter_user") or "",
                created_at=created,
                points=story.get("score"),
                comments=story.get("comment_count"),
                meta={"kind": "story", "tags": story.get("tags", []),
                      "niche_prior": "devtools-infra"},
            ))
    return out
