"""Tiny stdlib HTTP layer: retries, timeouts, optional on-disk cache."""
from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request

USER_AGENT = (
    "Mozilla/5.0 (compatible; IntentWire/1.0; +https://github.com/LOV2HJ/) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)

DEFAULT_TIMEOUT = 25
RETRIES = 3
BACKOFF = 2.0

CACHE_DIR = os.environ.get("INTENTWIRE_CACHE", "cache")
CACHE_TTL = int(os.environ.get("INTENTWIRE_CACHE_TTL", "0"))  # 0 = disabled

# Shared wall-clock budget for one collection pass. Without it a slow or
# throttling host can eat the whole Actor run before anything is pushed.
_DEADLINE: float | None = None


def set_deadline(seconds: float | None) -> None:
    """Start a budget of `seconds` from now shared by every request (None/0 = off)."""
    global _DEADLINE
    _DEADLINE = None if not seconds or seconds <= 0 else time.monotonic() + float(seconds)


def budget_left() -> float:
    """Seconds left in the shared budget; `inf` when no budget is set."""
    if _DEADLINE is None:
        return float("inf")
    return _DEADLINE - time.monotonic()


def _cache_path(url: str) -> str:
    h = hashlib.sha256(url.encode("utf-8")).hexdigest()[:20]
    return os.path.join(CACHE_DIR, h + ".json")


def _read_cache(url: str):
    if CACHE_TTL <= 0:
        return None
    p = _cache_path(url)
    try:
        if time.time() - os.path.getmtime(p) > CACHE_TTL:
            return None
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _write_cache(url: str, payload) -> None:
    if CACHE_TTL <= 0:
        return
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        with open(_cache_path(url), "w", encoding="utf-8") as f:
            json.dump(payload, f)
    except Exception:
        pass


class HttpError(RuntimeError):
    pass


def get_json(url: str, headers: dict | None = None, timeout: int = DEFAULT_TIMEOUT):
    """GET a URL and parse JSON, with retry/backoff. Raises HttpError on failure."""
    cached = _read_cache(url)
    if cached is not None:
        return cached

    hdrs = {"User-Agent": USER_AGENT, "Accept": "application/json, text/plain, */*"}
    if headers:
        hdrs.update(headers)

    left = budget_left()
    if left <= 2:
        raise HttpError("time budget exhausted")
    timeout = max(5, min(timeout, int(left)))

    last_err = None
    for attempt in range(RETRIES):
        if budget_left() <= 2:
            raise HttpError(last_err or "time budget exhausted")
        try:
            req = urllib.request.Request(url, headers=hdrs)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read().decode("utf-8", errors="replace")
                data = json.loads(body)
                _write_cache(url, data)
                return data
        except urllib.error.HTTPError as e:
            last_err = f"HTTP {e.code} for {url}"
            if e.code in (400, 401, 403, 404, 422):
                raise HttpError(last_err) from e
        except Exception as e:  # noqa: BLE001 - network layer is best-effort
            last_err = f"{type(e).__name__}: {e} ({url})"
        time.sleep(BACKOFF ** attempt)

    raise HttpError(last_err or f"failed: {url}")


def get_text(url: str, headers: dict | None = None, timeout: int = DEFAULT_TIMEOUT) -> str:
    hdrs = {"User-Agent": USER_AGENT, "Accept": "text/html,application/xml,*/*"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")
