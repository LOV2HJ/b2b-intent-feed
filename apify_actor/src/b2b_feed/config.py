"""Static configuration: sources, query phrases, competitor dictionary, niches."""

BRAND = "IntentWire"
TAGLINE = "B2B buying-intent signals, refreshed every day."
VERSION = "2.0.0"

# --------------------------------------------------------------------------------------
# Time windows
# --------------------------------------------------------------------------------------
DEFAULT_WINDOW_DAYS = 7
MAX_LEADS = 250          # cap kept in data/latest_leads.json
SAMPLE_SIZE = 10         # free public sample
MAX_FETCH_WORKERS = 4    # sources fetched in parallel (one host per worker)
BUDGET_SECONDS = 600     # shared fetch budget; keeps a slow host from eating the run
MARGINAL_SCORE = 44      # boundary leads (44..MIN_SCORE-1) are kept with quality_tier="marginal"
DEGRADED_MIN_LEADS = 8   # below this (or when a source is unavailable) the run is marked degraded

# --------------------------------------------------------------------------------------
# Intent phrases, weighted in three tiers. (tier_score, phrases)
# --------------------------------------------------------------------------------------
INTENT_TIERS = [
    (40, [
        "alternative to",
        "alternatives to",
        "switching from",
        "migrating from",
        "replace our",
        "replacing our",
        "looking to replace",
        "want to replace",
        "we are evaluating",
        "we're evaluating",
        "currently evaluating",
        "evaluating vendors",
        "vendor evaluation",
        "request for proposal",
        "rfi for",
        "in the market for",
        "shopping for",
        "considering alternatives",
        "looking to move off",
        "rip out",
        "ditching",
        "desperate for alternatives",
    ]),
    (30, [
        "looking for a tool",
        "looking for software",
        "looking for a platform",
        "looking for a solution",
        "looking for a crm",
        "looking for an app",
        "looking for recommendations",
        "any recommendations",
        "recommendations for",
        "recommend a tool",
        "recommend a crm",
        "recommend an app",
        "anyone recommend",
        "can anyone recommend",
        "would recommend",
        "what do you use for",
        "what are you using for",
        "what does everyone use",
        "best software for",
        "best tool for",
        "best platform for",
        "what's the best way to manage",
        "good tool for",
        "need a solution",
        "need a tool",
        "suggestions for",
        "tool recommendations",
        "which tool",
        "which platform",
        "help me choose",
        "help us choose",
        "any suggestions",
        "recommend any",
        "what would you recommend",
        "what should we use",
        "need something like",
        "we need something",
        "help me pick",
        "help us pick",
        "vendor recommendations",
    ]),
    (20, [
        "should we use",
        "worth paying for",
        "is it worth paying",
        "pricing for",
        "how much does",
        "what does it cost",
        "comparing",
        "compared to",
        "thoughts on",
        "experience with",
        "pros and cons of",
        "an alternative",
        "switch from",
        "switched from",
        "move away from",
        "moving off of",
        "migrating away",
        "migrate away from",
    ]),
]

# Phrases that turn a generic recommendation ask into a commercial opportunity.
COMMERCIAL_SIGNALS = {
    "budget": [
        r"\$\s?\d[\d,.]*\s?(?:-|to)?\s?\$?\d{0,6}\s?(?:k|/mo|/month|per month|a month|/yr|/year|per year|annually|/seat|per seat|/user)",
        r"\bbudget\b",
        r"\bwilling to pay\b",
        r"\bpay for\b",
        r"\bprice range\b",
        r"\bper seat\b",
        r"\bper user\b",
        r"\bpaid plan\b",
        r"\baffordable\b",
        r"\benterprise plan\b",
    ],
    "team_size": [
        r"\b(?:team|company|org|startup|agency|firm)\s+of\s+\d{1,4}\b",
        r"\b\d{1,4}[\s-]?(?:person|people|employee|employees|seat|seats|user|users|head|heads|devs|engineers|customers)\b",
        r"\bseries\s+[abc]\b",
        r"\bseed[- ]stage\b",
        r"\bsmb\b",
        r"\bmid[- ]market\b",
    ],
    "urgency": [
        r"\basap\b",
        r"\burgent(?:ly)?\b",
        r"\bthis (?:week|month|quarter)\b",
        r"\bnext (?:week|month|quarter)\b",
        r"\bq[1-4]\b",
        r"\bby (?:end of|the end of|q[1-4])\b",
        r"\bdeadline\b",
        r"\bbefore (?:launch|we launch|the launch)\b",
        r"\btime[- ]sensitive\b",
    ],
}

