"""Intent scoring, competitor extraction, niche tagging and commercial signals."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

from . import config
from .model import Candidate
from .filters import FilterResult
from .textutil import normalize, word_count

_COMPETITOR_INDEX = {
    name: niche for name, niche in config.COMPETITORS.items()
}
# Display names for lowercase dictionary keys
_DISPLAY = {k: (k if any(c.isupper() for c in k) else k.title()) for k in _COMPETITOR_INDEX}
_DISPLAY.update({
    "zapier": "Zapier", "n8n": "n8n", "chatgpt": "ChatGPT", "openai": "OpenAI", "aws": "AWS",
    "gcp": "GCP", "azure": "Azure", "github": "GitHub", "gitlab": "GitLab", "jira": "Jira",
    "hubspot": "HubSpot", "salesforce": "Salesforce", "notion": "Notion", "airtable": "Airtable",
    "slack": "Slack", "zendesk": "Zendesk", "intercom": "Intercom", "datadog": "Datadog",
    "kubernetes": "Kubernetes", "docker": "Docker", "terraform": "Terraform", "vercel": "Vercel",
    "heroku": "Heroku", "supabase": "Supabase", "stripe": "Stripe", "xero": "Xero",
    "quickbooks": "QuickBooks", "mailchimp": "Mailchimp", "klaviyo": "Klaviyo",
    "calendly": "Calendly", "figma": "Figma", "monday.com": "Monday.com", "clickup": "ClickUp",
    "confluence": "Confluence", "teams": "Microsoft Teams", "box": "Box", "1password": "1Password",
    "make.com": "Make", "tray.io": "Tray.io", "apollo.io": "Apollo.io", "cal.com": "Cal.com",
    "pipedrive": "Pipedrive", "freshdesk": "Freshdesk", "help scout": "Help Scout",
    "customer.io": "Customer.io", "pagerduty": "PagerDuty", "new relic": "New Relic",
    "bigquery": "BigQuery", "posthog": "PostHog", "mixpanel": "Mixpanel", "amplitude": "Amplitude",
    "elevenlabs": "ElevenLabs", "synthesia": "Synthesia", "heygen": "HeyGen", "descript": "Descript",
    "otter.ai": "Otter.ai", "langchain": "LangChain", "llamaindex": "LlamaIndex",
    "pinecone": "Pinecone", "weaviate": "Weaviate", "qdrant": "Qdrant", "chroma": "Chroma",
    "windsurf": "Windsurf", "codeium": "Codeium", "cursor": "Cursor", "copilot": "Copilot",
    "replit": "Replit", "lovable": "Lovable", "bolt.new": "Bolt.new", "v0": "v0",
    "flowise": "Flowise", "dify": "Dify", "voiceflow": "Voiceflow", "botpress": "Botpress",
    "webflow": "Webflow", "wordpress": "WordPress", "framer": "Framer", "wix": "Wix",
    "squarespace": "Squarespace", "shopify": "Shopify", "woocommerce": "WooCommerce",
    "semrush": "Semrush", "ahrefs": "Ahrefs", "moz": "Moz", "buffer": "Buffer",
    "hootsuite": "Hootsuite", "activecampaign": "ActiveCampaign", "brevo": "Brevo",
    "sendgrid": "SendGrid", "postmark": "Postmark", "convertkit": "ConvertKit",
    "instantly": "Instantly", "lemlist": "Lemlist", "outreach": "Outreach", "salesloft": "Salesloft",
    "freshsales": "Freshsales", "zoho crm": "Zoho CRM", "close crm": "Close",
    "copper": "Copper", "attio": "Attio", "smartsheet": "Smartsheet", "coda": "Coda",
    "asana": "Asana", "trello": "Trello", "linear": "Linear", "miro": "Miro", "mural": "Mural",
    "loom": "Loom", "zoom": "Zoom", "dropbox": "Dropbox", "docusign": "DocuSign",
    "pandadoc": "PandaDoc", "chargebee": "Chargebee", "recurly": "Recurly", "paddle": "Paddle",
    "ramp": "Ramp", "brex": "Brex", "expensify": "Expensify", "gusto": "Gusto",
    "rippling": "Rippling", "bamboohr": "BambooHR", "workday": "Workday",
    "greenhouse": "Greenhouse", "lever": "Lever", "ashby": "Ashby", "deel": "Deel",
    "lastpass": "LastPass", "bitwarden": "Bitwarden", "twilio": "Twilio", "aircall": "Aircall",
    "dialpad": "Dialpad", "ahrefs": "Ahrefs", "claude": "Claude", "anthropic": "Anthropic",
    "gemini": "Gemini", "perplexity": "Perplexity", "jasper": "Jasper", "copy.ai": "Copy.ai",
    "writer": "Writer", "sentry": "Sentry", "grafana": "Grafana", "prometheus": "Prometheus",
    "opsgenie": "Opsgenie", "netlify": "Netlify", "render": "Render", "railway": "Railway",
    "fly.io": "Fly.io", "digitalocean": "DigitalOcean", "cloudflare": "Cloudflare",
    "circleci": "CircleCI", "jenkins": "Jenkins", "argocd": "ArgoCD", "postman": "Postman",
    "insomnia": "Insomnia", "snyk": "Snyk", "sonarqube": "SonarQube", "auth0": "Auth0",
    "okta": "Okta", "clerk": "Clerk", "firebase": "Firebase", "planetscale": "PlanetScale",
    "mongodb": "MongoDB", "redis": "Redis", "snowflake": "Snowflake", "databricks": "Databricks",
    "segment": "Segment", "rudderstack": "RudderStack", "launchdarkly": "LaunchDarkly",
    "statsig": "Statsig", "logrocket": "LogRocket", "fullstory": "FullStory", "hotjar": "Hotjar",
    "typeform": "Typeform", "surveyMonkey": "SurveyMonkey", "jotform": "Jotform", "tally": "Tally",
    "google workspace": "Google Workspace", "microsoft 365": "Microsoft 365",
    "tidio": "Tidio", "drift": "Drift", "gorgias": "Gorgias", "workato": "Workato",
    "integromat": "Integromat", "make": "Make", "indeed": "Indeed", "dreamhost": "DreamHost",
    "vultr": "Vultr", "linode": "Linode", "hetzner": "Hetzner",
})

_COMPETITOR_PATTERNS: list[tuple[str, str, re.Pattern]] = []
for _name, _niche in _COMPETITOR_INDEX.items():
    if _name in config.AMBIGUOUS_BRANDS:
        # ordinary English word: only the brand's own capitalisation counts
        _pat = re.compile(r"(?<![A-Za-z0-9])" + re.escape(_DISPLAY.get(_name, _name.title())) + r"(?![A-Za-z0-9])")
    else:
        _pat = re.compile(r"(?<![a-z0-9])" + re.escape(_name) + r"(?![a-z0-9])", re.IGNORECASE)
    _COMPETITOR_PATTERNS.append((_name, _niche, _pat))

_SIGNAL_RES = {
    key: [re.compile(p, re.IGNORECASE) for p in patterns]
    for key, patterns in config.COMMERCIAL_SIGNALS.items()
}

_QUESTION_RE = re.compile(r"\?")
_FIRST_PERSON_RE = re.compile(
    r"\b(i need|i'm looking|i am looking|we need|we're looking|we are looking|my company|our company|"
    r"our team|for our|i want to|we want to|we're considering|we are considering|my team)\b",
    re.IGNORECASE,
)


@dataclass
class ScoreBreakdown:
    trigger: int
    clarity: int
    product: int
    commercial: int
    engagement: int
    recency: int
    penalty: int
    total: int


def find_competitors(text: str) -> list[tuple[str, str]]:
    """Return [(display_name, niche)] for competitor products named in text."""
    found: list[tuple[str, str]] = []
    seen: set[str] = set()
    for name, niche, pat in _COMPETITOR_PATTERNS:
        if name in seen:
            continue
        if pat.search(text):
            seen.add(name)
            found.append((_DISPLAY.get(name, name), niche))
    return found


def _find_signal(text: str, key: str) -> str | None:
    for pat in _SIGNAL_RES[key]:
        m = pat.search(text)
        if m:
            val = m.group(0).strip()
            return val[:60]
    return None


def pick_niche(text: str, competitors: list[tuple[str, str]], prior: str | None) -> str:
    scores = {n: 0.0 for n in config.NICHES}
    if prior:
        scores[prior] += 1.5
    for _, niche in competitors:
        scores[niche] += 3.0
    t = normalize(text)
    for niche, keywords in config.NICHE_KEYWORDS.items():
        for kw in keywords:
            if re.search(r"(?<![a-z])" + re.escape(kw) + r"(?![a-z])", t):
                scores[niche] += 1.0
    best = max(scores.items(), key=lambda kv: (kv[1], kv[0] == (prior or ""), kv[0]))
    return best[0]


def _engagement_points(points: int | None, comments: int | None) -> int:
    raw = (points or 0) + 2 * (comments or 0)
    if raw <= 0:
        return 1 if (points is not None or comments is not None) else 0
    return int(min(10, max(1, round(math.log10(1 + raw) / math.log10(600) * 10))))


def _recency_points(age_hours: float) -> int:
    if age_hours <= 24:
        return 10
    if age_hours <= 48:
        return 8
    if age_hours <= 72:
        return 6
    if age_hours <= 24 * 7:
        return 4
    return 2


def score(candidate: Candidate, fr: FilterResult) -> tuple[ScoreBreakdown, dict]:
    text = candidate.full_text
    norm = normalize(text)

    trigger = fr.tier_score

    clarity = 0
    if fr.intent_in_title:
        clarity += 6
    if _QUESTION_RE.search(text):
        clarity += 3
    if _FIRST_PERSON_RE.search(text):
        clarity += 4
    if word_count(candidate.body) >= 25:
        clarity += 2
    clarity = min(15, clarity)

    competitors = find_competitors(text)
    # a clean software ask without a named incumbent still signals a real category need
    product = min(15, 6 * len(competitors)) if competitors else 3

    budget = _find_signal(norm, "budget")
    team = _find_signal(norm, "team_size")
    urgency = _find_signal(norm, "urgency")
    commercial = (7 if budget else 0) + (5 if team else 0) + (3 if urgency else 0)
    commercial = min(15, commercial)

    engagement = _engagement_points(candidate.points, candidate.comments)
    recency = _recency_points(candidate.age_hours)

    penalty = 0
    if "free_seeking" in fr.flags:
        penalty += 12
    if len(candidate.body.strip()) < 150:
        penalty += 5
    if candidate.meta.get("kind") == "comment" and not _QUESTION_RE.search(text):
        penalty += 3
    if not fr.intent_in_title and len(candidate.body) > 1500:
        penalty += 20  # long essays mention phrases in passing, not as a need

    total = trigger + clarity + product + commercial + engagement + recency - penalty
    total = max(0, min(100, total))

    breakdown = ScoreBreakdown(trigger, clarity, product, commercial, engagement, recency, penalty, total)

    niche = pick_niche(text, competitors, candidate.meta.get("niche_prior"))
    details = {
        "competitors": [c[0] for c in competitors][:5],
        "niche": niche,
        "budget_signal": budget,
        "team_size_signal": team,
        "urgency_signal": urgency,
    }
    return breakdown, details
