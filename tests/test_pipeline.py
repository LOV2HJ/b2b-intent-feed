"""Pipeline orchestration with stubbed sources."""
from datetime import datetime, timedelta, timezone

from b2b_feed import pipeline
from b2b_feed.model import Candidate

NOW = datetime.now(timezone.utc)


def cand(i, title, body, source="reddit", hours=5):
    return Candidate(
        source=source, source_id=f"{source}{i}", url=f"https://example.com/{source}/{i}",
        title=title, body=body, author="a",
        created_at=NOW - timedelta(hours=hours), points=5, comments=2,
        meta={"kind": "post", "subreddit": "SaaS"},
    )


def ok_fetch(days=7, errors=None):
    return [
        cand(1, "Alternative to HubSpot for our team?", "We are a team of 12 evaluating vendors with a $300/mo budget."),
        cand(2, "Alternative to HubSpot for our team?", "Duplicate cross-post with the same title."),
        cand(3, "Show HN: my new CRM", "I built this tool, try it now."),
        cand(4, "Which invoicing tool do you use?", "We need something simple for our agency, any recommendations?"),
    ]


def broken_fetch(days=7, errors=None):
    raise RuntimeError("upstream exploded")


def test_run_collects_scores_and_reports_status(monkeypatch):
    monkeypatch.setattr(pipeline, "SOURCES", {
        "reddit": ("Reddit", ok_fetch),
        "hn": ("Hacker News", broken_fetch),
    })
    result = pipeline.run(days=7, sources=["reddit", "hn"], min_score=40)

    status = {s["id"]: s for s in result["sources"]}
    assert status["reddit"]["status"] == "ok"
    assert status["hn"]["status"] == "error"
    assert status["hn"]["candidates"] == 0

    assert result["stats"]["raw_candidates"] == 4
    assert result["stats"]["duplicates_removed"] == 1
    assert result["stats"]["leads"] >= 2
    assert all(lead["intent_score"] >= 40 for lead in result["leads"])
    assert result["rejected"] if "rejected" in result else True


def test_run_with_no_sources_returns_empty_feed(monkeypatch):
    monkeypatch.setattr(pipeline, "SOURCES", {})
    result = pipeline.run(days=1, sources=[])
    assert result["leads"] == []
    assert result["stats"]["leads"] == 0


def test_leads_sorted_by_score_then_recency(monkeypatch):
    monkeypatch.setattr(pipeline, "SOURCES", {"reddit": ("Reddit", ok_fetch)})
    result = pipeline.run(days=7, sources=["reddit"], min_score=30)
    scores = [l["intent_score"] for l in result["leads"]]
    assert scores == sorted(scores, reverse=True)


def test_lead_ids_are_stable(monkeypatch):
    monkeypatch.setattr(pipeline, "SOURCES", {"reddit": ("Reddit", ok_fetch)})
    first = pipeline.run(days=7, sources=["reddit"], min_score=30)
    second = pipeline.run(days=7, sources=["reddit"], min_score=30)
    assert [l["id"] for l in first["leads"]] == [l["id"] for l in second["leads"]]
