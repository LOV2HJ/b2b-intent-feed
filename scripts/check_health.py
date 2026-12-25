#!/usr/bin/env python3
"""Post-run guard: the published feed must be fresh, complete and well-formed.

Exits non-zero (failing the GitHub Action before it commits) when:
  * fewer than MIN_LEADS leads were published — unless the run is flagged ``degraded``
    (a source unavailable or the degraded window), in which case it is a warning
  * a lead breaks the documented schema
  * the sample / RSS / landing page disagree with the data
  * the run is older than MAX_AGE_HOURS (stale cache or frozen source)
"""
from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from b2b_feed import config
from b2b_feed.export import LEAD_SCHEMA

MIN_LEADS = 8
MAX_AGE_HOURS = 36
REQUIRED = list(LEAD_SCHEMA["required"])
ALL_FIELDS = [
    "id", "intent_score", "title", "url", "source", "source_label", "channel", "author",
    "created_at", "age_hours", "niche", "niche_label", "competitors", "intent_phrases",
    "budget_signal", "team_size_signal", "urgency_signal", "points", "comments",
    "excerpt", "collected_at", "quality_tier",
]

errors: list[str] = []
warnings: list[str] = []


def fail(msg: str) -> None:
    errors.append(msg)


def main(data_dir: str = "data", docs_dir: str = "docs") -> int:
    data_path = Path(data_dir) / "latest_leads.json"
    if not data_path.exists():
        print(f"FAIL: {data_path} missing")
        return 1

    payload = json.loads(data_path.read_text())
    leads = payload.get("leads", [])
    stats = payload.get("stats", {})
    degraded = bool(payload.get("degraded"))
    reasons = payload.get("degraded_reasons") or []

    if len(leads) < MIN_LEADS:
        if degraded:
            warnings.append(f"degraded run: only {len(leads)} leads published "
                            f"(minimum {MIN_LEADS} relaxed; reasons={reasons})")
        else:
            fail(f"only {len(leads)} leads published (minimum {MIN_LEADS})")
    if degraded and not reasons:
        fail("degraded=true but degraded_reasons is empty")
    if stats.get("leads") != len(leads):
        fail(f"stats.leads={stats.get('leads')} does not match {len(leads)} lead objects")

    generated = datetime.fromisoformat(payload["generated_at"].replace("Z", "+00:00"))
    age_h = (datetime.now(timezone.utc) - generated).total_seconds() / 3600
    if age_h > MAX_AGE_HOURS:
        fail(f"feed is {age_h:.1f}h old (max {MAX_AGE_HOURS})")

    seen_ids = set()
    for i, lead in enumerate(leads):
        missing = [f for f in ALL_FIELDS if f not in lead]
        if missing:
            fail(f"lead #{i} missing fields {missing}")
            continue
        if list(lead.keys()) != ALL_FIELDS:
            fail(f"lead #{i} field order changed (schema drift)")
        if not (0 <= lead["intent_score"] <= 100):
            fail(f"lead #{i} score out of range: {lead['intent_score']}")
        if not str(lead["url"]).startswith("http"):
            fail(f"lead #{i} has non-http url: {lead['url']}")
        if lead["niche"] not in config.NICHES:
            fail(f"lead #{i} unknown niche: {lead['niche']}")
        if lead["id"] in seen_ids:
            fail(f"duplicate lead id: {lead['id']}")
        seen_ids.add(lead["id"])

    scores = [l["intent_score"] for l in leads]
    if scores and scores != sorted(scores, reverse=True):
        fail("leads are not sorted by intent_score")

    # sample + RSS + landing page agree with the data
    docs = Path(docs_dir)
    expected = min(config.SAMPLE_SIZE, len(leads))
    sample_path = docs / "sample.json"
    if not sample_path.exists():
        fail("docs/sample.json missing")
    else:
        sample = json.loads(sample_path.read_text())
        if sample.get("sample_size") != expected or len(sample.get("leads", [])) != expected:
            fail(f"sample has {len(sample.get('leads', []))} leads, expected {expected}")
        if sample.get("total_leads") != len(leads):
            fail("sample.total_leads does not match the full feed")

    feed = docs / "feed.xml"
    if not feed.exists():
        fail("docs/feed.xml missing")
    else:
        try:
            items = ET.parse(feed).getroot().find("channel").findall("item")
            if len(items) != expected:
                fail(f"RSS has {len(items)} items, expected {expected}")
        except ET.ParseError as e:
            fail(f"feed.xml is not valid XML: {e}")

    index = docs / "index.html"
    if not index.exists():
        fail("docs/index.html missing")
    else:
        html = index.read_text()
        if "{{" in html:
            fail("landing page still contains template placeholders")
        if str(len(leads)) not in html:
            fail("landing page does not show the current lead count")

    for src in payload.get("sources", []):
        if src["status"] in ("error", "unavailable"):
            warnings.append(f"source {src['id']} {src['status']}: "
                            f"{src.get('notes') or src.get('errors')}")
        elif src["status"] == "partial":
            warnings.append(f"source {src['id']} partial: "
                            f"{src.get('notes') or src.get('errors')}")
        elif src["status"] == "skipped":
            warnings.append(f"source {src['id']} skipped: "
                            f"{src.get('notes') or src.get('errors')}")

    print(f"leads={len(leads)} avg_score={stats.get('avg_score')} "
          f"raw={stats.get('raw_candidates')} niches={stats.get('by_niche')} "
          f"degraded={degraded}{(' ' + str(reasons)) if degraded else ''}")
    for w in warnings:
        print(f"WARN: {w}")
    if errors:
        for e in errors:
            print(f"FAIL: {e}")
        return 1
    print("OK: feed is healthy" + (" (degraded)" if degraded else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
