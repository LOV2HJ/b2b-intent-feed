"""Collection pipeline: fetch -> filter -> score -> dedupe -> sort."""
from __future__ import annotations

import hashlib
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

from . import config
from . import http as http_layer
from .dedupe import dedupe
from .filters import evaluate
from .model import Candidate, Lead
from .scoring import score
from .sources import SOURCES
from .textutil import canonical_url, first_sentences


def _lead_id(url: str, source_id: str) -> str:
    return hashlib.sha1((canonical_url(url) or source_id).encode()).hexdigest()[:12]


def _fetch_source(name: str, days: int) -> tuple[list[Candidate], dict]:
    """Run one source collector; never raises, always returns a status record."""
    label, fetch = SOURCES[name]
    errors: list[str] = []
    started = time.time()
    items: list[Candidate] = []
    try:
        items = fetch(days=days, errors=errors)
    except Exception as e:  # noqa: BLE001 - a source must never kill the run
        errors.append(f"{type(e).__name__}: {e}")
    elapsed = round(time.time() - started, 1)
    status = {
        "id": name,
        "label": label,
        "candidates": len(items),
        "seconds": elapsed,
        "status": "ok" if not errors else ("partial" if items else "error"),
        "errors": errors[:6],
    }
    return items, status


def _collect(days: int, enabled: list[str] | None,
             budget_seconds: int | None = None, log=None) -> tuple[list[Candidate], list[dict]]:
    enabled = [n for n in (enabled or list(config.ALL_SOURCES)) if n in SOURCES]
    budget = budget_seconds if budget_seconds is not None else int(os.environ.get("INTENTWIRE_BUDGET_SECONDS", "900"))
    http_layer.set_deadline(budget)

    results: dict[str, tuple[list[Candidate], dict]] = {}
    try:
        workers = max(1, min(len(enabled), config.MAX_FETCH_WORKERS))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(_fetch_source, name, days): name for name in enabled}
            for fut in as_completed(futures):
                name = futures[fut]
                try:
                    results[name] = fut.result()
                except Exception as e:  # noqa: BLE001 - defensive: status must always exist
                    results[name] = ([], {
                        "id": name, "label": SOURCES[name][0], "candidates": 0, "seconds": 0.0,
                        "status": "error", "errors": [f"{type(e).__name__}: {e}"],
                    })
                st = results[name][1]
                if log:
                    log(f"source {name}: {st['candidates']} candidates in {st['seconds']}s ({st['status']})")
    finally:
        http_layer.set_deadline(None)

    candidates: list[Candidate] = []
    status: list[dict] = []
    for name in enabled:
        items, st = results.get(name, ([], {
            "id": name, "label": SOURCES[name][0], "candidates": 0, "seconds": 0.0,
            "status": "skipped", "errors": ["not started: time budget exhausted"],
        }))
        candidates.extend(items)
        status.append(st)
    return candidates, status


def run(days: int = config.DEFAULT_WINDOW_DAYS,
        sources: list[str] | None = None,
        min_score: int = config.MIN_SCORE,
        max_leads: int = config.MAX_LEADS,
        budget_seconds: int | None = None,
        log=None) -> dict:
    generated_at = datetime.now(timezone.utc)
    candidates, source_status = _collect(days, sources, budget_seconds=budget_seconds, log=log)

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