# --------------------------------------------------------------------------------------
# Exclusions
# --------------------------------------------------------------------------------------
PROMO_PATTERNS = [
    r"\bshow hn\b",
    r"\bi built\b",
    r"\bi made\b",
    r"\bi created\b",
    r"\bi launched\b",
    r"\bwe built\b",
    r"\bwe just launched\b",
    r"\bwe launched\b",
    r"\bthrough my work at\b",
    r"\bdisclaimer:\b",
    r"\bthis is (?:a|an) ad\b",
    r"\bour (?:new )?(?:product|tool|app|platform|startup|service)\b",
    r"\bmy (?:new )?(?:product|tool|app|platform|startup|service)\b",
    r"\btry (?:it|my|our)\b",
    r"\bcheck out my\b",
    r"\bfeedback on my\b",
    r"\bbeta (?:testers|users) wanted\b",
    r"\bwaitlist\b",
    r"\bdm me\b",
    r"\bdrop me a (?:dm|message)\b",
    r"\bsign up (?:for|today|now)\b",
    r"\bdiscount code\b",
    r"\bpromo code\b",
    r"\baffiliate\b",
]

JOB_PATTERNS = [
    r"\bhiring\b",
    r"\bwe'?re hiring\b",
    r"\b\[for hire\]\b",
    r"\bfor hire\b",
    r"\bsalary\b",
    r"\bresume\b",
    r"\bcv\b",
    r"\bfreelanc(?:e|er|ing)\b",
    r"\blooking for (?:a |an )?(?:developer|engineer|designer|freelancer|contractor|consultant)\b",
    r"\bjob (?:opening|posting|opportunity)\b",
    r"\bposition (?:is )?open\b",
    r"\brecruit(?:er|ing|ment)\b",
    r"\binternship\b",
    r"\bremote (?:job|position|role)\b",
    r"\bcareer (?:change|advice|path|pivot)\b",
    r"\bmy career\b",
    r"\bburnout\b",
    r"\bmy (?:manager|boss) (?:said|asked|wants)\b",
    r"\bjob (?:hunt|search|market)\b",
    r"\bshould i (?:stay|leave|quit)\b",
]

REMOVED_PATTERNS = [
    r"\[removed by moderator\]",
    r"\[removed\]",
    r"\[deleted\]",
    r"removed by reddit",
    r"deleted by user",
    r"this post was removed",
]

SPAM_PATTERNS = [
    r"\bcasino\b",
    r"\bbetting\b",
    r"\bcrypto (?:giveaway|airdrop)\b",
    r"\bessay (?:writing|help)\b",
    r"\bassignment help\b",
    r"\bseo services\b",
    r"\bbuy followers?\b",
    r"\bescort\b",
    r"\bviagra\b",
    r"\bmake money online\b",
    r"\bclick here\b",
    r"\blimited[- ]time offer\b",
    r"\bloan offer\b",
    r"\bwork from home\b.*\$\d",
]

CONTENT_PATTERNS = [
    r"\bultimate guide\b",
    r"\bcomprehensive guide\b",
    r"\btop \d+ (?:tools|software|apps|platforms|crm)\b",
    r"\bbest \d+ (?:tools|software|apps|platforms|crm)\b",
    r"\btop \w+ tools compared\b",
    r"\btools compared\b",
    r"\bcase study\b",
    r"\bcomplete guide\b",
    r"\breminder:\b",
    r"\bexam\b",
    r"\bcertification\b",
    r"\bbootcamp\b",
    r"\bcourse(?:s)? (?:in|on|for|recommendation|review)\b",
    r"\binterview questions\b",
    r"\bstudy guide\b",
    r"\blawyer\b",
    r"\battorney\b",
    r"\blegal advice\b",
    r"\bsell (?:their|my|our) (?:resort|business|company|agency|shop)\b",
]

