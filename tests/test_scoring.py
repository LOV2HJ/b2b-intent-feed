"""Scoring: components, competitors, niche tagging, commercial signals."""
from datetime import datetime, timedelta, timezone

from b2b_feed import config
from b2b_feed.filters import FilterResult
from b2b_feed.model import Candidate
from b2b_feed.scoring import find_competitors, pick_niche, score

NOW = datetime.now(timezone.utc)


def make(title="", body="", hours_ago=5, points=10, comments=4, kind="post"):
    return Candidate(
        source="reddit", source_id="x", url="https://example.com/x",
        title=title, body=body, author="a",
        created_at=NOW - timedelta(hours=hours_ago),
        points=points, comments=comments, meta={"kind": kind},
    )


def fr(tier=40, phrases=None, flags=None, in_title=True):
    return FilterResult(False, None, phrases or ["alternative to"], tier, flags or [], in_title)


def test_score_is_bounded_and_components_sum():
    c = make(title="Alternative to HubSpot?", body="We are a team of 12 with a $300/mo budget, need it this quarter.")
    breakdown, details = score(c, fr())
    assert 0 <= breakdown.total <= 100
    assert breakdown.total == max(0, min(100,
        breakdown.trigger + breakdown.clarity + breakdown.product + breakdown.commercial
        + breakdown.engagement + breakdown.recency - breakdown.penalty))
    assert details["competitors"] == ["HubSpot"]


def test_commercial_signals_extracted():
    c = make(title="Looking for a CRM alternative for our team of 20",
             body="Our budget is $500/mo and we need to decide this quarter. Any recommendations?")
    _, details = score(c, fr(30, ["looking for a crm"]))
    assert details["budget_signal"]
    assert details["team_size_signal"]
    assert details["urgency_signal"]


def test_strong_lead_scores_higher_than_weak_one():
    strong = make(title="Alternative to HubSpot for our 12 person team?",
                  body="We are evaluating vendors and have a budget of $300/mo. Any recommendations? " * 2,
                  hours_ago=3, points=40, comments=25)
    weak = make(title="Alternative to something?",
                body="Looking for an alternative to a thing that does stuff. " * 2,
                hours_ago=150, points=0, comments=0)
    strong_total = score(strong, fr())[0].total
    weak_total = score(weak, fr())[0].total
    assert strong_total > weak_total


def test_free_seeking_penalty_applied():
    c = make(title="Free open-source alternative to Notion?", body="I want a free alternative, without paying.")
    base = score(c, fr(40, ["alternative to"], flags=[]))[0].total
    penalised = score(c, fr(40, ["alternative to"], flags=["free_seeking"]))[0].total
    assert penalised == base - 12


def test_competitor_detection_ignores_generic_words():
    assert find_competitors("I have a box of cables and our teams meet daily") == []
    # capitalised brand still detected
    names = [n for n, _ in find_competitors("We moved our docs to Notion last year")]
    assert "Notion" in names


def test_competitor_detection_multiple():
    names = [n for n, _ in find_competitors("Comparing HubSpot vs Salesforce vs Pipedrive")]
    assert {"HubSpot", "Salesforce", "Pipedrive"} <= set(names)


def test_niche_from_competitor_beats_source_prior():
    niche = pick_niche("alternative to HubSpot", [("HubSpot", "sales-marketing-crm")], "devtools-infra")
    assert niche == "sales-marketing-crm"


def test_niche_is_always_one_of_four():
    for text in ["", "kubernetes cluster", "payroll and invoicing", "seo campaigns"]:
        assert pick_niche(text, [], None) in config.NICHES


def test_recency_decays():
    fast = score(make(title="Alternative to X?", body="we need a tool", hours_ago=2), fr())[0].recency
    slow = score(make(title="Alternative to X?", body="we need a tool", hours_ago=140), fr())[0].recency
    assert fast > slow


def test_long_essay_penalty_without_title_intent():
    body = "word " * 400
    c = make(title="Some essay", body=body)
    breakdown, _ = score(c, fr(40, ["alternative to"], in_title=False))
    assert breakdown.penalty >= 20
