"""Collection pipeline: fetch -> filter -> score -> dedupe -> sort."""
from __future__ import annotations

import hashlib
import time
from datetime import datetime, timezone

from . import config
from .dedupe import dedupe
from .filters import evaluate
from .model import Candidate, Lead
from .scoring import score
from .sources import SOURCES
from .textutil import canonical_url, first_sentences


def _lead_id(url: str, source_id: str) -> str:
    return hashlib.sha1((canonical_url(url) or source_id).encode()).hexdigest()[:12]


def _collect(days: int, enabled: list[str] | None) -> tuple[list[Candidate], list[dict]]:
    enabled = enabled or list(config.ALL_SOURCES)
    candidates: list[Candidate] = []
    status: list[dict] = []

    for name in enabled:
        if name not in SOURCES:
            continue
        label, fetch = SOURCES[name]
        errors: list[str] = []
        started = time.time()
        try:
            items = fetch(days=days, errors=errors)
        except Exception as e:  # noqa: BLE001 - a source must never kill the run
            items = []
            errors.append(f"{type(e).__name__}: {e}")
        elapsed = round(time.time() - started, 1)
        candidates.extend(items)
        status.append({
            "id": name,
            "label": label,
            "candidates": len(items),
            "seconds": elapsed,
            "status": "ok" if not errors else ("partial" if items else "error"),
            "errors": errors[:6],
        })
    return candidates, status


def run(days: int = config.DEFAULT_WINDOW_DAYS,
        sources: list[str] | None = None,
        min_score: int = config.MIN_SCORE,
        max_leads: int = config.MAX_LEADS) -> dict:
    generated_at = datetime.now(timezone.utc)
    candidates, source_status = _collect(days, sources)

    rejected: dict[str, int] = {}
    scored: list[Lead] = []
    below_threshold = 0

    for c in candidates:
        fr = evaluate(c)
        if not fr.ok:
            rejected[fr.reason or "unknown"] = rejected.get(fr.reason or "unknown", 0) + 1
            continue
        if c.created_at > generated_at:
            c.created_at = generated_at  # clock skew guard
        breakdown, details = score(c, fr)
        if breakdown.total < min_score:
            below_threshold += 1
            continue

        scored.append(Lead(
            id=_lead_id(c.url, c.source_id),
            title=c.title,
            url=c.url,
            source=c.source,
            source_label=SOURCES[c.source][0],
            author=c.author or "anonymous",
            created_at=c.created_at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            age_hours=round(c.age_hours, 1),
            excerpt=first_sentences(c.body, 280),
            intent_score=breakdown.total,
            intent_phrases=fr.intent_phrases,
            competitors=details["competitors"],
            niche=details["niche"],
            niche_label=config.NICHES[details["niche"]],
            budget_signal=details["budget_signal"],
            team_size_signal=details["team_size_signal"],
            urgency_signal=details["urgency_signal"],
            points=c.points,
            comments=c.comments,
            channel=c.meta.get("subreddit") or c.meta.get("site") or c.meta.get("kind"),
            collected_at=generated_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        ))

    unique, duplicates = dedupe(scored)
    unique.sort(key=lambda l: (l.intent_score, l.created_at), reverse=True)
    kept = unique[:max_leads]

    by_niche: dict[str, int] = {n: 0 for n in config.NICHES}
    by_source: dict[str, int] = {}
    for lead in kept:
        by_niche[lead.niche] = by_niche.get(lead.niche, 0) + 1
        by_source[lead.source] = by_source.get(lead.source, 0) + 1

    scores = sorted(l.intent_score for l in kept)
    stats = {
        "raw_candidates": len(candidates),
        "intent_candidates": len(scored),
        "leads": len(kept),
        "below_threshold": below_threshold,
        "duplicates_removed": duplicates,
        "rejected": dict(sorted(rejected.items(), key=lambda kv: -kv[1])),
        "by_niche": by_niche,
        "by_source": by_source,
        "score_min": scores[0] if scores else 0,
        "score_median": scores[len(scores) // 2] if scores else 0,
        "score_max": scores[-1] if scores else 0,
        "avg_score": round(sum(scores) / len(scores), 1) if scores else 0,
    }

    return {
        "brand": config.BRAND,
        "version": config.VERSION,
        "generated_at": generated_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "window_days": days,
        "min_score": min_score,
        "sources": source_status,
        "stats": stats,
        "leads": [l.to_dict() for l in kept],
    }
