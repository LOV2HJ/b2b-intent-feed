# IntentWire — B2B buying-intent feed

A zero-cost, near-zero-touch pipeline that turns **public** posts on Hacker News, Reddit and Lobsters into a **daily ranked feed of B2B buying-intent leads** — scored 0-100, de-spammed, and tagged into four niches — published as a free 10-lead sample on GitHub Pages and rentable as an Apify Actor.

> Built 2026-12-06. First live run: **29 published leads from 5,235 scanned posts** (7-day window), average intent score 60.4, 0 spam items. The daily 3-day window produced 12 leads the same day. Precision spot check in [`data/qa_report.md`](data/qa_report.md).

---

## 1. What it does

```
Hacker News ─┐
Reddit ──────┼─▶ collect ─▶ filter ─▶ score ─▶ dedupe ─▶ rank ─▶ data/*.json,csv
Lobsters ────┘                                                    docs/ (Pages)
                                                                  Apify Actor (rent)
```

| Stage | Rule |
| --- | --- |
| **Collect** | Keyless public APIs only (see §4) |
| **Filter** | Show HN/launch posts, "I built", hiring & career threads, listicles, exams/courses, link farms, spam, deleted posts, link-only posts, non-question narration |
| **Offer gate** | Must be an *ask*, must be about *software*, and the intent phrase must sit next to a product/competitor |
| **Score** | trigger 0-40 · clarity 0-15 · named incumbent 0-15 · commercial signals 0-15 · engagement 0-10 · freshness 0-10 − penalties |
| **Dedupe** | Canonical URL + title Jaccard ≥ 0.85, keeps the higher score |
| **Publish** | `data/latest_leads.json|csv`, `docs/{index.html,sample.json,feed.xml,llms.txt,schema.json}` |

## 2. Quick start

```bash
python3 -m pytest -q                       # 79 tests
python collector.py --diagnose             # per-source yield, writes nothing
python collector.py --days 7               # full publish into data/ + docs/
python scripts/check_health.py             # post-run guard (also run in CI)
python scripts/build_actor.py              # re-vendor the core into apify_actor/
```

Optional environment variables:

| Variable | Default | Used by |
| --- | --- | --- |
| `INTENTWIRE_BUY_URL` | `https://apify.com/store?search=intent` | landing page CTA |
| `INTENTWIRE_APIFY_URL` | same | landing page "Open on Apify" |
| `INTENTWIRE_PRICE_BASIC` / `_PRO` | `19` / `29` | pricing cards |
| `INTENTWIRE_CACHE_TTL` | `0` (off) | on-disk response cache while tuning |
| `REDDIT_CLIENT_ID` / `REDDIT_CLIENT_SECRET` | unset (`reddit_oauth` skipped) | optional Reddit official OAuth source (free, 100 QPM) |

In CI these come from **repository variables** (`Settings → Secrets and variables → Actions → Variables`), so the buy link can change without touching code.

## 3. Files

```
b2b-intent-feed/
├── collector.py                 CLI entry point
├── b2b_feed/
│   ├── config.py                phrases, competitors, niches, subreddits, exclusions
│   ├── http.py                  stdlib HTTP with retry + optional cache
│   ├── model.py                 Candidate / Lead
│   ├── textutil.py              HTML strip, canonical URL, token similarity
│   ├── filters.py               intent + spam/promo/job gates (precision core)
│   ├── scoring.py               score, competitors, niche, commercial signals
│   ├── dedupe.py                cross-post collapsing
│   ├── pipeline.py              guard → fetch → filter → score → dedupe → rank (+degraded)
│   ├── guard.py                 per-source budget cap, redirect abort, circuit breaker, soft 429
│   ├── social.py                strict Bluesky gate before scoring
│   ├── export.py                JSON/CSV/RSS/llms.txt/landing renderer
│   ├── sources/                 hn.py · lobsters.py · discourse.py · bluesky.py ·
│   │                            reddit.py (Arctic mirror) · reddit_oauth.py · stackexchange.py
│   └── templates/landing.html   landing page template (no JS build step)
├── data/latest_leads.json       full feed + stats + per-source status
├── data/latest_leads.csv        Excel/Sheets friendly
├── data/qa_report.md            manual precision review of the first run
├── docs/                        GitHub Pages: landing, sample.json, feed.xml, llms.txt,
│                                schema.json, legal.html
├── apify_actor/                 ready-to-upload Actor (.actor/, src/, Dockerfile, README)
├── scripts/build_actor.py       vendor core into the Actor + --check drift test
├── scripts/check_health.py      publish guard (freshness, schema, sample/RSS agreement)
├── tests/                       49 tests: filters, scoring, dedupe, export, pipeline, actor
└── .github/workflows/daily-intent-feed.yml
```

