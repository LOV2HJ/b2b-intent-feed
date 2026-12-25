"""Hacker News collector (Algolia search API, public, no key)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .. import config
from ..guard import GuardedHttp, HttpRequestError, UA_INTENTWIRE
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


def fetch(http: GuardedHttp, days: int = config.DEFAULT_WINDOW_DAYS) -> list[Candidate]:
    since = int((datetime.now(timezone.utc) - timedelta(days=days)).timestamp())
    out: list[Candidate] = []
    fetch.last_out = out  # partial results survive a budget abort
    seen: set[str] = set()

    def add(hit: dict, kind: str) -> None:
        c = _candidate(hit, kind)
        if c.source_id not in seen:
            seen.add(c.source_id)
            out.append(c)

    def search(query: str, tags: str, pages: int = 1) -> None:
        for page in range(pages):
            r = http.get(API, params={"query": query, "tags": tags,
                                      "numericFilters": f"created_at_i>{since}",
                                      "hitsPerPage": 100, "page": page}, ua=UA_INTENTWIRE)
            try:
                batch = r.json().get("hits", [])
            except ValueError:
                return
            for hit in batch:
                add(hit, "comment" if tags == "comment" else "story")
            if len(batch) < 100:
                break

    comment_queries = list(dict.fromkeys(config.HN_COMMENT_QUERIES + config.HN_EXTRA_COMMENT_QUERIES))
    story_queries = list(dict.fromkeys(config.HN_STORY_QUERIES + config.HN_EXTRA_STORY_QUERIES))

    for q in comment_queries:
        try:
            search(q, "comment", 1)
        except HttpRequestError:
            continue  # one failed query must not stop the sweep
    for q in story_queries:
        try:
            search(q, "story", 1)
        except HttpRequestError:
            continue
    for q in config.HN_STORY_QUERIES[:4]:
        try:
            search(q, "story,ask_hn", 1)
        except HttpRequestError:
            continue
    try:
        search("", "story,ask_hn", 2)  # every Ask HN of the window
    except HttpRequestError:
        pass

    return out
