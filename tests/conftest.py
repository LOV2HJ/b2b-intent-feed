"""Shared fixtures."""
import pytest


def lead_dict(i: int, score: int = 60, niche: str = "saas-ops") -> dict:
    return {
        "id": f"id{i:04d}",
        "intent_score": score,
        "title": f"Alternative to HubSpot? #{i}",
        "url": f"https://example.com/posts/{i}",
        "source": "reddit",
        "source_label": "Reddit",
        "channel": "SaaS",
        "author": "someone",
        "created_at": "2026-12-05T10:00:00Z",
        "age_hours": 10.5,
        "niche": niche,
        "niche_label": "SaaS & Business Ops",
        "competitors": ["HubSpot"],
        "intent_phrases": ["alternative to"],
        "budget_signal": "$300/mo",
        "team_size_signal": "team of 12",
        "urgency_signal": "this quarter",
        "points": 12,
        "comments": 5,
        "excerpt": "We are a 12 person agency looking for an alternative to HubSpot.",
        "collected_at": "2026-12-06T00:00:00Z",
        "quality_tier": "standard",
    }


@pytest.fixture
def fake_result():
    leads = [lead_dict(i, score=80 - i) for i in range(14)]
    return {
        "brand": "IntentWire",
        "version": "1.0.0",
        "generated_at": "2026-12-06T00:10:00Z",
        "window_days": 7,
        "min_score": 50,
        "sources": [
            {"id": "hn", "label": "Hacker News", "candidates": 100, "seconds": 1.2, "status": "ok", "errors": []},
            {"id": "reddit", "label": "Reddit", "candidates": 900, "seconds": 30.0, "status": "partial", "errors": ["r/x: 422"]},
        ],
        "stats": {
            "raw_candidates": 1000,
            "intent_candidates": 14,
            "leads": len(leads),
            "below_threshold": 3,
            "duplicates_removed": 2,
            "rejected": {"no_intent": 900, "self_promo": 40},
            "by_niche": {"ai-automation": 3, "devtools-infra": 3, "sales-marketing-crm": 5, "saas-ops": 3},
            "by_source": {"reddit": 12, "hn": 2},
            "score_min": 60,
            "score_median": 73,
            "score_max": 80,
            "avg_score": 73.0,
        },
        "leads": leads,
    }
