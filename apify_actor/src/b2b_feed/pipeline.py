"""Collection pipeline: guard -> fetch -> filter -> score -> dedupe -> sort.

v2 (2026-12-26, 20th round): every source runs behind :class:`b2b_feed.guard.GuardedHttp`
— per-source budget cap, immediate abort on redirect loops, a 3-failure circuit breaker and
soft per-host 429 handling for Discourse — and the Reddit mirror gets a one-request preflight.
Partial candidates survive an abort. A run where a source is unavailable or fewer than
``config.DEGRADED_MIN_LEADS`` leads are found is still published, flagged with
``degraded`` / ``degraded_reasons`` / the source status table instead of freezing the feed.
"""
from __future__ import annotations

import hashlib
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

from . import config
from .dedupe import dedupe
from .filters import evaluate
from .guard import (GuardedHttp, HttpRequestError, SourceAbort, SourceBudget,
                    SourceResult, UA_INTENTWIRE)
from .model import Candidate, Lead
from .scoring import score
from .social import SOCIAL_SOURCES, social_gate
from .sources import ALIASES, SOURCE_LABELS, SOURCES
from .textutil import canonical_url, first_sentences


def _lead_id(url: str, source_id: str) -> str:
    return hashlib.sha1((canonical_url(url) or source_id).encode()).hexdigest()[:12]


def _preflight(http: GuardedHttp, spec: dict) -> str | None:
    """One-request health probe; returns a reason string when the source is down."""
    pf = spec.get("preflight")
    if not pf:
        return None
    kind, url, params = pf
    try:
        if kind == "arctic":
            # Do not follow redirects: a 301 self-loop is detected on the first response.
            r = http.get(url, params=params, allow_redirects=False, timeout=8, ua=UA_INTENTWIRE)
            if r.status_code != 200:
                return f"preflight HTTP {r.status_code}"
            try:
                data = r.json()
            except ValueError:
                return "preflight bad payload"
            if not isinstance(data, (dict, list)):
                return "preflight bad payload"
        else:
            r = http.get(url, params=params, timeout=8)
            if r.status_code != 200:
                return f"preflight HTTP {r.status_code}"
    except (SourceAbort, HttpRequestError) as exc:
        return f"preflight: {exc}"
    return None


def run_source(name: str, days: int, budget_cap: float | None = None
               ) -> tuple[list[Candidate], SourceResult]:
    spec = SOURCES[name]
    cap = float(budget_cap if budget_cap is not None else spec["cap"])
    t0 = time.monotonic()
    budget = SourceBudget(cap=cap)
    http = GuardedHttp(budget)
    res = SourceResult()

    req_env = spec.get("requires_env")
    if req_env and not all(os.environ.get(k) for k in req_env):
        res.status = "skipped"
        res.notes.append(f"env not set: {','.join(req_env)}")
        res.seconds = round(time.monotonic() - t0, 2)
        return [], res

    reason = _preflight(http, spec)
    if reason:
        res.status = "unavailable"
        res.notes.append(reason)
        res.requests = http.requests
        res.seconds = round(time.monotonic() - t0, 2)
        return [], res

    fn = spec["fn"]
    try:
        cands = fn(http, days)
        res.candidates = list(cands or [])
        res.status = "ok"
    except SourceAbort as exc:
        res.notes.append(f"{exc}")
        res.candidates = list(getattr(fn, "last_out", []) or [])
        res.status = "partial" if res.candidates else "error"
    except Exception as exc:  # noqa: BLE001 — a source must never kill the run
        res.notes.append(f"{type(exc).__name__}: {str(exc)[:160]}")
        res.candidates = list(getattr(fn, "last_out", []) or [])
        res.status = "error"
    for note in http.notes:
        if note not in res.notes:
            res.notes.append(note)
    res.requests = http.requests
    res.seconds = round(time.monotonic() - t0, 2)
    return res.candidates, res


def evaluate_candidates(candidates: list[Candidate], min_score: int, marginal_score: int
                        ) -> tuple[list[dict], dict]:
    """Filter + score; keep leads >= marginal_score and tag standard vs marginal tier."""
    rejected: dict[str, int] = {}
    scored: list[Lead] = []
    below = 0
    now = datetime.now(timezone.utc)

    for c in candidates:
        if c.source in SOCIAL_SOURCES:
            g = social_gate(c)
            if g:
                rejected[g] = rejected.get(g, 0) + 1
                continue
        fr = evaluate(c)
        if not fr.ok:
            rejected[fr.reason or "unknown"] = rejected.get(fr.reason or "unknown", 0) + 1
            continue
        if c.created_at > now:
            c.created_at = now  # clock skew guard
        breakdown, details = score(c, fr)
        if breakdown.total < marginal_score:
            below += 1
            continue
        scored.append(Lead(
            id=_lead_id(c.url, c.source_id),
            title=c.title,
            url=c.url,
            source=c.source,
            source_label=SOURCE_LABELS.get(c.source, c.source),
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
            channel=(c.meta.get("subreddit") or c.meta.get("site") or c.meta.get("host")
                     or c.meta.get("kind")),
            collected_at=now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        ))

    unique, dupes = dedupe(scored)
    unique.sort(key=lambda l: (l.intent_score, l.created_at), reverse=True)

    out: list[dict] = []
    for lead in unique:
        d = lead.to_dict()
        d["quality_tier"] = "standard" if lead.intent_score >= min_score else "marginal"
        out.append(d)
    stats = {
        "scored": len(scored),
        "leads": len(out),
        "standard": sum(1 for l in out if l["quality_tier"] == "standard"),
        "marginal": sum(1 for l in out if l["quality_tier"] == "marginal"),
        "below_marginal": below,
        "duplicates_removed": dupes,
        "rejected": dict(sorted(rejected.items(), key=lambda kv: -kv[1])),
    }
    return out, stats


