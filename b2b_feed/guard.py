"""Per-source guards for the collector: budget caps, redirect-loop abort, circuit breaker.

Ported from the 20th-round isolated prototype (2026-12-26, 27 unit tests) after the 2026-12-22..25
outage, when the Reddit mirror answered with a 301 self-redirect loop and the old collector retried
45 subreddits until the shared 900 s budget was gone (0 leads, frozen feed).

Rules enforced here:
  * every source gets its own wall-clock cap (``SourceBudget``) — a slow host cannot starve others
  * a redirect loop (``requests.TooManyRedirects``) aborts the source immediately, no retry
  * three consecutive failed requests (5xx / 429 / network) open the circuit for that source
  * Discourse rate limits (HTTP 429) are "soft": they stop the current host only and never
    count towards the circuit breaker
  * whatever candidates a source already produced survive an abort (``fn.last_out``)
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

import requests

UA_BROWSER = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
UA_INTENTWIRE = (
    "Mozilla/5.0 (compatible; IntentWire/2.0; +https://github.com/LOV2HJ/) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)


class SourceAbort(RuntimeError):
    """Abort the whole source now (redirect loop, budget exhausted, circuit breaker open)."""


class HttpRequestError(RuntimeError):
    """A single request failed (5xx / 429 / timeout) — the caller moves on to the next query."""


@dataclass
class SourceBudget:
    cap: float
    started: float = field(default_factory=time.monotonic)

    def left(self) -> float:
        return self.cap - (time.monotonic() - self.started)

    def expired(self) -> bool:
        return self.left() <= 1.0


class GuardedHttp:
    """Thin HTTP wrapper that enforces a source budget, redirect-loop abort and a breaker."""

    def __init__(self, budget: SourceBudget, session=None, breaker: int = 3,
                 timeout: float = 15.0, max_redirects: int = 3):
        self.budget = budget
        self.session = session or requests.Session()
        self.session.max_redirects = max_redirects
        self.breaker = breaker
        self.timeout = timeout
        self.requests = 0
        self.consecutive_failures = 0
        self.notes: list[str] = []

    def _fail(self, message: str, *, count: bool = True) -> HttpRequestError:
        if count:
            self.consecutive_failures += 1
        if message not in self.notes:
            self.notes.append(message)
        return HttpRequestError(message)

    def get(self, url: str, params: dict | None = None, headers: dict | None = None,
            timeout: float | None = None, allow_redirects: bool = True, ua: str = UA_BROWSER,
            soft_429: bool = False):
        if self.budget.expired():
            raise SourceAbort("source budget exhausted")
        if self.consecutive_failures >= self.breaker:
            raise SourceAbort(f"circuit breaker open after {self.breaker} failures")
        t = max(1.0, min(timeout or self.timeout, self.budget.left()))
        self.requests += 1
        hdrs = {"User-Agent": ua, "Accept": "application/json, text/plain, */*"}
        if headers:
            hdrs.update(headers)
        try:
            r = self.session.get(url, params=params, headers=hdrs, timeout=t,
                                 allow_redirects=allow_redirects)
        except requests.TooManyRedirects as exc:
            self.consecutive_failures += 1
            self.notes.append(f"redirect loop: {url}")
            raise SourceAbort(f"redirect loop: {url}") from exc
        except requests.RequestException as exc:
            raise self._fail(f"{type(exc).__name__}: {str(exc)[:120]}") from exc
        if r.status_code == 429 and soft_429:
            # host-level rate limit: do not count towards the breaker; caller skips this host
            raise self._fail(f"HTTP 429 from {url}", count=False)
        if r.status_code >= 500 or r.status_code == 429:
            raise self._fail(f"HTTP {r.status_code} from {url}")
        if r.status_code == 301 and not allow_redirects:
            raise self._fail(f"redirect (301) from {url}")
        self.consecutive_failures = 0
        return r


@dataclass
class SourceResult:
    candidates: list = field(default_factory=list)
    status: str = "ok"           # ok | partial | error | unavailable | skipped
    requests: int = 0
    seconds: float = 0.0
    notes: list[str] = field(default_factory=list)

    def as_dict(self, sid: str, label: str) -> dict:
        notes = self.notes[:8]
        return {"id": sid, "label": label, "status": self.status,
                "candidates": len(self.candidates), "requests": self.requests,
                "seconds": self.seconds, "notes": notes, "errors": notes}
