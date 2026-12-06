"""Hacker News collector (Algolia search API, public, no key)."""
from __future__ import annotations

import urllib.parse
from datetime import datetime, timedelta, timezone

from .. import config
from ..http import HttpError, budget_left, get_json
from ..model import Candidate
from ..textutil import clean_html

API = "https://hn.algolia.com/api/v1/search_by_date"
SOURCE = "hn"
LABEL = "Hacker News"


def _parse_ts(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _candidate(hit: dict, kind: str) -> Candidate:
    oid = str(hit.get("objectID"))
    title = hit.get("title") or hit.get("story_title") or ""
    body = hit.get("story_text") if kind == "story" else hit.get("comment_text")
    body = clean_html(body)
    url = hit.get("url") or hit.get("story_url") or f"https://news.ycombinator.com/item?id={oid}"
    if kind == "comment":
        url = f"https://news.ycombinator.com/item?id={oid}"
    return Candidate(
        source=SOURCE,
        source_id=f"{kind}:{oid}",
        url=url,
        title=title.strip(),
        body=body,
        author=hit.get("author") or "",
        created_at=_parse_ts(hit["created_at"]),
        points=hit.get("points"),
        comments=hit.get("num_comments"),
        meta={"kind": kind, "hn_id": oid, "tags": hit.get("_tags", []),
              "discussion_url": f"https://news.ycombinator.com/item?id={oid}"},
    )


def _search(query: str, tags: str, since: int, pages: int = 1) -> list[dict]:
    hits: list[dict] = []
    for page in range(pages):
        params = {
            "query": query,
            "tags": tags,
            "numericFilters": f"created_at_i>{since}",
            "hitsPerPage": 100,
            "page": page,
        }
        data = get_json(API + "?" + urllib.parse.urlencode(params))
        batch = data.get("hits", [])
        hits.extend(batch)
        if len(batch) < 100:
            break
    return hits


def fetch(days: int = config.DEFAULT_WINDOW_DAYS, errors: list | None = None) -> list[Candidate]:
    since = int((datetime.now(timezone.utc) - timedelta(days=days)).timestamp())
    out: list[Candidate] = []
    seen: set[str] = set()

    def add(hit: dict, kind: str) -> None:
        c = _candidate(hit, kind)
        if c.source_id in seen:
            return
        seen.add(c.source_id)
        out.append(c)

    for kind, queries, tags, pages in [
        ("story", config.HN_STORY_QUERIES, "story", 1),
        ("story", config.HN_STORY_QUERIES, "story,ask_hn", 1),
        ("comment", config.HN_COMMENT_QUERIES, "comment", 2),
    ]:
        for q in queries:
            if budget_left() <= 3:
                if errors is not None:
                    errors.append("hn: time budget reached, remaining queries skipped")
                return out
            try:
                for hit in _search(q, tags, since, pages):
                    add(hit, kind)
            except HttpError as e:
                if errors is not None:
                    errors.append(f"hn query {q!r} ({tags}): {e}")

    # every Ask HN of the window, filtered locally — richest question source
    try:
        for hit in _search("", "story,ask_hn", since, pages=2):
            add(hit, "story")
    except HttpError as e:
        if errors is not None:
            errors.append(f"hn ask_hn sweep: {e}")

    return out
