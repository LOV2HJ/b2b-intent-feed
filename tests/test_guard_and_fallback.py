"""v2 guards and multi-source fallback (ported from the 20th-round isolated prototype).

No network: a fake session simulates preflight failures, slow sources, redirect loops,
429 rate limits and source yields. Also pins the last good feed (2026-12-21) as a
regression fixture.
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import requests

import collector
from b2b_feed import config, guard, pipeline
from b2b_feed.model import Candidate
from b2b_feed.social import social_gate
from b2b_feed.sources import bluesky as bluesky_src
from b2b_feed.sources import discourse as discourse_src
from b2b_feed.sources import hn as hn_src
from b2b_feed.sources import lobsters as lobsters_src
from b2b_feed.sources import reddit_oauth as reddit_oauth_src

ARCTIC_URL = config.ARCTIC_PREFLIGHT_URL
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "last_good_feed_2026-12-21.json"


class FakeResponse:
    def __init__(self, status_code=200, payload=None, headers=None):
        self.status_code = status_code
        self._payload = payload if payload is not None else {}
        self.headers = headers or {}

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


class FakeSession:
    """routes: url(prefix) -> FakeResponse | Exception | callable(url, params, allow_redirects)."""

    def __init__(self, routes=None, post_routes=None):
        self.routes = routes or {}
        self.post_routes = post_routes or {}
        self.calls: list[tuple] = []
        self.max_redirects = 10

    def _pick(self, table, url):
        for key in sorted(table, key=len, reverse=True):
            if url.startswith(key):
                return key
        return None

    def get(self, url, params=None, headers=None, timeout=None, allow_redirects=True):
        self.calls.append(("GET", url, dict(params or {}), timeout, allow_redirects))
        key = self._pick(self.routes, url)
        if key is None:
            raise AssertionError(f"unexpected GET {url}")
        handler = self.routes[key]
        if callable(handler):
            return handler(url, params, allow_redirects)
        if isinstance(handler, Exception):
            raise handler
        return handler

    def post(self, url, data=None, auth=None, headers=None, timeout=None):
        self.calls.append(("POST", url, data, timeout, None))
        key = self._pick(self.post_routes, url)
        if key is None:
            raise AssertionError(f"unexpected POST {url}")
        handler = self.post_routes[key]
        if callable(handler):
            return handler(url, data)
        if isinstance(handler, Exception):
            raise handler
        return handler


def patch_session(monkeypatch, fake: FakeSession) -> None:
    monkeypatch.setattr(requests, "Session", lambda: fake)


# --------------------------------------------------------------------------------------
# 1) Preflight — an Arctic Shift 301 loop / 500 is one probe -> unavailable
# --------------------------------------------------------------------------------------
def test_arctic_preflight_redirect_loop_marks_unavailable(monkeypatch):
    def handler(url, params, allow_redirects):
        if not allow_redirects:
            return FakeResponse(301, {})
        raise requests.TooManyRedirects("30 redirects")

    fake = FakeSession({ARCTIC_URL: handler})
    patch_session(monkeypatch, fake)
    cands, res = pipeline.run_source("reddit_arctic", 3)
    assert cands == []
    assert res.status == "unavailable"
    assert "301" in res.notes[0]
    assert res.requests == 1  # v1: 45 subreddits x retries burned 900 s
    assert res.seconds < 2.0


def test_arctic_preflight_500_marks_unavailable(monkeypatch):
    fake = FakeSession({ARCTIC_URL: FakeResponse(500, {"error": "Technical difficulties"})})
    patch_session(monkeypatch, fake)
    cands, res = pipeline.run_source("reddit_arctic", 3)
    assert cands == [] and res.status == "unavailable"
    assert "HTTP 500" in res.notes[0]
    assert res.requests == 1


def test_preflight_timeout_is_unavailable(monkeypatch):
    fake = FakeSession({ARCTIC_URL: requests.ConnectTimeout("timeout")})
    patch_session(monkeypatch, fake)
    _, res = pipeline.run_source("reddit_arctic", 3)
    assert res.status == "unavailable"


# --------------------------------------------------------------------------------------
# 2) Budget and circuit breaker
# --------------------------------------------------------------------------------------
def test_guarded_http_budget_expires():
    def slow(url, params, allow_redirects):
        time.sleep(0.05)
        return FakeResponse(200, {})

    fake = FakeSession({"https://example.test/": slow})
    budget = guard.SourceBudget(cap=1.2)
    http = guard.GuardedHttp(budget, session=fake)
    with pytest.raises(guard.SourceAbort):
        for _ in range(100):
            http.get("https://example.test/x")
    assert fake.calls
    assert budget.left() <= 1.0


def test_circuit_breaker_aborts_after_three_failures():
    fake = FakeSession({"https://example.test/": requests.ConnectionError("boom")})
    http = guard.GuardedHttp(guard.SourceBudget(cap=10), session=fake, breaker=3)
    for _ in range(3):
        with pytest.raises(guard.HttpRequestError):
            http.get("https://example.test/x")
    with pytest.raises(guard.SourceAbort, match="circuit breaker"):
        http.get("https://example.test/x")
    assert len(fake.calls) == 3


def test_redirect_loop_inside_request_is_fatal_immediately():
    fake = FakeSession({"https://example.test/": requests.TooManyRedirects("loop")})
    http = guard.GuardedHttp(guard.SourceBudget(cap=10), session=fake)
    t0 = time.monotonic()
    with pytest.raises(guard.SourceAbort, match="redirect loop"):
        http.get("https://example.test/x")
    assert time.monotonic() - t0 < 1.0
    assert len(fake.calls) == 1


def test_5xx_is_request_error_and_resets_breaker_on_success():
    seq = [FakeResponse(503, {}), FakeResponse(200, {"ok": True})]
    state = {"i": 0}

    def handler(url, params, allow_redirects):
        r = seq[state["i"]]
        state["i"] += 1
        return r

    fake = FakeSession({"https://example.test/": handler})
    http = guard.GuardedHttp(guard.SourceBudget(cap=10), session=fake, breaker=2)
    with pytest.raises(guard.HttpRequestError):
        http.get("https://example.test/x")
    assert http.consecutive_failures == 1
    assert http.get("https://example.test/x").status_code == 200
    assert http.consecutive_failures == 0


def test_429_soft_does_not_trip_breaker():
    fake = FakeSession({"https://example.test/": FakeResponse(429, {})})
    http = guard.GuardedHttp(guard.SourceBudget(cap=10), session=fake, breaker=2)
    for _ in range(4):
        with pytest.raises(guard.HttpRequestError, match="429"):
            http.get("https://example.test/x", soft_429=True)
    assert http.consecutive_failures == 0  # host quota never opens the breaker
    assert len(fake.calls) == 4


def test_discourse_429_breaks_host_only(monkeypatch):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    ok_payload = {"posts": [{"id": 1, "topic_id": 9, "created_at": now, "blurb": "blurb text",
                              "username": "u", "post_number": 1}],
                  "topics": [{"id": 9, "title": "Ask: alternative to X?", "slug": "ask", "posts_count": 4}]}
    state = {"h1": 0}

    def h1(url, params, allow_redirects):
        state["h1"] += 1
        if state["h1"] == 1:
            return FakeResponse(200, ok_payload)
        return FakeResponse(429, {})

    fake = FakeSession({"https://h1.test/": h1, "https://h2.test/": FakeResponse(200, ok_payload)})
    monkeypatch.setattr(config, "DISCOURSE_HOSTS", ["h1.test", "h2.test"])
    monkeypatch.setattr(config, "DISCOURSE_QUERIES", ["alternative to", "recommend", "looking for"])
    monkeypatch.setattr(time, "sleep", lambda s: None)
    http = guard.GuardedHttp(guard.SourceBudget(cap=10), session=fake)
    cands = discourse_src.fetch(http, 3)
    hosts = sorted(c.meta["host"] for c in cands)
    assert hosts == ["h1.test", "h2.test"]
    assert http.consecutive_failures <= 1  # 429 does not open the breaker
    assert len(fake.calls) == 5  # h1: 200 -> 429 stop (2), h2: 3 queries all 200 (3)


def test_partial_results_survive_source_abort(monkeypatch):
    c = _hn_story("555", "Ask HN: alternative to HubSpot?",
                  "We're looking for an alternative to HubSpot for our 20 person team. Any recommendations?")

    def flaky(http, days):
        out = [c]
        flaky.last_out = out
        for _ in range(50):  # ends in SourceAbort once the cap is gone
            http.get("https://slow.test/")
        return out

    fake = FakeSession({"https://slow.test/": lambda u, p, a: (time.sleep(0.03), FakeResponse(200, {}))[1]})
    patch_session(monkeypatch, fake)
    monkeypatch.setitem(pipeline.SOURCES, "flaky", {"label": "Flaky", "fn": flaky, "default": False,
                                                    "cap": 0.2, "preflight": None})
    res = pipeline.run(days=3, sources=["flaky"], budget_seconds=5)
    row = res["sources"][0]
    assert row["status"] == "partial"
    assert row["candidates"] == 1
    assert res["stats"]["raw_candidates"] == 1


def test_slow_source_capped_in_run(monkeypatch):
    def slow_fetch(http, days):
        for _ in range(100):
            http.get("https://slow.test/")
        return []

    fake = FakeSession({"https://slow.test/": lambda u, p, a: (time.sleep(0.05), FakeResponse(200, {}))[1]})
    patch_session(monkeypatch, fake)
    monkeypatch.setitem(pipeline.SOURCES, "slow", {"label": "Slow", "fn": slow_fetch, "default": False,
                                                   "cap": 0.3, "preflight": None})
    t0 = time.monotonic()
    result = pipeline.run(days=3, sources=["slow"], budget_seconds=10)
    assert time.monotonic() - t0 < 2.0
    row = result["sources"][0]
    assert row["status"] == "error" and "budget exhausted" in row["notes"][0]
    assert result["stats"]["leads"] == 0


# --------------------------------------------------------------------------------------
# 3) Source functions — one failed query must not stop the sweep
# --------------------------------------------------------------------------------------
def test_hn_continues_after_one_failed_query(monkeypatch):
    hit = {"objectID": "1", "title": "Ask HN: alternatives to Zapier?",
           "story_text": "We need a tool. Any recommendations?",
           "url": None, "author": "u", "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "points": 5, "num_comments": 3, "_tags": ["story", "ask_hn"]}

    def handler(url, params, allow_redirects):
        q = (params.get("query") or "").strip('"')
        if q == "alternative to" and params.get("tags") == "comment":
            raise requests.ConnectionError("net down")
        if q in ("any recommendations", "looking for a tool"):
            return FakeResponse(200, {"hits": [hit]})
        return FakeResponse(200, {"hits": []})

    fake = FakeSession({hn_src.API: handler})
    http = guard.GuardedHttp(guard.SourceBudget(cap=20), session=fake)
    cands = hn_src.fetch(http, 3)
    assert any(c.source_id.endswith(":1") for c in cands)
    assert any("ConnectionError" in n for n in http.notes)


def test_lobsters_collector_filters_old():
    now = datetime.now(timezone.utc)
    payload = [
        {"short_id": "abc", "created_at": (now - timedelta(hours=2)).isoformat(), "title": "Ask: alternative to",
         "url": "https://x.test/a", "comments_url": "https://lobste.rs/s/abc", "description": "d",
         "submitter_user": "u", "score": 3, "comment_count": 1, "tags": ["ask"]},
        {"short_id": "old", "created_at": (now - timedelta(days=30)).isoformat(), "title": "old",
         "url": "https://x.test/old", "comments_url": "https://lobste.rs/s/old", "description": "",
         "submitter_user": "u", "score": 3, "comment_count": 1, "tags": []},
    ]
    fake = FakeSession({"https://lobste.rs/": FakeResponse(200, payload)})
    http = guard.GuardedHttp(guard.SourceBudget(cap=5), session=fake)
    cands = lobsters_src.fetch(http, 3)
    assert [c.source_id for c in cands] == ["abc"]


def test_bluesky_collector_parses_posts():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    payload = {"posts": [{
        "uri": "at://did:plc:x/app.bsky.feed.post/rkey1",
        "author": {"handle": "founder.test"},
        "record": {"text": "Looking for an alternative to HubSpot? Any recommendations?", "createdAt": now},
        "likeCount": 2, "replyCount": 1,
    }]}
    fake = FakeSession({"https://api.bsky.app/": FakeResponse(200, payload)})
    http = guard.GuardedHttp(guard.SourceBudget(cap=5), session=fake)
    cands = bluesky_src.fetch(http, 3)
    assert len(cands) == 1
    assert cands[0].source == "bluesky"
    assert cands[0].url == "https://bsky.app/profile/founder.test/post/rkey1"


# --------------------------------------------------------------------------------------
# 4) Social gate — Bluesky chatter (dogs, grocery carts, promos) is rejected
# --------------------------------------------------------------------------------------
def _bsky(text: str) -> Candidate:
    return Candidate(source="bluesky", source_id="at://x", url="https://bsky.app/profile/a/post/1",
                     title=text.split("\n", 1)[0][:180], body=text, author="a",
                     created_at=datetime.now(timezone.utc), points=1, comments=0, meta={"kind": "post"})


def test_social_gate_rejects_grocery_cart_false_positive():
    c = _bsky("Did you know your grocery cart is your best tool for a strong heart? Buy now.")
    assert social_gate(c) == "social_no_software_noun"


def test_social_gate_rejects_promo_without_question():
    c = _bsky("Best open-source alternative to OpenAI Skydive for macOS, Windows, and Linux.")
    assert social_gate(c) == "social_no_question"


def test_social_gate_rejects_self_promo_question():
    c = _bsky("Looking for an open-source alternative to Jira? Meet Windshift, a self-hosted platform.")
    assert social_gate(c) == "social_promo"


def test_social_gate_accepts_real_software_ask():
    c = _bsky("We're looking for an alternative to HubSpot for our 20 person sales team. Any recommendations? "
              "Budget is around $200/month and we need a CRM with pipelines and email tracking for our team.")
    assert social_gate(c) is None
    leads, stats = pipeline.evaluate_candidates([c], min_score=50, marginal_score=44)
    assert stats["leads"] == 1
    assert leads[0]["quality_tier"] == "standard"
    assert "HubSpot" in leads[0]["competitors"]
    assert leads[0]["team_size_signal"]


def test_social_noise_is_counted_in_rejected():
    cands = [
        _bsky("Did you know your grocery cart is your best tool for a strong heart? Buy now."),
        _bsky("Think your dog is handling the summer heat okay? A kiddie pool is the best tool for your pup."),
    ]
    leads, stats = pipeline.evaluate_candidates(cands, 50, 44)
    assert leads == []
    assert stats["rejected"].get("social_no_software_noun") == 2


# --------------------------------------------------------------------------------------
# 5) Evaluation, dedupe, quality tiers
# --------------------------------------------------------------------------------------
def _hn_story(source_id: str, title: str, body: str, hours_ago: float = 2.0) -> Candidate:
    return Candidate(source="hn", source_id=source_id, url=f"https://news.ycombinator.com/item?id={source_id}",
                     title=title, body=body, author="u",
                     created_at=datetime.now(timezone.utc) - timedelta(hours=hours_ago),
                     points=40, comments=20, meta={"kind": "story"})


def test_marginal_tier_when_below_min_score():
    c = _hn_story("1", "Ask HN: Alternatives to HashiCorp HCP Terraform",
                  "With the drama, and downtime, of Terraform, what are the best alternatives to migrate to? "
                  "We are a 30 person platform team and currently evaluating vendors; budget around $2k/month. "
                  "Has anyone moved to OpenTofu or Scalr lately and what was your experience?")
    leads, stats = pipeline.evaluate_candidates([c], min_score=95, marginal_score=44)
    assert stats["leads"] == 1
    assert leads[0]["quality_tier"] == "marginal"
    assert leads[0]["intent_score"] < 95


def test_dedupe_collapses_same_url_across_sources():
    body = ("We're looking for an alternative to HubSpot for our 20 person sales team. Any recommendations? "
            "Budget is around $200/month and we need a CRM with pipelines and email tracking.")
    a = _hn_story("7", "Ask HN: alternative to HubSpot?", body)
    b = Candidate(source="discourse", source_id="d:1", url=a.url, title=a.title, body=body,
                  author="u", created_at=a.created_at, points=None, comments=2, meta={"kind": "post"})
    leads, stats = pipeline.evaluate_candidates([a, b], 50, 44)
    assert stats["leads"] == 1
    assert stats["duplicates_removed"] == 1


def test_leads_sorted_by_score_and_have_quality_tier():
    good = _hn_story("10", "Ask HN: Alternatives to HashiCorp HCP Terraform",
                     "With the drama, and downtime, of Terraform, what are the best alternatives to migrate to? "
                     "We are a 30 person platform team and currently evaluating vendors; budget around $2k/month. "
                     "Has anyone moved to OpenTofu or Scalr lately and what was your experience?")
    weak = _hn_story("11", "Ask HN: What is your experience with Software Factories?",
                     "Hi HN, If your team is using software factory, can you share your experience with using it? "
                     "Are you just creating tickets, and they are getting picked up by agents?",
                     hours_ago=72)
    leads, stats = pipeline.evaluate_candidates([weak, good], 50, 44)
    assert stats["leads"] >= 1
    scores = [l["intent_score"] for l in leads]
    assert scores == sorted(scores, reverse=True)
    assert all("quality_tier" in l for l in leads)


def test_hosting_companies_are_known_competitors():
    c = _hn_story("12", "Ask HN: Alternatives to cost-surging DreamHost",
                  "Our DreamHost renewal is too expensive. Looking for a Vultr or Hetzner alternative. Any recommendations?")
    leads, _ = pipeline.evaluate_candidates([c], 50, 44)
    assert leads and "DreamHost" in leads[0]["competitors"]


# --------------------------------------------------------------------------------------
# 6) run() orchestration — degraded flag, source status, zero leads without an exception
# --------------------------------------------------------------------------------------
def test_run_marks_degraded_when_source_unavailable(monkeypatch):
    fake = FakeSession({ARCTIC_URL: FakeResponse(500, {})})
    patch_session(monkeypatch, fake)
    result = pipeline.run(days=3, sources=["reddit_arctic"], budget_seconds=20)
    assert result["degraded"] is True
    assert any("source_unavailable:reddit_arctic" in r for r in result["degraded_reasons"])
    assert result["sources"][0]["status"] == "unavailable"
    assert result["stats"]["leads"] == 0
    json.dumps(result)  # serialisable


def test_run_merges_sources_and_counts_by_source(monkeypatch):
    body = ("We're looking for an alternative to HubSpot for our 20 person sales team. Any recommendations? "
            "Budget is around $200/month and we need a CRM with pipelines and email tracking.")
    c1 = _hn_story("101", "Ask HN: alternative to HubSpot?", body)
    c2 = _hn_story("102", "Ask HN: alternative to HubSpot?", body)  # same title -> duplicate
    c2.url = "https://news.ycombinator.com/item?id=102"

    def src_a(http, days):
        return [c1]

    def src_b(http, days):
        return [c2]

    monkeypatch.setitem(pipeline.SOURCES, "a", {"label": "A", "fn": src_a, "default": False, "cap": 5, "preflight": None})
    monkeypatch.setitem(pipeline.SOURCES, "b", {"label": "B", "fn": src_b, "default": False, "cap": 5, "preflight": None})
    result = pipeline.run(days=3, sources=["a", "b"], budget_seconds=20)
    assert result["stats"]["leads"] == 1
    assert result["stats"]["duplicates_removed"] == 1
    assert result["stats"]["by_source"] in ({"hn": 1},)
    assert [r["id"] for r in result["sources"]] == ["a", "b"]
    assert result["degraded"] is True  # fewer than 8 leads


def test_reddit_oauth_skipped_without_env(monkeypatch):
    monkeypatch.delenv("REDDIT_CLIENT_ID", raising=False)
    monkeypatch.delenv("REDDIT_CLIENT_SECRET", raising=False)
    cands, res = pipeline.run_source("reddit_oauth", 3)
    assert cands == [] and res.status == "skipped"
    assert "REDDIT_CLIENT_ID" in res.notes[0]


def test_reddit_oauth_parses_listing():
    now = int(time.time()) - 3600
    token_resp = FakeResponse(200, {"access_token": "tok"})
    listing = {"data": {"children": [
        {"kind": "t3", "data": {"id": "abc", "permalink": "/r/SaaS/comments/abc/", "title": "Need a CRM alternative?",
                                "selftext": "Any recommendations for a HubSpot alternative for our 20 person team?",
                                "author": "u", "created_utc": now, "score": 12, "num_comments": 4,
                                "subreddit": "SaaS"}},
        {"kind": "t3", "data": {"id": "old", "permalink": "/r/SaaS/comments/old/", "title": "old",
                                "selftext": "", "author": "u", "created_utc": now - 10 * 86400, "score": 1,
                                "num_comments": 0, "subreddit": "SaaS"}},
    ]}}
    fake = FakeSession({"https://oauth.reddit.com/": FakeResponse(200, listing)},
                       post_routes={"https://www.reddit.com/api/v1/access_token": token_resp})
    http = guard.GuardedHttp(guard.SourceBudget(cap=10), session=fake)
    cands = reddit_oauth_src.fetch(http, 3, client_id="id", client_secret="sec", subreddits=[("SaaS", "saas-ops")])
    assert [c.source_id for c in cands] == ["t3_abc"]
    assert cands[0].url == "https://www.reddit.com/r/SaaS/comments/abc/"


def test_collector_main_writes_output_with_zero_leads(monkeypatch, tmp_path):
    fake = FakeSession({ARCTIC_URL: FakeResponse(500, {})})
    patch_session(monkeypatch, fake)
    out_dir, docs_dir = tmp_path / "data", tmp_path / "docs"
    rc = collector.main(["--days", "3", "--sources", "reddit_arctic", "--budget", "10",
                         "--out", str(out_dir), "--docs", str(docs_dir)])
    assert rc == 0  # v1 collector.py exited 2 on zero leads and froze the feed
    data = json.loads((out_dir / "latest_leads.json").read_text())
    assert data["stats"]["leads"] == 0 and data["degraded"] is True
    assert data["degraded_reasons"]
    assert data["sources"][0]["status"] == "unavailable"


# --------------------------------------------------------------------------------------
# 7) Real-data regression — the last good feed (2026-12-21, 24 leads) still scores >= 50
# --------------------------------------------------------------------------------------
def test_last_good_feed_leads_pass_scorer_threshold():
    payload = json.loads(FIXTURE.read_text())
    leads = payload["leads"]
    assert len(leads) == 24
    assert min(l["intent_score"] for l in leads) >= 50
    scores = [l["intent_score"] for l in leads]
    assert scores == sorted(scores, reverse=True)
    assert payload["stats"]["by_source"] == {"reddit": 21, "hn": 3}