FREE_SEEKING_PATTERNS = [
    r"\bfree alternative\b",
    r"\bopen[- ]source alternative\b",
    r"\bself[- ]hosted alternative\b",
    r"\bwithout paying\b",
    r"\bfree (?:tool|version|plan)\b",
    r"\bno[- ]cost\b",
    r"\bfor free\b",
]

# --------------------------------------------------------------------------------------
# Niches + competitor dictionary (product name -> niche)
# --------------------------------------------------------------------------------------
NICHES = {
    "ai-automation": "AI & Automation",
    "devtools-infra": "DevTools & Infrastructure",
    "sales-marketing-crm": "Sales, Marketing & CRM",
    "saas-ops": "SaaS & Business Ops",
}

NICHE_KEYWORDS = {
    "ai-automation": [
        "ai", "llm", "gpt", "agent", "agents", "automation", "workflow", "chatbot", "rag",
        "vector", "embedding", "prompt", "copilot", "machine learning", "model", "inference",
        "fine-tune", "fine tuning", "transcription", "voice ai", "content generation",
    ],
    "devtools-infra": [
        "api", "sdk", "ci/cd", "cicd", "kubernetes", "k8s", "docker", "deploy", "deployment",
        "monitoring", "observability", "logging", "logs", "database", "infra", "infrastructure",
        "terraform", "container", "serverless", "devops", "self-hosted", "self hosted",
        "on-prem", "on prem", "repo", "git", "incident", "uptime", "load balancer",
    ],
    "sales-marketing-crm": [
        "crm", "email marketing", "lead", "leads", "pipeline", "outreach", "cold email",
        "newsletter", "ads", "advertising", "seo", "social media", "campaign", "sales",
        "prospect", "account executive", "marketing automation", "landing page", "attribution",
    ],
    "saas-ops": [
        "invoice", "invoicing", "payroll", "hr", "accounting", "project management", "docs",
        "notes", "wiki", "spreadsheet", "billing", "subscription", "storage", "team chat",
        "calendar", "expense", "expenses", "helpdesk", "support tickets", "contract",
        "e-signature", "signature", "onboarding", "knowledge base", "timesheet",
    ],
}

