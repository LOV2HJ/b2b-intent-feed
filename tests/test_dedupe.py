"""Duplicate collapsing and URL canonicalisation."""
from b2b_feed.dedupe import dedupe
from b2b_feed.model import Lead
from b2b_feed.textutil import canonical_url


def lead(url, title, score=60, points=0, comments=0):
    return Lead(
        id=url[-6:], title=title, url=url, source="reddit", source_label="Reddit",
        author="a", created_at="2026-12-05T10:00:00Z", age_hours=10.0, excerpt="",
        intent_score=score, intent_phrases=["alternative to"], competitors=[],
        niche="saas-ops", niche_label="SaaS & Business Ops", budget_signal=None,
        team_size_signal=None, urgency_signal=None, points=points, comments=comments,
        channel="SaaS", collected_at="2026-12-06T00:00:00Z",
    )


def test_canonical_url_strips_tracking_and_www():
    a = canonical_url("https://www.reddit.com/r/SaaS/comments/abc/?utm_source=x&utm_medium=y")
    b = canonical_url("https://reddit.com/r/SaaS/comments/abc")
    assert a == b == "https://reddit.com/r/SaaS/comments/abc"


def test_same_url_collapses_and_keeps_best_score():
    a = lead("https://example.com/post?utm_source=a", "Alternative to HubSpot?", score=70)
    b = lead("https://example.com/post", "Alternative to HubSpot?", score=55)
    kept, removed = dedupe([a, b])
    assert removed == 1 and len(kept) == 1
    assert kept[0].intent_score == 70


def test_near_identical_titles_collapse_across_sources():
    a = lead("https://example.com/1", "Alternative to MS Project?", score=66)
    b = lead("https://another.com/2", "Alternative to MS Project", score=50)
    kept, removed = dedupe([a, b])
    assert removed == 1 and kept[0].intent_score == 66


def test_different_posts_survive():
    a = lead("https://example.com/1", "Alternative to MS Project?")
    b = lead("https://example.com/2", "Best CRM for a small sales team")
    kept, removed = dedupe([a, b])
    assert removed == 0 and len(kept) == 2


def test_empty_titles_do_not_collapse():
    a = lead("https://example.com/1", "")
    b = lead("https://example.com/2", "")
    kept, removed = dedupe([a, b])
    assert len(kept) == 2
