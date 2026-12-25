"""Collector registry.

Each source is a dict::

    {"label": str, "fn": (http: GuardedHttp, days: int) -> list[Candidate],
     "default": bool, "cap": seconds, "preflight": ("arctic", url, params) | None,
     "requires_env": (VAR, ...) | None}

``fn.last_out`` is set to the list being filled so partial candidates survive a
budget abort (see ``b2b_feed.guard``).

Sources live (probed 2026-12-26, when the Reddit mirror was down):
  hn             hn.algolia.com/api/v1/search_by_date      200, keyless, 0.2-0.8 s
  lobsters       lobste.rs/newest.json + hottest.json     200, 0.2 s
  discourse      12 community hosts /search.json          200, 429 per host after 4-5 queries
  bluesky        api.bsky.app/xrpc/...searchPosts         200, 100 posts per request (noisy)
  reddit_arctic  arctic-shift.photon-reddit.com           500 / 301 loop -> preflight marks unavailable
  reddit_oauth   oauth.reddit.com (official, free)        skipped unless REDDIT_CLIENT_ID/SECRET set
  stackexchange  api.stackexchange.com/2.3               200, opt-in (no in-window questions)

Gone (do not re-add without probing): reddit.com/*.json|rss (403/429), api.pullpush.io (403),
public.api.bsky.app (403), x.com/api.twitter.com (login wall), github issues search (low precision).
"""
from __future__ import annotations

from .. import config
from . import bluesky, discourse, hn, lobsters, reddit, reddit_oauth, stackexchange

SOURCES: dict[str, dict] = {
    "hn": {"label": hn.LABEL, "fn": hn.fetch, "default": True, "cap": 60, "preflight": None},
    "lobsters": {"label": lobsters.LABEL, "fn": lobsters.fetch, "default": True, "cap": 20,
                 "preflight": None},
    "discourse": {"label": discourse.LABEL, "fn": discourse.fetch, "default": True, "cap": 45,
                  "preflight": None},
    "bluesky": {"label": bluesky.LABEL, "fn": bluesky.fetch, "default": True, "cap": 45,
                "preflight": None},
    "reddit_arctic": {"label": reddit.LABEL, "fn": reddit.fetch, "default": True, "cap": 60,
                      "preflight": ("arctic", config.ARCTIC_PREFLIGHT_URL,
                                    config.ARCTIC_PREFLIGHT_PARAMS)},
    "reddit_oauth": {"label": reddit_oauth.LABEL, "fn": reddit_oauth.fetch, "default": True,
                     "cap": 90, "preflight": None, "requires_env": reddit_oauth.REQUIRED_ENV},
    "stackexchange": {"label": stackexchange.LABEL, "fn": stackexchange.fetch, "default": False,
                      "cap": 30, "preflight": None},
}

# Old CLI / Actor input names kept working.
ALIASES = {"reddit": "reddit_arctic"}

# Labels for Candidate.source values (lead.source in the published feed).
SOURCE_LABELS = {
    "hn": "Hacker News",
    "reddit": "Reddit",
    "lobsters": "Lobsters",
    "discourse": "Discourse",
    "bluesky": "Bluesky",
    "stackexchange": "Stack Exchange",
}

ALL = list(SOURCES)


def resolve(name: str) -> str:
    return ALIASES.get(name, name)