COMPETITORS = {
    # AI & automation
    "chatgpt": "ai-automation", "openai": "ai-automation", "claude": "ai-automation",
    "anthropic": "ai-automation", "gemini": "ai-automation", "perplexity": "ai-automation",
    "jasper": "ai-automation", "copy.ai": "ai-automation", "writer": "ai-automation",
    "zapier": "ai-automation", "make.com": "ai-automation", "integromat": "ai-automation",
    "n8n": "ai-automation", "workato": "ai-automation", "tray.io": "ai-automation",
    "langchain": "ai-automation", "llamaindex": "ai-automation", "pinecone": "ai-automation",
    "weaviate": "ai-automation", "qdrant": "ai-automation", "chroma": "ai-automation",
    "elevenlabs": "ai-automation", "synthesia": "ai-automation", "heygen": "ai-automation",
    "descript": "ai-automation", "otter.ai": "ai-automation", "fireflies": "ai-automation",
    "cursor": "ai-automation", "copilot": "ai-automation", "codeium": "ai-automation",
    "windsurf": "ai-automation", "replit": "ai-automation", "lovable": "ai-automation",
    "bolt.new": "ai-automation", "v0": "ai-automation", "flowise": "ai-automation",
    "dify": "ai-automation", "voiceflow": "ai-automation", "botpress": "ai-automation",
    "intercom fin": "ai-automation", "indeed": "saas-ops",
    # DevTools & infra
    "dreamhost": "devtools-infra", "vultr": "devtools-infra", "linode": "devtools-infra",
    "hetzner": "devtools-infra",
    "github": "devtools-infra", "gitlab": "devtools-infra", "bitbucket": "devtools-infra",
    "jira": "devtools-infra", "linear": "devtools-infra", "datadog": "devtools-infra",
    "new relic": "devtools-infra", "sentry": "devtools-infra", "grafana": "devtools-infra",
    "prometheus": "devtools-infra", "pagerduty": "devtools-infra", "opsgenie": "devtools-infra",
    "vercel": "devtools-infra", "netlify": "devtools-infra", "heroku": "devtools-infra",
    "render": "devtools-infra", "railway": "devtools-infra", "fly.io": "devtools-infra",
    "aws": "devtools-infra", "gcp": "devtools-infra", "azure": "devtools-infra",
    "digitalocean": "devtools-infra", "cloudflare": "devtools-infra", "docker": "devtools-infra",
    "kubernetes": "devtools-infra", "terraform": "devtools-infra", "circleci": "devtools-infra",
    "jenkins": "devtools-infra", "argocd": "devtools-infra", "postman": "devtools-infra",
    "insomnia": "devtools-infra", "snyk": "devtools-infra", "sonarqube": "devtools-infra",
    "auth0": "devtools-infra", "okta": "devtools-infra", "clerk": "devtools-infra",
    "supabase": "devtools-infra", "firebase": "devtools-infra", "planetscale": "devtools-infra",
    "mongodb": "devtools-infra", "redis": "devtools-infra", "snowflake": "devtools-infra",
    "bigquery": "devtools-infra", "databricks": "devtools-infra", "segment": "devtools-infra",
    "rudderstack": "devtools-infra", "launchdarkly": "devtools-infra", "statsig": "devtools-infra",
    "posthog": "devtools-infra", "mixpanel": "devtools-infra", "amplitude": "devtools-infra",
    "logrocket": "devtools-infra", "fullstory": "devtools-infra", "hotjar": "devtools-infra",
    # Sales, marketing, CRM
    "hubspot": "sales-marketing-crm", "salesforce": "sales-marketing-crm",
    "pipedrive": "sales-marketing-crm", "zoho crm": "sales-marketing-crm",
    "close crm": "sales-marketing-crm", "copper": "sales-marketing-crm",
    "freshsales": "sales-marketing-crm", "attio": "sales-marketing-crm",
    "apollo.io": "sales-marketing-crm", "outreach": "sales-marketing-crm",
    "salesloft": "sales-marketing-crm", "instantly": "sales-marketing-crm",
    "lemlist": "sales-marketing-crm", "mailchimp": "sales-marketing-crm",
    "klaviyo": "sales-marketing-crm", "convertkit": "sales-marketing-crm",
    "activecampaign": "sales-marketing-crm", "brevo": "sales-marketing-crm",
    "sendgrid": "sales-marketing-crm", "postmark": "sales-marketing-crm",
    "customer.io": "sales-marketing-crm", "intercom": "sales-marketing-crm",
    "zendesk": "sales-marketing-crm", "freshdesk": "sales-marketing-crm",
    "help scout": "sales-marketing-crm", "gorgias": "sales-marketing-crm",
    "drift": "sales-marketing-crm", "tidio": "sales-marketing-crm",
    "calendly": "sales-marketing-crm", "cal.com": "sales-marketing-crm",
    "typeform": "sales-marketing-crm", "surveyMonkey": "sales-marketing-crm",
    "jotform": "sales-marketing-crm", "tally": "sales-marketing-crm",
    "webflow": "sales-marketing-crm", "wordpress": "sales-marketing-crm",
    "framer": "sales-marketing-crm", "wix": "sales-marketing-crm",
    "squarespace": "sales-marketing-crm", "shopify": "sales-marketing-crm",
    "woocommerce": "sales-marketing-crm", "semrush": "sales-marketing-crm",
    "ahrefs": "sales-marketing-crm", "moz": "sales-marketing-crm",
    "buffer": "sales-marketing-crm", "hootsuite": "sales-marketing-crm",
    # SaaS & ops
    "notion": "saas-ops", "airtable": "saas-ops", "coda": "saas-ops",
    "smartsheet": "saas-ops", "clickup": "saas-ops", "monday.com": "saas-ops",
    "asana": "saas-ops", "trello": "saas-ops", "confluence": "saas-ops",
    "google workspace": "saas-ops", "microsoft 365": "saas-ops", "slack": "saas-ops",
    "teams": "saas-ops", "zoom": "saas-ops", "loom": "saas-ops",
    "figma": "saas-ops", "miro": "saas-ops", "mural": "saas-ops",
    "docusign": "saas-ops", "pandadoc": "saas-ops", "dropbox": "saas-ops",
    "box": "saas-ops", "quickbooks": "saas-ops", "xero": "saas-ops",
    "stripe": "saas-ops", "chargebee": "saas-ops", "recurly": "saas-ops",
    "paddle": "saas-ops", "ramp": "saas-ops", "brex": "saas-ops",
    "expensify": "saas-ops", "gusto": "saas-ops", "rippling": "saas-ops",
    "bamboohr": "saas-ops", "workday": "saas-ops", "greenhouse": "saas-ops",
    "lever": "saas-ops", "ashby": "saas-ops", "deel": "saas-ops",
    "1password": "saas-ops", "lastpass": "saas-ops", "bitwarden": "saas-ops",
    "twilio": "saas-ops", "aircall": "saas-ops", "dialpad": "saas-ops",
}

