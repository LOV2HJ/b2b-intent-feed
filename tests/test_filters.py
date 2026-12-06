"""Filter behaviour: intent detection, spam/promo/job rejection, context gates."""
from datetime import datetime, timezone

import pytest

from b2b_feed.filters import evaluate, is_ask, match_intent
from b2b_feed.model import Candidate

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)


def make(src="reddit", title="", body="", kind="post", source_id="1", points=5, comments=3):
    return Candidate(
        source=src, source_id=source_id,
        url=f"https://example.com/{source_id}",
        title=title, body=body, author="someone",
        created_at=NOW, points=points, comments=comments,
        meta={"kind": kind},
    )


def test_match_intent_prefers_strongest_tier():
    phrases, tier = match_intent("We are looking for an alternative to HubSpot")
    assert "alternative to" in phrases
    assert tier == 40


def test_generic_phrase_alone_is_weak():
    assert match_intent("compared to last year things got better")[1] == 20


@pytest.mark.parametrize("title", [
    "Show HN: Our new CRM for small teams",
    "I built a tool that replaces HubSpot",
    "We launched our alternative to Notion today",
])
def test_self_promotion_rejected(title):
    fr = evaluate(make(src="hn", title=title, body="Looking for feedback? Try it now."))
    assert fr.excluded and fr.reason in ("self_promo", "content_marketing")


@pytest.mark.parametrize("title,body", [
    ("[For Hire] Senior backend dev", "Looking for alternative to Jira? No, looking for contract work."),
    ("We are hiring a RevOps lead", "You will own our CRM stack. Any recommendations for interview questions?"),
    ("Went from loving my job to burnout", "Should I stay in this industry or move away from it?"),
])
def test_job_and_career_posts_rejected(title, body):
    fr = evaluate(make(title=title, body=body))
    assert fr.excluded and fr.reason in ("job_post", "content_marketing", "weak_context", "not_an_ask")


def test_removed_post_rejected():
    fr = evaluate(make(title="[ Removed by moderator ]", body=""))
    assert fr.excluded and fr.reason == "removed"


def test_link_only_post_without_question_rejected():
    fr = evaluate(make(src="hn", title="Nami - a simple alternative to Nix", body=""))
    assert fr.excluded and fr.reason == "no_context"


def test_narrative_mention_is_not_an_intent():
    body = ("I started this in May with whatever the best model was. In June I switched from the old "
            "provider and the results were great. The tooling has been stable ever since, and I kept "
            "building on it for months without issue.")
    fr = evaluate(make(title="Racing through an O'Neill cylinder", body=body))
    assert fr.excluded


def test_hn_comment_digression_rejected():
    body = "This seems like a reasonable alternative to paying the big labs for tokens, honestly."
    fr = evaluate(make(src="hn", title="Anthropic is not living up to its ideals", body=body, kind="comment"))
    assert fr.excluded and fr.reason == "comment_digression"


def test_hn_comment_with_real_question_accepted():
    body = "Does anyone have a recommendation for an alternative to Datadog that is cheaper?"
    fr = evaluate(make(src="hn", title="Observability pricing", body=body, kind="comment"))
    assert fr.ok


def test_software_context_required():
    body = ("We're a sauna brand on Shopify doing 175k a year. Any suggestions on how to increase our "
            "sales and get more traffic before the holidays?")
    fr = evaluate(make(title="Any ideas on how to increase our sales?", body=body))
    assert fr.excluded and fr.reason in ("no_software_context", "weak_context")


def test_clean_ask_is_accepted():
    body = ("We're a 12 person agency and we're looking for an alternative to HubSpot. Budget is around "
            "$300/mo and we need to migrate this quarter. Any recommendations?")
    fr = evaluate(make(title="Alternative to HubSpot for a 12 person agency?", body=body))
    assert fr.ok
    assert fr.intent_in_title is True
    assert "alternative to" in fr.intent_phrases


def test_is_ask_detects_questions_and_requests():
    assert is_ask(make(title="Which tool do you use for invoicing?"))
    assert is_ask(make(title="Looking for a CRM"))
    assert not is_ask(make(title="Essential use cases of Notion", body="Here is how I use it daily."))


def test_spam_and_link_farms_rejected():
    spam = make(title="Make money online fast", body="casino betting crypto giveaway click here")
    assert evaluate(spam).excluded
    farm = make(title="Looking for a tool?", body="https://a.com https://b.com https://c.com "
                                                  "https://d.com https://e.com https://f.com https://g.com")
    assert evaluate(farm).excluded
