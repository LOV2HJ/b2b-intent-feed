"""Reddit collector through the public Arctic Shift archive API.

reddit.com itself answers 403/429 to unauthenticated clients from datacenter IPs,
so we read the same public posts from the Arctic Shift mirror (no key, no login).
"""
from __future__ import annotations

import time
import urllib.parse
from datetime import datetime, timedelta, timezone

from .. import config
from ..http import HttpError, budget_left, get_json
from ..model import Candidate

API = "https://arctic-shift.photon-reddit.com/api/posts/search"
SOURCE = "reddit"
LABEL = "Reddit"
PER_SUB_LIMIT = 100
THROTTLE = 0.9


def _candidate(post: dict, niche_prior: str) -> Candidate | None:
    permalink = post.get("permalink") or ""
    if not permalink:
        return None
    body = (post.get("selftext") or "").strip()
    if body in ("[removed]", "[deleted]"):
        body = ""
    title = (post.get("title") or "").strip()
    if not title:
        return None
    created = datetime.fromtimestamp(int(post.get("created_utc", 0)), tz=timezone.utc)
    return Candidate(
        source=SOURCE,
        source_id="t3_" + str(post.get("id")),
        url="https://www.reddit.com" + permalink,
        title=title,
        body=body,
        author=post.get("author") or "",
        created_at=created,
        points=post.get("score"),
        comments=post.get("num_comments"),
        meta={
            "kind": "post",
            "subreddit": post.get("subreddit"),
            "flair": post.get("link_flair_text"),
            "niche_prior": niche_prior,
        },
    )


def fetch(days: int = config.DEFAULT_WINDOW_DAYS, errors: list | None = None) -> list[Candidate]:
    since = int((datetime.now(timezone.utc) - timedelta(days=days)).timestamp())
    out: list[Candidate] = []

    for sub, niche in config.REDDIT_SUBREDDITS:
        if budget_left() <= 3:
            if errors is not None:
                errors.append("reddit: time budget reached, remaining subreddits skipped")
            break
        posts = _pull_window(sub, since)
        if posts is None:
            if errors is not None:
                errors.append(f"reddit r/{sub}: request failed")
        else:
            for post in posts:
                if int(post.get("created_utc", 0)) < since:
                    continue
                c = _candidate(post, niche)
                if c is not None:
                    out.append(c)
        time.sleep(THROTTLE)

    return out


def _pull_window(sub: str, since: int) -> list[dict] | None:
    """Page backwards through a subreddit until the window is covered.

    The mirror intermittently answers 422 on windowed queries (server-side query
    timeout), so each step retries with a smaller page before giving up.
    """
    collected: list[dict] = []
    before = None
    for _ in range(config.REDDIT_PAGES):
        params = {"subreddit": sub, "limit": PER_SUB_LIMIT, "sort": "desc", "after": since}
        if before:
            params["before"] = before
        posts = None
        for attempt in (params, {**params, "limit": 50}):
            try:
                data = get_json(API + "?" + urllib.parse.urlencode(attempt))
                payload = data.get("data", data) if isinstance(data, dict) else data
                if isinstance(payload, list):
                    posts = payload
                    break
            except HttpError:
                time.sleep(1.5)
        if posts is None:
            break
        collected.extend(posts)
        if len(posts) < 10:
            break
        oldest = min(int(p.get("created_utc", 0)) for p in posts)
        if oldest <= since:
            break
        before = oldest

    if not collected:
        # last resort: newest page, filtered locally by the caller
        try:
            data = get_json(API + "?" + urllib.parse.urlencode(
                {"subreddit": sub, "limit": 50, "sort": "desc"}))
            payload = data.get("data", data) if isinstance(data, dict) else data
            return payload if isinstance(payload, list) else None
        except HttpError:
            return None
    return collected