## 4. Sources: what was tested and what was adopted

Every endpoint was probed live from this environment on 2026-12-06 before being used;
re-probed on 2026-12-26 (v2, 20th round) when the Reddit mirror went down.

| Source | Endpoint | Result | Decision |
| --- | --- | --- | --- |
| Hacker News | `hn.algolia.com/api/v1/search_by_date` | HTTP 200, keyless | **adopted** (extended story/comment queries + Ask HN sweep) |
| Reddit | `arctic-shift.photon-reddit.com/api/posts/search` | HTTP 200 on 12-06; 500 / 301 self-redirect loop since 12-17 | **adopted behind a 1-request preflight** (marks `unavailable` when down) |
| Reddit (OAuth, official) | `oauth.reddit.com/r/<sub>/new` | free 100 QPM with a script app | **optional**: runs only when `REDDIT_CLIENT_ID`/`REDDIT_CLIENT_SECRET` are set, else `skipped` |
| Discourse | 12 community hosts `/search.json` | HTTP 200; anonymous search HTTP 429 after 4-5 queries per host | **adopted** (a 429 stops that host only) |
| Bluesky | `api.bsky.app/xrpc/app.bsky.feed.searchPosts` | HTTP 200, 100 posts/request | **adopted behind the strict social gate** (`b2b_feed/social.py`); `public.api.bsky.app` is 403 |
| Reddit (native) | `reddit.com/...json`, `api.reddit.com`, `*.rss` | HTTP 403 "Blocked" / 429 | rejected — datacenter traffic blocked |
| Reddit (pullpush) | `api.pullpush.io` | HTTP 403 | rejected |
| Lobsters | `lobste.rs/newest.json`, `hottest.json` | HTTP 200 | **adopted** (devtools stories) |
| Stack Exchange | `api.stackexchange.com/2.3/search/advanced` | HTTP 200 but newest indexed question = 2025-10 → **0 in-window items** | implemented, **opt-in only** |
| GitHub Search | `api.github.com/search/issues` | HTTP 200, 430 recent "alternative to" hits, but PRs/bug reports ("Blur as an alternative to pixelation") | rejected — precision too low for a paid feed |
| X / Twitter | `x.com`, `api.twitter.com` | login wall, no public read | rejected — never scrape behind a login |
| Product Hunt / StackShare / IndieHackers | HTML/RSS | launch feeds = self-promo, 429 on StackShare | rejected |

Per-source status, candidate counts, requests, seconds and notes are recorded every run in `data/latest_leads.json → sources[]`. When a source is `unavailable`/`error` or fewer than `DEGRADED_MIN_LEADS` (8) leads are found, the run is still published with `degraded: true` and `degraded_reasons` (e.g. `source_unavailable:reddit_arctic`, `leads_below_8`); `check_health.py` relaxes MIN_LEADS to a warning for degraded runs and the landing page shows a "Partial source outage" banner.

## 5. Output schema

`docs/schema.json` is the machine-readable version. One lead:

```json
{
  "id": "9f3c1a7b2e40",
  "intent_score": 82,
  "title": "What Payment Gateway Are You Using? I'm Desperate for Alternatives",
  "url": "https://www.reddit.com/r/SaaS/comments/...",
  "source": "reddit",
  "source_label": "Reddit",
  "channel": "SaaS",
  "author": "…",
  "created_at": "2026-12-06T…Z",
  "age_hours": 14.9,
  "niche": "saas-ops",
  "niche_label": "SaaS & Business Ops",
  "competitors": ["Stripe", "Paddle"],
  "intent_phrases": ["desperate for alternatives", "anyone recommend"],
  "budget_signal": null,
  "team_size_signal": null,
  "urgency_signal": null,
  "points": 12,
  "comments": 9,
  "excerpt": "I'm a solo founder running an AI image and video generation SaaS…",
  "collected_at": "2026-12-06T07:18:17Z"
}
```

`data/latest_leads.json` wraps these in `{brand, version, generated_at, window_days, min_score, marginal_score, elapsed_seconds, degraded, degraded_reasons, sources[], stats, leads[]}` where `stats` carries raw candidate counts, every rejection reason, niche/source distribution and score min/median/max — that is the audit trail for "did today's run actually work". Each lead also carries `quality_tier` (`standard` when score >= `min_score`, `marginal` for boundary leads 44..min_score-1).

