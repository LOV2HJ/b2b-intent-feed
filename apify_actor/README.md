# IntentWire — B2B Buying Intent Feed

Find companies that are **already shopping**. This Actor scans Hacker News, Reddit and Lobsters for public posts where someone asks for a tool, compares vendors or plans to switch — then scores each one 0-100 for purchase intent and tags it into one of four B2B niches.

No API keys. No logins. Every run returns fresh leads with the original post URL, so you can reply in-thread the same day.

## What you get per lead

| Field | Meaning |
| --- | --- |
| `intent_score` | 0-100 purchase-intent score (see model below) |
| `title`, `url` | The original public post |
| `source`, `source_label`, `channel` | Hacker News / Reddit / Lobsters + subreddit or thread type |
| `created_at`, `age_hours` | When it was posted, so you can filter to the last 24 h |
| `niche`, `niche_label` | `ai-automation`, `devtools-infra`, `sales-marketing-crm`, `saas-ops` |
| `competitors` | Named incumbents in the post (HubSpot, Salesforce, Notion, Zapier, Datadog, … 240+) |
| `intent_phrases` | Which buying phrases triggered it ("alternative to", "switching from", …) |
| `budget_signal`, `team_size_signal`, `urgency_signal` | Verbatim commercial signals ("$300/mo", "team of 12", "this quarter") |
| `excerpt` | First sentences of the post, plain text |

## How the score works

```
trigger phrases (0-40)  + question/need clarity (0-15) + named incumbent (0-15)
+ commercial signals (0-15) + engagement (0-10) + freshness (0-10) − penalties
```

Show HN launches, "I built" posts, hiring/career threads, listicles, link farms, exam/course questions and freebie hunters are filtered out **before** scoring. Everything is deterministic — the same post always scores the same.

## Input

| Field | Default | Notes |
| --- | --- | --- |
| `days` | 7 | Look-back window, 1-30 |
| `minScore` | 50 | 65+ returns only warm leads |
| `niches` | all | Filter to one or more of the four categories |
| `sources` | all | `hn`, `reddit`, `lobsters`, `stackexchange` |
| `maxItems` | 100 | Dataset cap per run |
| `maxAgeHours` | 0 | Drop leads older than N hours |

## Example input

```json
{
  "days": 2,
  "minScore": 65,
  "niches": ["sales-marketing-crm", "saas-ops"],
  "maxItems": 50,
  "maxAgeHours": 48
}
```

## Scheduling

Set a schedule on this Actor (daily at 06:00 in your timezone) and add a webhook to `ACTOR.RUN.SUCCEEDED` pointing at your CRM or automation tool. Because each run is a dataset, Clay, n8n, Make and Zapier can pull it natively.

## Pricing suggestion

- **Rental** `$29/month` — unlimited runs, any window.
- or **Pay per result** `$0.30 / lead` for teams that only want warm leads.

## Source notes

- Hacker News: Algolia Search API (keyless).
- Reddit: public posts through the Arctic Shift mirror — reddit.com blocks unauthenticated datacenter traffic with 403/429, the mirror serves the same public posts without a key.
- Lobsters: public JSON feeds.
- Stack Exchange: supported as an optional source; its public API returns no in-window questions for the current query set, so it is off by default.
- X/Twitter is **not** included: public reads require a logged-in account, and we don't scrape behind a login.

## Output example

```json
{
  "intent_score": 82,
  "title": "What Payment Gateway Are You Using? I'm Desperate for Alternatives",
  "url": "https://www.reddit.com/r/SaaS/comments/...",
  "source": "reddit",
  "channel": "SaaS",
  "niche_label": "SaaS & Business Ops",
  "competitors": ["Stripe", "Paddle"],
  "intent_phrases": ["desperate for alternatives", "anyone recommend"],
  "budget_signal": null,
  "team_size_signal": null,
  "age_hours": 14.1,
  "excerpt": "I'm a solo founder running an AI image and video generation SaaS…"
}
```

## Privacy

Only public fields are stored: post text, URL, public handle, timestamps and counts. No emails, phone numbers or private messages. Removal requests are honoured within one daily cycle.

## Support

Open an issue at <https://github.com/LOV2HJ/b2b-intent-feed/issues>.
