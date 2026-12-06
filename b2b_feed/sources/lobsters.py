"""Lobsters collector (public JSON feeds, no key)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .. import config
from ..http import HttpError, budget_left, get_json
from ..model import Candidate
from ..textutil import clean_html

SOURCE = "lobsters"
LABEL = "Lobsters"


def fetch(days: int = config.DEFAULT_WINDOW_DAYS, errors: list | None = None) -> list[Candidate]:
    since = datetime.now(timezone.utc) - timedelta(days=days)
    out: list[Candidate] = []
    seen: set[str] = set()

    for feed in config.LOBSTERS_FEEDS:
        if budget_left() <= 3:
            if errors is not None:
                errors.append("lobsters: time budget reached")
            break
        try:
            data = get_json(feed)
        except HttpError as e:
            if errors is not None:
                errors.append(f"lobsters {feed}: {e}")
            continue
        for story in data if isinstance(data, list) else []:
            sid = story.get("short_id") or ""
            if not sid or sid in seen:
                continue
            created = datetime.fromisoformat(story.get("created_at", "").replace("Z", "+00:00"))
            if created < since:
                continue
            seen.add(sid)
            out.append(Candidate(
                source=SOURCE,
                source_id=sid,
                url=story.get("comments_url") or story.get("url") or "",
                title=story.get("title") or "",
                body=clean_html(story.get("description") or ""),
                author=story.get("submitter_user") or "",
                created_at=created,
                points=story.get("score"),
                comments=story.get("comment_count"),
                meta={"kind": "story", "tags": story.get("tags", []),
                      "niche_prior": "devtools-infra"},
            ))
    return out