def _resolve_names(sources: list[str] | None) -> list[str]:
    if sources is None:
        return [n for n, s in SOURCES.items() if s.get("default")]
    names: list[str] = []
    for raw in sources:
        n = raw if raw in SOURCES else ALIASES.get(raw, raw)
        if n in SOURCES and n not in names:
            names.append(n)
    return names


def run(days: int = config.DEFAULT_WINDOW_DAYS,
        sources: list[str] | None = None,
        min_score: int = config.MIN_SCORE,
        max_leads: int = config.MAX_LEADS,
        budget_seconds: float | None = None,
        log=None,
        marginal_score: int | None = None,
        per_source_cap: float | None = None,
        max_workers: int | None = None) -> dict:
    started = time.monotonic()
    generated_at = datetime.now(timezone.utc)
    if budget_seconds is None:
        budget_seconds = float(os.environ.get("INTENTWIRE_BUDGET_SECONDS", config.BUDGET_SECONDS))
    marginal = min(int(marginal_score if marginal_score is not None else config.MARGINAL_SCORE),
                   min_score)
    names = _resolve_names(sources)

    results: dict[str, tuple[list[Candidate], SourceResult]] = {}
    if names:
        workers = max(1, min(len(names), int(max_workers or config.MAX_FETCH_WORKERS)))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = {pool.submit(run_source, n, days, per_source_cap): n for n in names}
            for fut in as_completed(futs):
                n = futs[fut]
                try:
                    results[n] = fut.result()
                except Exception as e:  # noqa: BLE001 — defensive: status must always exist
                    results[n] = ([], SourceResult(status="error",
                                                   notes=[f"{type(e).__name__}: {e}"]))
                st = results[n][1]
                if log:
                    log(f"source {n}: {len(results[n][0])} candidates in {st.seconds}s ({st.status})")

    candidates: list[Candidate] = []
    status_rows: list[dict] = []
    for n in names:
        cands, st = results.get(n, ([], SourceResult(status="skipped", notes=["not started"])))
        candidates.extend(cands)
        status_rows.append(st.as_dict(n, SOURCES[n]["label"]))

    leads_all, raw_stats = evaluate_candidates(candidates, min_score, marginal)
    kept = leads_all[:max_leads]

    by_niche: dict[str, int] = {n: 0 for n in config.NICHES}
    by_source: dict[str, int] = {}
    for lead in kept:
        by_niche[lead["niche"]] = by_niche.get(lead["niche"], 0) + 1
        by_source[lead["source"]] = by_source.get(lead["source"], 0) + 1
    scores = sorted(l["intent_score"] for l in kept)

    stats = {
        "raw_candidates": len(candidates),
        "intent_candidates": raw_stats["standard"],
        "leads": len(kept),
        "standard": sum(1 for l in kept if l["quality_tier"] == "standard"),
        "marginal": sum(1 for l in kept if l["quality_tier"] == "marginal"),
        "below_threshold": raw_stats["below_marginal"],
        "below_marginal": raw_stats["below_marginal"],
        "duplicates_removed": raw_stats["duplicates_removed"],
        "rejected": raw_stats["rejected"],
        "by_niche": by_niche,
        "by_source": by_source,
        "score_min": scores[0] if scores else 0,
        "score_median": scores[len(scores) // 2] if scores else 0,
        "score_max": scores[-1] if scores else 0,
        "avg_score": round(sum(scores) / len(scores), 1) if scores else 0,
    }

    unavailable = [r["id"] for r in status_rows if r["status"] in ("unavailable", "error")]
    degraded = bool(unavailable) or len(kept) < config.DEGRADED_MIN_LEADS
    elapsed = round(time.monotonic() - started, 1)
    reasons: list[str] = []
    if unavailable:
        reasons.append("source_unavailable:" + ",".join(unavailable))
    if len(kept) < config.DEGRADED_MIN_LEADS:
        reasons.append(f"leads_below_{config.DEGRADED_MIN_LEADS}")
    if elapsed > budget_seconds:
        reasons.append("budget_exceeded")

    return {
        "brand": config.BRAND,
        "version": config.VERSION,
        "generated_at": generated_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "window_days": days,
        "min_score": min_score,
        "marginal_score": marginal,
        "budget_seconds": budget_seconds,
        "elapsed_seconds": elapsed,
        "degraded": degraded,
        "degraded_reasons": reasons,
        "sources": status_rows,
        "stats": stats,
        "leads": kept,
    }
