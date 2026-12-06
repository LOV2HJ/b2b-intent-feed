"""Collector registry.

Adopted sources were chosen by live probing from this environment on 2026-12-06:

  source        endpoint                                   status
  ------------  -----------------------------------------  -------------------------------
  hacker news   hn.algolia.com/api/v1/search_by_date       HTTP 200, keyless
  reddit        arctic-shift.photon-reddit.com/api/...     HTTP 200, keyless mirror
  stackexchange api.stackexchange.com/2.3/...             HTTP 200, keyless quota
  lobsters      lobste.rs/newest.json + hottest.json       HTTP 200

Rejected:
  reddit.com/api, www.reddit.com/*.rss  -> HTTP 403 "Blocked" / 429 from this network
  api.pullpush.io                       -> HTTP 403
  x.com / api.twitter.com               -> login wall, no public read without auth
  github.com/search/issues              -> HTTP 200 but ~430 recent "alternative to"
                                           hits were PRs/bug reports, not buying
                                           decisions (precision too low to publish)
  producthunt, stackshare, indiehackers -> HTML/RSS only, launch feeds = self-promo
"""
from __future__ import annotations

from . import hn, lobsters, reddit, stackexchange

SOURCES = {
    hn.SOURCE: (hn.LABEL, hn.fetch),
    reddit.SOURCE: (reddit.LABEL, reddit.fetch),
    stackexchange.SOURCE: (stackexchange.LABEL, stackexchange.fetch),
    lobsters.SOURCE: (lobsters.LABEL, lobsters.fetch),
}

ALL = list(SOURCES.keys())
