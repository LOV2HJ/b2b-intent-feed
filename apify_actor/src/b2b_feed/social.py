"""Strict gate for social sources (Bluesky) applied before scoring.

The general filter accepts generic words such as tool / app / platform / server,
which turns chatter into 50-60 point false positives ("your grocery cart is the
best tool for a strong heart"). A social post survives only when it asks a
question, names software or a competitor product, and is not self-promotion.
"""
from __future__ import annotations

import re

from .model import Candidate

SOCIAL_SOURCES = {"bluesky"}

# Generic words (tool, app, platform, server ...) are deliberately absent.
_SOCIAL_SOFTWARE_RE = re.compile(
    r"\b(saas|crm|erp|api|sdk|software|dashboard|hosting|database|cloud|automation|workflow|"
    r"notion|jira|hubspot|salesforce|zapier|slack|stripe|shopify|airtable|asana|"
    r"monday\.com|clickup|quickbooks|xero|mailchimp|klaviyo|intercom|zendesk|datadog|sentry|github|gitlab|"
    r"openai|chatgpt|claude|gemini|cursor|copilot|figma|webflow|wordpress|wix|squarespace|postman|"
    r"docker|kubernetes|aws|azure|gcp|supabase|firebase|linear|attio|pipedrive|n8n|make\.com|"
    r"integromat|langchain|pinecone|weaviate|qdrant|terraform|hcp|dreamhost|vultr|linode|hetzner)\b",
    re.IGNORECASE,
)
_SOCIAL_PROMO_RE = re.compile(
    r"(?:^|\s)(?:meet\s+[A-Z]|introducing\b|we built\b|i built\b|our (?:new )?(?:tool|product|platform)\b|"
    r"try (?:it|us)\b|sign up\b|free trial\b|launch(?:ed|ing)?\b|github\.com/|https?://\S+\.(?:dev|io|app|com/p)\b)",
    re.IGNORECASE,
)


def social_gate(c: Candidate) -> str | None:
    """Return a rejection reason, or None when the post passes the gate."""
    text = c.full_text
    if "?" not in text:
        return "social_no_question"
    if _SOCIAL_PROMO_RE.search(text):
        return "social_promo"
    if not _SOCIAL_SOFTWARE_RE.search(text):
        return "social_no_software_noun"
    return None