# Brand names that are ordinary English words: only a capitalised mention counts.
AMBIGUOUS_BRANDS = {
    "notion", "box", "teams", "make", "writer", "render", "linear", "segment",
    "ramp", "tally", "lever", "copper", "coda", "loom", "zoom", "mural", "wix",
    "buffer", "drift", "close crm", "paddle", "docker", "render", "fly.io",
}

# --------------------------------------------------------------------------------------
# Reddit subreddits (via Arctic Shift mirror) with a niche prior
# --------------------------------------------------------------------------------------
REDDIT_SUBREDDITS = [
    ("SaaS", "saas-ops"),
    ("sysadmin", "devtools-infra"),
    ("devops", "devtools-infra"),
    ("selfhosted", "devtools-infra"),
    ("msp", "devtools-infra"),
    ("ITManagers", "devtools-infra"),
    ("cybersecurity", "devtools-infra"),
    ("aws", "devtools-infra"),
    ("ExperiencedDevs", "devtools-infra"),
    ("smallbusiness", "saas-ops"),
    ("Entrepreneur", "saas-ops"),
    ("startups", "saas-ops"),
    ("agency", "saas-ops"),
    ("consulting", "saas-ops"),
    ("ecommerce", "saas-ops"),
    ("bookkeeping", "saas-ops"),
    ("humanresources", "saas-ops"),
    ("productivity", "saas-ops"),
    ("sales", "sales-marketing-crm"),
    ("marketing", "sales-marketing-crm"),
    ("SEO", "sales-marketing-crm"),
    ("EmailMarketing", "sales-marketing-crm"),
    ("CustomerSuccess", "sales-marketing-crm"),
    ("hubspot", "sales-marketing-crm"),
    ("salesforce", "sales-marketing-crm"),
    ("notion", "saas-ops"),
    ("airtable", "saas-ops"),
    ("zapier", "ai-automation"),
    ("asana", "saas-ops"),
    ("jira", "devtools-infra"),
    ("atlassian", "devtools-infra"),
    ("Zoho", "sales-marketing-crm"),
    ("erp", "saas-ops"),
    ("netsuite", "saas-ops"),
    ("odoo", "saas-ops"),
    ("shopify", "sales-marketing-crm"),
    ("Wordpress", "sales-marketing-crm"),
    ("nocode", "ai-automation"),
    ("lowcode", "ai-automation"),
    ("automation", "ai-automation"),
    ("OpenAI", "ai-automation"),
    ("ClaudeAI", "ai-automation"),
    ("LangChain", "ai-automation"),
    ("ChatGPTCoding", "ai-automation"),
    ("projectmanagement", "saas-ops"),
    ("BusinessIntelligence", "devtools-infra"),
    ("dataengineering", "devtools-infra"),
    ("ProductManagement", "saas-ops"),
]