## 6. Daily automation

`.github/workflows/daily-intent-feed.yml`:

- **21:10 UTC daily** (06:10 KST) → 3-day window, ~15-30 fresh leads
- **21:15 UTC Sunday** → 7-day full sweep
- `workflow_dispatch` with a `days` input
- runs `pytest` → `collector.py` → `check_health.py` → `build_actor.py --check` → commit `data/` + `docs/` → push with 5 retries (GitHub 502s are common) → job summary with the top 5 leads
- no paid APIs, no servers, GitHub-hosted minutes only. Optional free Reddit OAuth: register a 'script' app at reddit.com/prefs/apps, add repository secrets `REDDIT_CLIENT_ID` / `REDDIT_CLIENT_SECRET`, and pass them to the collect step's `env:` (`reddit_oauth` is reported `skipped` until then).

### Setup status (2026-12-06)

1. Public repo `b2b-intent-feed` under `@LOV2HJ`. — **done**
2. `git remote add origin … && git push -u origin main`. — **done**
3. `Settings → Pages → Source: Deploy from a branch → Branch: main / docs`. — **done** → https://lov2hj.github.io/b2b-intent-feed/
4. Workflow `.github/workflows/daily-intent-feed.yml` installed (same file as `ci/`). — **done**
5. Repository variables (`Settings → Secrets and variables → Actions → Variables`):
   `INTENTWIRE_BUY_URL` and `INTENTWIRE_APIFY_URL` = `https://apify.com/jinsu84/b2b-intent-feed`. — **done**
6. `Actions → daily-intent-feed → Run workflow`. — **done** (run #2 green, 4m17s; `docs/index.html` now points all CTAs at the listing)

`ci/daily-intent-feed.yml` is the same file as the installed workflow; keep them in sync (or delete `ci/` once installed).

## 7. Renting it out

| Channel | What to do | Revenue |
| --- | --- | --- |
| **GitHub Pages sample** | free 10 leads + RSS + llms.txt → funnel | 0 |
| **Apify Actor** | **live: <https://apify.com/jinsu84/b2b-intent-feed>** — source is the `apify_actor/` folder of this repo, linked as the Actor's Git source (branch `main`, folder `apify_actor`); publishing a commit = click **Build** in the console | primary |
| **Direct subscription** | point `INTENTWIRE_BUY_URL` at the Apify listing; buyers self-serve | `$19-29/mo` |

The Actor ships `.actor/actor.json` (dataset views, default run options), `.actor/input_schema.json` (days, minScore, niches, sources, maxItems, maxAgeHours), `.actor/output_schema.json` (required by the Store: `leads` + `stats`), `Dockerfile` (`apify/actor-python:3.12`) and a Store-ready `README.md`. The collector core depends only on `requests`; the Actor adds `apify>=4.3` (crawlee 1.x).

### Actor runtime notes

- Sources are fetched **in parallel** (`config.MAX_FETCH_WORKERS = 4`), each behind its own budget cap (hn 60 s, lobsters 20 s, discourse 45 s, bluesky 45 s, reddit_arctic 60 s, reddit_oauth 90 s), so a dead or slow host cannot starve the others. A redirect loop aborts the source on the first response; three consecutive failures open its circuit breaker; partial candidates survive an abort.
- A **global budget** caps the whole pass: `INTENTWIRE_BUDGET_SECONDS` (default `config.BUDGET_SECONDS = 600`), or, on the Apify platform, the remaining run timeout minus 45 s.
- A 3-day window on the Apify platform takes ~4 min and costs ~$0.014 of platform usage (1 GB memory).

## 8. Quality & limits

- First-run manual review (all 29 published leads): **20 clearly relevant (69%)**, 6 borderline (21%), 3 false positives (10%), **0 spam** — see `data/qa_report.md`.
- A paid feed at this precision is honest for "people raising their hand", but it is **not** a verified purchase order. Landing page and Actor README both say so.
- Volume is source-bound: ~29 leads/week at min_score 50 today; raising recall (more subreddits, more query phrases) trades precision. `--diagnose` prints the exact rejection funnel so tuning is measurable.
- Stack Exchange yields nothing in-window right now; GitHub/X are deliberately excluded for quality/privacy reasons.

## 9. Privacy

Only public fields are stored (post text, URL, public handle, timestamps, counts). No emails, phone numbers, DMs or location. Removed/deleted source posts drop out on the next run. Removal requests are honoured within one cycle (`docs/legal.html`).
