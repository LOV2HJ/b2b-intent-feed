"""Duplicate collapsing across sources and cross-posts."""
from __future__ import annotations

from .model import Lead
from .textutil import canonical_url, jaccard, tokens

TITLE_SIMILARITY = 0.85


def dedupe(leads: list[Lead]) -> tuple[list[Lead], int]:
    """Collapse leads sharing a URL or a near-identical title.

    Keeps the higher intent score (then the more engaged one).
    Returns (unique_leads, removed_count).
    """
    kept: list[Lead] = []
    by_url: dict[str, int] = {}
    removed = 0

    ordered = sorted(
        leads,
        key=lambda l: (l.intent_score, (l.points or 0) + (l.comments or 0)),
        reverse=True,
    )

    for lead in ordered:
        url = canonical_url(lead.url)
        if url and url in by_url:
            removed += 1
            continue

        title_tokens = tokens(lead.title)
        duplicate_of = None
        for i, existing in enumerate(kept):
            if jaccard(title_tokens, tokens(existing.title)) >= TITLE_SIMILARITY:
                duplicate_of = i
                break
        if duplicate_of is not None:
            removed += 1
            continue

        by_url[url] = len(kept)
        kept.append(lead)

    return kept, removed