REDDIT_PAGES = 2

# --------------------------------------------------------------------------------------
# Hacker News queries (Algolia)
# --------------------------------------------------------------------------------------
HN_STORY_QUERIES = [
    '"alternative to"',
    '"looking for" tool',
    '"recommendations"',
    '"switching from"',
    '"best software"',
    '"self-hosted alternative"',
]

HN_COMMENT_QUERIES = [
    '"alternative to"',
    '"any recommendations"',
    '"anyone recommend"',
    '"looking for a tool"',
    '"switching from"',
    '"what do you use for"',
    '"best tool for"',
    '"we are evaluating"',
    '"currently evaluating"',
    '"willing to pay"',
    '"in the market for"',
    '"recommendations for"',
    '"any suggestions"',
    '"looking for software"',
]

# Extended Hacker News queries (v2, 2026-12-26): the 14 base comment queries plus these
# low-cost sweeps widened the candidate pool without adding noise.
HN_EXTRA_COMMENT_QUERIES = [
    "looking for a platform", "looking for a solution", "recommend a crm", "recommend an app",
    "what are you using for", "what does everyone use", "best platform for", "help us choose",
    "vendor recommendations", "need a solution", "need a tool", "pros and cons of",
]

HN_EXTRA_STORY_QUERIES = [
    "alternatives to", "recommendations", "looking for", "best software", "best tool",
    "self-hosted alternative", "switching from", "Ask HN tools", "Ask HN software", "Ask HN stack",
    "Ask HN SaaS", "Ask HN CRM",
]

# Bluesky public search (api.bsky.app, keyless). Volume is high and noisy, so candidates
# pass a strict social gate before scoring (question + software/competitor noun, no promo).
BSKY_SEARCH = "https://api.bsky.app/xrpc/app.bsky.feed.searchPosts"
BSKY_QUERIES = [
    "alternative to", "any recommendations", "anyone recommend", "can anyone recommend",
    "recommendations for", "looking for a tool", "looking for software", "looking for a platform",
    "switching from", "migrating from", "we are evaluating", "what do you use for",
    "what are you using for", "best software for", "best tool for", "willing to pay",
    "in the market for", "any suggestions", "which tool", "which platform",
]

# Discourse communities (/search.json, keyless). Anonymous search allows only a few queries
# per host before HTTP 429, so a 429 stops that host and moves on to the next one.
DISCOURSE_HOSTS = [
    "community.n8n.io", "forum.cursor.com", "community.openai.com", "discuss.huggingface.co",
    "community.asana.com", "community.retool.com", "community.softr.io", "community.shopify.dev",
    "community.grafana.com", "discuss.python.org", "community.coda.io", "forum.obsidian.md",
]
DISCOURSE_QUERIES = ["alternative to", "recommend", "recommendations", "looking for", "switching from"]

# One-request preflight for the Arctic Shift Reddit mirror (no redirect following):
# a 301 self-loop or 500 marks the source unavailable instead of burning the whole budget.
ARCTIC_PREFLIGHT_URL = "https://arctic-shift.photon-reddit.com/api/posts/search"
ARCTIC_PREFLIGHT_PARAMS = {"subreddit": "SaaS", "limit": 1, "sort": "desc"}

STACKEXCHANGE_SITES = ["softwareengineering", "stackoverflow", "serverfault", "salesforce"]
STACKEXCHANGE_QUERIES = ['"alternative to"', '"recommend a tool"', '"looking for a tool"']

LOBSTERS_FEEDS = ["https://lobste.rs/newest.json", "https://lobste.rs/hottest.json"]

# Sources used when --sources is not given (registry order).
# stackexchange is implemented and keyless but its newest indexed question in this
# environment is 2025-10 (zero in-window items), so it stays opt-in.
ALL_SOURCES = ["hn", "lobsters", "discourse", "bluesky", "reddit_arctic", "reddit_oauth"]

# Minimum intent score kept in the published feed
MIN_SCORE = 50
