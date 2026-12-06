"""Intent detection and spam / promo / job filtering."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import config
from .model import Candidate
from .textutil import link_count, normalize, word_count

_COMPILED = {}
_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")
_FIRST_PERSON = re.compile(r"\b(i|we|my|our|me|us)\b", re.IGNORECASE)
_CATEGORY_WORDS = re.compile(
    r"\b(software|tool|tools|platform|app|saas|crm|service|vendor|solution|system|"
    r"subscription|stack|workflow|api|dashboard)\b", re.IGNORECASE
)
_RECOMMEND_ASK = re.compile(
    r"\b(recommend|suggest|anyone|anybody|which|what do you use|looking for|in the market|any good)\b",
    re.IGNORECASE,
)
_ASK_START = re.compile(
    r"^\s*(?:ask hn|any(?:one|body)|what|which|how|where|when|should|is |are |does |do |can |could |would |"
    r"recommend|looking|seeking|help|need|tips|advice|best|alternatives?|switching|switch|comparing|thoughts)\b",
    re.IGNORECASE,
)
_ASK_BODY = re.compile(
    r"\b(i'?m looking for|i am looking for|i need|we need|we'?re looking|does anyone|can anyone|"
    r"any recommendations|recommend me|anyone know|any suggestions|help me (?:choose|pick)|we'?re evaluating|"
    r"what do you recommend|what would you recommend)\b",
    re.IGNORECASE,
)
# A recommendation ask only matters when it is about software, not about sales tips or legal advice.
_SOFTWARE_SIGNAL = re.compile(
    r"\b(tool|tools|software|platform|app|apps|service|services|solution|solutions|vendor|vendors|"
    r"system|systems|saas|api|crm|erp|hris|ats|ide|editor|builder|plugin|plugins|extension|connector|"
    r"integration|integrations|hosting|gateway|scanner|automation|helpdesk|chatbot|analytics|dashboard|"
    r"scheduler|documentation|docs|wiki|database|server|infrastructure|monitoring|backup|security|"
    r"outreach|billing|invoicing|payroll|accounting|subscription|pricing|seat|seats|email|newsletter|"
    r"transcription|speech|ocr|pdf|signature|scheduling|survey|forms|reporting|scraping|scraper|proxy|"
    r"vpn|password|storage|cdn|dns|domain|seo|ads|warehouse|etl|cache|chat|voice|search|tracking|"
    r"payments?|gateways?)\b",
    re.IGNORECASE,
)
_COMPETITOR_NAMES = sorted(
    (k for k in config.COMPETITORS if k not in config.AMBIGUOUS_BRANDS),
    key=len, reverse=True,
)
_WINDOW = 130


def _pat(pattern: str) -> re.Pattern:
    if pattern not in _COMPILED:
        _COMPILED[pattern] = re.compile(pattern, re.IGNORECASE)
    return _COMPILED[pattern]


def any_match(text: str, patterns: list[str]) -> str | None:
    for p in patterns:
        if _pat(p).search(text):
            return p
    return None


def sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENT_SPLIT.split(text or "") if s.strip()]


def context_ok(text: str, phrase: str) -> bool:
    """The sentence holding the intent phrase must read like a person with a need."""
    for sent in sentences(text):
        if phrase in sent.lower():
            has_question = "?" in sent
            has_subject = bool(_FIRST_PERSON.search(sent))
            if has_question or has_subject:
                return True
    return False


@dataclass
class FilterResult:
    excluded: bool
    reason: str | None
    intent_phrases: list[str] = field(default_factory=list)
    tier_score: int = 0
    flags: list[str] = field(default_factory=list)
    intent_in_title: bool = False

    @property
    def ok(self) -> bool:
        return not self.excluded


def match_intent(text: str) -> tuple[list[str], int]:
    """Return (matched phrases, strongest tier score)."""
    t = normalize(text)
    hits: list[str] = []
    best = 0
    for tier_score, phrases in config.INTENT_TIERS:
        for phrase in phrases:
            if phrase in t:
                hits.append(phrase)
                best = max(best, tier_score)
    seen = set()
    unique = []
    for h in hits:
        if h not in seen:
            seen.add(h)
            unique.append(h)
    return unique[:6], best


def has_software_context(text: str, phrases: list[str], tier: int = 30) -> bool:
    """Is the intent phrase adjacent to something that is actually bought software?"""
    t = normalize(text)
    for phrase in phrases:
        start = 0
        while True:
            i = t.find(phrase, start)
            if i < 0:
                break
            window = t[max(0, i - _WINDOW): i + len(phrase) + _WINDOW]
            if _SOFTWARE_SIGNAL.search(window):
                return True
            # a named incumbent only counts when the ask is itself about replacement
            if tier >= 40 and any(name in window for name in _COMPETITOR_NAMES):
                return True
            start = i + len(phrase)
    return False


def is_ask(candidate: Candidate) -> bool:
    """Is the author asking, rather than telling? Asking authors are the buyers."""
    title = candidate.title.strip()
    if "?" in title or _ASK_START.match(title):
        return True
    return bool(_ASK_BODY.search(candidate.body[:1200]))


_CASE_PROMO = re.compile(r"\bMeet [A-Z][\w]*(?: [A-Z][\w]*)*")


def evaluate(candidate: Candidate) -> FilterResult:
    title = normalize(candidate.title)
    body = normalize(candidate.body)
    full = f"{title} {body}".strip()

    title_hits, title_best = match_intent(candidate.title)
    body_hits, body_best = match_intent(candidate.body)
    intent = title_hits + [h for h in body_hits if h not in title_hits]
    tier = max(title_best, body_best)

    # 1) removed / deleted bodies carry no signal
    if any_match(full, config.REMOVED_PATTERNS):
        return FilterResult(True, "removed", intent, tier)
    if candidate.title.strip().startswith("[") and "removed" in title:
        return FilterResult(True, "removed", intent, tier)

    # 2) hard spam
    if any_match(full, config.SPAM_PATTERNS):
        return FilterResult(True, "spam", intent, tier)
    if link_count(candidate.body) > 6 or link_count(candidate.title) > 2:
        return FilterResult(True, "link_farm", intent, tier)

    # 3) hiring / career questions
    job_title = any_match(title, config.JOB_PATTERNS)
    job_body = any_match(body, config.JOB_PATTERNS)
    if job_title:
        return FilterResult(True, "job_post", intent, tier)
    if job_body and not intent:
        return FilterResult(True, "job_post", intent, tier)

    # 4) self promotion / launch announcements
    promo_title = any_match(title, config.PROMO_PATTERNS) or _CASE_PROMO.search(candidate.title)
    promo_body = any_match(body, config.PROMO_PATTERNS)
    if promo_title:
        return FilterResult(True, "self_promo", intent, tier)
    # a self-disclosure in the opening lines means the author is selling, whatever they ask after
    if any_match(normalize(candidate.body[:220]), config.PROMO_PATTERNS):
        return FilterResult(True, "self_promo", intent, tier)
    if promo_body and not intent:
        return FilterResult(True, "self_promo", intent, tier)

    # 5) content marketing listicles
    if any_match(title, config.CONTENT_PATTERNS):
        return FilterResult(True, "content_marketing", intent, tier)

    # 6) must carry a real intent phrase
    if not intent or tier == 0:
        return FilterResult(True, "no_intent", intent, tier)

    # 6b) a link-only post carries no context to judge (launch announcements live here)
    if not candidate.body.strip() and "?" not in candidate.title:
        return FilterResult(True, "no_context", intent, tier)

    if word_count(candidate.full_text) < 8:
        return FilterResult(True, "too_thin", intent, tier)

    # 6c) HN comments only count when they actually ask for a recommendation
    if candidate.meta.get("kind") == "comment":
        if "?" not in candidate.full_text or not _RECOMMEND_ASK.search(candidate.full_text):
            return FilterResult(True, "comment_digression", intent, tier)
        if not any("?" in sent and _RECOMMEND_ASK.search(sent) for sent in sentences(candidate.body)):
            return FilterResult(True, "comment_digression", intent, tier)

    # 6d) the author must be asking, not narrating or publishing
    if not is_ask(candidate):
        return FilterResult(True, "not_an_ask", intent, tier)

    # 6e) the ask must be about software, not about sales tips or legal advice
    if not has_software_context(candidate.full_text, intent, tier):
        return FilterResult(True, "no_software_context", intent, tier)

    # 7) context gate — the phrase must sit in a sentence with a buyer or a question
    title_hit = bool(title_hits)
    body_ctx = any(context_ok(candidate.body, p) for p in body_hits)
    has_question = "?" in candidate.full_text
    has_person = bool(_FIRST_PERSON.search(full))

    if tier <= 20:
        # generic phrases ("compared to", "switched from") only count when asked in the title
        if not (title_hit and has_question):
            return FilterResult(True, "weak_context", intent, tier)
    elif tier <= 30:
        if not ((title_hit or body_ctx) and (has_question or has_person)):
            return FilterResult(True, "weak_context", intent, tier)
    else:
        if not (title_hit or (body_ctx and (has_question or has_person))):
            return FilterResult(True, "weak_context", intent, tier)

    flags: list[str] = []
    if any_match(full, config.FREE_SEEKING_PATTERNS):
        flags.append("free_seeking")
    if any_match(full, config.PROMO_PATTERNS):
        flags.append("promo_hint")
    if any_match(full, config.JOB_PATTERNS):
        flags.append("job_hint")

    return FilterResult(
        excluded=False,
        reason=None,
        intent_phrases=intent,
        tier_score=tier,
        flags=flags,
        intent_in_title=bool(title_hits),
    )
