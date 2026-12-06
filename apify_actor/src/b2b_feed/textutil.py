"""Text normalisation helpers shared by every source and filter."""
from __future__ import annotations

import html
import re
import unicodedata
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_URL_RE = re.compile(r"https?://\S+")
_TOKEN_RE = re.compile(r"[a-z0-9]+")

TRACKING_PREFIXES = ("utm_", "ref", "ref_src", "fbclid", "gclid", "mc_cid", "mc_eid", "igshid")


def clean_html(raw: str | None) -> str:
    """Strip HTML tags/entities and collapse whitespace."""
    if not raw:
        return ""
    txt = _TAG_RE.sub(" ", raw)
    txt = html.unescape(txt)
    txt = txt.replace("\u00a0", " ")
    return _WS_RE.sub(" ", txt).strip()


def normalize(text: str | None) -> str:
    """Lowercase + unicode-normalised text used for pattern matching."""
    if not text:
        return ""
    t = unicodedata.normalize("NFKC", text).lower()
    return _WS_RE.sub(" ", t).strip()


def canonical_url(url: str | None) -> str:
    """Drop tracking params, fragments and trailing slashes so duplicates collapse."""
    if not url:
        return ""
    try:
        parts = urlsplit(url.strip())
    except ValueError:
        return url.strip()
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if not k.lower().startswith(TRACKING_PREFIXES)]
    path = parts.path.rstrip("/") or "/"
    netloc = parts.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    return urlunsplit((parts.scheme or "https", netloc, path, urlencode(query), ""))


def tokens(text: str | None) -> set[str]:
    return set(_TOKEN_RE.findall(normalize(text)))


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def word_count(text: str | None) -> int:
    return len((text or "").split())


def link_count(text: str | None) -> int:
    return len(_URL_RE.findall(text or ""))


def first_sentences(text: str, limit: int = 300) -> str:
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    for sep in (". ", "! ", "? ", "\n"):
        i = cut.rfind(sep)
        if i > limit * 0.5:
            return cut[: i + 1].strip()
    return cut.rstrip() + "…"


def mask_author(author: str | None) -> str:
    """Public feed shows an abbreviated author to respect pseudonymity."""
    if not author or author in ("[deleted]", "None"):
        return "anonymous"
    a = author.strip()
    if len(a) <= 2:
        return a[0] + "*"
    return a[:2] + "*" * min(4, len(a) - 2)
